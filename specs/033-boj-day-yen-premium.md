# Spec 033: BoJ-day yen depreciation (monetary-policy-uncertainty premium)

**Author:** Claude (for Haru), strategy-ideas thread · **Date:** 2026-12-18 · **Status:** **REJECTED** 2026-12-18 (all three variants); USDJPY N 6 → 7. Pre-registered 2026-12-18
(backtest thread; amendment below, before any price was read). It supersedes item N3 of spec 018, which must then not be run
separately: the same test cannot be counted twice. Runs under Haru's standing OK (2026-12-18
18:09 UTC), which covers USDJPY trials.

## Hypothesis
Holding yen into a BoJ decision carries the risk of a yen-specific policy surprise. Investors are
paid for bearing that risk, so the yen tends to **weaken** on BoJ decision days, as foreign currencies
weaken against the dollar on FOMC days in the same paper. This is a risk premium, not a forced flow.
It earns a test because the published effect is large (about 17 bp, roughly 25 pips) against a cost
of about one pip plus one night of financing, and because the data is on hand.

## Evidence
- Mueller, Tahbaz-Salehi & Vedolin, *J. Finance* 72(3), 2017 (working version
  [FMG DP 54](https://www.fmg.ac.uk/sites/default/files/publications/dp-54.pdf), §4.4, Table 5),
  daily, Feb 1998 to Dec 2010. Each portfolio is long other currencies and short JPY, so a positive
  return is a weaker yen. On BoJ days against other days, in bp: the JPY portfolio 18.16 vs 0.75
  (diff 17.41, t 2.80); by interest-rate tercile 16.9 / 17.0 / 20.5, all t ≥ 2.59. The BoJ is the
  only central bank besides the Fed with such a pattern. **Sign checked 2026-12-18** (spec 018 had
  it marked unverified).
- After the paper: the Kuroda era (2013-2023) brought large easing surprises, which weakened the yen.
  2022-2024 brought hawkish ones (Dec 2022 YCC widening, Mar and Jul 2024 hikes), which strengthened
  it. So the post-2010 sign is not obviously the same, and the half-sample criterion matters.
- Kamada (Keio-IES DP2025-015; spec 009): large yen surprises are three times as frequent on BoJ days
  (13.3% vs 4.4%). Volatility is higher, so the sd per event is larger than on a normal day.
- No retail-cost or post-2010 replication found.

## Rules (exact, no discretion)
- **Events:** scheduled BoJ Monetary Policy Meeting decision dates, 2007-01-01 to 2024-12-31.
  `datasets.boj()` covers 2010 onward. Add 2007-2009 from the BoJ's statement pages
  ([2007](https://www.boj.or.jp/en/mopo/mpmdeci/state_2007/index.htm),
  [2008](https://www.boj.or.jp/en/mopo/mpmdeci/state_2008/index.htm),
  [2009](https://www.boj.or.jp/en/mopo/mpmdeci/state_2009/index.htm)), keeping only scheduled meetings.
  The proposed list is below. Verify it against the BoJ's schedule before any price is read.
  - 2007: Jan 18, Feb 21, Mar 20, Apr 10, Apr 27, May 17, Jun 15, Jul 12, Aug 23, Sep 19, Oct 11,
    Oct 31, Nov 13, Dec 20.
  - 2008: Jan 22, Feb 15, Mar 7, Apr 9, Apr 30, May 20, Jun 13, Jul 15, Aug 19, Sep 17, Oct 7,
    Oct 31, Nov 21, Dec 19. Excluded as unscheduled or extraordinary: Sep 18, Sep 29, Oct 14, Dec 2.
  - 2009: Jan 22, Feb 19, Mar 18, Apr 7, Apr 30, May 22, Jun 16, Jul 15, Aug 11, Sep 17, Oct 14,
    Oct 30, Nov 20, Dec 18. Excluded: Dec 1 (extraordinary).
  - 2010 onward: also drop unscheduled meetings from `boj_mpm.csv` if any are there (check before
    use).
- **Excluded days:** MOF intervention days and the day after (`datasets.interventions()`; e.g. the
  2011-08-04 intervention fell on a BoJ decision day). The exclusion is declared here, not chosen
  later.
- **Instrument (primary): yen basket**, the equal-weight mean of long USDJPY, EURJPY, GBPJPY and AUDJPY,
  USD 100k a leg. This matches the paper's "long all, short JPY" and averages out non-yen noise.
- **Variants (three):**
  - **A (primary, confirmatory): NY close to NY close.** Entry 16:50 ET on the US business day
    before the JST decision date (21:50 / 20:50 UTC, EST / EDT; 06:50 / 05:50 JST on T). Exit 16:50
    ET on T (06:50 / 05:50 JST on T+1). One 17:00 ET roll, charged.
  - **B (confirmatory): USDJPY alone,** window A. This is the instrument that would be traded. It may
    pass on its own.
  - **C (exploratory): pre-statement.** Basket, entry as A, exit 11:00 JST on T (02:00 UTC). It ends
    before every 2007-2009 statement time listed by the BoJ (earliest 11:51 JST). If statements from
    2010 on were sometimes earlier, those days are dropped from C only, by the same rule.
- Fills: `quote_at`, bid. Costs: USDJPY `CostModel` and `PESSIMISTIC`. Crosses use the explicit table
  from spec 006's amendment with JPY pip sizes. Financing is 2.0% a year of notional (2.5% under
  `PESSIMISTIC`) for one night. The rate differential is not modelled; that is stated as a
  limitation, as in 030.
- **Control:** the same windows on every other Japanese business day, excluding T−1 to T+1 of any BoJ
  decision and MOF days. **Weekday-matched** with `events.stratified_compare`.

## Data needed
On the SSD: HistData M1 for USDJPY, EURJPY, GBPJPY and AUDJPY (`fix_dst=True`, per spec 019 Step 0),
`boj_mpm.csv`, and MOF intervention days. To add: BoJ dates for 2007-2009 (above).

## Sample (trial accounting)
A yen-side hypothesis, so the crosses count with USDJPY (`TRIAGE-006-018.md` amendment). **USDJPY
2007-2024: N 6 → 7.** Spec 004 clears its Deflated Sharpe hurdle up to N = 10 on the prefix leg
without its 2011-03-18 trade, and N = 11 on postfix (`CLAUDE.md`). So this spends one of the roughly
four specs left.

## Power (planning; recompute from the sample's own SE before reading the mean)
Assumed: about 200 events (14 a year to 2015, 8 a year after); basket sd on BoJ days about 70 bp
(above a normal day). SE ≈ 5.0 bp; the t = 2 threshold is ≈ 9.9 bp; MDE@80% ≈ 14 bp, against the paper's
17.4 bp. Power is about 93% at full size and about 40% at half size. 2011-2024 alone (about 140
events): MDE ≈ 17 bp. **A null rules out effects of about 14 bp or more; it says nothing about smaller ones.**

## Kill criteria (decided BEFORE testing)
A or B passes only if all of these hold:
1. Mean net of Base costs (including financing) > 0, with t ≥ 2.
2. BoJ minus weekday-matched control, t ≥ 2.5. The repo's bar for a USDJPY calendar effect, the same
   as spec 004's.
3. Same sign in 2007-2015 and 2016-2024, **and** mean > 0 on 2011-2024 (post-paper).
4. Mean net > 0 under `PESSIMISTIC`.
5. `stats.deflated_sharpe` ≥ 0.95 at N = 7, with the series' own skew and kurtosis.

C (exploratory) needs t ≥ 3 on criterion 1, plus criteria 2-5. **Tradeability bar, separate:** annual
Sharpe ≥ 0.5 net of `PESSIMISTIC`, about 9-14 events a year. A significant result below it is logged
as "real, not worth trading". The MDE goes beside every null.

## Parameters
None tuned. Window edges are 16:50 ET (spec 018 N3's NY close) and 11:00 JST. The basket weights are
equal. Three variants.

## Amendment (2026-12-18, backtest thread, before any price was read)

1. **Dates verified.** Every proposed 2007-2009 date is on the BoJ statement pages (links above), and
   the pages list no other scheduled date; the 2008 and 2009 exclusions are the extraordinary meetings
   (2008-09-18 16:00, 09-29 23:00, 10-14 21:38 JST; 2008-12-02; 2009-12-01). Earliest 2007-2009
   statement 11:51 JST (2009-08-11), so variant C's 11:00 exit is before every one of them.
   `boj_mpm.csv` gains these rows and a `scheduled` column. **2010+ unscheduled, set to 0 by the yearly
   count** (14 scheduled a year to 2015, 8 after; the extra rows are the extraordinary meetings):
   2010-05-10, 2010-08-30, 2011-11-30, 2020-05-22. Meetings moved or shortened but held as the
   scheduled meeting (2011-03-14, 2011-08-04, 2020-03-16, 2020-04-27) stay scheduled.
   2010+ statement times are not in the calendar, so C drops no day by time; a statement before 11:00
   JST is rare and would bias C toward A.
2. **USDJPY bars:** `datasets.load_minute("combined")` bid (Dukascopy 2007-2014, HistData 2015-2024-05, Eightcap bid after,
   DST-corrected), the repo's standard USDJPY series. Crosses: HistData, `fix_dst=True`.
3. **Costs:** every leg, USDJPY included, uses spec 006's explicit table in bp (`weekend_gap.GapCosts`
   with JPY pip 0.01): Base 1.0-pip spread + 0.1 pip slippage a side + 0.2 bp commission a side,
   PESSIMISTIC 3.0 / 0.3. For USDJPY this is about 1.8 pips a round trip against `CostModel`'s ~1.2,
   so it is the more conservative of the two; one table keeps the basket's legs comparable.
   Financing 2.0% / 2.5% a year for each 17:00 New York roll crossed (see 4).
4. **Financing is charged per 17:00 New York roll actually crossed**, counted from the timestamps
   (`fomc_basket._nights`). A, B and C all cross the roll ten minutes after entry, so C pays it too
   (corrected before data: an earlier draft of this note said C crossed none). When the previous US
   business day is a Friday or before a US holiday the window crosses three or more rolls, and each is
   charged, as IBKR does; the ideas draft's "one roll" is the usual case, not a cap.
5. **US business day before T:** the latest US business day (`USFederalHolidayCalendar`) whose date
   is before T's JST date. Control days: every Japanese business day (`calendars.jp_business_days`)
   2007-2024 not within T−1..T+1 (JP business days) of any BoJ decision, scheduled or not, and not an
   MOF day or the day after.

## Results

### 2026-12-18 — **REJECTED, all three variants**

`python scripts/033_boj_day.py`; `results/033_events_base.csv`, `results/033_results.json`. 196 scheduled
BoJ decisions 2007-2024 (MOF days and the day after excluded), 3,702-3,767 control days. Net bp
per event; positive = weaker yen.

| Variant | n | Gross | Net Base (t) | Net PESS | BoJ − matched control (t) | 2007-15 / 2016-24 | 2011-24 | MDE | DSR @7 |
|---|---|---|---|---|---|---|---|---|---|
| **A** basket, NY close to NY close | 196 | −3.58 | −5.64 (−0.82) | −7.89 | −3.06 (−0.44), SE 6.98 | −6.28 / −4.53 | −5.71 | 19.4 | 0.01 |
| B USDJPY alone | 141 | −8.89 | −11.04 (−1.38) | −13.45 | −10.02 (−1.25) | −13.41 / −8.50 | −7.60 | 22.4 | 0.00 |
| C basket, to 11:00 JST | 196 | −2.42 | −4.49 (−1.90) | −6.73 | −0.45 (−0.19) | −6.50 / −0.96 | −1.70 | 6.6 | 0.00 |

Every criterion fails on every variant. The sign is the opposite of the paper's (yen slightly
**stronger** on BoJ days). Power came in below plan: per-event sd 97 bp, not 70, so MDE 19 bp
rather than 14. But the paper's +17.4 bp sits 3.0 SE above the measured BoJ-minus-control
difference of −3.1 bp (SE 7.0), so **the published effect is rejected for 2007-2024**, not merely
undetected. Pre-statement (C), the BoJ day is indistinguishable from control (−0.45 bp, MDE 6.6).

Coverage: 136 events have all four legs, 49 three, 8 two, 3 one. USDJPY (`combined`) has no bar
within 5 minutes of 16:50 ET on 55 events, 52 of them in the Dukascopy years 2007-2014 (16:50 ET is
the thin minute before the roll), so B has 141 events. A missing leg drops out of that event, as
declared.

**USDJPY count 6 → 7.** At N = 7 spec 004 still clears its Deflated Sharpe hurdle on both legs
(limits N = 17 prefix, 10 without 2011-03-18, 11 postfix). Spec 018 N3 is superseded and must not run.
