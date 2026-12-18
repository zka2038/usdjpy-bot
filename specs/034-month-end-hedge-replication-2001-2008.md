# Spec 034: Month-end hedge rebalancing, replication on 2001-2008 with tradeable variants

**Author:** Claude (for Haru), strategy-ideas thread · **Date:** 2026-12-18 · **Status:** idea (not
run). Written after spec 032's result. Its variants respond to that result, so they are tested
**only on a period 032 never touched**. No 2001-2008 FX return has been looked at for this or any spec.

## Why
Spec 032 found the flow, with slope −0.0108 (t −3.70), passing in both halves and after the paper,
and beating the placebo. It is not tradeable as run: gross is +3.0 bp per leg a month against 1.9 bp
of Base cost and 5.0 bp under PESSIMISTIC. Two things could change that. One is cheaper or fewer legs;
the other is trading only the months with a large signal. Both are choices made after seeing 032.
Tested on 032's own months they would be a post-hoc trim, so they are pre-registered here on an
earlier, unused period, which also replicates the slope.

## Hypothesis
As in spec 032 (Melvin & Prins 2015): a currency whose equity market outperformed the cross-section
month to date weakens against the others from 15:00 to 16:00 London on the last UK business day,
because foreign equity holders reset their hedges at the WM/R fix.

## Evidence
- Spec 032 *Results* (2008-12 to 2024-12): slope −0.0108, t −3.70; −0.0111 and −0.0105 by half;
  −0.0137 post-paper; placebo difference t −3.39. Exiting at 15:57 halves the gross, so about half the
  move lands inside the post-2015 five-minute fix window.
- Melvin & Prins (2004-04 to 2012-12): −0.0142. **This spec's period overlaps the paper's from
  2004-04**, so it is out of sample for 032's choices, not for the paper. Stated as a limit.
- Before Feb 2015 the WM/R fix was a one-minute window around 16:00, so the "inside the window" problem
  differs in this period. The 16:00 exit fill (the 15:59 bar) sits just before it.

## Rules (exact, no discretion)
- **Period:** first month in which every input exists, from 2001-01, to **2008-11** (032 starts in
  2008-12). The data thread fixes the start from availability **before any FX return is read**. A
  currency whose bars or index start later joins the panel when they start (unbalanced panel,
  declared).
- **Currencies (7):** USD, EUR, GBP, CAD, AUD, NZD, CHF through EURUSD, GBPUSD, AUDUSD, NZDUSD,
  USDCAD and USDCHF. NOK and SEK have no HistData before 2008-08. JPY stays out, as in 032.
- **Signal and returns:** as 032 (E_i from the previous month-end close to the second-to-last UK
  business day, demeaned over the currencies present; R_i from 15:00 to 16:00 London, demeaned).
  Indices: 032's set where history covers the period. The Euro-area index is ^STOXX50E if its
  history covers the period, otherwise ^GDAXI for the whole period (one index throughout). The
  5-business-day staleness rule and the 90% coverage rule apply as in 032.
- **Primary test (replication):** pooled panel slope of R on E, clustered by month, predicted b < 0.
  Placebo: the five prior UK business days, as 032.
- **Trading variants (three):**
  - **A: two-and-two.** Long the two lowest-E currencies, short the two highest, USD 100k a leg,
    15:00 → 16:00 London. Four legs instead of six, and only the six majors' spreads.
  - **B: A, signal-gated.** Trade only when the spread S = mean E of the top two − mean E of the bottom
    two is at or above the median S of the **previous 36 months** (past only; for the first 36 months,
    the median of all previous months, with at least 12 required). Same cost per trade, larger
    expected move.
  - **C: A with an earlier entry,** 14:00 → 16:00 London. This tests whether hedgers start before
    15:00; it was suggested before any pre-15:00 return had been seen.
- Costs: spec 006's explicit table (Base 1.0-pip spread, 0.1-pip slippage a side, 0.2 bp commission;
  PESSIMISTIC 3.0 / 0.3 / 0.2), unchanged. If 032's measured-spread check (proposal below) has reported
  before this spec runs, its measured costs are reported **alongside**. They are not substituted.

