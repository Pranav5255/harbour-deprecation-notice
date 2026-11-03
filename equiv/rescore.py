"""Rescore stored runs under the current protocol, from their recorded evidence. No model calls.

    python3 -m equiv rescore results/raw/<run> [...]

Reruns the official goal scorer on each case's rebuilt database and the official policy scorer on
its audit rows, then applies the current gates. Use it after any protocol change (PROTOCOL.md).
"""
from __future__ import annotations

import argparse
from pathlib import Path

from .io import write_json
from .score import score_run


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m equiv rescore")
    ap.add_argument("runs", nargs="+", type=Path)
    a = ap.parse_args(argv)
    for run_dir in a.runs:
        report = score_run(run_dir, rescore=True)
        write_json(run_dir / f"score_protocol_v{report['protocol_version']}.json", report)
        print(f"{report['run_id']}: {'PASS' if report['pass'] else 'FAIL'} {report['failed_gates']}")
    return 0
