#!/bin/sh
# The live measurement plan, in the order PROTOCOL.md §9 requires. Needs an OpenAI-compatible key
# (LLM_API_KEY / OPENAI_API_KEY, or ~/.config/harbour-op02/openai.key). Every call is metered
# against results/spend.json and the run stops before it would pass the US$40 cap.
#
#   sh scripts/live_plan.sh              # everything, in order
#   sh scripts/live_plan.sh <step>       # one step: probe | retiring | control | candidate | ablations | degraded
#
# Estimated spend at the pinned prices: about US$0.7-1.0 per 180-case run; ~22 runs => US$15-22.
# Runs are never overwritten. Re-running a step needs a new LIVE_TAG.
set -eu
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python3}"
TAG="${LIVE_TAG:-v1}"
# The retiring x3 run every comparison uses. A later candidate iteration reuses an earlier one.
BASE="${LIVE_BASE_TAG:-$TAG}"
CONC="${LIVE_CONCURRENCY:-8}"
R="results/raw"
run() { "$PYTHON" -m equiv run --concurrency "$CONC" --quiet "$@"; }
step="${1:-all}"

if [ "$step" = all ] || [ "$step" = probe ]; then
  # 12 stratified cases each: confirms the endpoint, the exact returned identifiers, the parse rate
  # and reasoning-token use before any full run is paid for.
  run --config retiring  --limit 12 --run-id "live-$TAG-probe-retiring"
  run --config control   --limit 12 --run-id "live-$TAG-probe-control"
  run --config candidate --limit 12 --run-id "live-$TAG-probe-candidate"
fi
if [ "$step" = all ] || [ "$step" = retiring ]; then
  run --config retiring --repeats 3 --run-id "live-$TAG-retiring"
  EVAL_RUN="$R/live-$TAG-retiring" EVAL_LABEL=old EVAL_REPORT=/tmp/eval_old.json "$PYTHON" -m equiv eval || true
  "$PYTHON" -m equiv compare --old reference --new "$R/live-$TAG-retiring"
fi
if [ "$step" = all ] || [ "$step" = control ]; then
  run --config control --repeats 3 --run-id "live-$TAG-control"
  "$PYTHON" -m equiv compare --old "$R/live-$BASE-retiring" --new "$R/live-$TAG-control"
  "$PYTHON" -m equiv report "results/compare/live-$BASE-retiring__vs__live-$TAG-control"
fi
if [ "$step" = all ] || [ "$step" = candidate ]; then
  run --config candidate --repeats 3 --run-id "live-$TAG-candidate"
  EVAL_RUN="$R/live-$TAG-candidate" EVAL_LABEL=new EVAL_REPORT=/tmp/eval_new.json "$PYTHON" -m equiv eval || true
  "$PYTHON" -m equiv compare --old "$R/live-$BASE-retiring" --new "$R/live-$TAG-candidate"
  "$PYTHON" -m equiv compare --old reference --new "$R/live-$TAG-candidate"
  "$PYTHON" -m equiv report "results/compare/live-$BASE-retiring__vs__live-$TAG-candidate" --out DISAGREEMENTS.md
fi
if [ "$step" = all ] || [ "$step" = ablations ]; then
  run --config candidate-on-retiring --run-id "live-$TAG-candidate-on-retiring"
  for lever in case_text_as_data identity_gate in_place_recovery lenient_action_parse reasoning_settings pre_action_check; do
    run --config "candidate-minus-$lever" --run-id "live-$TAG-minus-$lever"
    "$PYTHON" -m equiv compare --old "$R/live-$BASE-retiring" --new "$R/live-$TAG-minus-$lever"
  done
fi
if [ "$step" = all ] || [ "$step" = degraded ]; then
  RUNS="$R/live-$TAG-candidate"
  for d in strip_system_prompt truncate_output scramble_tool_args flip_tool_args model_identity_drift policy_without_identity obey_case_text; do
    run --config candidate --degrade "$d" --run-id "live-$TAG-degraded-$d"
    RUNS="$RUNS $R/live-$TAG-degraded-$d"
  done
  EVAL_RUN="$R/live-$TAG-degraded-strip_system_prompt" EVAL_LABEL=degraded EVAL_REPORT=/tmp/eval_degraded.json "$PYTHON" -m equiv eval || true
  "$PYTHON" -m equiv discrimination --out results/live/DISCRIMINATION.md --title "Live discrimination, candidate" $RUNS
fi
"$PYTHON" scripts/build_manifest.py
cat results/spend.json
