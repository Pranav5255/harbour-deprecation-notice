#!/usr/bin/env python3
"""Check that the frozen reference material is byte-identical to the Season 1 release.

`reference/` and `gateway/` must never change: they are the scorers, the retiring decisions and the
reviewer gateway we measure against. `harbour/` is expected to drift once the migration starts, so
its files are reported as "migrated" rather than as failures.

    python3 scripts/check_vendored.py            # exit 1 if any frozen file changed
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FROZEN_PREFIXES = ("reference/", "gateway/", "cases/")


def main() -> int:
    record = json.loads((ROOT / "reference" / "VENDORED.json").read_text())
    failures, migrated = [], []
    for local, meta in sorted(record["files"].items()):
        path = ROOT / local
        actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
        if actual == meta["release_manifest_sha256"]:
            continue
        (failures if local.startswith(FROZEN_PREFIXES) else migrated).append(local)
    for local in migrated:
        print(f"migrated  {local}")
    for local in failures:
        print(f"CHANGED   {local}  (frozen reference material must match the release)")
    print(f"{len(record['files'])} vendored files; {len(failures)} frozen changes; {len(migrated)} migrated")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
