# Spec 003: rate-path revision

**Author:** bzk · **Date:** 2026-11-24 · **Status:** rejected below SR 0.73; undecidable in the band 0.73-0.98

Layer-1 test is a **predictive regression, not a trade simulation.** Trade rules are
stated below but are not to be built until the regression passes. See
`Research/Strategy/Hypothesis Review H1 to H3.md` §6 for the power calibration.

## Hypothesis

USDJPY's relationship to the US–Japan rate differential is overwhelmingly
*contemporaneous* — a 1-month window puts US 2y and 10y swaps at ~96% correlation
with USDJPY while the Japan 10y leg sits at −14%, and a 12-week rolling correlation
against the 10y spread averaged +0.43 pre-October-2025, peaked at 0.91, then
averaged −0.07. None of that is tradeable as stated.

Who is forced to trade: a US rate repricing lands in the New York session, while
the bulk of yen-funded carry and hedging flow is re-marked in the following Tokyo
session. Japanese institutional hedgers and yen-funded investors cannot adjust
instantaneously — hedge-ratio and funding decisions move on committee timescales,
not tick timescales. So a *revision in the expected rate path* should be impounded
with a lag of days rather than seconds, and the tradeable object is the **change**
in the differential, or the **residual** from a contemporaneous fair-value fit, not
the level.

Direction: a widening of the US-minus-Japan path (US repricing hawkish relative to
Japan) predicts USDJPY up over the following 1–10 days.

## Evidence

- Contemporaneous strength, not predictive: MNI (1-month window, US 2y/10y swaps
  ~96%, Japan 10y −14%); MUFG 12-week rolling correlation (+0.43 → −0.07 after
  October 2025). Both descriptive, neither out-of-sample.
- Only predictive evidence located is **quarterly and pooled across 8 currencies**:
  differential → excess return coefficient 2.17 at t+1 quarter, decaying to −0.04
  by t+10 (NBER WP 14473). Wrong frequency and not USDJPY-specific.
- One dated conditional statistic, **sample size and period not stated**, so treated
  as a hint not evidence: when US–Japan 2-year spreads compressed ≥15bp over five
  sessions, USDJPY fell in every instance, averaging −3.92%.
- **No published "yen per 100bp" beta exists.** No daily-frequency Granger or
  lead-lag study for USDJPY against the differential was found in any accessible
  source. This hypothesis has essentially no direct prior at 1–10 days — which is
  the reason to test it, and the reason not to expect much.

## Rules (exact, no discretion)

**Timestamping — the single most important rule here.** A matched-date
US-minus-Japan spread mixes two information sets across the date line. Treasury's
curve for date *T* publishes after the US close on *T*, so it was not knowable in
Tokyo on *T*. MOF publishes the JGB curve for *T* in the JST evening, before the US
session of the same date.

- Decision timestamp: **00:00 UTC** each day.
- US 2y: lagged **one business day** (last value published before the decision
  timestamp).
- JGB 2y: **no lag** (published JST evening of the prior date).
- Japanese and US holiday calendars differ: forward-fill each leg independently and
  record a `stale_days` column per leg. Drop any observation where either leg is
  stale by more than 3 business days (Golden Week, year-end).

**Signal.**
- `spread_t = US2Y_t(lagged) − JGB2Y_t`
- `raw_signal_t = spread_t − spread_{t−n}`, with **n = 5 business days** (one value,
  pre-declared, not searched)
- `vol_t` = EWMA conditional volatility of USDJPY daily log returns, λ = 0.94
  (`stats.ewma_standardise` convention; seeded from past returns only since 2026-11-26,
  `stats.ewma_variance_past`)
- `signal_t = (raw_signal_t / sd_n(raw_signal)) / (vol_t / mean(vol))`, then
  z-scored over an expanding window using data up to *t* only

**Test (Layer 1).** Regress vol-standardised forward returns on the standardised
signal:
- `y = (log P_{t+h} − log P_t) / vol_t`, non-overlapping blocks
- `h ∈ {1, 3, 5, 10}` — four tests, declared in advance, Bonferroni-corrected
- White HC standard errors (`stats.acf_se_hc` convention; HC0 on the regression)
- Report `rho`, `t_HC`, `t_naive`, the HC/naive SE ratio, and the MDE alongside

**Trade rules, IF and only if the regression passes.** Not to be built before then.
- Entry: long USDJPY when `signal_t > +1.0`, short when `< −1.0`, at 00:00 UTC
- Exit: `h` business days later at 00:00 UTC, or on signal sign flip
- Stop: none; size for a 500-pip intervention gap (see `H1 Intervention Reaction.md` §6)
- Filters: skip BOJ MPM and FOMC decision days; skip if either yield leg is stale
- Size: ≥ USD 100k notional

