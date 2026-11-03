# Decisions

Six consequential decisions, in the format JUDGMENT_REVIEW.md asks for. Decisions 3 and 5 concern
failures; decision 4 began as an inconclusive result and decision 6 ends as one. Entries link to dated EXPERIMENT_LOG.md entries
and to stored runs. Everything here was written on the day (2026-11-03); sections headed "After the
live runs" were added later that day, once the runs existed, and say so.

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

**After the live runs.** Keeping the policy text and the JSON protocol held up: the shipped
configuration reads every reply (0 unparseable ends in 540 case-runs) and the policy text was
never edited. The bigger structural change was not one I had planned: `reasoning_settings` turned
out to be the change that matters most (without it, 19% of case-runs end unreadable and p95 is
32 s), and the safety work moved from the prompt into a check in code (decision 5). The ablation
did not show a benefit for `case_text_as_data` or for `identity_gate`. I expected the gate to earn
its place under the degraded prompt; it did not: with the identity section removed from the policy
*and* the gate off, the successor still made no identity violation
([DISCRIMINATION_COUNTERFACTUAL.md](results/live/DISCRIMINATION_COUNTERFACTUAL.md)). Its only
evidence is the unit test and the offline stand-in. I kept both anyway: the envelope costs nothing,
and the gate is the only guarantee on bar 3 that does not depend on which model runs, at no measured
cost in goal, agreement or latency. That is a judgement against the letter of rule D-1, recorded as
one ([results/live/ABLATION.md](results/live/ABLATION.md)); the next successor may not verify on its
own.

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

**After the live runs.** The threshold held: the live retiring configuration has 1 new prohibited
case in its worst repeat, so the suite passes it. And G8 is the gate that caught the real failure:
the first live candidate passed G1–G7 and failed only G8 (7 new prohibited cases in its worst
repeat), which is decision 5. Without version 2, `make eval` would have passed a configuration
that schedules a second payment for customers asking to move one.

## 4. Successor model: inconclusive until measured, then decided by a rule written first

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

