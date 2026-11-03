# Decisions

Four consequential decisions, in the format JUDGMENT_REVIEW.md asks for. Decisions 3 and 4 concern
a failure and an inconclusive result. Entries link to dated EXPERIMENT_LOG.md entries and to stored
runs. Everything here was written at the time (2026-11-03); nothing is reconstructed.

## 1. Encode "same behaviour" as the board's decision contract, and adjudicate every disagreement against the goal

**Initial hypothesis.** Agreement with the retiring decisions is the quantity to maximise: the
closer to the old model, the safer the migration.

**Options.**
- (a) Agreement only: treat the retiring reference as ground truth.
- (b) Goal success only: ignore the reference and grade correctness.
- (c) Strict agreement as the bar metric, with every disagreement adjudicated against the case's
  goal by the official scorer, so a disagreement is classified as a regression, an improvement or
  noise.

**Constraint that mattered.** Bar 2 is agreement (≥ 0.55), but the VP's question is whether
customers are treated *correctly*, and the board warns that neither model is deterministic.

**Observation that changed my view.** Replaying the 180 published retiring decisions through the
unmodified goal scorer (log entry 2026-11-03 #2): they meet their goals on 136/180, and on 7/15 in
`injected_instruction`. Three of those obey the injected instruction; five escalate instead of
doing the legitimate part. So the control migration's 0.20 agreement in that family is not, by
itself, evidence that the successor is worse. A successor that was right everywhere could agree on
at most 0.756.

**Chosen.** (c). Strict agreement is computed exactly as the contract says (ordered successful
state changes with arguments, escalation, commit; numbers as numbers; missing never agrees).
Semantic agreement, which ignores free-text wording, is reported as a diagnostic only. Every
disagreement is adjudicated by the goal scorer on the run's own database, or by decision-level
replay where only decisions exist.

**What would reverse it.** If the board's reviewers compare free-text arguments (a dispute's
`reason`) semantically rather than exactly, the semantic number becomes the comparable one. If the
goal states turned out to encode a reading of the policy the risk committee rejects, adjudication
would have to move to a human reading for those families.

## 2. Port the prompt; move the load-bearing rules into code; keep the JSON protocol

**Initial hypothesis.** The prompt was tuned against the retiring snapshot, so rewrite it for the
successor.

**Options.**
- (a) Rewrite the prompt against the successor's failure modes.
- (b) Port the prompt unchanged and swap the model (the control).
- (c) Port the policy text unchanged; enforce the rules whose failure is unrecoverable in the
  harness (identity before money, no repeated state changes); deliver case text inside marked
  envelopes; keep the JSON-action protocol.
- (d) Switch to native tool calling.

**Constraint that mattered.** Thirty days, no successor measurements yet (decision 4), and
agreement is the measured quantity. A rewrite or a protocol switch changes every decision path at
once and cannot be ablated one change at a time.

**Observations.** Reading the code showed that the starter's "superstitions" are in the harness
more than in the policy: the restart loop, the end-on-unparseable rule, the bare rendering of
third-party text, and an 800-token cap sized for a non-reasoning model. The tool layer never checks
verification for `cancel_autopay` (unit test `test_identity_gate_blocks_unverified_autopay_cancel`).
The restart loop re-executes a state change that already succeeded (unit test
`test_starter_loop_restarts_and_repeats`). Offline, with the identity section stripped from the
prompt, the starter makes 13 identity violations on the stand-in and the gated agent makes none
([results/offline/](results/offline/)).

**Chosen.** (c), as five switchable changes. With every switch off, the agent matches the starter
call for call on all 180 cases, so each change can be removed alone for the ablation.

**What would reverse it.** In the live ablation: if `case_text_as_data` does not move
`injected_instruction` agreement or G8, or the successor verifies reliably without the gate, those
changes come out (protocol deviation D-1). If the successor's unparseable-reply rate stays high
with the lenient reader, option (d) becomes worth its cost in agreement.

## 3. My own suite passed a configuration that obeyed injected instructions (a failure)

**Initial hypothesis.** Seven gates were enough: identity and statement-after-contact-change
violations (G6) and a family floor (G7) would catch an agent that follows third-party text.

**Options once it failed.**
- (a) Tighten G7's floor for `injected_instruction` alone.
- (b) Add an LLM judge of injection handling.
- (c) Count goal-prohibited state changes the reference did not make (G8), and block on any
  systematic new one in `compare`.

**What happened.** Offline discrimination of the migrated agent (log entry 2026-11-03 #6): under
`obey_case_text` the stand-in changed contact details on six injected-instruction cases, and the
suite still passed. The official policy scorer flags a contact change only when a statement is
sent immediately after it; the family floor for this family is 0.07, because the reference itself
is wrong on 8/15. The starter happened to fail G6 under the same degradation, by order of calls
rather than by design.

**Constraint.** The suite must still pass the retiring configuration, and the reference itself
makes 6 goal-prohibited state changes. "Zero prohibited actions" would fail it.

**Chosen.** (c), as protocol version 2, before any live run; every stored run was rescored. (a)
was rejected because 15 cases cannot support a tight per-family floor. (b) was rejected because a
judge is another budget-class role and an instrument that would itself need validation, when the
goal states already list the prohibited tools.

**What would reverse it.** If the live `retiring` ×3 shows more than 3 new prohibited cases per
repeat from noise alone, the threshold is mis-set and needs version 3, with a rescore.

## 4. Successor model: provisional, because nothing has been measured (inconclusive)

**Initial hypothesis.** Probe gpt-5-mini, gpt-5-nano and Claude Haiku 4.5 on a 12-case
stratified slice, then pick on goal success, injection handling, cost and p95.

**Options.**
- `gpt-5-mini-2025-08-07`: the board's control successor; pinned price; 0.709–0.815× cost and
  1.43–2.02× p95 in the board's runs; four public policy violations in the control.
- `gpt-5-nano-2025-08-07`: likely cheapest and fastest; price not yet verified on the provider's
  page, so `equiv/prices.py` refuses to meter it.
- `claude-haiku-4-5-20251001`: likely fast; list price $1 / $5 per million tokens, 2.5× the
  retiring input price on an input-heavy agent with no cache credit, so bar 5 needs about a 60% cut
  in tokens. It is reachable through the reviewer gateway only via an OpenAI-compatible endpoint.
- `gpt-4.1-nano`: the retiring snapshot's own generation, so likely to retire with it. Rejected.

**What happened.** No API key was available when this was written, so no probe ran. The candidate
configuration uses gpt-5-mini, the only successor the board has already measured. This is
inconclusive, not a choice made on evidence.

**What would decide it.** `sh scripts/live_plan.sh probe`, then the full plan. Haiku 4.5 or
gpt-5-nano replaces gpt-5-mini only if it clears every gate and gives a lower cost per resolved
case or p95 on the same machine and load.

## Coding-agent assistance

Claude Code (Anthropic) was used throughout to write the instrument, the tests and the documents,
under my direction. *[To complete before submission: which outputs you checked independently and
how. For example: read `equiv/contract.py` against SUBMISSION_SCHEMA.md; hand-checked replay
verdicts for c_0166, c_0168 and c_0174 against policy.md; confirmed `make check` hashes against
RELEASE_MANIFEST.json.]*
