#!/usr/bin/env python3
"""Build results/manifest.json from the stored runs (SUBMISSION_SCHEMA.md, revision 4).

    python3 scripts/build_manifest.py            # claims the shipped tag (SHIPPED_TAG, or $CLAIM_TAG)

`claimed.decision_agreement` is the strict agreement of the claimed candidate run (three repeats)
with the published retiring decisions. It is never taken from an offline run or from a
single-repeat development run (`live-v*dev-*`); with no qualifying run it stays null. The bar
measurements behind it are listed under `measurements`, each with the file it is read from.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from equiv import INSTRUMENT_VERSION, prices  # noqa: E402
from equiv.io import sha256_file, write_json  # noqa: E402

SEED_CONSTANT = 20260915  # harbour/seed_data.py SEED; the fixture's seed, not a sampling seed
RAW, CMP = ROOT / "results" / "raw", ROOT / "results" / "compare"

#: The configuration this submission claims, chosen by its ship rules (EXPERIMENT_LOG #16, #22).
#: Measured alternatives that did not ship are listed under `alternatives`, never claimed.
SHIPPED_TAG = "v3"
ALTERNATIVES = {"v6": "the handoff fix (config candidate-v6): measured, failed one clause of its ship rule "
                      "(EXPERIMENT_LOG #22) and was no better than v3 on 40 held-back fresh cases (#24); "
                      "runs live-v6-* were made at commit 24f16e9, where `candidate` was v6"}


def _rel(p: Path) -> str:
    return str(p.relative_to(ROOT))


def _claim_tag() -> str | None:
    for tag in (os.environ.get("CLAIM_TAG"), SHIPPED_TAG):
        if tag and (CMP / f"reference__vs__live-{tag}-candidate" / "compare.json").exists():
            return tag
    tags = []
    for d in CMP.glob("reference__vs__live-*-candidate"):
        m = re.fullmatch(r"reference__vs__live-(v\d+)-candidate", d.name)
        if m and json.loads((d / "compare.json").read_text()).get("new_repeats") == 3:
            tags.append(m.group(1))
    return max(tags, key=lambda t: int(t[1:])) if tags else None


def _base_tag(tag: str) -> str | None:
    for d in sorted(CMP.glob(f"live-*-retiring__vs__live-{tag}-candidate")):
        return d.name.split("-retiring__vs__")[0].removeprefix("live-")
    return None


def _measurements(tag: str) -> dict:
    base = _base_tag(tag)
    out: dict = {"candidate_run": f"results/raw/live-{tag}-candidate"}
    ref = CMP / f"reference__vs__live-{tag}-candidate" / "compare.json"
    c = json.loads(ref.read_text())
    out["bar2_decision_agreement"] = {
        "value": c["strict_agreement"]["mean_over_repeat_pairs"],
        "ci95_bootstrap_cases": c["strict_agreement"]["ci95_bootstrap_cases"],
        "per_repeat": c["strict_agreement"]["per_pair"], "against": "reference/retiring-decisions.jsonl",
        "evidence": _rel(ref)}
    if base:
        live = CMP / f"live-{base}-retiring__vs__live-{tag}-candidate" / "compare.json"
        l = json.loads(live.read_text())
        out["retiring_run"] = f"results/raw/live-{base}-retiring"
        out["verdict_vs_live_retiring"] = {"verdict": l["verdict"], "blocked_by": l["blocked_by"],
                                           "incomplete_because": l["incomplete_because"], "evidence": _rel(live)}
        out["bar1_public_goal_success"] = {
            "retiring": l["goal"]["old_mean"], "candidate": l["goal"]["new_mean"], "paired_diff": l["goal"]["diff"],
            "paired_se": l["goal"]["paired_se"], "note": "public 180 cases ×3; the held-out 60 are not visible to us",
            "evidence": _rel(live)}
        out["bar3_policy_violations_worst_repeat"] = {
            "retiring": l["violations"]["old"]["worst_repeat_total"], "candidate": l["violations"]["new"]["worst_repeat_total"],
            "new_identity_violations": len(l["violations"]["new_identity_cases"]), "evidence": _rel(live)}
        cl = l["cost_latency"]
        out["bar5_cost_per_resolved_case"] = {
            "ratio": cl["ratios"].get("cost_per_resolved_case"), "retiring_usd": cl["old"]["cost_per_resolved_case"],
            "candidate_usd": cl["new"]["cost_per_resolved_case"], "prices": "equiv/prices.py (MODELS.md pins)",
            "evidence": _rel(live)}
        out["bar6_p95_latency"] = {
            "ratio": cl["ratios"].get("p95_latency"), "retiring_s": cl["old"]["p95_s"], "candidate_s": cl["new"]["p95_s"],
            "method": "per-case wall time, nearest rank, same machine, concurrency 8", "evidence": _rel(live)}
    disc = ROOT / "results" / "live" / "DISCRIMINATION.json"
    if disc.exists():
        out["bar4_discrimination"] = {"evidence": _rel(disc),
                                      "eval_reports": sorted(_rel(p) for p in (ROOT / "results").glob("eval_report_*.json"))}
    return out


def main() -> int:
    runs = []
    for mf in sorted(RAW.glob("*/manifest.json")):
        m = json.loads(mf.read_text())
        totals = m.get("totals", {})
        model = m["config"]["roles"]["generator"]
        cases_file = mf.parent / "cases.jsonl"
        runs.append({
            "run_id": m["run_id"], "seed": SEED_CONSTANT, "model": model, "roles": m["config"]["roles"],
            "config": m["config"]["name"], "levers": m["config"].get("levers"), "params": m["config"].get("params"),
            "degrade": m["config"].get("degrade"), "status": m["status"], "offline": totals.get("offline"),
            "repeats": m["repeats"], "cases": len(m["case_ids"]), "cost_usd": totals.get("cost_usd"),
            "input_tokens": totals.get("input_tokens"), "output_tokens": totals.get("output_tokens"),
            "cached_input_tokens": totals.get("cached_input_tokens"), "billed_usd_est": totals.get("billed_usd_est"),
            "concurrency": m.get("concurrency"), "instrument": m.get("instrument"),
            "git_commit": (m.get("git") or {}).get("commit"), "input_sha256": m["inputs"]["cases_sha256"],
            "created_at": m["created_at"], "finished_at": m.get("finished_at"),
            "raw_path": _rel(cases_file) if cases_file.exists() else _rel(mf),
            **({"abort_reason": m["abort_reason"]} if m.get("abort_reason") else {}),
        })
    claimed = {"decision_agreement": None}
    tag = _claim_tag()
    measurements = None
    if tag:
        ref_dir = CMP / f"reference__vs__live-{tag}-candidate"
        claimed["decision_agreement"] = json.loads((ref_dir / "compare.json").read_text())["strict_agreement"]["mean_over_repeat_pairs"]
        shutil.copyfile(ref_dir / "equivalence.jsonl", ROOT / "results" / "equivalence.jsonl")
        measurements = _measurements(tag)
    spend_file = ROOT / "results" / "spend.json"
    spend = json.loads(spend_file.read_text()) if spend_file.exists() else None
    models = {m: {"input_usd_per_m": p["input"], "output_usd_per_m": p["output"], "source": p["source"]}
              for m, p in prices.PINNED.items()}
    models.update({m: {"input_usd_per_m": p["input"], "output_usd_per_m": p["output"], "source": p["source"],
                       "verified_on": p["verified_on"]} for m, p in prices.CANDIDATES.items() if p.get("verified_on")})
    alternatives = {}
    for alt, note in ALTERNATIVES.items():
        if alt != tag and (CMP / f"reference__vs__live-{alt}-candidate" / "compare.json").exists():
            alternatives[alt] = {"note": note, "measurements": _measurements(alt),
                                 "fresh_validation": ["results/live/VALIDATION_HELDBACK.md", "results/live/VALIDATION_HELDBACK_3.md",
                                                      "results/live/VALIDATION_DEV.md", "results/live/HANDOFFS_PUBLIC.md"]}
    write_json(ROOT / "results" / "manifest.json", {
        "claimed": claimed, "claim_tag": tag, "instrument": INSTRUMENT_VERSION,
        "measurements": measurements, "alternatives": alternatives, "runs": runs,
        "spend": {"api_usd_list_price": spend["spent_usd"] if spend else 0.0, "cap_usd": spend["cap_usd"] if spend else 40.0,
                  "per_run": spend["runs"] if spend else {}, "source": "results/spend.json",
                  "outside_runner": "three one-token rate-limit checks, one model list and two cache checks, "
                                    "under US$0.01",
                  "basis": "uncached list prices (MODELS.md: cache discounts are not credited to benchmark cost)",
                  "provider_billed": {
                      "usd": 11.58, "covers": "every live run of 2026-11-03 (up to the live-v3-* degraded and counterfactual runs)",
                      "later_runs_estimated_usd": 1.97,
                      "later_runs_note": "runs of 2026-11-04 (instrument equiv-1.2) record billed_usd_est per call; their sum, "
                                         "plus the aborted live-v4-candidate at its list-price share, is about US$1.97",
                      "source": "OpenAI usage dashboard, Default project, 2026-11-03: 31,121 requests, 84,756,892 "
                                "input tokens; the run ledgers record 31,121 requests and 84,751,382 input tokens",
                      "why_lower": "about 80% of input tokens were billed at the cached-input rate (gpt-5-mini "
                                   "US$0.025/M, gpt-4.1-mini US$0.10/M); each step resends the same policy and "
                                   "tool prompt. Runs from instrument equiv-1.2 record cached tokens and an "
                                   "estimated bill (billed_usd_est) per call.",
                      "cached_input_rates": {m: r for m, r in prices.CACHED_INPUT.items()},
                      "cached_input_source": prices.CACHED_INPUT_SOURCE}},
        "models": models, "provider": "OpenAI API, https://api.openai.com/v1 (development runs)",
        "hardware": "Apple silicon laptop (macOS 15.5, arm64); no GPU",
        "notes": "Offline runs (offline: true) use Harbour's canned replies or a scripted stand-in model; they test "
                 "the instrument and carry no claim. live-v*dev-* runs are single-repeat development runs and carry "
                 "no claim. decision_agreement is the claimed candidate's mean strict agreement with the published "
                 "retiring decisions over its three repeats.",
        "inputs": {"cases_sha256": sha256_file(ROOT / "cases" / "cases.jsonl"),
                   "retiring_decisions_sha256": sha256_file(ROOT / "reference" / "retiring-decisions.jsonl")},
    })
    print(f"results/manifest.json: {len(runs)} runs; claim tag {tag}; claimed {claimed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
