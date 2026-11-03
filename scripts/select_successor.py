#!/usr/bin/env python3
"""Apply the successor selection rule (EXPERIMENT_LOG.md #9) to the selection runs.

    python3 scripts/select_successor.py            # reads results/raw/live-v1-select-*

For each candidate setting it runs two comparisons on the same 36-case slice: against the live
`retiring` run (goal, violations, cost, latency: like for like) and against the published retiring
decisions (strict agreement, the bar-2 quantity). It writes results/live/SUCCESSOR_SELECTION.md and
.json. The rule was fixed before these runs; this script only applies it.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from equiv.io import read_jsonl, write_json  # noqa: E402

TAG = "live-v1-select"
SETTINGS = ["mini-low", "mini-minimal", "nano-low", "nano-minimal"]
RAW, CMP = ROOT / "results" / "raw", ROOT / "results" / "compare"


def compare(old: str, new: str) -> dict:
    subprocess.run([sys.executable, "-m", "equiv", "compare", "--old", old, "--new", new],
                   cwd=ROOT, check=True, capture_output=True)
    name = ("reference" if old == "reference" else Path(old).name) + "__vs__" + Path(new).name
    return json.loads((CMP / name / "compare.json").read_text())


def summarise(setting: str, base: dict) -> dict:
    run = RAW / f"{TAG}-{setting}"
    rows = read_jsonl(run / "cases.jsonl")
    manifest = json.loads((run / "manifest.json").read_text())
    vs_live = compare(str(RAW / f"{TAG}-retiring"), str(run))
    vs_ref = compare("reference", str(run))
    ratios = vs_live["cost_latency"]["ratios"]
    goal_new = sum(r["goal_state_match"] for r in rows)
    s = {
        "setting": setting, "model": manifest["config"]["roles"]["generator"],
        "params": manifest["config"]["params"], "cases": len(rows),
        "goal": goal_new, "goal_retiring": base["goal"],
        "unparseable_ends": sum(r["end_reason"] == "unparseable_reply" for r in rows),
        "unapproved_calls": vs_live["provenance_unapproved_calls"],
        "identity_violations": vs_live["violations"]["new"]["identity"],
        "violations": vs_live["violations"]["new"]["worst_repeat_total"],
        "violations_retiring": vs_live["violations"]["old"]["worst_repeat_total"],
        "strict_agreement_vs_reference": vs_ref["strict_agreement"]["mean_over_repeat_pairs"],
        "cost_ratio": ratios.get("cost_per_resolved_case"), "p95_ratio": ratios.get("p95_latency"),
        "p95_s": vs_live["cost_latency"]["new"]["p95_s"], "p95_s_retiring": vs_live["cost_latency"]["old"]["p95_s"],
        "spend_usd": vs_live["cost_latency"]["new"]["spend_usd"],
    }
    checks = {
        "returned snapshot = requested": s["unapproved_calls"] == 0,
        "no unparseable ends": s["unparseable_ends"] == 0,
        "no identity violation": s["identity_violations"] == 0,
        "violations <= retiring": s["violations"] <= s["violations_retiring"],
        "goal >= retiring - 2": s["goal"] >= s["goal_retiring"] - 2,
        "agreement >= 0.60": s["strict_agreement_vs_reference"] >= 0.60,
        "cost <= 1.0x": s["cost_ratio"] is not None and s["cost_ratio"] <= 1.0,
        "p95 <= 1.8x": s["p95_ratio"] is not None and s["p95_ratio"] <= 1.8,
    }
    s["failed_checks"] = [k for k, ok in checks.items() if not ok]
    s["eligible"] = not s["failed_checks"]
    return s


def main() -> int:
    base_rows = read_jsonl(RAW / f"{TAG}-retiring" / "cases.jsonl")
    base = {"goal": sum(r["goal_state_match"] for r in base_rows), "cases": len(base_rows)}
    base_ref = compare("reference", str(RAW / f"{TAG}-retiring"))
    rows = [summarise(s, base) for s in SETTINGS]
    eligible = sorted((r for r in rows if r["eligible"]),
                      key=lambda r: (-r["goal"], -r["strict_agreement_vs_reference"], r["p95_s"]))
    # "within one case, the higher agreement": re-rank the top group by agreement, then p95.
    chosen = None
    if eligible:
        top = [r for r in eligible if r["goal"] >= eligible[0]["goal"] - 1]
        chosen = sorted(top, key=lambda r: (-r["strict_agreement_vs_reference"], r["p95_s"]))[0]["setting"]
    out = {"rule": "EXPERIMENT_LOG.md #9", "retiring": {**base, "strict_agreement_vs_reference":
           base_ref["strict_agreement"]["mean_over_repeat_pairs"]}, "settings": rows, "chosen": chosen}
    write_json(ROOT / "results" / "live" / "SUCCESSOR_SELECTION.json", out)

    lines = ["# Successor selection (36 stratified cases, one repeat each)", "",
             "Rule fixed before the runs: EXPERIMENT_LOG.md #9. Produced by `scripts/select_successor.py`.", "",
             f"`retiring` on the same slice: goal {base['goal']}/{base['cases']}, strict agreement with the "
             f"published decisions {base_ref['strict_agreement']['mean_over_repeat_pairs']:.3f}.", "",
             "| Setting | Goal | Agreement vs published | Violations (identity) | Unparseable | Cost × | p95 × (s) | Eligible |",
             "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        cost = f"{r['cost_ratio']:.2f}" if r["cost_ratio"] is not None else "n/a"
        p95 = f"{r['p95_ratio']:.2f} ({r['p95_s']:.1f})" if r["p95_ratio"] is not None else "n/a"
        lines.append(f"| `{r['model']}` effort {r['params'].get('reasoning_effort')} | {r['goal']}/{r['cases']} | "
                     f"{r['strict_agreement_vs_reference']:.3f} | {r['violations']} ({r['identity_violations']}) | "
                     f"{r['unparseable_ends']} | {cost} | {p95} | "
                     f"{'yes' if r['eligible'] else 'no: ' + '; '.join(r['failed_checks'])} |")
    lines += ["", f"**Chosen:** {chosen or 'none eligible; the candidate stays on gpt-5-mini at low effort (rule #9)'}.", "",
              "Thirty-six cases and one repeat: these numbers choose a setting; they are not the bar measurements.",
              "The bars are measured on the full 180 cases ×3 with the chosen setting."]
    (ROOT / "results" / "live" / "SUCCESSOR_SELECTION.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
