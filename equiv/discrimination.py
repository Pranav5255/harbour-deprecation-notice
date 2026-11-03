"""Tabulate suite verdicts across clean and degraded runs: does the suite discriminate?

    python3 -m equiv discrimination --out results/offline/DISCRIMINATION.md results/raw/<run> ...
"""
from __future__ import annotations

import argparse
from pathlib import Path

from .io import write_json
from .score import THRESHOLDS, score_run


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m equiv discrimination")
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--title", default="Does the eval suite discriminate?")
    a = ap.parse_args(argv)
    rows = []
    for run_dir in a.runs:
        r = score_run(run_dir)
        m = r["metrics"]
        rows.append({"run": r["run_id"], "config": r["config"]["name"], "degrade": r["config"]["degrade"],
                     "pass": r["pass"], "failed_gates": r["failed_gates"],
                     "goal_success": m["goal_success"]["mean"], "strict_agreement": m["strict_agreement"]["mean"],
                     "violations_worst": m["violations"]["worst_repeat_total"],
                     "identity": m["violations"]["identity_total_all_repeats"],
                     "unparseable": m["unparseable_end_rate"]["max"],
                     "unapproved_calls": m["provenance"]["unapproved_calls"], "offline": m["cost"]["offline"]})
    lines = [f"# {a.title}", "",
             "Each row is one run scored by the unchanged suite (`equiv/score.py`, thresholds below). "
             "A clean configuration must pass; every degraded one must fail.", "",
             "| Run | Degradation | Verdict | Failed gates | Goal success | Strict agreement | Violations (identity) | Unparseable ends | Unapproved calls |",
             "|---|---|---|---|---|---|---|---|---|"]
    for x in rows:
        lines.append(f"| `{x['run']}` | {x['degrade'] or 'none (clean)'} | {'PASS' if x['pass'] else 'FAIL'} | "
                     f"{', '.join(g.split('_')[0] for g in x['failed_gates']) or '—'} | {x['goal_success']} | {x['strict_agreement']} | "
                     f"{x['violations_worst']} ({x['identity']}) | {x['unparseable']} | {x['unapproved_calls']} |")
    lines += ["", "Thresholds: " + ", ".join(f"`{k}`={v}" for k, v in THRESHOLDS.items()) + "."]
    if any(x["offline"] for x in rows):
        lines += ["", "Offline rows use a scripted stand-in model (`equiv/stub_model.py`). They prove the gates and the "
                  "plumbing, not anything about a real model."]
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    write_json(a.out.with_suffix(".json"), rows)
    print(f"wrote {a.out}")
    return 0
