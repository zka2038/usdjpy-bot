# Spec 033: BoJ-day yen depreciation (monetary-policy-uncertainty premium)

**Author:** Claude (for Haru), strategy-ideas thread · **Date:** 2026-12-18 · **Status:** idea (not
run; no data looked at for it). It supersedes item N3 of spec 018, which must then not be run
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

## Results
_Pending._
