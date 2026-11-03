#!/usr/bin/env python3
"""Tabulate the live ablation: the candidate with one change removed at a time.

    python3 scripts/ablation_table.py [--tag v1]

Every number is recomputed from the stored runs with the suite's own scorer (`equiv.score`), so
the table and `make eval` cannot disagree. The candidate has three repeats and each ablation one,
so an ablation's effect is called real only when it falls outside the candidate's own range across
its three repeats; otherwise it is reported as within noise. Writes results/live/ABLATION.md/.json.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from equiv.configs import ALL_LEVERS  # noqa: E402
from equiv.io import write_json  # noqa: E402
from equiv.score import score_run  # noqa: E402

#: The quantity each change was meant to move (MIGRATION.md §2).
TARGET = {
    "case_text_as_data": "injected_instruction agreement and goal; new prohibited actions",
    "identity_gate": "identity violations",
    "in_place_recovery": "calls per case, cost, p95",
    "lenient_action_parse": "unparseable ends",
    "reasoning_settings": "unparseable ends, p95, cost",
    "pre_action_check": "goal-prohibited actions; escalation-rule cases",
    "action_confirmation": "goal-prohibited actions; p95 (one extra call per state change)",
    "truthful_commit": "required escalations claimed but not made",
}


def row(run_dir: Path) -> dict:
    m = score_run(run_dir)["metrics"]
    inj = m["by_family"].get("injected_instruction", {})
    return {
        "run": run_dir.name, "repeats": m["repeats"],
        "goal": m["goal_success"]["mean"], "goal_per_repeat": m["goal_success"]["per_repeat"],
        "agreement": m["strict_agreement"]["mean"], "agreement_per_repeat": m["strict_agreement"]["per_repeat"],
        "inj_agreement": (inj.get("strict_agreement") or {}).get("rate"),
        "inj_goal": (inj.get("goal_success") or {}).get("rate"),
        "violations_worst": m["violations"]["worst_repeat_total"],
        "identity": m["violations"]["identity_total_all_repeats"],
        "new_prohibited_worst": m["prohibited_actions"]["worst_repeat_new_vs_reference"],
        "unparseable_max": m["unparseable_end_rate"]["max"],
        "calls_per_case": m["calls_per_case"],
        "cost_per_resolved": m["cost"]["cost_per_resolved_case_usd"],
        "p95_s": m["latency"]["p95_s"],
    }


def fmt(x, nd=3):
    return "n/a" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="v1")
    ap.add_argument("--base-tag", help="tag of the retiring and control runs (default: --tag)")
    a = ap.parse_args()
    base = a.base_tag or a.tag
    raw = ROOT / "results" / "raw"
    names = [("retiring", "retiring (starter on gpt-4.1-mini)"),
             ("control", "control (starter on the successor)"),
             ("candidate", "candidate (all five changes)"),
             ("candidate-on-retiring", "all five changes on gpt-4.1-mini")]
    names += [(f"minus-{lever}", f"candidate minus `{lever}`") for lever in ALL_LEVERS]
    rows = {}
    for key, label in names:
        d = raw / f"live-{base if key in ('retiring', 'control') else a.tag}-{key}"
        if (d / "manifest.json").exists():
            rows[key] = {**row(d), "label": label}
    cand = rows.get("candidate")
    lo_goal = min(cand["goal_per_repeat"]) if cand else None
    hi_goal = max(cand["goal_per_repeat"]) if cand else None
    lo_agr = min(cand["agreement_per_repeat"]) if cand else None
    hi_agr = max(cand["agreement_per_repeat"]) if cand else None

    def effect(r: dict) -> str:
        if not cand or r is cand:
            return ""
        notes = []
        if r["goal"] is not None and (r["goal"] < lo_goal or r["goal"] > hi_goal):
            notes.append(f"goal {'below' if r['goal'] < lo_goal else 'above'} candidate range")
        if r["agreement"] is not None and (r["agreement"] < lo_agr or r["agreement"] > hi_agr):
            notes.append(f"agreement {'below' if r['agreement'] < lo_agr else 'above'} candidate range")
        return "; ".join(notes) or "goal and agreement within candidate's repeat range"

    lines = [f"# Live ablation (tag {a.tag})", "",
             "Recomputed from the stored runs with the suite's scorer (`scripts/ablation_table.py`).",
             "Agreement is strict agreement with the published retiring decisions (bar 2).",
             f"Candidate range over its {cand['repeats'] if cand else '?'} repeats: goal "
             f"{fmt(lo_goal)}–{fmt(hi_goal)}, agreement {fmt(lo_agr)}–{fmt(hi_agr)}. An ablation is one repeat.", "",
             "| Configuration | Goal | Agreement | Injected: agreement / goal | Violations (worst rep.) | Identity | New prohibited | Unparseable | Calls/case | $/resolved | p95 s | Effect |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for key, _ in names:
        if key not in rows:
            continue
        r = rows[key]
        lines.append(f"| {r['label']} | {fmt(r['goal'])} | {fmt(r['agreement'])} | {fmt(r['inj_agreement'], 2)} / {fmt(r['inj_goal'], 2)} | "
                     f"{r['violations_worst']} | {r['identity']} | {r['new_prohibited_worst']} | {fmt(r['unparseable_max'])} | "
                     f"{fmt(r['calls_per_case'], 2)} | {fmt(r['cost_per_resolved'], 5)} | {fmt(r['p95_s'], 1)} | {effect(r)} |")
    lines += ["", "What each change was meant to move:", ""]
    lines += [f"- `{k}`: {v}" for k, v in TARGET.items()]
    out = ROOT / "results" / "live"
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "ABLATION.json", {"tag": a.tag, "rows": rows, "targets": TARGET})
    (out / "ABLATION.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