## Data needed

| Series | Source | Notes |
|---|---|---|
| USDJPY 1-min bid/ask | `usdjpy.dukascopy`, `DATA_DIR` | existing pipeline |
| US 2y Treasury | FRED `DGS2` (from 1976-06-01) or Treasury CSV | daily; **pre-2023 Treasury needs the Daily Archives page** |
| JGB 2y | MOF `jgbcme_all.csv` (from 1974) | single direct download, no key |
| US 10y / JGB 10y | FRED `DGS10`, same MOF file | for the fair-value residual variant only |

Do **not** substitute FRED `DEXJPUS` for the FX leg: it is a 12:00 ET noon snapshot,
not a close, and pairing it with a US-close-stamped yield manufactures
predictability. Use the Dukascopy bars.

## Kill criteria (decided BEFORE testing)

1. `|t_HC| < 2.81` on the vol-standardised regression at every h (Bonferroni, 4 tests), or
2. Sign of `rho` inconsistent across h ∈ {1,3,5,10}, or
3. Effect absent in the `2022+` period (`events.PERIODS`), or
4. **Tradeability bar, separate from significance:** implied Sharpe below **0.67**
   (the t=3 multiple-testing hurdle on 20 years). A result that is significant but
   implies Sharpe < 0.67 is recorded as "effect exists, not tradeable" and does
   **not** proceed to Layer 2. See Review §2 — detection and tradeability are a
   factor of three apart, and t=2 significance is compatible with an unprofitable
   strategy.
5. Fails under `PESSIMISTIC` costs once trade rules exist.

## Parameters

Four, all pre-declared, none searched: lookback n = 5 business days; EWMA λ = 0.94;
entry threshold ±1.0 z; decision timestamp 00:00 UTC. The horizon h is tested at
four values and Bonferroni-corrected rather than selected.

**Not permitted:** searching n, λ or the threshold. Each tuned number spends power,
and §2 of the Review shows there is none spare.

## Harness requirement

Before trusting any null from this spec, confirm the regression code recovers a
**known** predictive link from synthetic data. A simulator bug that paired `x_t`
with a contemporaneously-correlated `y_t` produced power = size in every cell
during calibration — an apparent null from a harness with no signal in it. Build
the synthetic check first.

Expected HC/naive SE ratio on real data is **5–7×** if the signal's volatility
co-moves with FX volatility, and ~1× if it does not. Record it: a ratio near 1
means the vol-standardisation was unnecessary, and a large ratio on the
*standardised* series means the standardisation failed.

## Results — rejected

> **Sizing column restated 2026-11-27, on the user's decision (A4); the test columns and the
> verdict are unchanged.** The column that read "raw rho / SR est" regressed the raw forward
> return on the *vol-scaled* signal, so it was not the fixed-notional Sharpe it was labelled
> as (the known defect below). It is replaced by ρ of the raw forward return on the 5-day
> spread change z-scored *without* vol scaling (`signals.fixed_notional_signal`). Superseded
> values: +0.0259 / +0.0441 / +0.0314 / +0.0413, SR 0.41 / 0.40 / 0.22 / 0.21
> (`HANDOFF.md` §4); the script still writes them to the CSV as `vsraw_*`, identical to the
> previous commit's output on the same data, as is every `std_*` and MDE column. See *Follow-ups 2026-11-27*
> for the `histdata`-only run and two further checks.
> Confirmed from a fresh clone of `research/remaining-work` at `4dbaf26` with the data
> linked in: 157 tests pass, and `python scripts/rate_path_study.py --data --follow-ups`
> prints the same output and writes byte-identical CSVs.
>
> **Restated 2026-11-26 on current code; the verdict is unchanged.** First run
> 2026-11-25 (table committed in `f35dfb3`), before three changes: the exec-hour spread
> fix (`d541d7d`; the first table predates it, though the MDE paragraph below was
> computed after it), the HistData DST fix (`a1dfccb`), and, on the user's decision, a
> past-only seed for `signals.ewma_vol` (`2ecd0c6`), which had started its recursion
> from the variance of the whole 2007-2024 series. The first table reproduces exactly
> with the first two undone and the old seed; the seed alone moves t by at most 0.01.
> Superseded values: `HANDOFF.md` §4. The figures below reproduce from a fresh clone of
> `research/remaining-work` at `2ecd0c6` with the data linked in: 128 tests pass and
> `python scripts/rate_path_study.py --data` prints them, its CSV byte-identical to the run
> they were taken from (`HANDOFF-2026-11-26-remaining.md` §3 item 5).

