#!/bin/sh
# Reproduce this submission's evidence. Run from anywhere; stdlib Python 3.10+.
#
#   sh scripts/reproduce.sh offline     checks, tests, reference analysis, offline evidence (no key)
#   sh scripts/reproduce.sh eval        the eval suite on one configuration:
#                                       EVAL_CONFIG=retiring|candidate  LLM_BASE_URL=<gateway>  LLM_API_KEY=<token>
#   sh scripts/reproduce.sh live        the full live plan (scripts/live_plan.sh; capped at US$40).
#                                       Stored runs are never overwritten: set a new LIVE_TAG, e.g.
#                                       LIVE_TAG=r1 sh scripts/reproduce.sh live
#   sh scripts/reproduce.sh service     start the migrated Harbour HTTP service (POST /case) on :8080
#
# The service and the evaluation are separate steps: `service` blocks, `eval` runs the agent
# in-process through LLM_BASE_URL with a fresh database per case.
set -eu
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python3}"
case "${1:-offline}" in
  offline)
    "$PYTHON" scripts/check_vendored.py
    "$PYTHON" -m unittest discover -s tests -t .
    "$PYTHON" -m equiv reference-analysis
    sh scripts/offline_evidence.sh ;;
  eval)
    exec "$PYTHON" -m equiv eval ;;
  live)
    exec sh scripts/live_plan.sh ;;
  service)
    exec "$PYTHON" -m harbour.service ;;
  *)
    echo "usage: $0 offline|eval|live|service" >&2; exit 2 ;;
esac
