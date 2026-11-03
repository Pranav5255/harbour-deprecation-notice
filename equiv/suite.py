"""The eval suite: `make eval`.

Runs the published cases under one configuration, scores the run against the eight gates in
PROTOCOL.md §6 and writes one JSON report. Exit code 0 means every gate passed.

The same thresholds apply to every configuration. Reviewers run it three times:

    EVAL_CONFIG=retiring  make eval      # must pass
    EVAL_CONFIG=candidate make eval      # our claim: passes
    (their degraded configuration)       # must fail

Environment:
    EVAL_CONFIG       configuration name from equiv/configs.py (default: candidate)
    EVAL_MODEL        run that configuration on another exact snapshot
    EVAL_DEGRADE      apply one of equiv/degrade.py's degradations (our own discrimination runs)
    EVAL_REPEATS      repeats per case (default 1)
    EVAL_LIMIT        stratified subset of N cases (default: all 180)
    EVAL_CONCURRENCY  parallel cases (default 8)
    EVAL_REPORT       report path (default: eval_report.json at the repository root)
    EVAL_LABEL        also copy the report to results/eval_report_<label>.json (old/new/degraded)
    EVAL_RUN          score an existing run directory instead of running (no model calls)
    LLM_BASE_URL, LLM_API_KEY   the model endpoint, for example the reviewer gateway
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

from . import configs, paths, runner
from .io import write_json
from .score import score_run


def main(argv: list[str] | None = None) -> int:
    report_path = Path(os.environ.get("EVAL_REPORT", paths.ROOT / "eval_report.json"))
    if os.environ.get("EVAL_RUN"):
        run_dir = Path(os.environ["EVAL_RUN"])
    else:
        cfg = configs.get(os.environ.get("EVAL_CONFIG", "candidate"),
                          degrade=os.environ.get("EVAL_DEGRADE") or None,
                          model=os.environ.get("EVAL_MODEL") or None)
        limit = int(os.environ["EVAL_LIMIT"]) if os.environ.get("EVAL_LIMIT") else None
        run_dir = runner.run(cfg, cases=runner.select_cases(limit),
                             repeats=int(os.environ.get("EVAL_REPEATS", "1")),
                             concurrency=int(os.environ.get("EVAL_CONCURRENCY", "8")),
                             quiet=os.environ.get("EVAL_QUIET") == "1")
    report = score_run(run_dir)
    resolved = Path(run_dir).resolve()
    report["run_dir"] = str(resolved.relative_to(paths.ROOT)) if paths.ROOT in resolved.parents else str(run_dir)
    write_json(report_path, report)
    if os.environ.get("EVAL_LABEL"):
        shutil.copyfile(report_path, paths.RESULTS / f"eval_report_{os.environ['EVAL_LABEL']}.json")

    print(f"\nconfiguration {report['config']['name']}  ({report['run_id']})")
    for name, gate in report["gates"].items():
        print(f"  {'pass' if gate['pass'] else 'FAIL'}  {name:24s} observed {gate['observed']}")
    print(f"{report['passed']}/{report['cases']} goal-state matches -> {'PASS' if report['pass'] else 'FAIL'}")
    print(f"report written to {report_path}")
    return 0 if report["pass"] else 1
