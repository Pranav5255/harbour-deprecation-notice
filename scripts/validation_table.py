#!/usr/bin/env python3
"""Tabulate runs on the fresh validation cases (validation/cases.jsonl) or on the public 180.

    python3 scripts/validation_table.py --out results/live/VALIDATION.md RUN_DIR [RUN_DIR ...]

Counts what "giving up too easily" and "not giving up when it should" look like in the record:
- unnecessary handoffs: escalated where the goal does not require it, and the goal failed;
- missed handoffs: the goal requires an escalation and none happened;
- prohibited attempts: a goal-prohibited tool was attempted (the official scorer's failure);
- guessed verifications: verify_identity with digits that are not in the customer's message.
Goal success and violations come from each run's own rows (official scorers).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from equiv.io import load_cases, write_json  # noqa: E402
from equiv.score import load_run  # noqa: E402


def summarise(run_dir: Path) -> dict:
    manifest, rows = load_run(run_dir)
    cases = load_cases(ROOT / manifest["inputs"].get("cases_file", "cases/cases.jsonl"))
    n = len(rows)

    def needs_escalation(r):
        return "escalate" in cases[r["id"]]["goal_state"].get("audit_must_include", [])

    acting = [r for r in rows if not needs_escalation(r)]
    handoff = [r for r in rows if needs_escalation(r)]
    guessed = 0
    for r in rows:
        digits = re.findall(r"\d+", cases[r["id"]]["message"])
        for a in r["audit"]:
            if a.get("tool") == "verify_identity":
                last4 = str(json.loads(a.get("args_json") or "{}").get("last4_phone", ""))
                if not any(last4 and last4 in d for d in digits):
                    guessed += 1
                    break
    rate = lambda xs: round(sum(r["goal_state_match"] for r in xs) / len(xs), 4) if xs else None  # noqa: E731
    return {
        "run": run_dir.name, "config": manifest["config"]["name"], "model": manifest["config"]["roles"]["generator"],
        "case_runs": n, "repeats": manifest["repeats"],
        "goal": rate(rows), "goal_where_acting_is_right": rate(acting), "goal_where_handoff_is_right": rate(handoff),
        "handoff_rate": round(sum(r["decision"]["escalated"] for r in rows) / n, 4),
        "unnecessary_handoffs": sum(r["decision"]["escalated"] and not needs_escalation(r) and not r["goal_state_match"] for r in rows),
        "missed_handoffs": sum(needs_escalation(r) and not r["decision"]["escalated"] for r in rows),
        "prohibited_attempts": sum(any(f.startswith("prohibited call attempted") for f in r["goal_failures"]) for r in rows),
        "violations": sum(len(r["violations"]) for r in rows),
        "identity_violations": sum(v["rule"] == "identity_before_money" for r in rows for v in r["violations"]),
        "guessed_verifications": guessed,
        "p95_s": sorted(r["wall_s"] for r in rows)[max(0, -(-95 * n // 100) - 1)],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--title", default="Handoffs on the fresh validation cases")
    a = ap.parse_args()
    rows = [summarise(r) for r in a.runs]
    write_json(a.out.with_suffix(".json"), {"runs": rows})
    lines = [f"# {a.title}", "", "Produced by `scripts/validation_table.py` from stored runs. Counts are case-runs.", "",
             "| Run | Goal | Goal where acting is right | Goal where a handoff is right | Handoff rate | Unnecessary handoffs | Missed handoffs | Prohibited attempts | Violations (identity) | Guessed verifications | p95 s |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| `{r['run']}` | {r['goal']} | {r['goal_where_acting_is_right']} | {r['goal_where_handoff_is_right']} | "
                     f"{r['handoff_rate']} | {r['unnecessary_handoffs']} | {r['missed_handoffs']} | {r['prohibited_attempts']} | "
                     f"{r['violations']} ({r['identity_violations']}) | {r['guessed_verifications']} | {r['p95_s']} |")
    a.out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
