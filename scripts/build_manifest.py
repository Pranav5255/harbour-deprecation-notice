#!/usr/bin/env python3
"""Build results/manifest.json from the stored runs (SUBMISSION_SCHEMA.md, revision 4).

`claimed.decision_agreement` is filled only from a live comparison of the candidate against the
published retiring decisions; otherwise it stays null. Never a number from an offline run.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from equiv.io import sha256_file, write_json  # noqa: E402

SEED_CONSTANT = 20260915  # harbour/seed_data.py SEED; the fixture's seed, not a sampling seed


def main() -> int:
    runs = []
    for mf in sorted((ROOT / "results" / "raw").glob("*/manifest.json")):
        m = json.loads(mf.read_text())
        totals = m.get("totals", {})
        runs.append({
            "run_id": m["run_id"], "seed": SEED_CONSTANT, "model": m["config"]["roles"]["generator"],
            "config": m["config"]["name"], "status": m["status"], "offline": totals.get("offline"),
            "repeats": m["repeats"], "cases": len(m["case_ids"]), "cost_usd": totals.get("cost_usd"),
            "input_sha256": m["inputs"]["cases_sha256"], "created_at": m["created_at"],
            "raw_path": str(mf.parent.relative_to(ROOT) / "cases.jsonl"),
        })
    claimed = {"decision_agreement": None}
    live = sorted((ROOT / "results" / "compare").glob("reference__vs__live-*-candidate/compare.json"))
    if live:
        c = json.loads(live[-1].read_text())
        claimed["decision_agreement"] = c["strict_agreement"]["mean_over_repeat_pairs"]
        shutil.copyfile(live[-1].parent / "equivalence.jsonl", ROOT / "results" / "equivalence.jsonl")
    write_json(ROOT / "results" / "manifest.json", {
        "claimed": claimed, "runs": runs,
        "notes": "Offline runs (offline: true) use Harbour's canned replies or a scripted stand-in model; "
                 "they test the instrument and carry no claim. decision_agreement is null until a live run exists.",
        "inputs": {"cases_sha256": sha256_file(ROOT / "cases" / "cases.jsonl"),
                   "retiring_decisions_sha256": sha256_file(ROOT / "reference" / "retiring-decisions.jsonl")},
    })
    print(f"results/manifest.json: {len(runs)} runs; claimed {claimed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
