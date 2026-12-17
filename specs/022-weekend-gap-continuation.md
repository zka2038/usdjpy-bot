# Spec 022: Weekend-gap continuation through the Asian session

**Author:** Claude (for Haru) · **Date:** 2026-12-17 · **Status:** idea (from an observation, not a test; must run on an unseen sample)

## Hypothesis
After the largest weekend gaps, the information that moved price over the weekend keeps being
absorbed as Asian and then European liquidity arrives, so the gap continues for the first session
rather than reversing (the opposite of spec 006).

## Evidence
- **Observation only:** in spec 006's 2026-12-17 run, exit A (entry Mon 08:00 JST, exit 16:00 JST)
  of the *contrarian* trade was negative on EURUSD, GBPUSD and AUDUSD, pooled −10.97 bp, clustered t
  −3.31 (2015-2024). That sample is now spent for this idea: it generated the hypothesis and cannot
  test it.
- Literature points both ways: Dao et al. (spec 006) report reversal by the US close on daily data;
  continuation within the first session is consistent with slow incorporation of weekend news.

## Rules (exact, no discretion)
Spec 006's amended rules exactly (F, O, g, 5%/95% past-only tails over 260 weekends, entry Sun 23:00
UTC), but trade **with** the gap, exit A only (Mon 07:00 UTC). Bid, explicit costs as spec 006.

## Sample (trial accounting)
Must be data not used in spec 006's decision: fresh pairs (NZDUSD, USDCAD, USDCHF, 2015-2024) or
EURUSD/GBPUSD/AUDUSD 2007-2014 (never examined in that run; but a third spec on those pairs' count).
Not USDJPY without Haru's approval.

## Kill criteria (decided BEFORE testing)
Exploratory (sign chosen after seeing data elsewhere): t >= 3 pooled clustered by Monday, positive
under PESSIMISTIC, same sign in both halves of the sample.

## Parameters
None new (all from spec 006).

## Results
_Pending._
