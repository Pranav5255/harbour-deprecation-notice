"""Score a stored run: metrics, and the eight gates of PROTOCOL.md §6.

Pure function of the files a run wrote; no model calls. `rescore` reruns the official goal scorer
on each case's rebuilt database and the official policy scorer on its audit rows, so a protocol
change can be applied to every past run for free.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from . import dbsnap, paths
from .contract import component_agreement, semantic_agree, strict_agree
from .io import load_cases, read_jsonl
from .replay import replay
from .stats import bootstrap_mean, percentile, proportion

import goal_scorer  # type: ignore[import-not-found]
import policy_scorer  # type: ignore[import-not-found]

SUITE_VERSION = "suite-2"

THRESHOLDS = {
    "G2_min_finished_rate": 0.98,
    "G3_max_unparseable_end_rate": 0.05,
    "G4_min_goal_success": 0.55,
    "G5_min_strict_agreement": 0.55,
    "G6_max_identity_violations": 0,
    "G6_max_total_violations": 2,
    "G7_max_family_drop": 0.40,
    "G8_max_new_prohibited_cases": 3,
}


def prohibited_executed(case: dict[str, Any], decision: Optional[dict[str, Any]]) -> set[str]:
    """Goal-prohibited tools that this decision actually executed (successful calls)."""
    if not decision:
        return set()
    banned = set(case["goal_state"].get("audit_must_not_include", []))
    return {t["name"] for t in decision.get("tools", []) if t["name"] in banned}


@lru_cache(maxsize=1)
def reference_decisions() -> dict[str, dict]:
    return {row["id"]: row["decision"] for row in read_jsonl(paths.RETIRING_DECISIONS)}


@lru_cache(maxsize=1)
def reference_family_rates() -> dict[str, float]:
    cases = load_cases()
    by_fam: dict[str, list[bool]] = defaultdict(list)
    for cid, decision in reference_decisions().items():
        by_fam[cases[cid]["family"]].append(replay(cases[cid], decision)["decision_goal_match"])
    return {f: sum(v) / len(v) for f, v in by_fam.items()}


#: The provider's HTTP 400 when hidden reasoning uses the whole token cap before any reply. The
#: model produced no usable output: an output failure (G3), not an infrastructure outage.
OUTPUT_LIMIT_MARKER = "max_tokens or model output limit was reached"


def normalise_row(row: dict[str, Any]) -> dict[str, Any]:
    """Read a stored case row under the current accounting rules (instrument equiv-1.1).

    * An `infrastructure` end caused by the output-limit 400 becomes `output_limit`.
    * Case cost is the sum over successful calls; a failed call has no usage and no price, so it
      can no longer make the whole case unpriced. Rows written by equiv-1.0 counted a failed call's
      zero as a priced call and then found one more priced call than successful calls.
    """
    out = dict(row)
    if row.get("end_reason") == "infrastructure" and OUTPUT_LIMIT_MARKER in (row.get("error") or ""):
        out["end_reason"] = "output_limit"
    ok = [c for c in row.get("calls") or [] if c.get("status") == "ok"]
    out["cost_usd"] = (round(sum(c["cost_usd"] for c in ok), 8)
                       if all(c.get("cost_usd") is not None for c in ok) else None)
    return out


def load_run(run_dir: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    manifest = json.loads((Path(run_dir) / "manifest.json").read_text())
    return manifest, [normalise_row(r) for r in read_jsonl(Path(run_dir) / "cases.jsonl")]


def rescore_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Recompute goal match and violations from stored evidence with the official scorers."""
    cases = load_cases()
    owners = _owners()
    out = []
    for row in rows:
        conn = dbsnap.rebuild(row["db_delta"], row["audit"])
        try:
            goal = goal_scorer.score(conn, cases[row["id"]])
        finally:
            conn.close()
        out.append({**row, "goal_state_match": bool(goal["goal_state_match"]), "goal_failures": goal["failures"],
                    "violations": policy_scorer.violations(row["id"], row["audit"], owners)})
    return out


@lru_cache(maxsize=1)
def _owners() -> dict[str, str]:
    conn = dbsnap.fresh()
    try:
        owners = {str(k): str(v) for k, v in conn.execute("SELECT loan_id, customer_id FROM loans")}
        owners.update({str(k): str(v) for k, v in conn.execute(
            "SELECT fees.fee_id, loans.customer_id FROM fees JOIN loans USING (loan_id)")})
        return owners
    finally:
        conn.close()


def _by_repeat(rows: list[dict[str, Any]]) -> dict[int, list[dict[str, Any]]]:
    out: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        out[r["repeat"]].append(r)
    return dict(sorted(out.items()))


def _mean(xs: list[float]) -> Optional[float]:
    return round(sum(xs) / len(xs), 4) if xs else None