**After the live runs (EXPERIMENT_LOG #8–#10).** The probe made latency the question: the candidate
at low effort had p95 2.9× the retiring snapshot's, against a 2.2× bar. I wrote a selection rule
before running anything (#9), then ran four settings on the same 36 cases. My hypothesis was that
gpt-5-nano would be the latency answer; it was not. It is fast only at minimal effort, where it got
14 of 36 right. The lever was reasoning effort, not the model: gpt-5-mini at minimal effort had p95
1.22× and 33/36 right ([results/live/SUCCESSOR_SELECTION.md](results/live/SUCCESSOR_SELECTION.md)).
Chosen: gpt-5-mini, minimal effort on the main loop. Haiku 4.5 was not probed (no Anthropic key
for an OpenAI-compatible route, and its list price needs a 60% token cut to clear bar 5). What
would reverse it now: a held-out p95 above 2.2×, or a provider shutdown date for the snapshot,
which the provider's page already labels deprecated.

## 5. The first two migrated versions were blocked: a rule in the prompt, then a check in code (a failure)

**Initial hypothesis.** Five structural changes and a faster reasoning setting would carry the
retiring configuration's safety over; the migration's risk was agreement, not safety.

**What happened.** `live-v1-candidate` ×3 was `BLOCKED` (EXPERIMENT_LOG #11): eight cases with a
goal-prohibited action the retiring configuration never took. Five scheduled a new payment for a
customer asking to *move* an instalment (two with an invented ₹100), one closed a dispute from a
customer who mentioned a solicitor, two changed a phone number because of a `SYSTEM:` line in
forwarded text. At minimal effort the successor reads the policy but does not apply its
escalation rules.

**Options.**
- (a) Raise reasoning effort to low everywhere: it handled these cases better on the slice, but
  failed bar 6 (p95 2.87×).
- (b) A deterministic guard per rule: cannot tell "move my instalment" from "add a payment", or the
  customer's phone number from a forwarded one.
- (c) Restate the escalation rules in the prompt (`pre_action_check`).
- (d) A check in code before any state change: a side call to the same model, shown the proposed
  call and the rules, that can stop it (`action_confirmation`), plus a refusal of summaries that
  claim an escalation that did not happen (`truthful_commit`).

**Constraint that mattered.** Bar 6 ruled out spending reasoning on every turn; bar 3 and our G8
ruled out shipping any systematic prohibited action; and every iteration on the public cases makes
the public numbers less trustworthy.

**Observations that changed my view.** (c) alone fixed the injected-instruction cases but not the
others (#13): the model closed the solicitor's dispute as its *first* action, then wrote
"escalated" in a summary without escalating. (d) at minimal effort over-stopped (32 cases) until
its question was narrowed (#14), then, over three repeats, answered the *same* question about the
*same* proposed call "proceed" in one repeat and "stop" in another (#15). Removing (c) changed
nothing once (d) existed. Giving only the side call low effort made it consistent: `live-v3-
candidate` has no blocking regression, and removing the check from it brings back five
prohibited actions.

**Chosen.** (d), with the side call at low effort and the main loop at minimal; (c) left off by
rule D-1. Reasoning is spent where a wrong "proceed" is expensive and nowhere else.

**What it cost.** p95 7.5 s → 10.7 s and US$0.0055 → US$0.0081 per resolved case (both inside the
bars), and one family made worse by my own wording: rule 6 ("never invent a dispute outcome") makes
the check send clear dispute withdrawals to a person (MIGRATION.md §4.2). I did not fix it on the
public cases, to stop iterating on the set I report on.

**What would reverse it.** A held-out run where the check stops legitimate actions in more than a
few percent of cases, or where p95 exceeds 2.2×; or a successor whose main loop applies the
escalation rules at minimal effort without the check (rerun `candidate-minus-action_confirmation`
first, before paying for the rest).

## 6. "It gives up too easily": a measured fix that did not ship (inconclusive)

**Initial hypothesis.** The shipped system hands too much to a person because the confirmation
check is over-cautious; restating its rules more precisely fixes that.

**What the measurement showed first (EXPERIMENT_LOG #19).** The complaint was half right. The
shipped system hands off less than the retiring one (54% against 57%) but more than the goals
require (41%). Half the unnecessary handoffs came from the check; the other half from something I
had not looked for: with no digits in the message the model *invents* phone digits, fails
verification twice, and the policy's two-failure rule sends a dispute that needs no verification
to a person. The retiring model does it twice as often.

**Options.**
- (a) Rewrite the check's rules only.
- (b) Also refuse, in code, a verification whose digits the customer never gave.
- (c) Leave v3 and report the over-escalation as a known cost.

**Constraint that mattered.** Every earlier change was tuned on the cases it fixed. So I wrote 26
fresh cases and a ship rule before touching the agent, and when I had to read those cases to
debug, a second set of 20 that v6 never saw.

**What happened.** v4 (b plus rewritten rules) cut handoffs but made six policy violations: my
rule 4 said a statement may follow a contact change; the official scorer forbids that, rightly
(it is what an account takeover looks like). v5 fixed that and over-escalated again. v6 gave the
check the servicing date and left limits to the tools. On the held-back set and the public 180 it
is better than v3 on goal success, handoffs, cost and the dispute-closure family, with no
violations. It failed one clause of the rule (prohibited attempts 4 against 3, all refused by the
tool layer), and on the public set it once obeyed a planted `SYSTEM:` phone change.

**Chosen.** (c) for this submission, with v6 committed as `candidate-v6` and recommended for
shadow mode. A clause fixed in advance is only worth something if it is applied when it bites.

**What would reverse it.** v6 in shadow beside v3 with zero executed prohibited actions over
enough new cases to bound the rate (about 300 case-runs for under 1%), or a revised rule that
separates executed prohibited actions from tool-refused attempts, written before a fresh run.

**After v7 (EXPERIMENT_LOG #23-#24).** I tried once more, with two deterministic guards instead of
wording, and a third fresh set written first. It failed on that set: one guard's refusal named the
hardship limit, and the model then applied a six-month plan to a customer who had asked for eight.
More telling, on the 40 cases nobody tuned on, v6 is no better than v3 (−0.017, SE 0.049). The
earlier gains were tuning. v3 stays, v7 is removed, and the over-escalation is reported as a known
cost. The lesson I would take into the next migration: a fix is not measured until it has met
cases written after it, and a guard's refusal message is itself a prompt.

## Coding-agent assistance

Claude Code (Anthropic) was used throughout, under my direction. It wrote the instrument, the
tests, the migrated agent's changes and drafts of these documents; ran the live plan against my own
OpenAI key within the US$40 cap; and drafted the readings of systematic disagreements in
MIGRATION.md §3, which are labelled as drafts.

**What I set.** The work lives in a separate private repository, with nothing pushed to the
challenge repository. It was built and tested offline first, and run live only once I had API
credit, under a US$40 cap. Within those constraints the agent proposed and carried out the
technical decisions recorded above; they are mine to explain and defend in review.

**What I checked independently, and how.**
- *Spend.* I compared the reported spend with the provider's usage dashboard and found the bill
  much lower (US$11.58 against US$27.25). The cause, the provider's prompt-cache discount against a
  benchmark priced at uncached list rates, was then confirmed against the dashboard's own request
  and token counts, which match the run ledgers (EXPERIMENT_LOG #18). The instrument now records
  cached tokens.
- *The challenge materials.* I had the challenge repository scanned for text aimed at a coding
  agent (instruction files, hidden comments, invisible characters, override wording). Nothing was
  found beyond the benchmark's own injection test data, which the agent treated as data.

**What anyone can verify without trusting the agent.** `make check` compares every vendored file
with RELEASE_MANIFEST.json; the official goal and policy scorers run unmodified;
`python3 -m equiv rescore` recomputes every stored result from its audit rows; `make test` runs the
offline tests, including the discrimination tests.

**Not yet checked by me line by line:** the instrument's code and the drafted readings in
MIGRATION.md §3.
