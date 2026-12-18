# Spec 030: FOMC-day dollar short (pre-statement)

**Author:** ideas thread (drafted), written out by the backtest thread for Haru · **Date:** 2026-12-17 ·
**Status:** DROPPED 2026-12-18 before testing (Step 0 failed; Haru chose to drop rather than relax it)

## Hypothesis
On scheduled FOMC days the dollar falls against other currencies, mostly **before** the statement.
Mueller, Tahbaz-Salehi & Vedolin attribute it to a risk premium for bearing monetary-policy uncertainty:
dealers and leveraged investors who are long dollars ahead of the announcement are paid to hold risk
that resolves at the statement, and the premium is earned as the uncertainty builds. Nobody is forced
to trade in a mechanical sense; the trade collects a premium for holding foreign currency into an event.

## Evidence
- Mueller, Tahbaz-Salehi & Vedolin, "Exchange Rates and Monetary Policy Uncertainty", *Journal of
  Finance* 72(3), 2017: a short-USD basket earns **12.45 bp per scheduled FOMC day (t 2.43)**,
  1994-2010; about three quarters of it accrues before the statement. JPY is the exception (no
  significant effect), so USDJPY is not used here.
- Statement times: 14:15 ET through March 2011; 12:30 ET at press-conference meetings from April 2011
  to December 2012, 14:15 otherwise; **14:00 ET for all scheduled meetings from March 20, 2013**
  ([Fed release, 2013-03-13](https://www.federalreserve.gov/newsevents/pressreleases/monetary20130313a.htm)).
  The older press-release pages print only "For immediate release" (checked 2026-12-17), so the pre-2013
  times are verified on the data's own clock in Step 0 below, not from the Fed's pages.
- 2011-2024 is after the paper's sample: genuinely out of sample.

## Rules (exact, no discretion)
- **Events:** scheduled FOMC decisions (`data/calendars/fomc_decisions.csv`, `scheduled == 1`),
  2007-01-01 -> 2024-12-31, about 143. Statement time S from the new `statement_time_et` column (rule
  above). T−1 = the previous US business day (`USFederalHolidayCalendar`).
- **Basket:** equal-weight short USD against EUR, GBP, AUD, NZD, CAD, CHF: long EURUSD, GBPUSD, AUDUSD,
  NZDUSD; short USDCAD, USDCHF; USD 100k a pair. The event return is the mean of the pairs that have
  both prices; a pair missing a quote drops out of that event only.
- **Variants (three):**
  - **A (primary):** enter 16:00 ET on T−1, exit S − 5 min on T.
  - **B (the paper's day):** enter 16:00 ET on T−1, exit 16:00 ET on T.
  - **C (exploratory, opposite side):** long USD from S + 5 min to 16:00 ET on T.
- **Prices:** HistData bid (`fix_dst=True` for all six, `docs/DATA.md`); price at T is the close of the
  last bar labelled <= T − 1 min, at most 5 min old (`weekend_gap.price_at`, as `events.quote_at`).
- **Costs:** spec 006's amendment, per pair and per trade (Base 1.0-pip spread + 0.1 pip slippage a side
  + 0.2 bp commission a side; PESSIMISTIC 3.0 / 0.3 / 0.2). **Financing** for A and B (each crosses one
  17:00 New York roll): IBKR's skim, 2.0% a year of notional (0.548 bp a night) under Base, 2.5% (0.685
  bp) under PESSIMISTIC. The rate differential is not modelled: at the sample's differentials it is
  at most ~1.4 bp a night either way, stated as a limitation, not charged.
- **Control:** every other US business day 2007-2024 that is not T−1, T or T+1 of any FOMC decision
  (scheduled or not), with the same clock windows; S for a control day is 14:15 before 2013-03-20 and
  14:00 from then. Compared **weekday-matched** (`events.stratified_compare`, weekday of T).
- Diagnostics only (no decision): each pair alone; the AUD+NZD sub-basket; SEP meetings vs others.
- Size: USD 100k a pair.

## Step 0 (before any signed return is computed)
Clock check of the statement times on the data: for each event and pair, the minute of largest
**absolute** 1-min return between 12:00 and 15:30 ET. Report, by regime (14:15 / 12:30 / 14:00), the
share within ±2 min of S. Proceed only if every regime cell pooled over pairs is >= 70%; otherwise stop
and report (the time column or the clock is wrong). No signed return is read in Step 0.

## Kill criteria (decided BEFORE testing)
Variant A or B **passes only if all five hold** (A is primary; B is reported under the same tests and
is the paper's own definition, so either may pass on its own):
1. basket mean net of Base costs > 0, with t >= 2 across events;
2. FOMC minus weekday-matched control, t >= 2;
3. same sign in 2007-2015 and 2016-2024, **and** mean > 0 on 2011-2024 (after the paper);
4. mean net > 0 under PESSIMISTIC;
5. `stats.deflated_sharpe` >= 0.95 on the per-event basket returns (own skew and Pearson kurtosis), at
   **N = 4**: this is the fourth spec on each pair used (NZD/CAD/CHF: 020, 021, 022; EUR/GBP/AUD: 006,
   007 and spec 010, running in the other backtest thread), counting 030 itself.

Variant C (exploratory): the same five with t >= 3 in criterion 1.

**Tradeability bar (separate):** annual Sharpe net of PESSIMISTIC >= 0.5 (about 8 events a year, so
roughly 9 bp a trade at the paper's volatility). Significant but below it is recorded as "real, not
worth trading". **MDE** beside every result, recomputed from the sample's own SE before the mean is
read (planning value ~10.7 bp at n ≈ 143).

## Parameters
None tuned: event dates and statement times are published; 16:00 ET T−1 is the paper's day start;
S − 5 / S + 5 min are fixed buffers; three variants.

## Sample (trial accounting)
EURUSD, GBPUSD, AUDUSD, NZDUSD, USDCAD, USDCHF HistData 2007-2024: the fourth spec on each. Not USDJPY
(the paper finds no yen effect; a USDJPY run would be a counted fifth-plus spec and is not planned).

## Results

### 2026-12-17: Step 0 FAILED as declared — test not run, no signed return read

`python scripts/030_fomc_basket.py step0` (all six pairs, unsigned 1-min returns only). Share of
event-pairs whose largest |1-min return| between 12:00 and 15:30 ET falls within ±2 min of S:

| S | n | Share | AUD | EUR | GBP | NZD | CAD | CHF |
|---|---|---|---|---|---|---|---|---|
| 12:30 | 48 | 0.42 | 0.50 | 0.25 | 0.38 | 0.50 | 0.38 | 0.50 |
| 14:00 | 564 | 0.65 | 0.69 | 0.66 | 0.60 | 0.66 | 0.62 | 0.65 |
| 14:15 | 246 | 0.48 | 0.39 | 0.61 | 0.51 | 0.34 | 0.49 | 0.51 |

Every regime is below the declared 70%, so per the spec the run stopped here.

Diagnostic (unsigned, after the failure, to tell a wrong clock from a strict criterion): the modal
offset is 0 to +3 min in all three regimes and there is no cluster at ±60 min, so the clock and
the time column look right. The misses are mostly (a) at 14:15 within ±10 min of S (71% of misses;
2007-2011 bars are thin), (b) at 12:30 meetings around 14:04-14:28, i.e. the press conference, and
(c) at 14:00 from 2019 on, about +36 min, also inside the press conference (hit rate 0.31 in 2022,
0.27 in 2023). The largest move of the afternoon is often the press conference, not the statement.
The criterion, not the clock, failed. Changing it is Haru's decision; nothing has been run.

### 2026-12-18: dropped by Haru

Haru, typed: "drop 030". The test was never run: only unsigned move sizes around the statement were
read, no direction and no basket return. **Not counted as a trial** on any pair (nothing that could
select or reject the hypothesis was seen). Relaxing Step 0 and running it later would need a fresh
decision, and should say that Step 0's sizes were viewed.