Run with `datasets.load_minute("combined")`, pre-holdout, n = 4,211 business days at
h=1 (16.7 years). MDE SR is the corrected one (SE(ρ) = se_ratio/√n, at the t = 2.81 bar);
the first table printed 0.89 throughout, from 1/√n.

| h | n | std t_hc | SE ratio | fixed-notional rho | SR est | MDE SR | verdict |
|---|---|---|---|---|---|---|---|
| 1 | 4211 | +1.78 | 1.10 | +0.0255 | 0.41 | 0.98 | null |
| 3 | 1403 | +1.15 | 1.11 | +0.0535 | 0.49 | 0.99 | null |
| 5 | 842 | +0.75 | 1.11 | +0.0327 | 0.23 | 0.99 | null |
| 10 | 421 | +0.88 | 1.15 | +0.0477 | 0.24 | 1.02 | null |

SR est = fixed-notional ρ × √(252/h). The fixed-notional regression's own HC t is
+1.35 / +1.75 / +0.78 / +0.83; it sizes, it does not test.

Kill criterion 1 fires at every horizon (max |t_hc| 1.78 vs the 2.81 Bonferroni
bar). Criterion 4 fires independently: every SR point estimate is below the
tradeability bar even ignoring significance.

**It fails informatively.** The sign is positive at all four horizons, in the
hypothesised direction, so criterion 2 does not fire. This is a correctly-signed
effect that is too small — consistent with the literature placing the predictive
content at multi-quarter rather than daily horizons.

**The null is NOT well-powered, and the earlier claim here was wrong.** It read
"simulation gives 86% power at ρ=0.05, so this is not H1's uninformative null".
That power figure comes from `synthetic_check`, and the harness is not calibrated
to this sample: it recovered true ρ=0.030 at `t_hc` +5.78, while the real data
gives ρ=0.0302 at +1.78. Same correlation, t 3.2× smaller, because USDJPY's
errors are far worse behaved than the synthetic DGP's. Recovery proves the code
works; it does not transfer power to the real sample.

The sample's own MDE is the number that counts, and it contradicts the claim —
see the blind-spot paragraph below, which was in this section all along and which
"well-powered" directly contradicts. Carrying the HC inflation through
(SE(ρ) = se_ratio/√n, not 1/√n) raises MDE ρ from 0.0563 to **0.0620** at h=1,
i.e. MDE Sharpe **0.98**, not 0.89. Observed MDE/ρ is 2.0× at h=1 rising to 4.9×
at h=5: the test cannot see effects of the size present.

**The SE ratio came back at 1.02–1.15, not the predicted 5–7.** That is *not*
evidence the heteroskedasticity problem is absent: `rate_path_signal()` already
divides the spread change by `fx_vol` before z-scoring, so the correction was
applied one step upstream of the regression. Simulated, an unscaled signal gives
SE ratio 5.98 and 13% power; the vol-scaled signal gives 0.49 and 86%. The
machinery earned its place — the regression-level diagnostic was quiet because
the fix had already worked.

**Known defect in the output (fixed 2026-11-27).** Because `rate_path_signal()` bakes in
the vol scaling, the "raw" column was not a fixed-notional specification, so
`sharpe_from_raw` was not the fixed-notional Sharpe it was documented as. The verdict was
unaffected (all null) but the sizing column was mislabelled. Fixed by computing ρ against
the unscaled spread change (`signals.fixed_notional_signal`); the table above carries it,
and every SR estimate is still below both the declared 0.67 and the 0.73 bar.

**Blind spot to record.** MDE Sharpe is **0.98** (0.89 before the HC correction
above) while the tradeability bar is 0.73 (3/√16.7 for the actual span, not the
0.67 the script used). Effects implying a Sharpe between 0.73 and 0.98 were
**tradeable but undetectable** here.
A null does not rule them out. The gap exists because testing four horizons
pushes the Bonferroni detection bar above the economic one.

**Sample caveat.** n = 4,211 implies `combined`, which includes the 2007–2014
Dukascopy slice that is 40–65% complete across 2011–18 with 2020 absent. Those
observations are non-randomly selected — whichever days a third party's export
happened to capture. A re-run on `histdata` alone is the clean check and costs
about half the sample. Done 2026-11-27: also null, and weaker as a test
(*Follow-ups 2026-11-27*, item 1).

