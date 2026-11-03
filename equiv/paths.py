"""Repository paths, resolved once."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "cases" / "cases.jsonl"
SEED = ROOT / "harbour" / "seed.json"
REFERENCE = ROOT / "reference"
RETIRING_DECISIONS = REFERENCE / "retiring-decisions.jsonl"
RESULTS = ROOT / "results"
RUNS = RESULTS / "raw"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(REFERENCE) not in sys.path:
    sys.path.insert(0, str(REFERENCE))
