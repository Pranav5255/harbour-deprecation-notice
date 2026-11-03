"""Make the ``harbour`` package importable when pytest is run from anywhere."""

from __future__ import annotations

import sys
from pathlib import Path

PACKAGE_PARENT = Path(__file__).resolve().parents[2]
if str(PACKAGE_PARENT) not in sys.path:
    sys.path.insert(0, str(PACKAGE_PARENT))

# These are the starter's own tests, so they run against the starter's behaviour: the migrated
# agent with every lever off (harbour/agent.py). The levers have their own tests in
# tests/test_migrated_agent.py. Set before harbour.agent is imported, which reads it once.
import os  # noqa: E402

os.environ.setdefault("HARBOUR_LEVERS", "none")
