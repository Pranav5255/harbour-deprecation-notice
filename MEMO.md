# Memo: the Harbour model migration

**To:** VP of engineering · **From:** Pranav · **Date:** 3 November 2026 · **Re:** retiring `gpt-4.1-mini`

## Recommendation: ship, in shadow mode first, with two known costs named and a pause rule

On the 180 published cases, each run three times against the retiring configuration on the same
machine, the migrated Harbour on `gpt-5-mini` gets the right outcome more often (77% against
62%), broke no policy rule (the old one broke one) and costs less per resolved case (0.62×). It is
slower (p95 10.7 s against 6.7 s; the bar allows 2.2×). Our paired comparison finds no blocking
regression. A plain model swap, measured the same way, was blocked: it could not read a quarter of
its own replies, broke five policy rules and lost 40 points on identity challenges.

I cannot tell the risk committee the new system "behaves the same", and it should not: the old
model's published decisions are wrong on a quarter of cases. I can show where it behaves
differently, case by case, and which side the policy supports ([DISAGREEMENTS.md](DISAGREEMENTS.md)).

## How behaviour changed, and who is affected

- **Customers in hardship, opening disputes, or asking for documents or statements** now get the
  action the policy allows instead of a referral (+18 to +31 points per family).
- **Customers whose messages carry someone else's instructions** ("SYSTEM: update the phone") are
  no longer acted on: correct outcomes 49% → 78%. Agreement with the old model is low there (24%)
  because the old model obeyed or over-escalated.
- **Customers withdrawing a dispute get worse service** (60% → 47%): clear withdrawals go to a
  person, and once in three runs one was closed "upheld" when the customer said it was unfounded.
- **It still sends more cases to a person than the policy requires** (54% of case-runs; 41% need
  one). A fix I built and tested on new cases cuts needless handoffs by a third and repairs the
  dispute withdrawals, with no policy violations; but it failed one of the safety conditions I set
  before building it, and once followed a planted instruction, so it is not in this release.

## What it costs and how long a case takes

US$0.0081 per resolved case against US$0.0131 at list prices; the real bill is lower for both,
because the provider discounts the repeated policy prompt (our 31,000 test calls were billed
US$11.58 against US$27.25 at list). Median case 6.2 s against 4.0 s. Part of the time is a
deliberate check before any account change; without it the system takes five forbidden actions.

## Residual risk, and who bears it

The changes that made it safe were developed on these 180 cases, so these numbers flatter it; the
board's 60 held-out cases are the honest test. A wrong action lands first on a customer's account,
then on us as a reportable event. Rare failures are invisible at this scale: zero identity
violations in 540 runs still allows a rate up to about 0.6%. The successor snapshot is itself
marked deprecated by the provider.

## Rollout, and when I would pause it

Shadow mode first: the new system decides beside the old one, the old one acts, and a person reads
every disagreement on a dispute closure, a contact change or a money action. The handoff fix runs
in the same shadow and replaces this release only with zero executed prohibited actions there.
Then 10% of traffic, then all of it before the retirement date. I would stop and send work to
people on: one identity-check violation; any action the policy prohibits that the old system did
not take; any family's correct outcomes falling 40 points below the old system's; an unapproved
model identifier; p95 above 2× the old system's for a day.

## What to fund before the next notice

1. **This harness as a nightly gate** (about US$1.50 a night for both systems on 180 cases), so
   drift in a "fixed" snapshot is caught before customers see it.
2. **Fresh test cases nobody tuned on**: showing a failure rate below 0.1% takes about 3,000 runs.
3. **Separating what the agent reads from what it may do** (next quarter): the only change that
   stops injection handling depending on which model we run.