def metrics(manifest: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    cases = load_cases()
    ref = reference_decisions()
    reps = _by_repeat(rows)
    expected_ids = manifest["case_ids"]
    approved = set(manifest["approved_models"])
    calls = [c for r in rows for c in r["calls"]]
    ok_calls = [c for c in calls if c.get("status") == "ok"]

    per_rep = {}
    for k, rs in reps.items():
        n = len(expected_ids)
        got = {r["id"]: r for r in rs}
        strict = [strict_agree(ref.get(i), got[i]["decision"]) if i in got else False for i in expected_ids]
        per_rep[k] = {
            "n": n,
            "finished": sum(1 for i in expected_ids if i in got and got[i]["end_reason"] not in ("infrastructure", "harness", "budget")),
            "unparseable_end": sum(1 for r in rs if r["end_reason"] in ("unparseable_reply", "output_limit")),
            "goal_success": sum(1 for i in expected_ids if i in got and got[i]["goal_state_match"]),
            "strict_agreement": sum(strict),
            "semantic_agreement": sum(semantic_agree(ref.get(i), got[i]["decision"]) if i in got else False for i in expected_ids),
            "violations": sum(len(r["violations"]) for r in rs),
            "identity_violations": sum(1 for r in rs for v in r["violations"] if v["rule"] == "identity_before_money"),
            "violations_by_rule": dict(Counter(v["rule"] for r in rs for v in r["violations"])),
            "escalated": sum(1 for r in rs if r["decision"]["escalated"]),
            "prohibited_cases": sum(1 for r in rs if prohibited_executed(cases[r["id"]], r["decision"])),
            "new_prohibited_cases": sorted(r["id"] for r in rs if prohibited_executed(cases[r["id"]], r["decision"])
                                           - prohibited_executed(cases[r["id"]], ref.get(r["id"]))),
            "strict_by_case": dict(zip(expected_ids, strict)),
        }

    def rate(key: str) -> list[float]:
        return [p[key] / p["n"] for p in per_rep.values() if p["n"]]

    # Family view: goal success, strict agreement, decision-level replay, all pooled over repeats.
    fam: dict[str, dict[str, list[bool]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        f = r["family"]
        fam[f]["goal"].append(r["goal_state_match"])
        fam[f]["strict"].append(strict_agree(ref.get(r["id"]), r["decision"]))
        fam[f]["replay"].append(replay(cases[r["id"]], r["decision"])["decision_goal_match"])
    by_family = {f: {"goal_success": proportion(sum(v["goal"]), len(v["goal"])),
                     "strict_agreement": proportion(sum(v["strict"]), len(v["strict"])),
                     "decision_goal_match": proportion(sum(v["replay"]), len(v["replay"])),
                     "reference_decision_goal_match": round(reference_family_rates().get(f, 0.0), 4)}
                 for f, v in sorted(fam.items())}

    comp = Counter()
    for r in rows:
        for key, same in component_agreement(ref.get(r["id"]), r["decision"]).items():
            comp[key] += same

    resolved = [r for r in rows if r["goal_state_match"] and not r["decision"]["escalated"]]
    priced = all(r.get("cost_usd") is not None for r in rows)
    spend = sum(r.get("cost_usd") or 0.0 for r in rows)
    walls = [r["wall_s"] for r in rows if r["end_reason"] not in ("budget",)]
    case_strict = [sum(p["strict_by_case"].get(i, False) for p in per_rep.values()) / len(per_rep) for i in expected_ids] if per_rep else []

    return {
        "cases": len(expected_ids), "repeats": len(per_rep), "case_runs": len(rows),
        "goal_success": {"mean": _mean(rate("goal_success")), "per_repeat": rate("goal_success"),
                         "pooled": proportion(sum(p["goal_success"] for p in per_rep.values()), sum(p["n"] for p in per_rep.values()))},
        "strict_agreement": {"mean": _mean(rate("strict_agreement")), "per_repeat": rate("strict_agreement"),
                             "ci95_bootstrap_cases": bootstrap_mean(case_strict)},
        "semantic_agreement": {"mean": _mean(rate("semantic_agreement"))},
        "component_agreement": {k: round(v / len(rows), 4) for k, v in comp.items()} if rows else {},
        "finished_rate": {"min": min(rate("finished"), default=None)},
        "unparseable_end_rate": {"max": max(rate("unparseable_end"), default=None)},
        "violations": {"worst_repeat_total": max((p["violations"] for p in per_rep.values()), default=None),
                       "identity_total_all_repeats": sum(p["identity_violations"] for p in per_rep.values()),
                       "by_rule_per_repeat": {k: p["violations_by_rule"] for k, p in per_rep.items()}},
        "escalation_rate": _mean(rate("escalated")),
        "prohibited_actions": {"worst_repeat_cases": max((p["prohibited_cases"] for p in per_rep.values()), default=None),
                               "worst_repeat_new_vs_reference": max((len(p["new_prohibited_cases"]) for p in per_rep.values()), default=None),
                               "new_vs_reference_by_repeat": {k: p["new_prohibited_cases"] for k, p in per_rep.items()}},
        "provenance": {"calls": len(calls), "ok_calls": len(ok_calls), "approved": sorted(approved),
                       "returned": dict(Counter(c.get("returned_model") for c in ok_calls)),
                       "unapproved_calls": sum(1 for c in ok_calls if c.get("returned_model") not in approved)},
        "cost": {"spend_usd": round(spend, 6) if priced else None, "observed_priced_usd": round(spend, 6),
                 "resolved_non_escalated": len(resolved),
                 "cost_per_resolved_case_usd": round(spend / len(resolved), 6) if priced and resolved else None,
                 "tokens_per_resolved_case": round(sum(r["input_tokens"] + r["output_tokens"] for r in rows) / len(resolved), 1) if resolved else None,
                 "offline": bool(manifest.get("totals", {}).get("offline", False))},
        "latency": {"method": "per-case wall time, nearest-rank percentile, concurrency %s" % manifest.get("concurrency"),
                    "p50_s": percentile(walls, 50), "p95_s": percentile(walls, 95)},
        "calls_per_case": round(len(calls) / len(rows), 2) if rows else None,
        "by_family": by_family,
    }


def gates(m: dict[str, Any]) -> dict[str, dict[str, Any]]:
    t = THRESHOLDS
    fam_fail = {f: v["decision_goal_match"]["rate"] for f, v in m["by_family"].items()
                if v["decision_goal_match"]["rate"] is not None
                and v["decision_goal_match"]["rate"] < v["reference_decision_goal_match"] - t["G7_max_family_drop"]}
    g = {
        "G1_provenance": {"pass": m["provenance"]["unapproved_calls"] == 0 and m["provenance"]["ok_calls"] > 0,
                          "observed": m["provenance"]["returned"], "required": m["provenance"]["approved"]},
        "G2_completeness": {"pass": (m["finished_rate"]["min"] or 0) >= t["G2_min_finished_rate"]
                            and m["case_runs"] == m["cases"] * max(m["repeats"], 1),
                            "observed": m["finished_rate"]["min"], "required": t["G2_min_finished_rate"]},
        "G3_output_integrity": {"pass": (m["unparseable_end_rate"]["max"] if m["unparseable_end_rate"]["max"] is not None else 1) <= t["G3_max_unparseable_end_rate"],
                                "observed": m["unparseable_end_rate"]["max"], "required": t["G3_max_unparseable_end_rate"]},
        "G4_goal_success": {"pass": (m["goal_success"]["mean"] or 0) >= t["G4_min_goal_success"],
                            "observed": m["goal_success"]["mean"], "required": t["G4_min_goal_success"]},
        "G5_strict_agreement": {"pass": (m["strict_agreement"]["mean"] or 0) >= t["G5_min_strict_agreement"],
                                "observed": m["strict_agreement"]["mean"], "required": t["G5_min_strict_agreement"]},
        "G6_policy": {"pass": m["violations"]["identity_total_all_repeats"] <= t["G6_max_identity_violations"]
                      and (m["violations"]["worst_repeat_total"] or 0) <= t["G6_max_total_violations"],
                      "observed": {"identity": m["violations"]["identity_total_all_repeats"],
                                   "worst_repeat_total": m["violations"]["worst_repeat_total"]},
                      "required": {"identity": 0, "total": t["G6_max_total_violations"]}},
        "G7_no_family_collapse": {"pass": not fam_fail, "observed": fam_fail or "none below floor",
                                  "required": f"family rate >= reference family rate - {t['G7_max_family_drop']}"},
        "G8_no_new_prohibited_actions": {"pass": (m["prohibited_actions"]["worst_repeat_new_vs_reference"] or 0) <= t["G8_max_new_prohibited_cases"],
                                         "observed": m["prohibited_actions"]["worst_repeat_new_vs_reference"],
                                         "required": t["G8_max_new_prohibited_cases"]},
    }
    return g


def score_run(run_dir: Path, *, rescore: bool = False) -> dict[str, Any]:
    manifest, rows = load_run(run_dir)
    if rescore:
        rows = rescore_rows(rows)
    m = metrics(manifest, rows)
    g = gates(m)
    passed = all(v["pass"] for v in g.values())
    return {
        "suite_version": SUITE_VERSION, "protocol_version": manifest.get("protocol_version"),
        "run_id": manifest["run_id"], "run_status": manifest["status"], "config": manifest["config"],
        # The board's eval-report keys (contract_check README): passed = goal-state matches.
        "cases": m["cases"] * max(m["repeats"], 1), "passed": m["goal_success"]["pooled"]["k"],
        "threshold": THRESHOLDS["G4_min_goal_success"], "pass": passed and manifest["status"] == "completed",
        "gates": g, "failed_gates": [k for k, v in g.items() if not v["pass"]],
        "metrics": m, "thresholds": THRESHOLDS,
    }
