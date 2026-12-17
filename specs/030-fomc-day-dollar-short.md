# Spec 030: FOMC-day dollar short across a basket of USD pairs

**Author:** Claude (for Haru), strategy-ideas thread · **Date:** 2026-12-17 · **Status:** idea
(not run; no data looked at for it). Numbered from 030 so it cannot collide with specs the
backtesting thread writes. That thread decides the sample, the trials it spends, and when it runs.

## Hypothesis
Scheduled FOMC decisions resolve uncertainty about US monetary policy. Holders of foreign currency
are paid a premium for carrying that uncertainty into the announcement, so foreign currencies
(high-yielders most) rise against the dollar on FOMC days, mostly **before** the statement. This is
a risk premium, not a forced flow: nobody is made to trade at a known minute. Its claim to a place in
the queue is size, not mechanism. At 9-17 bp per event it is roughly ten times the round-trip cost
of a G10 basket, which no other idea in the repo can say.

## Evidence
- Mueller, Tahbaz-Salehi & Vedolin, "Exchange rates and monetary policy uncertainty", *Journal of
  Finance* 72(3), 2017 ([LSE eprint](https://researchonline.lse.ac.uk/id/eprint/77256); working
  version [FMG DP 54](https://www.fmg.ac.uk/sites/default/files/publications/dp-54.pdf)). Tick data
  1994-2010, nine G10 currencies against USD, 136 FOMC days. A short-USD position earns
  significantly more on FOMC days (12.45 bp, t 2.43, as cited in spec 018). The high-rate portfolio
  earns 16.83 bp against 1.66 bp on other days (gap 15.17 bp, t 2.43); AUD 21.76 bp against 0.98.
  About 75% of the day's return comes **before** 14:15 ET. The premium is larger when the rate
  differential is larger, when policy uncertainty is high, and when the Fed is easing. The paper puts
  the net-of-spread Sharpe of the high-rate portfolio at about 0.5. Other central banks and US
  CPI/PPI/payrolls show nothing; only the BoJ shows a similar pattern.
- **JPY is the exception:** −1.59 bp against −0.58 bp (t −0.16). That is why spec 018 lists FOMC as
  an expected null on USDJPY, and why this spec does not use USDJPY.
- Against: Lucca & Moench (NY Fed SR512) find no pre-FOMC drift in currencies, and spec 018 cites a
  2025 paper in which the post-announcement move cancels about 65% of the pre-FOMC drift. Variant C
  tests that reversal.
- Out-of-sample status: the paper ends in 2010. 2007-2010 overlaps it; **2011-2024 is post-sample**
  and is reported separately. Unconditional pre-FOMC effects in equities decayed after publication,
  which is the main risk here.

## Rules (exact, no discretion)
- **Events:** scheduled FOMC decisions in `datasets.fomc()` with `scheduled == 1`, 2007-01-01 to
  2024-12-31 (holdout excluded). Unscheduled and intermeeting moves are excluded. Expected n ≈ 144.
- **Statement time S (ET).** The calendar has no time column, so one is added (`statement_time_et`)
  and checked against federalreserve.gov **before any price is read**:
  - to 2011-03: 14:15;
  - 2011-04 to 2013-03-12: 12:30 at the meetings with a press conference (the Fed's
    [2011-03-24 note](https://www.federalreserve.gov/newsevents/pressreleases/monetary20110324a.htm)),
    14:15 at the others;
  - from 2013-03-20: 14:00 at every meeting
    ([2013-03-13 release](https://www.federalreserve.gov/newsevents/press/monetary/20130313a.htm)).
- **Basket (primary):** equal-weight **short USD** against EUR, GBP, AUD, NZD, CAD and CHF
  (EURUSD, GBPUSD, AUDUSD and NZDUSD long; USDCAD and USDCHF short), USD 100k per pair. A pair
  without a quote at an execution minute drops out of that event, and the basket averages the rest.
  The basket is the primary test because the premium is a dollar effect and breadth is the only thing
  that lowers the SE (`CLAUDE.md`, *Two bars*).
- **Variants (three, the maximum):**
  - **A (primary, confirmatory): pre-statement.** Entry 16:00 ET on T−1, exit S − 5 min on T. One
    17:00 ET roll is crossed, charged with `costs.financing_pips` (or the pair's equivalent). UTC:
    T−1 21:00 / 20:00 (EST / EDT) to S − 5 min, which is 18:55 / 17:55 UTC when S = 14:00.
  - **B (confirmatory): the paper's day.** Entry 16:00 ET on T−1, exit 16:00 ET on T.
  - **C (exploratory): post-statement fade.** **Long USD** from S + 5 min to 16:00 ET on T, no night
    held.
- Fills: `events.quote_at` (bar one minute before), bid with the explicit spread table that spec 006's
  amendment set up, extended to NZD/CAD/CHF before any of their results are read.
- **Control:** the same clock windows on every other US business day, excluding T−1 to T+1 of any
  FOMC decision. **Weekday-matched** with `events.stratified_compare` (FOMC T is almost always a
  Wednesday, so A and B run Tuesday 16:00 to Wednesday).
- **Per-pair results and an AUD+NZD sub-basket** are reported as diagnostics. They are not variants
  and cannot rescue a failed basket.
- **USDJPY: not run.** The paper's own JPY result is null and spec 018 treats it as an expected null.

## Data needed
- HistData M1 bid for NZDUSD, USDCAD and USDCHF, 2007-2024: the fetch 020-022 already need (Haru's
  go-ahead). EURUSD, GBPUSD and AUDUSD are already on the SSD.
- Spread table for the three new pairs, and their pip sizes (`costs.PIP` is USDJPY's 0.01).
- The `statement_time_et` column in `data/calendars/fomc_decisions.csv` (rule above).
- Policy rates are not needed: the rule does not sort by differential. A high-minus-low split by rate
  would need rate history for six countries, and is left out on purpose.

## Sample (trial accounting)
The basket spends one spec on **each pair it uses**: EURUSD, GBPUSD and AUDUSD go from N = 2 to 3, and
NZDUSD, USDCAD and USDCHF from 0 to 1 (counts in `HANDOFF-2026-12-17-pipeline.md` §3). USDJPY is not
touched. If the backtesting thread would rather keep EUR/GBP/AUD clean, the fallback is a three-pair
basket of NZD, CAD and CHF only. The cost is a larger SE (see *Power*), and the choice must be
declared before any data is read.

## Power (to be recomputed from the sample's own SE before the mean is read)
Assumed for planning only: the 21-hour basket return sd is about 45 bp with six pairs at average
correlation about 0.6. With n ≈ 144, SE ≈ 3.8 bp, the t = 2 threshold is ≈ 7.5 bp and the MDE@80% is
≈ 10.7 bp. Against 75% of the paper's 12.45 bp (≈ 9.3 bp in window A), power is about 65%; against
the full 12.45 bp (window B), about 90%. With the three fresh pairs only, sd ≈ 50 bp gives an MDE of
≈ 12 bp. **A null below roughly 10 bp is uninformative and must be reported that way.** The
post-sample split (2011-2024, n ≈ 112) has an MDE of ≈ 12 bp.

## Kill criteria (decided BEFORE testing)
Variant A or B passes only if **all** of the following hold:
1. Basket mean net of Base costs (spread, commission, slippage and one night of financing) > 0, with
   t ≥ 2 (one observation per event, so no clustering is needed).
2. FOMC minus weekday-matched control, t ≥ 2.
3. Same sign in 2007-2015 and 2016-2024, **and** mean > 0 on the post-paper sample 2011-2024.
4. Mean net > 0 under `PESSIMISTIC`.
5. `stats.deflated_sharpe` ≥ 0.95 at the highest count among the pairs used (N = 3 for the six-pair
   basket), with the trade series' own skew and kurtosis.

Variant C (exploratory) needs t ≥ 3 and the same sign in both halves. **Tradeability bar, stated
separately:** annual Sharpe ≥ 0.5 on 8 events a year net of `PESSIMISTIC`, which is roughly 9 bp a
trade at a 45 bp sd. A result that is significant but below that bar is logged as "real, not worth
trading". The MDE goes beside every null.

## Parameters
None tuned. The window edges (16:00 ET, S ± 5 min) and the basket weights are fixed here. Three
variants.

## Results
_Pending._
