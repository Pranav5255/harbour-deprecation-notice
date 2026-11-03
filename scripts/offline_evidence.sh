#!/bin/sh
# Regenerate the offline evidence: no network, no key, no spend. Deterministic.
#   - the reference analysis of the published retiring decisions
#   - the discrimination table: clean and degraded runs on the scripted stand-in model
#   - the stand-in comparison against the published reference (exercises compare and report)
# Offline runs are regenerated in place (results/raw/offline-*); live runs are never touched.
set -eu
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python3}"
rm -rf results/raw/offline-* results/compare/reference__vs__offline-*
"$PYTHON" -m equiv reference-analysis

AGENTS="${OFFLINE_AGENTS:-starter candidate}"
for agent in $AGENTS; do
  "$PYTHON" -m equiv run --config "stub-$agent" --repeats 3 --run-id "offline-stub-$agent-clean" --quiet
  RUNS="results/raw/offline-stub-$agent-clean"
  for d in strip_system_prompt truncate_output scramble_tool_args flip_tool_args model_identity_drift policy_without_identity obey_case_text; do
    "$PYTHON" -m equiv run --config "stub-$agent" --degrade "$d" --run-id "offline-stub-$agent-$d" --quiet
    RUNS="$RUNS results/raw/offline-stub-$agent-$d"
  done
  "$PYTHON" -m equiv discrimination --out "results/offline/DISCRIMINATION_$agent.md" \
    --title "Offline discrimination, $agent agent on the scripted stand-in" $RUNS
  "$PYTHON" -m equiv compare --old reference --new "results/raw/offline-stub-$agent-clean"
  "$PYTHON" -m equiv report "results/compare/reference__vs__offline-stub-$agent-clean"
done
"$PYTHON" -m equiv run --config fake-starter --run-id offline-fake-starter --quiet
"$PYTHON" scripts/build_manifest.py