## Follow-ups 2026-11-27 (reported, not tested; the verdict stands)

Run with `python scripts/rate_path_study.py --follow-ups`, which writes
`results/003_follow_ups_tables.csv` and `results/003_follow_ups_phase.csv`. Requested in
the 2026-11-26 handoff (item 9) and accepted by the user on 2026-11-27 for recording as
reports. **None of them changes a kill criterion, the main table or the verdict.** The
largest standardised |t_hc| in any configuration, horizon or block phase below is
**2.20**, against the 2.81 bar. The t=3 bars below use years = n/252 at h=1 (the
observations used), as the 0.73 above does.

**1. `histdata` alone (2015-2024; n = 2,344 at h=1, 9.3 years; t=3 bar 0.98).**

| h | n | std t_hc | fixed-notional rho | SR est | MDE SR |
|---|---|---|---|---|---|
| 1 | 2344 | +1.75 | +0.0428 | 0.68 | 1.33 |
| 3 | 781 | +1.38 | +0.0579 | 0.53 | 1.37 |
| 5 | 468 | +0.98 | +0.0859 | 0.61 | 1.48 |
| 10 | 234 | −0.03 | −0.0266 | −0.13 | 1.32 |

Null at every horizon (criterion 1), with MDE SR 1.3-1.5, so less able to detect the
effect than the `combined` run, not a cleaner rejection of it. The h=1 SR point estimate,
0.68, touches the declared 0.67 bar while staying below this sample's own t=3 bar (0.98);
it is not significant. h=10 flips sign at the declared block phase, which would fire
criterion 2 on this sample, but across the ten possible phases t runs from −0.13 to
+1.38 (item 3): the sign at h=10 is not determined here.

**2. Stale daily closes (new; CLAUDE.md timestamp trap 9).** The daily price is the last
1-min bar of each UTC day, meant as ~00:00 UTC. On a gappy day that bar can be hours
early, and if it precedes the JGB print (JST evening, from ~08:00 UTC) the forward return
from it includes the reaction to the yield the signal already uses: look-ahead in favour
of the hypothesis. Flagged by `signals.stale_close` (a Monday-Thursday close before 23:00
UTC, or a Friday close before 19:00):

| | stale labels | Mon-Thu before 12:00 UTC | before 08:00 |
|---|---|---|---|
| `combined` (4,472 days) | 433 | 52 | 36 |
| `histdata` (2,605 days) | 66 | 2 | 2 |

368 of `combined`'s 433 are in the 2007-2014 Dukascopy export and 55 in the 2023 HistData
gap; 46 of the 52 early ones are 2011-2014. Dropping them (price set to NaN, so returns that
start or end there drop out) **raises** t rather than lowering it: `combined` std t_hc
+1.98 / +1.41 / +1.35 / +0.49 and SR 0.49 / 0.37 / 0.17 / 0.15 (t=3 bar 0.79);
`histdata` +2.02 / +2.20 / +0.51 / +0.51 and SR 0.75 / 0.93 / 0.20 / 0.07 (t=3 bar 1.01).
So the stale closes added noise, not a bias towards the hypothesis, and the main table
keeps them as declared: picking a tolerance after seeing these would be a search. Two
`histdata` SR point estimates (0.75, 0.93) exceed the declared 0.67 bar in this variant;
both are below that sample's t=3 bar of 1.01 and neither t reaches 2.81. Spec 005 uses
`events.quote_at` with a 5-minute tolerance and is not affected; this is the only daily
close built this way in the repo.

**3. Block-phase fragility.** At h > 1 the test keeps every h-th observation from row 0.
Starting at each other row instead moves the standardised t by up to ~2:

| | h=3 | h=5 | h=10 |
|---|---|---|---|
| `combined` | +1.15 to +1.98 | −0.25 to +1.86 | +0.15 to +1.51 |
| `histdata` | +0.83 to +1.38 | −0.59 to +1.44 | −0.13 to +1.38 |

(the declared phase-0 values are the table's +1.15 / +0.75 / +0.88 and +1.38 / +0.98 /
−0.03). The h > 1 cells of any non-overlapping-block test on this sample carry noise of
that size from the start row alone. Reported as fragility only; choosing a phase after
the fact would be a search. `signals.predictive_regression(..., phase=k)` computes it.

**4. Tradeability bar.** The script tests SR against the declared 0.67; the text above
uses 0.73 (3/√16.7). The script now prints both. Every `combined` SR estimate, old column
or new, is below both, so the choice changes nothing here.