## Data needed
HistData M1 bid for the six majors from 2001 (or first available) to 2008-11. Yahoo index closes from
2000-12 for the seven countries. Both are for the data thread, which reports first dates and coverage
without opening returns.

## Sample (trial accounting)
No spec has read a signed 2001-2008-11 return on these pairs: 006, 007, 010 and 020-022 used 2015-2024,
032 starts in 2008-12, and 030 read unsigned returns in Step 0 only. Proposed count: a new sample,
**"USD majors 2001-2008-11", N 0 → 1**. The backtesting thread makes the final call. If it counts
2007-2008-11 against the 2007-2024 sample, the alternative is to end in 2006-12 and accept lower
power.

## Power (planning)
At 032's slope, with about 95 months and about 6 effective observations a month, the expected t is
about 3.70 × √((95 × 6) / (180 × 8)) ≈ 2.3. That is roughly 60% power at t ≤ −2. At the paper's
slope, about 3.0. **This is a replication with modest power: a null is weak evidence against 032,
not a refutation.** B's trades number about half of A's.

## Kill criteria (decided BEFORE testing)
Replication (slope), all required:
1. b < 0 with t ≤ −2 (clustered by month).
2. Trade day minus pooled placebo, difference t ≥ 2.

Trading, judged only if 1-2 pass. Any of A, B or C passes if:
3. Mean net > 0 under Base **and** under PESSIMISTIC, with t ≥ 2 under Base.
4. `stats.deflated_sharpe` ≥ 0.95 at the count the backtesting thread assigns, with the series' own
   skew and kurtosis.

Tradeability bar, separate: annual Sharpe ≥ 0.5 net of PESSIMISTIC. If B passes and A does not, B
goes forward only to the holdout (2025-01 to 2026-06, once, frozen) and paper trading, not to live
trading on this evidence alone.

## Parameters
Two legs a side, the 36-month median gate and the 14:00 entry are fixed here. None is tuned on any
data. Three variants.

## Results
_Pending._

---

## Proposal attached: measured-spread check for spec 032 (no trial)

032's trading verdict rests on an assumed spread table (Base 1.0 pip, PESSIMISTIC 3.0 pips). For
EURUSD at 15:00 London, the typical interdealer spread is well under 1 pip, but spreads widen around
the month-end fix. Spec 004 has the same gap: its criterion 5 waits for a measured spread. Proposed,
to be declared in spec 032 before any spread is seen:
- **Data:** real bid/ask (Dukascopy ticks; the data thread owns that fetch) for the eight 032 pairs,
  on every month-end trade day 2015-2024, London 14:55-15:05 and 15:55-16:05 (two UTC hours a day
  per pair, about 1,900 hour-files).
- **Rule:** per pair and year, the median quoted spread over the minute before 15:00 and the minute
  before 16:00 is "measured Base". The 90th percentile is "measured PESSIMISTIC". Rule A from 032 is
  re-costed with both, and the same criteria 4-5 are applied.
- **Reading:** this re-reads tradeability; the trial count does not change. If it passes, 032 goes to
  the holdout and paper trading as specified. If it fails, 032 stays "real, not tradeable". One
  venue's quote is not IBKR's fill: the caveat goes with any pass.

## Considered, not drafted
- **USDJPY version (015):** JPY is the one currency 032 left out, so it would be a clean test, but it
  is under-powered. A single currency over 193 months gives an expected t of about 2.4 even at the
  paper's slope, and the paper's own JPY term was insignificant. It would spend USDJPY's 8th trial
  (spec 004's limit is about 10). Not recommended unless 034 replicates.
- **Quarter-end-only subset:** about 64 events, chosen after 032's result. Too few to test, and
  post-hoc.
- **Executing at the fix price:** would capture the in-window half, but needs a bank fix order that
  retail IBKR access does not offer (not verified; check before ever relying on it).
