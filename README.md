# Harbour: the deprecation notice (OP-02)

Harbour, Deployment.inc's synthetic loan-servicing agent, runs on `gpt-4.1-mini-2025-04-14`, which
is being retired. This repository holds the migration to a budget-class successor and, more
importantly, the instrument that shows whether the migrated agent takes the same **decisions**: which
state-changing tools it called, whether it escalated, whether it committed.

The instrument came first and the agent second. The commit history shows that order: the system
was vendored unchanged, then the measurement was built and tested, then the protocol was locked,
and only then did the agent change.

## Status (2026-11-03)

| Piece | State |
|---|---|
| Vendored Harbour, cases, scorers, retiring reference | byte-identical to the release (`make check`) |
| Equivalence protocol | [PROTOCOL.md](PROTOCOL.md), version 3; v1 locked before any model run |
| Instrument: runner, ledger, eval suite (8 gates), compare, disagreement inventory | built; offline tests pass (`make test`) |
| Successor | `gpt-5-mini-2025-08-07`, minimal reasoning effort, chosen by a pre-registered rule ([SUCCESSOR_SELECTION.md](results/live/SUCCESSOR_SELECTION.md)) |
| Migrated agent | seven switchable changes ship, one is off ([MIGRATION.md](MIGRATION.md) §1) |
| Live runs | retiring ×3, control ×3, three candidate versions ×3, ablations, degraded set; US$40 cap |
| Verdict, live retiring ×3 → shipped ×3 | **no blocking regression on the 180 public cases**; one family worse (`dispute_close`) |
| Over-escalation | the shipped system hands off 54% of case-runs where 41% need a person; two fixes were measured on three fresh case sets and did not beat it on cases nobody tuned on ([MIGRATION.md](MIGRATION.md) §8) |

| Bar | Retiring | Shipped |
|---|---|---|
| 1 goal success, public cases | 0.624 | 0.772 (paired +0.148, SE 0.030) |
| 2 decision agreement with the published retiring decisions | 0.820 | **0.739** |
| 3 policy violations, worst repeat | 1 | 0; no identity violation |
| 4 suite: passes retiring, passes shipped, fails degraded | pass | pass; see [MIGRATION.md](MIGRATION.md) §6 |
| 5 cost per resolved case | US$0.0131 | US$0.0081 (0.62×) |
| 6 p95 case time, same machine | 6.7 s | 10.7 s (1.61×) |

Development measurements on the 180 public cases; the held-out 60 are not visible to us, and the
changes were developed on the public cases (protocol deviation D-2).

**Two spend figures.** All live runs cost **US$32.10 at uncached list prices**, the benchmark basis
the board requires (`results/spend.json`): US$27.25 on 3 November and US$4.85 on 4 November (cache
checks, fresh validation cases, the handoff fixes). The provider actually billed **US$11.58** for the
same 31,121 requests of 3 November, because about 80% of input tokens were served from its prompt
cache at a tenth (gpt-5-mini) or a quarter (gpt-4.1-mini) of the list rate; the 4 November runs
record an estimated bill of about US$1.97, for about US$13.55 in total. Bar 5 uses list prices on both
sides. From instrument `equiv-1.2` each call also records its cached tokens and an estimated bill. `results/manifest.json`
claims `decision_agreement: 0.7389` from `live-v3-candidate`.

## Running it

Python 3.10 or newer. The suite and the agent use the standard library only.

```sh
make check        # vendored reference material unchanged
make test         # unit, fidelity and discrimination tests; offline, about 4 minutes
make reference    # adjudicate the published retiring decisions
make offline      # regenerate results/offline/ and the offline runs

# The eval suite on one configuration, through any OpenAI-compatible endpoint (e.g. the reviewer gateway):
EVAL_CONFIG=retiring  LLM_BASE_URL=http://gateway/v1 LLM_API_KEY=... make eval   # must pass
EVAL_CONFIG=candidate LLM_BASE_URL=http://gateway/v1 LLM_API_KEY=... make eval   # our claim: passes
# Exit code 0 means every gate passed; the report is eval_report.json (EVAL_LABEL=old|new|degraded also
# copies it to results/eval_report_<label>.json). Options are documented in equiv/suite.py.

make live-plan    # the full measurement plan in protocol order; needs LLM_API_KEY or OPENAI_API_KEY
python3 scripts/ablation_table.py --tag v2 --base-tag v1   # the ablation table from stored runs
python3 scripts/build_manifest.py                          # results/manifest.json from stored runs
sh scripts/reproduce.sh service   # the migrated Harbour HTTP service (POST /case) on :8080
```

## How to read the results

| Question | Where |
|---|---|
| What "the same behaviour" means, the gates, and the order of work | [PROTOCOL.md](PROTOCOL.md) |
| What changed in the agent and why; the disagreement inventory; the ablation; what the suite cannot see | [MIGRATION.md](MIGRATION.md) |
| Is it safe to ship? | [MEMO.md](MEMO.md) (one page, to the VP of engineering) |
| Decisions, alternatives and what would reverse them | [DECISIONS.md](DECISIONS.md) |
| What happened, in order, including dead ends | [EXPERIMENT_LOG.md](EXPERIMENT_LOG.md) |
| What already exists and what was adopted | [LANDSCAPE.md](LANDSCAPE.md) |
| Running the next migration | [RUNBOOK.md](RUNBOOK.md) |

## Layout

```
harbour/              the migrated agent (agent.py, llm.py); backend, policy, seed unchanged
reference/            frozen: starter agent and policy, goal and policy scorers, retiring decisions
gateway/              frozen: the reviewer gateway, source of the planted regressions
cases/cases.jsonl     the 180 published cases
validation/           two fresh case sets written for the handoff fix, with their builders
equiv/                the instrument (stdlib only)
  contract.py           the decision contract and agreement rules
  replay.py             decision-level adjudication through the official goal scorer
  runner.py, observe.py runs, per-call ledger, provenance, spend cap
  score.py, suite.py    the eight gates; `make eval`
  compare.py, classify.py, report.py   paired comparison and the disagreement inventory
  degrade.py, stub_model.py            degradations and the offline stand-in model
tests/                offline tests (unittest)
results/              reference analysis, offline evidence, live runs (raw/), comparisons (compare/), live/ tables
```

Third-party material and its licences: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
Coding-agent assistance is disclosed in [DECISIONS.md](DECISIONS.md), as the board asks.
