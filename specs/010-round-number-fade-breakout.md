# Spec 010: Round-number fade and breakout vs placebo levels

**Author:** Haru · **Date:** 2026-11-24 · **Status:** rejected on EURUSD, GBPUSD, AUDUSD (2026-12-17); USDJPY not run

## Hypothesis
Dealers hold clients' conditional orders. Take-profits cluster *at* round numbers and stop-losses
*just beyond* them. When price reaches a figure, the dealer has to fill the take-profits, which brakes
the move and produces more reversals. When price crosses it, the stops trigger as market orders,
pushing price further. The flow is price-contingent and non-informative, and the dealer is obliged to
execute it.

## Evidence
- Osler ([J. Finance 2003](https://ideas.repec.org/a/bla/jfinan/v58y2003i5p1791-1819.html); NY Fed SR125):
  ~9,700 stop-loss and take-profit orders at one bank, Sep 1999 – Apr 2000, incl. USDJPY. About 10% of
  conditional orders sit at rates ending in 00. Executed take-profits cluster at 00 (9.9% vs 3.8% for
  stops, value-weighted), and stop-loss buys cluster just above figures (14.3% in [01,10] vs 6.9% in [90,99]).
- Osler ([NY Fed SR150](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr150.pdf)),
  minute Reuters quotes, Jan 1996 – Apr 1998, NY hours 09:00–16:00, vs 10,000 bootstrap sets of
  arbitrary levels:
  - **Reversal:** USDJPY reverses at 00/50 levels **60.1% of the time vs 57.3%** at arbitrary levels.
    Significant for < 30 min, stronger in the NY afternoon, robust to excluding intervention months.
  - **Continuation:** after a crossing, the 15-min move is 6.89 vs 5.98 (hundredths of a %); USDJPY moves
    **1.3bp further** after crossing than after reversing. The two-hour significance is printed as both
    0.017 and 0.145 (internal inconsistency).
- Weaknesses: in-sample data that predates algorithmic liquidity provision; no post-2005 replication
  found; edges are ~1–2× the 1.1-pip cost. Treated as **confirmatory** (levels and windows come from
  Osler), so t ≥ 2, but the trade parameters (offsets, stops, targets) are the report's design.

## Rules (exact, no discretion)
- Levels L: every XXX.00 and every XXX.50, tested **separately**. Placebo: 1,000 sets, each a uniform
  random offset o ∈ [0.10, 0.40] applied as XXX.00 + o and XXX.50 + o (never within 10 pips of a
  figure or half-figure).
- Arming: a level is armed after mid has been ≥ 15 pips away from it; the first approach after arming
  is the only one traded.
- Fade: on the first approach within 1.5 pips of L from below, place a sell limit at L − 1 pip; stop
  L + 5 pips; target 5 pips below entry; time stop 30 min. Mirror from above (buy limit L + 1, stop
  L − 5).
- Breakout: from below, buy stop-entry at L + 2 pips; stop at L − 3 pips; exit after 60 min (variant
  B60) or 120 min (B120). Mirror from above.
- Hours: 09:00–02:00 JST (00:00–17:00 UTC). Subset reported separately: NY afternoon 12:00–16:00 ET
  (17:00–21:00 / 16:00–20:00 UTC; 02:00–06:00 / 01:00–05:00 JST).
- Filters / skip conditions: no entries ±15 min around 08:30, 10:00 and 14:00 ET, 08:50 JST
  (23:50 UTC) and 09:55 JST (00:55 UTC); none on BoJ decision days 11:00–16:00 JST; none on MOF
  intervention days.
- Fills: a limit fills only if the bid (sell) or ask (buy) trades through it by ≥ 1 tick.
- Size: USD 100k.
- Statistic: mean net pips at round levels **minus** the placebo distribution; bootstrap p = share of
  placebo sets with mean ≥ the round-level mean.

## Data needed
- `datasets.load_minute('histdata')` 2015–2024, extended to return bid high/low (the parquet has OHLC;
  the loader returns close only).
- `datasets.load_minute('eightcap')` and `datasets.load_ticks('YYYYMM')`, 2024-06 → 2024-12, to
  validate the bar-based fill model; `datasets.load_minute('dukascopy')` 2007–2014 as a robustness check.
- `datasets.fomc()`, `datasets.boj()`, `datasets.interventions()`. US release calendar (Tier 0c) to
  replace the fixed-time exclusion once built.

## Kill criteria (decided BEFORE testing)
Confirmatory, so t ≥ 2. Applied to each of fade-00, fade-50, breakout-00 and breakout-50. Reject that
rule if any of:
- Round-minus-placebo bootstrap p ≥ 0.05 (≈ t < 2);
- Mean net pips ≤ 0 under base costs, or ≤ 0 under `PESSIMISTIC`;
- Effect absent in 2022+ (events are plentiful, so the template criterion applies);
- Tick-validated P&L on 2024-06 → 2024-12 is < 50% of the bar-based P&L for the same trades. In that
  case the bar results are void, and the rule is retested with tick fills only.
If every standalone rule fails but the round-minus-placebo difference is significant, keep the result
as a **modifier** for other specs (no targets just beyond a figure, no stops just beyond one).

## Parameters
Approach band 1.5, arming distance 15, limit offset 1, fade stop 5 / target 5 / time 30 min, breakout
offset 2, stop 3, hold 60/120 min. All fixed in advance. Variants: B60, B120 and the NY-afternoon
subset (three).

## Implementation notes
Touch-triggered with stops and targets, so this needs a bar-loop simulator using bid/ask high/low. If
stop and target fall in the same bar, assume the stop filled first. `window_trades` does not fit.
Validate on Eightcap ticks before reading any number. This is a natural point to start the
NautilusTrader layer (README Layer 2).

## Amendment 2026-12-17: USD-pair discovery run (written and committed before any pair data is loaded for this spec)

Routed by `TRIAGE-006-018.md` (accepted 2026-11-27): dealer stop-loss and take-profit clustering at
round numbers is not yen-specific (Osler's evidence is multi-currency), so 010 runs first on USD pairs
with their own counts, **not on USDJPY**. Where this section and the text above disagree, this
section governs. Written on branch `bt2/010` before this spec's code existed and before any bar of the
three files below was loaded for it. (The same files were used by specs 006 and 007; this spec has
seen none of their levels, approaches or fills.)

**Sample and trial accounting.** HistData 1-min **bid** OHLC, `histdata_<pair>_bid_2007_2024.parquet`
for EURUSD, GBPUSD and AUDUSD, loaded with `fix_dst=True` for all three (spec 006 Step 0, recorded in
`docs/DATA.md`). This is **trial 3** on each of EURUSD, GBPUSD and AUDUSD 2007-2024 (006 and 007 are
trials 1 and 2). Nothing of USDJPY 2007-2024 is spent. **Main test 2015-01-01 -> 2024-12-31**;
2007-2014 is reported for the four primary rules as a descriptive robustness line and decides nothing.
Halves 2015-2019 / 2020-2024; the spec's "2022+" check is 2022-01-01 -> 2024-12-31.

**Units.** Pip = 0.0001 for all three pairs; the spec's pip distances are in each pair's pips.
Returns in bp of price, r = 10,000 x ln(exit / entry) x side. Tick = 0.1 pip (0.00001, HistData's
price increment).

**Levels.**
- Round levels: **"00" = every x.xx00** (a figure, 100 pips apart, e.g. 1.1000, 1.1100) and
  **"50" = every x.xx50** (half-figures, e.g. 1.1050), tested separately as the spec says.
- Placebo: 1,000 sets, seeded (`numpy.random.default_rng(10)`), each a uniform offset o in [10, 40]
  pips, rounded to the 0.1-pip tick, applied as x.xx00 + o (placebo for "00") and x.xx50 + o
  (placebo for "50"). Every placebo level is at least 10 pips from any figure or half-figure. The
  same 1,000 offsets are used for every pair, rule and period, and set j uses the same o for all
  three pairs (so sets can be pooled). Sets with the same rounded offset are simulated once.

**Rules** (identical for round and placebo levels; all prices are bid):
- *Arming:* a level is armed by any bar whose **close** is >= 15 pips from it; the side of that close
  (below / above) is the side it is armed from. *Approach:* the first bar after arming whose high
  (armed from below) reaches L - 1.5 pips, or whose low (from above) reaches L + 1.5 pips. Each
  arming yields at most one approach; after an approach the level needs a new arming bar.
- Orders are placed at the close of the approach bar and are live from the next bar. An unfilled
  order is cancelled at the first bar whose close is >= 15 pips from L (the level re-arms), at the
  end of the entry window, or if its fill condition is first met on a bar inside an excluded window
  (below). No new parameter is added for order life.
- *Fade* (from below): sell limit at L - 1 pip; stop L + 5; target entry - 5 pips; time stop 30 min.
  Mirror from above: buy limit at L + 1, stop L - 5, target entry + 5.
- *Breakout* (from below): buy stop-entry at L + 2; stop L - 3; exit at 60 min (B60) or 120 min
  (B120). Mirror from above: sell stop-entry at L - 2, stop L + 3.
- Every approach is evaluated independently per level set and rule (positions on different levels
  may overlap; with levels 100 pips apart this is rare).

**Entry window and exclusions.**
- Fills only on weekdays with the fill bar labelled in **00:00-17:00 UTC** (09:00-02:00 JST); only
  approaches whose bar is inside that window place orders; orders are cancelled at 17:00 UTC.
- **Kept:** no fills within +/-15 min of 08:30, 10:00 and 14:00 New York time, every weekday.
- **Dropped as yen-specific:** 08:50 JST (Japanese data) and 09:55 JST (Tokyo fix), BoJ decision days
  and MOF intervention days. No pair-specific news exclusions are added (round and placebo levels
  face the same news; the comparison is the test).
- *NY-afternoon subset* (descriptive only): the same rules run with the entry window **12:00-16:00
  New York time** instead. Its time exits can cross the 17:00 NY roll (at most 2 h); no financing is
  charged and this is flagged in the report. B120 is likewise descriptive.

**Fill model (replaces the spec's Eightcap tick-validation criterion, which cannot be applied: there
are no tick data for these pairs).** Declared conservative bid-bar model, the same for round and
placebo levels:
- The bid is treated as the traded price for every trigger and fill; **one full spread is charged
  per round trip explicitly in the costs** (below), exactly as specs 006 and 007 did. There is no
  synthetic ask for these pairs (the repo's synthetic ask is keyed on USDJPY's Eightcap profile; spec
  006's amendment), so none is used.
- Limit orders (fade entries and fade targets) fill only if the bar trades **through** the limit by
  >= 1 tick (sell limit P: high >= P + 0.1 pip; buy limit P: low <= P - 0.1 pip), and fill **at P**,
  never better.
- Stop-entry orders (breakouts) trigger when the bar touches the trigger and fill at the **worst** of
  the trigger, the bar's open and the bar's close (buy: max; sell: min), so a jump through the trigger
  inside one bar is not filled at the trigger (spec 007's correction, 2026-12-17).
- Protective stops fill at the **worst of the stop level, the bar's open and the bar's close**
  (spec 007's rule). **If a stop and a target are both reached in one bar, the stop is taken first.**
- On the entry bar: if the fill was inside the bar (any fill not at the bar's close), the rest of the
  bar is unknown, so the trade is **stopped** there if the bar also reaches the stop (fill at the
  worse of stop and close); the target is never taken on the entry bar. If the fill was at the
  close, monitoring starts with the next bar.
- Time exit: close of the last bar labelled <= fill bar + H minutes (H = 30 fade, 60 / 120 breakout);
  if that bar is more than 5 min older than the target time the trade is dropped and counted.

**Costs** (bp of price, round trip; spec 006's amendment, `weekend_gap.GapCosts`): **Base** 1.0-pip
spread + 0.1 pip slippage per side + 0.2 bp commission per side; **PESSIMISTIC** 3.0 / 0.3 / 0.2;
**Base x3** (every component tripled: 3.0 / 0.3 / 0.6). The Base spread is above the London-hours
spread of all three pairs, so Base is already an overestimate in most of the window.

**Statistic.** For each pair, rule and period: mean net bp per trade at the round levels, and the
same mean for each of the 1,000 placebo sets. **Bootstrap p = share of placebo sets whose mean is >=
the round-level mean** (one-sided). "Round minus placebo" = round mean - mean of the 1,000 set means.
The round-level mean is also reported with its t clustered by UTC trade date (`stats.clustered_t`,
max_gap_days=0).

**Multiplicity: Bonferroni across the four primary rules** (fade-00, fade-50, B60-00, B60-50): the
bar is **p < 0.05 / 4 = 0.0125** for each rule on each pair. B120 and the NY-afternoon subset are
reported as descriptive and can pass nothing.

**Kill criteria, per pair and per primary rule, 2015-2024.** The rule is **rejected** on that pair if
any of:
1. bootstrap p >= 0.0125;
2. round-level mean net <= 0 under Base, under PESSIMISTIC, or under Base x3;
3. round minus placebo is <= 0 in 2015-2019 or in 2020-2024 (sign check across halves);
4. effect absent in 2022+: round-level mean net (Base) <= 0 or round minus placebo <= 0 in 2022-2024.
As the spec says: if every standalone rule fails on a pair but a round-minus-placebo difference has
p < 0.0125, that result is kept as a **modifier** for other specs (avoid targets just beyond a
figure, stops just beyond one), not as a strategy.

**Pooled across pairs.** For each rule, set j's pooled mean is the mean over the three pairs' trades
at offset j; pooled bootstrap p is the share of sets >= the pooled round mean; the same four criteria
are applied to the pooled trades. Reported for every rule.

**What happens next (decided now).** A USDJPY run of a rule is **proposed to Haru, never run without
Haru's approval** (it would be counted against USDJPY 2007-2024), only if that rule passes on at least
two of the three pairs, or passes the pooled test. Otherwise 010 is rejected on USD pairs for that
rule and USDJPY keeps its trial. Nothing is traded on this result either way.

**Power / MDE.** Not computable before data without inventing a variance. Reported beside every
result, from the data: the sd of the 1,000 placebo-set means, and the MDE of the round-minus-placebo
difference at the test's own bar, MDE = (z(1 - 0.0125) + z(0.80)) x sd = 3.08 x sd (one-sided,
80% power); plus `stats.min_detectable_pips` (bp) for the round-level mean against zero at the same
alpha, on day clusters. Osler's continuation edge (~1.3 bp) and reversal edge (2.8 percentage points
of hit rate) are the reference sizes.

**Code.** `src/usdjpy/round_levels.py`, `scripts/010_round_levels.py`, `tests/test_round_levels.py`.
Before any real data is loaded, the harness must recover a planted level effect on synthetic minute
bars (a fade-able stall at figures, and a continuation after crossing them) and must not pass a
synthetic null, with jumps (`CLAUDE.md`, *Validate the harness*).

**Correction 2026-12-17, before any real data (harness validation found it).** On synthetic 10-year
null random walks with jumps (no level effect; `tests/test_round_levels.py` and a 36-seed size run,
200 placebo sets each), the across-set bootstrap p fell below 0.0125 in **9 of 144** rule-samples
(6%, about 5x its nominal 1.25%): the placebo sets are offsets 10-40 pips from the same price path,
so they are strongly correlated with each other and give only a few independent comparisons, and the
round set is often the extreme of very few. Criterion 1 is therefore kept and **criterion 1b is
added** (stricter only; nothing is loosened): with d_q = round-level mean net (Base) in calendar
quarter q minus the mean over the 1,000 sets of their quarter-q means, the one-sided t of mean(d_q)
over the 2015-2024 quarters must be >= the Student-t critical value at alpha = 0.0125 (k - 1 df). On
the same nulls the quarter t passed 1 of 96, and criteria 1 and 1b together 1 of 96. The modifier
rule needs both 1 and 1b. The MDE of the quarter test, (t_crit + z(0.80)) x sd(d_q) / sqrt(k), is
reported beside the across-set MDE. Pooled: the same, with quarter sums added across pairs. No
threshold, parameter, level or other criterion changed. Synthetic recovery: a planted stall at
figures gives fade-00 round-minus-placebo +4.2 bp, p 0.000, quarter t +8.3 (fails only the cost
criteria, as a 5-pip target cannot pay PESSIMISTIC's 3-pip spread); a planted continuation after
crossing gives B60-00 +17.1 bp, p 0.000, quarter t +27.9, passes every criterion.

## Results

### 2026-12-17: USD-pair discovery run (amendment and correction of 2026-12-17, as pre-registered) — **REJECTED on all three pairs, every rule; USDJPY not proposed**

`python scripts/010_round_levels.py` on branch `bt2/010` (HistData bid, `fix_dst=True`, pre-registration
`c197324`, criterion 1b `b7801c7`, both committed before any of this spec's data was loaded). Outputs:
`results/010_usd_pairs_results.json`, `results/010_<pair>_<window>_<rule>.csv` (round-level trades,
2007-2024), `results/010_run.log`. 2015-2024, entry window 00:00-17:00 UTC, net bp per trade.
"Diff" = round-level mean minus the mean of the 1,000 placebo-set means (Base). Bar: p < 0.0125 and
quarter t >= 2.33 (40 quarters).

| Pair | Rule | n | Net Base / PESS / x3 | Gross | Placebo mean | Diff | Boot p | Quarter t | Diff 2015-19 / 2020-24 | 2022+ net / diff | MDE set / quarter | Diff 2007-14 (descr.) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD | fade-00 | 3172 | -3.39 / -5.55 / -6.35 | -1.91 | -2.80 | -0.58 | 1.000 | -4.43 | -0.71 / -0.43 | -3.42 / -0.56 | 0.57 / 0.35 | -0.90 | reject (1,1b,2,3,4) |
| EURUSD | fade-50 | 3205 | -3.15 / -5.32 / -6.12 | -1.67 | -2.81 | -0.34 | 0.997 | -2.46 | -0.48 / -0.19 | -2.80 / -0.00 | 0.45 / 0.40 | -0.93 | reject (1,1b,2,3,4) |
| EURUSD | B60-00 | 2719 | -3.32 / -5.48 / -6.28 | -1.84 | -3.57 | +0.26 | 0.135 | +1.59 | +0.20 / +0.35 | -2.48 / +0.80 | 0.60 / 0.87 | +0.03 | reject (1,1b,2,4) |
| EURUSD | B60-50 | 2737 | -3.34 / -5.51 / -6.31 | -1.86 | -3.33 | -0.02 | 0.467 | -0.44 | -0.10 / +0.08 | -3.47 / +0.23 | 0.45 / 0.74 | -0.14 | reject (1,1b,2,3,4) |
| GBPUSD | fade-00 | 5804 | -3.71 / -5.55 / -6.35 | -2.40 | -3.22 | -0.49 | 1.000 | -4.51 | -0.56 / -0.40 | -3.55 / -0.39 | 0.26 / 0.29 | -0.58 | reject (1,1b,2,3,4) |
| GBPUSD | fade-50 | 5925 | -3.48 / -5.32 / -6.12 | -2.16 | -3.22 | -0.26 | 1.000 | -3.23 | -0.09 / -0.46 | -3.65 / -0.54 | 0.21 / 0.26 | -0.53 | reject (1,1b,2,3,4) |
| GBPUSD | B60-00 | 5003 | -3.15 / -4.98 / -5.78 | -1.83 | -3.39 | +0.24 | 0.005 | +1.15 | +0.61 / -0.18 | -3.67 / -0.30 | 0.39 / 0.56 | -0.17 | reject (1b,2,3,4) |
| GBPUSD | B60-50 | 5123 | -3.27 / -5.11 / -5.91 | -1.95 | -3.52 | +0.25 | 0.008 | +1.16 | +0.41 / +0.06 | -3.71 / -0.33 | 0.27 / 0.54 | +0.07 | reject (1b,2,4) |
| AUDUSD | fade-00 | 2588 | -4.11 / -7.48 / -8.28 | -2.02 | -3.82 | -0.29 | 0.970 | -1.90 | +0.14 / -0.69 | -4.10 / -0.53 | 0.49 / 0.56 | -1.13 | reject (1,1b,2,3,4) |
| AUDUSD | fade-50 | 2323 | -4.82 / -8.20 / -9.00 | -2.73 | -3.98 | -0.84 | 1.000 | -3.63 | -0.92 / -0.77 | -4.71 / -1.13 | 0.54 / 0.73 | -0.81 | reject (1,1b,2,3,4) |
| AUDUSD | B60-00 | 2225 | -4.45 / -7.82 / -8.62 | -2.37 | -4.48 | +0.02 | 0.480 | -0.81 | +0.26 / -0.22 | -3.34 / +0.80 | 0.71 / 0.94 | -0.75 | reject (1,1b,2,3,4) |
| AUDUSD | B60-50 | 1992 | -4.09 / -7.46 / -8.26 | -2.00 | -4.96 | +0.87 | 0.000 | +3.72 | +1.05 / +0.73 | -3.54 / +0.95 | 0.66 / 0.99 | -0.26 | reject (2,4) |
| Pooled | fade-00 | 11564 | -3.71 / -5.98 / -6.78 | -2.18 | -3.23 | -0.48 | 1.000 | -6.55 | -0.47 / -0.49 | -3.65 / -0.49 | 0.34 / 0.21 | -0.81 | reject (1,1b,2,3,4) |
| Pooled | fade-50 | 11453 | -3.66 / -5.90 / -6.70 | -2.14 | -3.27 | -0.39 | 1.000 | -6.55 | -0.34 / -0.44 | -3.62 / -0.48 | 0.28 / 0.19 | -0.73 | reject (1,1b,2,3,4) |
| Pooled | B60-00 | 9947 | -3.49 / -5.75 / -6.55 | -1.95 | -3.67 | +0.18 | 0.018 | +1.36 | +0.41 / -0.07 | -3.27 / +0.25 | 0.29 / 0.41 | -0.25 | reject (1,1b,2,3,4) |
| Pooled | B60-50 | 9852 | -3.46 / -5.69 / -6.49 | -1.94 | -3.77 | +0.32 | 0.000 | +3.05 | +0.40 / +0.23 | -3.61 / +0.12 | 0.30 / 0.36 | -0.08 | reject (2,4) |

**Decision (pre-declared): 0 of 3 pairs pass any rule and the pooled test fails every rule, so spec
010 is rejected on USD pairs for fade-00, fade-50, B60-00 and B60-50, and a USDJPY run is not
proposed.** Trial ledger: third spec on each of EURUSD, GBPUSD, AUDUSD 2007-2024; nothing spent on
USDJPY. B120 and the NY-afternoon subset (descriptive) are negative net on every pair as well
(NY afternoon: net -2.7 to -5.8 bp; no rule clears both 1 and 1b on any pair or pooled).

**Reading.**
- **No rule is tradeable.** Every rule loses 3-5 bp a trade net under Base, and the gross is already
  negative (-1.7 to -2.7 bp) at round and placebo levels alike, under the declared conservative
  bid-bar fill model. So the cost criteria would fail even with an edge of the size Osler reports
  (~1 bp): the rules lose on gross before costs, not only after them.
- **Fades at figures are worse than at placebo levels**, not better: diff -0.3 to -0.8 bp, quarter t
  -1.9 to -4.5 on every pair (pooled -6.6). The 2007-2014 diff is negative too. This is the opposite
  of the take-profit stall the spec hypothesised (a sign seen after the fact, not a test).
- **Breakouts through levels do slightly better than through placebo levels** (diff +0.2 to +0.9
  bp), in the direction of Osler's stop-loss cascade, but small. Only AUDUSD B60-50 (+0.87 bp,
  p 0.000, quarter t +3.72, both halves positive, 2007-2014 -0.26) and pooled B60-50 (+0.32 bp,
  p 0.000, quarter t +3.05) clear criteria 1 and 1b. Both fail the cost criteria (net -4.1 / -3.5 bp)
  and the 2022+ criterion. Twelve rule-pair tests plus four pooled were run at 0.0125 each, so one
  or two clearing 1 and 1b is within what chance gives.
- **Modifier (spec's rule):** on AUDUSD every standalone rule fails while B60-50's round-minus-placebo
  difference clears p < 0.0125 and the quarter t, so it is recorded as a modifier only: avoid
  placing stops just beyond AUDUSD half-figures (x.xx50). Its 2007-2014 diff is negative, so it is
  weak even as a modifier.
- **Power.** The MDE of the round-minus-placebo difference at the 0.0125 bar is 0.2-1.0 bp per trade
  (set / quarter test), at or below Osler's ~1.3 bp continuation edge, so for the fade and B60-00
  this is an informative null for effects of the published size on these pairs, under this fill model.
  The fill model is conservative by design (limits need a trade-through, stop-entries fill at the
  worst of trigger, open and close, the entry bar can stop a trade but not take its target); the
  same model is applied to the placebo levels, so the diff column is not biased by it, but the net
  columns are pessimistic for these pairs' real spreads.

