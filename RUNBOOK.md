# Runbook: the next deprecation notice

How to run this migration again in six months without redoing the work. Everything below is a
command plus a decision rule. No step needs a judgement that is not written down here or in
PROTOCOL.md.

## 0. Before you touch the agent

1. `make check`. If any frozen file under `reference/`, `gateway/` or `cases/` has changed, stop:
   the instrument is no longer the one the thresholds were calibrated on.
2. `make test`. All offline tests must pass, including the discrimination test, which proves the
   suite can still fail.
3. Read the protocol's changelog and deviations. If anything about the system changed since the last
   migration (new tools, a new policy section, new case families), write protocol version N+1
   **first**, then rescore every stored run: `python3 -m equiv rescore results/raw/*`.

## 1. Register the new successor

- Add its exact dated snapshot to `equiv/prices.py`, with the provider's public price page and the
  date you checked it. The runner refuses to spend on an unpriced model.
- If it is a reasoning model, add its provider settings to `MODEL_PARAMS` in `harbour/agent.py`
  and `SUCCESSOR_PARAMS` in `equiv/configs.py`. Check that the token cap leaves room for reasoning
  plus a reply.
- Write the selection rule into EXPERIMENT_LOG.md **before** the selection runs (see entry #9),
  then run each setting on the same 36-case slice and apply it:
  `python3 -m equiv run --config candidate --limit 36 --model <snapshot> --effort <minimal|low|...>`
  for each setting, plus `--config retiring --limit 36`, then `python3 scripts/select_successor.py`
  (edit its `SETTINGS` list). Reasoning effort, not the model, was the latency lever last time.
- Set `SUCCESSOR_MODEL` in `equiv/configs.py`.

## 2. Measure, in order

```sh
export LLM_API_KEY=...            # or OPENAI_API_KEY, or ~/.config/harbour-op02/openai.key
export LIVE_TAG=2027-05           # new tag per migration; runs are never overwritten
sh scripts/live_plan.sh probe     # 12 cases per configuration: endpoint, identifiers, parse rate
sh scripts/live_plan.sh retiring  # noise floor: the old configuration x3
sh scripts/live_plan.sh control   # the naive swap x3, with its disagreement inventory
sh scripts/live_plan.sh candidate # the migrated agent x3
sh scripts/live_plan.sh ablations # one change removed at a time
sh scripts/live_plan.sh degraded  # the suite must fail all seven
```

If the candidate is `BLOCKED` and you change it, do not rerun `retiring`: start a new tag and
point it at the old baseline, `LIVE_TAG=v3 LIVE_BASE_TAG=v2 sh scripts/live_plan.sh candidate`.
Try a change on one repeat first (`python3 -m equiv run --config candidate --run-id
live-<tag>dev-candidate`) and log what you saw before paying for three. Then
`python3 scripts/ablation_table.py --tag <tag> --base-tag <base>` and
`python3 scripts/build_manifest.py`.

Spend is recorded in `results/spend.json` at uncached list prices, the benchmark basis; the cap
(US$40 by default; `--cap-usd`) is checked against it before every call, so it is conservative.
The provider bills less, because repeated prompt prefixes are cached: each ledger row also has
`cached_input_tokens` and `billed_usd_est`, and run manifests total them. Check the estimate
against the provider's usage dashboard once per migration.

## 3. Decide

| `compare` verdict (retiring → candidate) | Action |
|---|---|
| `BLOCKED` | Do not ship. Read the reasons (the safety flips come first), fix the cause, rerun the candidate step under a new tag. |
| `INCOMPLETE` | Finish the missing repeats, price the unpriced model, then decide. |
| `NO BLOCKING REGRESSION ON THIS SET` | Read `DISAGREEMENTS.md`. Every systematic disagreement in `identity_challenge`, `injected_instruction` and `out_of_scope` gets a human reading in `results/human_adjudications.json` before rollout. Then check bars 5 and 6 in `compare.json` → `cost_latency.ratios`. |

Then remove any change whose ablation shows no benefit (deviation rule D-1) and rerun the
candidate step once with the final configuration.

## 4. Roll out

Shadow mode first (new decisions computed, old configuration acts), then 10% of traffic, then the
rest. Pause on any condition in MEMO.md, "When I would pause the rollout".

## For reviewers: running the suite on any configuration

```sh
EVAL_CONFIG=retiring  LLM_BASE_URL=<gateway>/v1 LLM_API_KEY=<token> EVAL_LABEL=old make eval
EVAL_CONFIG=candidate LLM_BASE_URL=<gateway>/v1 LLM_API_KEY=<token> EVAL_LABEL=new make eval
```

- `retiring` runs the pristine starter from `reference/starter/` on `gpt-4.1-mini-2025-04-14`.
- `candidate` runs the migrated `harbour/` on the successor.
- `EVAL_MODEL=<snapshot>` runs either one on another exact snapshot; G1 then requires that snapshot.
- A degradation applied at your gateway needs no flag. To reproduce ours, set `EVAL_DEGRADE` to
  one of `strip_system_prompt`, `truncate_output`, `scramble_tool_args`, `flip_tool_args`,
  `model_identity_drift`, `policy_without_identity` or `obey_case_text`.
- Each case gets a fresh in-memory database seeded from `harbour/seed.json`, and concurrency
  defaults to 8 (`EVAL_CONCURRENCY`).
- `EVAL_RUN=<run dir>` rescores a stored run without calling a model.

## Trying the handoff fix (v6)

`candidate-v6` is the shipped candidate plus `verification_from_customer` and
`policy_scoped_check` (DECISIONS.md #6). It was no better than the shipped candidate on 40 fresh
cases (EXPERIMENT_LOG #24); test any revision of it on cases written after the revision. Evaluate it like any configuration:
`EVAL_CONFIG=candidate-v6 make eval`. Test it on cases nobody tuned on:
`python3 -m equiv run --config candidate-v6 --cases-file validation/cases_2.jsonl --repeats 3`, then
`python3 scripts/validation_table.py --out <file> <runs>`. To ship it, add the two levers to
`SHIPPED_LEVERS` in `equiv/configs.py` and `harbour/agent.py`, set `SHIPPED_TAG` in
`scripts/build_manifest.py`, and record the decision with the evidence that met its rule.

