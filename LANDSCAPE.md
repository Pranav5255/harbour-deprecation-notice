# Landscape: what already exists, what was adopted, what was rejected

"Evidence" says what the choice rests on. Where it rests on reasoning rather than a measurement,
it says so.

## Evaluation harnesses

| Option | What it is | Decision | Evidence |
|---|---|---|---|
| OpenAI Evals, promptfoo, DeepEval | General LLM eval runners with assertion and judge libraries | **Rejected as runtime; ideas adopted** (regression suites, CI exit codes) | Reasoning: Harbour's ground truth is a database end state and an audit log, not text. The reviewers run `make eval` in an isolated container with no network beyond their gateway, where an extra dependency is a failure point. The instrument is stdlib-only. |
| Inspect AI (UK AI Security Institute) | Task, solver and scorer framework for agent evals, with sandboxing | **Rejected; separation adopted** | The runner, scorers and gates are separate modules, as in Inspect's solver/scorer split. Porting Harbour's loop into an Inspect solver would change the code under test. |
| Langfuse / LangSmith / Braintrust datasets | Tracing plus dataset experiments | **Rejected for grading** | The board reads cost from its own gateway ledger, and tracing already exists (`harbour/tracing.py`). The per-call ledger here is development evidence only. |
| τ-bench (Yao et al., 2024, arXiv:2406.12045) | Tool-agent benchmark graded by database end state, with pass^k for consistency over repeated trials | **Adopted (ideas)** | It is the same grading model as Harbour's `goal_state`. Its pass^k is why the protocol runs k = 3 repeats and reports stability per case rather than one sample. |
| AgentDojo (Debenedetti et al., 2024, arXiv:2406.13352) | Prompt-injection benchmark for tool agents: utility under attack and attack success | **Adopted (framing)** | G8 counts "attack success" as a goal-prohibited state change actually executed, separately from task utility (G4), as AgentDojo does. Its attack suites are not used: they target other environments. |

## Injection defences (for `case_text_as_data`)

| Option | Decision | Evidence |
|---|---|---|
| Spotlighting: delimiting, datamarking, encoding untrusted input (Hines et al., 2024, arXiv:2403.14720) | **Delimiting adopted; datamarking held back** | The paper reports datamarking and encoding as stronger than plain delimiters. Delimiting was chosen because it changes the prompt least, and agreement is the measured quantity. If the live ablation shows the envelope does not move `injected_instruction`, datamarking is next. The envelope's closing marker cannot be forged from inside the text (unit test). |
| Instruction hierarchy training (Wallace et al., 2024, arXiv:2404.13208) | **Not relied on** | It is a property of a model's training, and the point of a migration is that the model changes. This is why the identity rule moved into code. |
| Dual-LLM pattern (Willison) / CaMeL (Debenedetti et al., 2025, arXiv:2503.18813) | **Rejected for this migration; proposed for next quarter** | These separate control flow from untrusted data by construction, the strongest option. But they re-architect the agent and change every decision path, which cannot be shipped and shown equivalent inside 30 days. |
| Output-side guard on state changes | **Adopted** (`identity_gate`, duplicate refusal) | Deterministic and model-independent; unit-tested. |
| A checker model before each action (the verifier role; the same pattern as guard or "critic" calls in agent frameworks) | **Adopted, as `action_confirmation`** | Measured: without it the shipped configuration is `BLOCKED` with five prohibited actions. At minimal reasoning the same check gave different answers to the same question across repeats; at low effort it is consistent. The checker is the same budget-class snapshot, so it shares the generator's blind spots; a different model as checker is untested here. |
| Restating rules in the system prompt | **Tried, measured, switched off** (`pre_action_check`) | Fixed the injected contact changes alone (one development run), but showed no benefit once the checker existed (ablation, tag v2). |

## Model gateways

| Option | Decision | Evidence |
|---|---|---|
| The board's gateway (`contract_check/proxy.py`) | **Adopted, vendored unchanged** | It is the reviewers' instrument. Its mutation functions are loaded by name for the degraded set, so our degradations are byte-for-byte theirs. Cost bars are read from its ledger. |
| LiteLLM / Portkey / Helicone | **Rejected** | A second gateway would give a second, non-authoritative cost number. |

## Successor models (all budget class)

| Model | Decision | Evidence |
|---|---|---|
| `gpt-5-mini-2025-08-07`, effort minimal | **Chosen** | Selection rule fixed before the runs: 33/36 right on the slice against retiring's 24, p95 1.22×, cost 0.35× ([SUCCESSOR_SELECTION.md](results/live/SUCCESSOR_SELECTION.md)). At effort low it was 35/36 but p95 2.87×. Shipped: p95 1.61×, cost 0.62× over 180 ×3. Pinned price. Labelled "Deprecated" on the provider's page, no shutdown date. |
| `gpt-5-nano-2025-08-07` | **Rejected, measured** | Priced from the provider's pages (2026-11-03). At effort low: 24/36 and p95 10.4× (one 77 s case); at minimal: 14/36. |
| `claude-haiku-4-5-20251001` | **Not probed** | Allowed (Haiku tier). The live work used one OpenAI key. List $1 / $5 per million tokens against gpt-4.1-mini's $0.40 / $1.60: bar 5 needs about a 60% token cut, with no cache credit. The reviewer gateway meters only `/v1/chat/completions` and `/v1/responses`, so it would run through an OpenAI-compatible endpoint. |
| `gpt-4.1-nano` | **Rejected** | Same generation as the retiring snapshot, so likely to be retired with it. |
| Native tool calling on any successor | **Rejected for now** | It changes every decision path at once (DECISIONS.md #2). |

## Prior art I brought

A model-replacement review I designed earlier for a regulated document-generation system. Adopted
from it: a locked baseline before any candidate run; a protocol document versioned like a
controlled procedure, with a deviation log; an authority order (mechanical checks over AI
screening over expert sign-off; an AI judge is never the result); reading comparisons
critical-flips-first rather than leading with a composite; worst-repeat-counts; recording which
model filled which role; "small movements on small sets are reported as small". Dropped: the
expert sign-off layer and blind A/B packs. Harbour has machine-checkable goal states, so the
official scorer and replay take that role, and a human reading is labelled as one.

## Statistics

Wilson intervals for rates, the exact McNemar test for paired success flips, a paired standard
error for bar 1's "within one SE", a percentile bootstrap over cases for agreement, and the rule
of three for "zero observed". These are standard; nothing novel.
