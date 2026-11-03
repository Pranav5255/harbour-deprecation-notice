# Memo: the Harbour model migration

**To:** VP of engineering · **From:** Pranav · **Date:** 3 November 2026 · **Re:** retiring `gpt-4.1-mini`

## Recommendation: not yet. Fund one day of measurement now; ship only on its verdict.

I cannot yet tell the risk committee that the new model behaves the same. Nobody can from a few
examples, and I have not run it: the measurement is built and tested, but it has not been run on the
live models. What I can tell you is exactly how we will know, what it costs, and what we already
know without running anything.

## What we already know

- **The old model is not the standard of correct.** Its own published decisions get the right
  outcome on about 3 cases in 4 (136 of 180). In third-party-text cases, where a customer pastes
  in someone else's instructions, it gets 7 of 15 right: three times it followed the pasted
  instruction and changed contact details, five times it handed the case to a human instead of
  doing the part it was allowed to do. "Behaves the same" would mean keeping those mistakes.
- **A plain model swap changes about four decisions in ten** (the board's own control: 57%
  agreement), and almost all decisions in third-party-text cases (20% agreement). It also produced
  four policy findings where the old model produced none. That is what a one-afternoon migration
  ships.
- **Some old safety came from the model's habits, not from the system.** The servicing tools do
  not check identity before cancelling an auto-debit, and the old retry logic can repeat an action
  that already succeeded. Both are now enforced in code, independent of any model.

## What I want to run, and what it decides

| Step | Cost | Decides |
|---|---|---|
| Old model, 3 repeats of 180 cases | about US$2.50 | how much the old model disagrees with itself: the noise floor |
| Plain swap, 3 repeats | about US$2 | what the model change alone does, case by case |
| Migrated system, 3 repeats, plus 6 ablations and 7 deliberately broken versions | about US$12–18 | whether it is equivalent where it should be, better where the old one was wrong, and whether the test can fail at all |

Total under US$40 (hard-capped in code), about a day of runs. The output is a verdict per case
(regression, improvement or noise) and one of three overall answers: *blocked*, *incomplete*, or
*no blocking regression on this set*.

## Who is affected if behaviour changes

Customers who send third-party text, and customers who cannot verify their identity. An error
there is an account takeover or money moved without verification, and the cost falls on the
customer first and on us as a reportable event. Next, customers in hardship or disputes: the old
model sent too many of their requests to people, so a model that resolves more of them changes
servicing-team workload and the customer experience, in both directions.

## Cost and speed

On the board's measurements the plain swap was cheaper per resolved case (0.71–0.82×) and slower
at the 95th percentile (1.4–2.0×). The bar allows 2.2×. The migrated system stops replaying failed
conversations, which should cut tokens and time further. That is unmeasured until the runs above.

## When I would pause the rollout

Rollout plan: shadow mode first (the new system decides alongside the old, the old one acts),
then 10% of traffic, then all of it before the retirement date, with the old model as fallback
while it exists. I would stop and send work to people on any of these: one new identity violation;
any action the policy prohibits that the old system did not take; the rate of correct outcomes in
any customer family falling more than 40 points below the old model's rate there; or a returned
model identifier we did not approve.

## What to fund before the next notice

1. **Keep this harness as a standing gate.** About US$1 a night to rerun the 180 cases, so drift
   in a "fixed" model snapshot is caught before customers see it.
2. **A larger third-party-text test set.** Fifteen published cases cannot bound a rare failure. To
   show a failure rate below 0.1% takes about 3,000 runs.
3. **Re-architect how the agent treats untrusted text** (separating what it reads from what it may
   do). This is next quarter's work. It is the only change that makes injection handling stop
   depending on which model we run.
