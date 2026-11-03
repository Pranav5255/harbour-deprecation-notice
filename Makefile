# Harbour model migration (OP-02). Stdlib Python 3.10+ only; no install step for the suite.
PYTHON ?= python3

.PHONY: eval test test-harbour check reference offline live-plan help

help:
	@echo "make eval        run the eval suite (EVAL_CONFIG=retiring|candidate|..., see equiv/suite.py)"
	@echo "make test        offline unit and discrimination tests (no network, no key)"
	@echo "make test-harbour Harbour's own tests, starter behaviour (needs pytest)"
	@echo "make check       verify vendored reference material is byte-identical to the release"
	@echo "make reference   adjudicate the published retiring decisions (offline)"
	@echo "make offline     regenerate the offline evidence in results/ (stub and fake models)"
	@echo "make live-plan   the full live measurement plan (needs an API key; capped at US\$$40)"

eval:
	$(PYTHON) -m equiv eval

test:
	$(PYTHON) -m unittest discover -s tests -t . -v

test-harbour:
	$(PYTHON) -m pytest harbour/tests -q

check:
	$(PYTHON) scripts/check_vendored.py

reference:
	$(PYTHON) -m equiv reference-analysis

offline:
	sh scripts/offline_evidence.sh

live-plan:
	sh scripts/live_plan.sh
