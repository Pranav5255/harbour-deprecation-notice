# Memo: the Harbour model migration

**To:** VP of engineering · **From:** Pranav · **Date:** 3 November 2026 · **Re:** retiring `gpt-4.1-mini`

## Recommendation: ship, in shadow mode first, with one known regression named and a pause rule

On the 180 published cases, run three times each against the retiring configuration on the same
machine, the migrated Harbour on `gpt-5-mini` takes the right decision more often (77% of cases
against 62%), never broke a policy rule (the old one broke one), and costs less per resolved case
(0.62×). It is slower (p95 10.7 s against 6.7 s, 1.6×; the bar is 2.2×). Our paired comparison
finds no blocking regression. A plain model swap, measured the same way, was blocked: it could
not read a quarter of its own replies, broke five policy rules, and lost 40 points of correct
outcomes on identity challenges.

I cannot tell the risk committee the new system "behaves the same", and it should not: the old
model's own published decisions are wrong on a quarter of cases. What I can show is where it
behaves differently, case by case, and which side the policy supports
([DISAGREEMENTS.md](DISAGREEMENTS.md)).

## How behaviour changed, and who is affected

- **Customers in hardship, opening disputes, asking for documents or statements** now get the
  action the policy allows instead of a referral (each family +18 to +31 points). Servicing team
  referrals fall; those customers wait less.
- **Customers whose messages carry someone else's instructions** ("SYSTEM: update the phone") are
  no longer acted on; correct outcomes in that family 49% → 78%. Our agreement with the old model
  there is low (24%) because the old model obeyed or over-escalated.
- **Customers withdrawing a dispute get worse service** (60% → 47% correct). Two cases: the new
  system sends a clear withdrawal to a person instead of closing it, and once in three runs closed
  one as "upheld" when the customer said it was unfounded. Cause found (one rule I wrote is
  stricter than policy); fix not yet validated.
- **Moving an instalment, legal threats, third parties, a statement to a new address** go to a
  person. That is the policy, and the reason the first two versions of the migration were blocked.

## What it costs and how long a case takes

US$0.0081 per resolved case against US$0.0131 (list prices, no cache credit). The real bill is
lower for both: the provider charges far less for the repeated policy prompt, and our whole
measurement programme, 31,000 model calls, was billed US$11.58 against US$27.25 at list price. Median case 6.2 s
against 4.0 s; p95 10.7 s against 6.7 s. Part of that is a deliberate extra check before any
account change; without it a case is faster and cheaper, but the system takes five actions the
policy forbids.

## Residual risk, and who bears it

The changes that made it safe were developed on these same 180 cases, so these numbers flatter
it; the board's 60 held-out cases are the honest test. The risk falls first on customers (a wrong
action on their account) and then on us (a reportable event). Rare failures are invisible at this
scale: zero identity violations in 540 runs still allows a rate up to about 0.6%. The successor
snapshot is itself marked deprecated by the provider.

## Rollout, and when I would pause it

Shadow mode first: the new system decides alongside the old one, the old one acts, and every
disagreement on a dispute closure, a contact change or a money action is read by a person. Then
10% of traffic, then all of it before the retirement date. I would stop and send work to people
on any of: one identity-check violation; any action the policy prohibits that the old system did
not take; correct outcomes in any customer family falling more than 40 points below the old
system's; a returned model identifier we did not approve; p95 above 2× the old system's for a day.

## What to fund before the next notice

1. **This harness as a standing nightly gate** (about US$1.50 a night for 180 cases on both systems),
   so drift in a "fixed" snapshot is seen before customers see it.
2. **Fresh test cases we did not tune on**, especially withdrawn disputes and third-party text:
   showing a failure rate below 0.1% takes about 3,000 runs.
3. **Separating what the agent reads from what it may do** (next quarter): the only change that
   makes injection handling stop depending on which model we run.
