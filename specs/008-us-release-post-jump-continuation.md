# Spec 008: US release (NFP/CPI) post-jump continuation

**Author:** Haru · **Date:** 2026-11-24 · **Status:** rejected on EURUSD, GBPUSD (2026-12-18; under-powered); USDJPY not run

## Hypothesis
NFP and CPI surprises force a repricing of Fed expectations. Fast money sets the first jump within
minutes, and that jump is the market-implied surprise. End users (real money, corporates, hedgers,
CTAs) rebalance over hours to days, and their order flow keeps pushing price the same way. Entering
after the first five minutes, once spreads normalise, skips the latency race that rules out news
scalping and tries to harvest only the slow-flow leg.

## Evidence
- For continuation (indirect): Evans & Lyons, "Do Currency Markets Absorb News Quickly?"
  ([NBER w11041](https://www.nber.org/papers/w11041.pdf)): news-induced customer flow stays
  significant for days, with persistent price effects. Evans & Lyons (JFE 2008, DM/$): about two-thirds
  of macro news's price effect runs through order flow.
- Against (direct, USDJPY-specific): Chaboud et al. ([Fed IFDP 823](https://www.federalreserve.gov/pubs/IFDP/2004/823/ifdp823.htm)),
  EBS EURUSD and USDJPY: the effect of a surprise on the conditional mean is absorbed quickly.
  Hashimoto & Ito (CIRJE): USDJPY reprices within minutes; deal counts stay elevated for 15–30 min.
- Pre-release drift: Kurov et al. ([ECB WP 1901](https://ecb.europa.eu/pub/pdf/scpwps/ecbwp1901.lv.pdf))
  find drift in the direction of the coming surprise from ~30 min before several US releases, mostly in
  E-mini futures.
- No paper documents a tradeable post-announcement drift in USDJPY beyond the first hour.
  **Exploratory.** About 240 NFP+CPI events in 2015–2024 before the filter.

## Rules (exact, no discretion)
- Days: BLS Employment Situation (NFP) and CPI release days, 08:30 ET. NFP and CPI are handled as
  separate series.
- r₅ = ln(mid 08:35 ET / mid 08:29 ET). In UTC: 13:29→13:35 (EST) / 12:29→12:35 (EDT). In JST:
  22:29→22:35 / 21:29→21:35.
- Signal: |r₅| > 2 × median |r₅| over that release's previous 12 occurrences (warm-up: seed with
  Dukascopy 2014 where bars exist, else skip until 12 are observed).
- Entry: in the direction of r₅ at **08:35 ET** (13:35 / 12:35 UTC; 22:35 / 21:35 JST), market order.
- Exit (three variants): (A) 10:00 ET (15:00 / 14:00 UTC; 00:00 next day / 23:00 JST); (B) 16:00 ET
  (21:00 / 20:00 UTC; 06:00 / 05:00 JST next day); (C) next Tokyo close 15:00 JST (06:00 UTC), held
  through one 17:00 ET roll. Stop: none in the event study; record MAE.
- Filters / skip conditions: skip MOF intervention days and T+1 (e.g. the 2024-07-11 CPI day carried a
  −340-pip intervention move, per docs/DATA.md); skip if FOMC statement falls inside the holding window.
- Diagnostic (logged, not traded): does sign(mid 08:29 ET / mid 08:00 ET) predict sign(r₅)? Report the
  hit rate and binomial p.
- Size: USD 100k.

## Data needed
- **Missing:** `data/calendars/us_releases.csv` (date, release, time_et) built from BLS release
  schedules and archives (free). Check rescheduled or delayed releases against the BLS archive.
  Consensus data are **not** needed (r₅ is the surprise proxy). This is Tier 0c.
- `datasets.load_minute('histdata')` 2015–2024; `datasets.load_minute('eightcap')` 2024-06 → 2024-12
  for the real spread at 08:35 ET; `datasets.fomc()`, `datasets.interventions()`.

## Kill criteria (decided BEFORE testing)
Exploratory, so t ≥ 3. The primary statistic is pooled NFP+CPI at exit B. Reject if any of:
- Mean net pips ≤ 0 under base costs, or t < 3;
- Sign differs between 2015–2019 and 2020–2024;
- Mean net ≤ 0 under `PESSIMISTIC`;
- Median real (Eightcap) spread at 08:35 ET > 1 pip *and* the result is ≤ 0 re-costed at that spread;
- Filtered events do not beat unfiltered events (if continuation is no stronger after big r₅, it is not
  the flow mechanism).

## Parameters
Multiplier 2×, lookback 12 releases, entry 08:35 ET, exits A/B/C (the three variants). Releases stay
limited to NFP and CPI; adding retail sales or PCE later counts as a new ledger entry.

## Implementation notes
`window_trades` fits: precompute up-signal and down-signal date lists and call with fixed side and
`tz="America/New_York"` for exits A/B ("08:35"→"10:00", "08:35"→"16:00"). For exit C use
`tz="Asia/Tokyo"`, splitting dates by US DST (entry "22:35" on EST dates, "21:35" on EDT dates, exit
"15:00", which rolls to the next day). Computing r₅ is a two-quote lookup per date. Add one night of
financing for C.

## Amendment 2026-12-18: discovery run on EURUSD and GBPUSD (written and committed before any pair data is loaded for this spec)

Routed by `TRIAGE-006-018.md` (accepted 2026-11-27): the Fed-repricing flow after NFP and CPI hits
every USD pair, so 008 runs first on USD pairs with their own counts, **not on USDJPY**. Where this
section and the text above disagree, this section governs. Written on branch `bt2/008` before this
spec's code existed and before any bar of the files below was loaded for it (the same files served
specs 006, 007 and 010, which never looked at 08:29-16:00 ET on release days as a trade).

**Sample and trial accounting.** HistData 1-min **bid** OHLC, `histdata_<pair>_bid_2007_2024.parquet`
for **EURUSD and GBPUSD** (the pairs `TRIAGE-006-018.md` names for 008), `fix_dst=True` for both
(spec 006 Step 0, `docs/DATA.md`). This is **trial 4** on each of EURUSD and GBPUSD 2007-2024 (006,
007, 010 are trials 1-3). Nothing of USDJPY 2007-2024 is spent. **Main test 2015-01-01 -> 2024-12-31**
(240 releases a pair: 120 NFP, 120 CPI); 2007-2014 serves only the r5 warm-up and a descriptive line.
Halves 2015-2019 / 2020-2024; "2022+" is 2022-01-01 -> 2024-12-31.

**Calendar.** `data/calendars/us_releases.csv` (BLS archive, 216 NFP + 216 CPI 2007-2024, all 08:30
ET; provenance and checks in `docs/DATA.md`). NFP and CPI never fall on the same day in it.

**Step 0 (clock; no returns, no trades).** For each pair, over all 432 release days 2007-2024, the bar
with the largest |close - open| between 08:20 and 08:44 ET is counted by its ET label. The clock is
accepted if the bar labelled 08:30 ET is that bar on >= 70% of release days with bars, and no other
single minute takes more than 10%. Otherwise the run stops and reports (a clock fault would move the
jump out of r5's window). Coverage: a pair with prices missing on > 10% of 2015-2024 release days at
entry or exit is reported and excluded from the decision.

**Rules** (changes to the text above):
- Prices are **bid**; P(T) = close of the last bar labelled <= T - 1 min, at most 5 min old
  (`weekend_gap.price_at`, as specs 006 and 022). A trade with a missing price is counted and dropped.
- r5 = ln(P(08:35 ET) / P(08:29 ET)). Signal: |r5| > 2 x median |r5| of the same release's previous
  12 occurrences **on the same pair** (warm-up from the pair's own 2007-2014 releases; a release with
  fewer than 12 earlier valid r5 is skipped).
- Entry at 08:35 ET at P(08:35 ET), in the direction of r5 (long the pair if r5 > 0).
- **Exits A (10:00 ET) and B (16:00 ET) only. Exit C is dropped** (it holds through the 17:00 ET roll:
  triage). Neither A nor B crosses the roll, so no financing is charged.
- **Filters:** the MOF-intervention skip is dropped (yen-specific). Exit B trades are skipped on FOMC
  decision days (`datasets.fomc()`; statement at 14:00-14:15 ET, inside B's window); exit A (ends 10:00)
  is not affected.
- **Units and costs** (bp of price, round trip; spec 006/010 amendments, `weekend_gap.GapCosts`): Base
  1.0-pip spread + 0.1 pip slippage a side + 0.2 bp commission a side; PESSIMISTIC 3.0 / 0.3 / 0.2;
  Base x3 3.0 / 0.3 / 0.6. Pip 0.0001. The spec's Eightcap 08:35 ET spread criterion cannot be applied
  (no measured spread for these pairs): the break-even spread (gross mean minus slippage and commission,
  in pips) is reported beside every result instead, and PESSIMISTIC's 3-pip spread is the cost test.
- Diagnostic (logged, decides nothing): hit rate of sign(ln P(08:29)/P(08:00)) for sign(r5), binomial p.

**Rules tested and multiplicity.** Two rules per pair: **exit A and exit B, each on the pooled NFP+CPI
signals** (the spec's primary statistic, extended to A because both are spot-tradeable now). NFP-only
and CPI-only are reported, decide nothing. The spec's exploratory bar **t >= 3** is kept; one-sided,
it is p <= 0.00135 per rule, below the Bonferroni bar for two rules (0.05 / 2, one-sided t ~ 1.97),
so no further adjustment is needed. t is the trade-level t clustered by release date
(`stats.clustered_t`, max_gap_days = 0: one trade per release a pair).

**Kill criteria, per pair and per rule, 2015-2024.** The rule is **rejected** on that pair if any of:
1. mean net <= 0 under Base, or t < 3;
2. mean net has a different sign in 2015-2019 and 2020-2024 (or is <= 0 in either);
3. mean net <= 0 under PESSIMISTIC or under Base x3;
4. mean net (Base) <= 0 in 2022-2024;
5. filtered trades do not beat the unfiltered ones: mean net (Base) of signal trades <= mean net of the
   same rule applied to the non-signal releases (traded in r5's direction, same entry and exit).
A pair passes 008 if either rule passes.

**Pooled across the two pairs** (trades on the same release date form one cluster): the same five
criteria per rule, t clustered by release date. Reported for both rules.

**What happens next (decided now).** A USDJPY run of 008 (counted against USDJPY 2007-2024) is
**proposed to Haru, never run without Haru's approval**, only if a rule passes on both pairs, or passes
pooled. Otherwise 008 is rejected on USD pairs and USDJPY keeps its trial. Nothing is traded either way.

**Power / MDE.** Not computable before data without inventing a variance; reported beside every result:
`stats.min_detectable_pips` (applied in bp) at two-sided alpha = 2 x (1 - Phi(3)) (the t = 3 bar) and
80% power, on release-date clusters. Expect it to be large: about 100 signal trades a pair over a
6-hour hold.

**Code.** `src/usdjpy/release_continuation.py`, `scripts/008_release_continuation.py`,
`tests/test_release_continuation.py`. Before real data: recover a planted post-release continuation on
synthetic release-day bars, not pass a synthetic null, and measure the null false-positive rate of
criterion 1 over many synthetic samples (`CLAUDE.md`, *Validate the harness*); if it exceeds its
nominal rate materially, tighten before data and record it here.

**Harness validation 2026-12-18 (synthetic data only, before any real data).** Release-day minute
bars on the real calendar (432 releases), Student-t(3) minute returns, a N(0, 15 bp) jump on the 08:30
bar. Null (no continuation), 400 samples x 2 rules: gross t mean -0.07, sd 1.00; share t >= 2 1.9%
(one-sided nominal 2.3%), t >= 3 0.13% (nominal 0.13%); 0 of 800 rule-samples pass the criteria. The
t is correctly sized, so nothing is tightened. Planted continuation (c x the jump, spread linearly over
08:35-16:00 ET), 40 samples each: c = 0.5 passes A 0% / B 90%; c = 1.0 A 55% / B 100%; c = 2.0
A 100% / B 100%. Step 0 catches a one-hour clock shift; the r5 threshold uses only the 12 earlier
releases (tested).

**Amendment 2026-12-18 (Step 0 revised AFTER the original Step 0 failed, BEFORE any signal, return
or trade was computed).** The original Step 0 (above) failed on EURUSD: the bar labelled 08:30 ET was
the largest of 08:20-08:44 on 52.2% of release days against a 70% bar, and 08:31 took 11.2% against
10% (*Results*, first entry). A clock-only diagnostic showed no hour offset; in 1-minute bars the
release move often peaks 1-3 minutes after 08:30, and other news competes for the largest bar, so the
original bar tested the wrong thing. Step 0 is replaced by an **hour-shift test**: the largest
|close - open| bar of 07:20-09:44 ET must fall in 08:30-08:34 ET on >= 50% of release days with bars,
and in 07:30-07:34 or 09:30-09:34 ET (where a one-hour clock fault puts it) on <= 10%. Decided by
Haru's standing instruction to keep improving specs autonomously (2026-12-18); the clock-only figures
already seen (66.8% / 2.6% EURUSD, 60.6% / 4.4% GBPUSD) are disclosed here. No rule, parameter or kill
criterion changes. `release_continuation.clock_check` implements it; its test checks that a one-hour
shift still fails.

## Results

### 2026-12-18: Step 0 failed as declared — run stopped before any return was computed

`python scripts/008_release_continuation.py` stopped at Step 0 on EURUSD (`results/008_run.log`,
`results/008_usd_pairs_results.json`, step 0 only): the bar labelled 08:30 ET was the largest
|close - open| bar of 08:20-08:44 ET on **52.2%** of 429 release days (bar: >= 70%), and 08:31 took
**11.2%** (bar: <= 10%); then 08:33 6.8%, 08:32 5.6%, 08:35 3.7%. No r5, signal or trade return was
computed; GBPUSD was not reached.

Diagnostic on the clock only (largest bar in a wider 07:20-09:44 ET window, no returns): it lands in
08:30-08:34 on 66.8% (EURUSD) / 60.6% (GBPUSD) of release days, and in 07:3x or 09:3x (where a
one-hour clock fault would put it) on only 2.6% / 4.4%, with no year above 12%. So there is **no sign
of an hour offset**; the declared bar was too strict for real minute bars, where the release move
often peaks one to three minutes after 08:30 and other news competes for the largest bar. A decision
on a revised Step 0 (for example the hour-offset test above) is needed before the run; any revision
must be committed before r5 or any return is looked at.


### 2026-12-18: EURUSD/GBPUSD run (amendment 4a0588b, Step 0 as revised in 75bbb38) — **REJECTED on both pairs, both exits; USDJPY not proposed**

`python scripts/008_release_continuation.py` (HistData bid, `fix_dst=True`); outputs
`results/008_usd_pairs_results.json`, `results/008_<pair>_events.csv`, `results/008_run.log`.
Step 0 (revised): largest bar in 08:30-08:34 ET on 66.8% / 60.6% of release days, an hour off on
1.4% / 2.3% (EURUSD / GBPUSD): passes. Releases with a missing price 3.7% / 4.2% (under 10%).
Signal trades 2015-2024, net bp per trade; t clustered by release date (pooled: both pairs' trades on
one date form one cluster, so its t is on date means).

| Pair | Exit | n | Net Base / PESS / x3 | Gross | t (bar 3) | 2015-19 / 2020-24 | 2022+ | Non-signal net | MDE (t=3) | 2007-14 (descr.) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD | A 10:00 | 51 | +1.19 / -0.96 / -1.76 | +2.66 | +0.28 | -0.24 / +1.90 | +5.43 | -2.79 | 16.2 | -8.69 | reject (1, 2, 3) |
| EURUSD | B 16:00 | 50 | -1.90 / -4.05 / -4.85 | -0.43 | -0.27 | -5.43 / -0.24 | -6.17 | -5.45 | 27.2 | -14.81 | reject (1, 2, 3, 4) |
| GBPUSD | A 10:00 | 54 | +4.59 / +2.76 / +1.96 | +5.90 | +1.25 | +11.02 / +1.10 | +11.59 | -3.14 | 14.1 | -3.46 | reject (1) |
| GBPUSD | B 16:00 | 51 | +2.95 / +1.13 / +0.33 | +4.27 | +0.38 | +1.69 / +3.64 | +10.78 | -4.78 | 30.2 | -7.79 | reject (1) |
| Pooled | A | 105 (63 dates) | +2.94 / +0.95 / +0.15 | +4.33 | +0.45 | +5.70 / +1.49 | +8.69 | -2.96 | 14.0 | | reject (1) |
| Pooled | B | 101 (60 dates) | +0.55 / -1.44 / -2.24 | +1.94 | -0.51 | -1.66 / +1.67 | +2.56 | -5.11 | 26.4 | | reject (1, 2, 3) |

Exit B skipped on FOMC days: 1 (EURUSD) / 3 (GBPUSD) signal trades. NFP-only and CPI-only (descriptive)
are all within |t| < 1. Pre-release diagnostic, sign(08:00 -> 08:29) predicting sign(r5): hit rate
48.3% (p 0.64) / 47.0% (p 0.39): no pre-release drift.

**Decision (pre-declared): no rule passes on either pair or pooled, so spec 008 is rejected on USD
pairs and a USDJPY run is not proposed.** Trial ledger: fourth spec on each of EURUSD and GBPUSD
2007-2024; nothing spent on USDJPY.

**Reading.** GBPUSD is positive under every cost model at both exits and signal trades beat
non-signal ones everywhere (non-signal trades lose 3-5 bp), but no t comes near 3 (best +1.25), and
2007-2014 is negative on both pairs and both exits. The MDE at the t = 3 bar is 14-30 bp per trade on
about 50 signal trades a pair, against means of a few bp: **an uninformative null**, not evidence of
absence. Ten years of NFP and CPI give too few large-surprise events to test a few-bp continuation at
this bar; only more events (more releases or more pairs) could, and each would be a new spec.
