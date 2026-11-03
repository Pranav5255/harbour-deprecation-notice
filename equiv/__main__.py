"""Command line: python3 -m equiv <command> [options]. Run with no arguments for the list."""
from __future__ import annotations

import sys

COMMANDS = {
    "reference-analysis": ("equiv.reference_analysis", "adjudicate the published retiring decisions (offline)"),
    "run": ("equiv.runner", "run cases under a configuration (live or offline)"),
    "eval": ("equiv.suite", "the eval suite behind `make eval` (gates G1-G8)"),
    "compare": ("equiv.compare", "compare two configurations case by case"),
    "report": ("equiv.report", "render a comparison as a disagreement inventory (markdown)"),
    "rescore": ("equiv.rescore", "rescore stored runs under the current protocol (no model calls)"),
    "discrimination": ("equiv.discrimination", "tabulate suite verdicts over clean and degraded runs"),
}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help") or argv[0] not in COMMANDS:
        print("usage: python3 -m equiv <command> [options]\n")
        for name, (_, text) in COMMANDS.items():
            print(f"  {name:20s} {text}")
        return 0 if not argv or argv[0] in ("-h", "--help") else 2
    import importlib
    module = importlib.import_module(COMMANDS[argv[0]][0])
    return module.main(argv[1:]) if module.main.__code__.co_argcount else module.main()


if __name__ == "__main__":
    raise SystemExit(main())
