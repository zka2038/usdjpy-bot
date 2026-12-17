# Spec 007: No-news 1-minute shock fade

**Author:** Haru · **Date:** 2026-11-24 · **Status:** rejected on EURUSD, GBPUSD, AUDUSD (2026-12-17); USDJPY not run

## Hypothesis
A very large 1-minute move with no scheduled news is usually a liquidity event, not information: a
large market order, or a cascade of price-contingent stop-loss orders, hits a thin book. The traders who
must act are stop-loss holders and margin-called leveraged accounts, and their orders carry no
information. Liquidity providers then lean against the overshoot and price partly reverts within an
hour. The yen-specific danger is that the largest "no-news" moves of 2022–2026 were interventions,
rate checks and BoJ leaks, which *continue*. The exclusion list matters more than the threshold.

## Evidence
- Xiao, Yin & Zhao (J. Financial Research 2020), equity ETFs: 57% of intraday jumps have no associated
  news, and **no-news jumps are followed by significant reversals for at least 60 minutes**
  ([vLex](https://law-journals-books.vlex.com/vid/jumps-news-and-subsequent-855590156)). Not FX.
- Only FX trading evidence: a jump-cluster study on 8 USD pairs, 5-min data, **1 Mar – 6 Jun 2013**
  (Bayes WP 08-2014): very short and regime-specific.
- FX jump detection is "extremely sensitive" to sampling frequency and test choice
  ([PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC9563180)). FX volatility is strongly periodic intraday
  (St. Louis Fed WP 2012-008), so without minute-of-week normalisation "shocks" just pick out 08:30 ET
  and 09:55 JST.
- Osler (NY Fed SR150): large stop-losses cluster near round numbers, a mechanism for cascades.
- No USDJPY-specific result exists. **Exploratory** (thresholds are our own).

## Rules (exact, no discretion)
- Days: all bars 2015-01-01 → 2024-12-31 outside the exclusions below.
- Shock: r = 1-min **bid** log return *(was "mid"; amended 2026-11-27, see below)*. s_m = median |r| at the same minute-of-week over the previous 60
  trading days. Shock if |r| > 5 × s_m.
- Entry: against the shock at the **close of the next bar** (one-bar delay), at bid/ask. No new entry
  while a position is open.
- Exit (three variants): time exit after 15, 30 or 60 minutes. Stop: 1.5 × |shock size| beyond entry,
  checked on bar highs/lows (from the notes' proposed design).
- Filters / skip conditions (until the release calendar, Tier 0c, exists):
  - ±5 min around 08:30, 10:00 and 14:00 ET on every weekday (13:30/12:30, 15:00/14:00 and
    19:00/18:00 UTC, EST/EDT; 22:30/21:30, 00:00/23:00 and 04:00/03:00 JST).
  - 08:25–08:55 JST (23:25–23:55 UTC, Japanese data); 09:50–10:00 JST (00:50–01:00 UTC, Tokyo fix).
  - BoJ decision days 11:00–16:00 JST (02:00–07:00 UTC); FOMC days after 14:00 ET.
  - MOF intervention days and T+1; rate-check days.
  - 16:55–17:10 ET (21:55–22:10 / 20:55–21:10 UTC; 06:55–07:10 / 05:55–06:10 JST).
  - Mondays before 09:00 JST (00:00 UTC).
  - Once 0c exists, add ±5 min around every timed release in it.
- Twin test (separate ledger entry): shocks *inside* the news windows above, traded **with** the shock,
  same exits. Hypothesis: these continue.
- Size: USD 100k.

## Data needed
- `datasets.load_minute('histdata')` 2015–2024; `datasets.fomc()`, `datasets.boj()`,
  `datasets.interventions()`.
- `datasets.load_minute('eightcap')` + `datasets.load_ticks('YYYYMM')` for 2024-06 → 2024-12 to check
  real spreads and next-bar fills at shock minutes. Synthetic HistData spreads (hourly median) will
  **understate** cost at shock minutes.
- Missing: US release calendar (`data/calendars/us_releases.csv`, from BLS/BEA schedules) and
  rate-check dates (`data/calendars/rate_checks.csv`, by hand; e.g. 2026-01-23, which is in the holdout).
- Loader gap: `load_minute` returns bar close only. Stops need bid high/low (present in the HistData and
  Eightcap parquet files), so extend the loader.

## Kill criteria (decided BEFORE testing)
Exploratory, so the bar is t ≥ 3. Reject if any of:
- Mean net pips ≤ 0 under base costs (2015–2024), or t < 3 for the chosen variant;
- Mean has a different sign in 2015–2019 and 2020–2024;
- Mean net ≤ 0 under `PESSIMISTIC`;
- Fails against a placebo: the same fade at random non-shock minutes matched by minute-of-week must
  earn less (difference t ≥ 2);
- On 2024-06 → 2024-12 Eightcap data, the mean real entry spread at shock+1 bars is more than 2× the
  synthetic spread *and* the result turns ≤ 0 when re-costed with measured spreads.
Also report the result with the top 1% of trades by |P&L| removed (no decision, a robustness check).

## Parameters
k = 5, lookback = 60 days, entry delay = 1 bar, stop = 1.5 × shock, exits 15/30/60 min (the three
variants). Do not tune k on the full sample.

## Implementation notes
Path-dependent (detection, stop), so `window_trades` does not fit. Write a vectorised shock scanner
plus a per-trade bar loop over the next ≤60 bars with bid/ask high/low, then validate fills on Eightcap
ticks (a limit or stop counts as filled only if price trades through by ≥ 1 tick). In Eightcap-period
runs, record the spread z-score at entry for the spec 017 spread filter.

## Amendment 2026-11-27 (user's decision; spec not run, no results seen)

**The shock series is the 1-min bid log return, not the mid.** On the bid-only sources the
synthetic ask makes the mid jump about 2.3 pips at 05:59 and 06:59 JST every day. With the
minute-of-week baseline those jumps are absorbed into s_m, so they hide real shocks at
those minutes: a 5× rule fires on 0.9% of days on the mid against 5.7% on the bid.
Measurement: `HANDOFF-2026-11-25-during-fetch.md`, Task 6. Fills stay at bid/ask as
written. The minute-of-week clock is `"hybrid"` (decided 2026-11-26). The routing of this
spec (run on major pairs first) is in `TRIAGE-006-018.md`.

## Amendment 2026-12-17: discovery run on EURUSD, GBPUSD, AUDUSD (written before any 007 statistic exists)

Routed by `TRIAGE-006-018.md` (accepted 2026-11-27): the liquidity-event mechanism is pair-generic,
so 007 runs first on USD pairs with their own counts, **not on USDJPY**. This is **trial 2** on each of
EURUSD, GBPUSD and AUDUSD (spec 006 is trial 1) and spends nothing of USDJPY 2007-2024. Written on
2026-12-17 after those pairs' HistData files were built and before any return, shock count or spread
was computed from them; at the time of writing only spec 006's Step 0 (bar coverage and the clock,
no returns) was due to run. Where this section and the text above disagree, this section governs.

**Data.** `histdata_<pair>_bid_2007_2024.parquet` (bid OHLC, spec 006's fetch), loaded with the
per-pair `fix_dst` that spec 006's Step 0 records in `docs/DATA.md` (one clock decision per file, not
two). Main test **2015-01-01 -> 2024-12-31**; nothing earlier decides anything.

**Shock.** As above: r = 1-min **bid** log return, only between bars exactly one minute apart
(`vol.minute_returns`); s_m = median |r| of the same `"hybrid"` minute-of-week cell over the previous
84 calendar days, at least 8 observations (`vol.seasonal_baseline(|r|, "hybrid", "84D", 8)`); shock if
|r| > 5 x s_m and s_m > 0. k = 5, unchanged.

**Entry, exit, stop.**
- Entry against the shock at the close of the next bar (the bar one minute after the shock bar; if it
  is missing, no trade). Bid prices throughout; the spread is charged explicitly (below).
- Stop 1.5 x |shock size| from the entry price, shock size = |exp(r) - 1| x entry price. Checked on
  bid high (shorts) / low (longs) from the first bar after entry. The stop fills at the worst of the
  stop level, the bar's open and the bar's close *(corrected 2026-12-17 before any data; see below)*. If the stop and the time exit fall in the same bar, the
  stop is taken.
- Time exit at the close of the last bar labelled at or before entry + H minutes, H = 15, 30, 60; if
  that bar is more than 5 min older than the target, the trade is dropped and counted.
- One position at a time per pair and variant; shocks while a position is open are not traded.
- **Primary variant: H = 60** (the only cited FX-relevant horizon: reversal "for at least 60 minutes").
  H = 15 and 30 are reported and cannot rescue a pair whose H = 60 fails.

**Exclusions** (USDJPY-specific ones replaced by each pair's own scheduled news; all fixed now):
- All pairs: +/-5 min around 08:30, 10:00 and 14:00 ET every weekday; FOMC days after 13:55 ET
  (`datasets.fomc()`); 16:55-17:10 ET; the Sunday-reopen session until Monday 00:00 UTC; +/-5 min
  around the WM/R fix, 16:00 London.
- EURUSD: +/-5 min around 08:00, 09:00, 10:00 and 11:00 Frankfurt (Europe/Berlin) every weekday
  (German and euro-area releases); Thursdays 13:40-16:00 Frankfurt (ECB decisions and press
  conferences; no ECB date file exists, so every Thursday is excluded in that window).
- GBPUSD: +/-5 min around 07:00, 09:30 and 12:00 London every weekday; Thursdays 11:55-13:00 London
  (BoE decisions).
- AUDUSD: +/-5 min around 11:30 Sydney (Australian releases) and 10:00 Beijing (Chinese releases)
  every weekday; Tuesdays 14:25-15:30 Sydney (RBA decisions).
- A shock is excluded if its own bar or its entry bar is in a window. Unscheduled news (SNB
  2015-01-15, the Brexit vote night, flash crashes) is **not** removed: it is what the twin and the
  robustness line below are for, and dropping it after the fact would be a choice made on results.
- The twin test (shocks inside news windows, traded with the shock) is **not run** in this amendment:
  it would be a second hypothesis on each pair's sample.

**Costs** (bp of price, as spec 006's amendment, round trip): Base 1.0-pip spread + 0.1 pip slippage
per side + 0.2 bp commission per side; PESSIMISTIC 3.0 + 0.3 + 0.2. Pip 0.0001 for all three pairs.
The Eightcap-spread criterion above cannot be applied (no measured spread for these pairs); the
break-even spread (gross mean minus slippage and commission, in pips) is reported beside every result
instead, and PESSIMISTIC's 3-pip spread is the cost test.

**Kill criteria, per pair** (exploratory: t >= 3), primary variant H = 60, 2015-2024, Base costs.
Shocks cluster in time, so the t used is **clustered by UTC trade date** (`stats.clustered_t`,
max_gap_days=0). The pair is **rejected** if any of:
1. mean net <= 0, or day-clustered t < 3;
2. mean net has a different sign in 2015-2019 and 2020-2024;
3. mean net <= 0 under PESSIMISTIC;
4. placebo: for each trade, 10 placebo minutes are drawn (seeded, 7) from non-shock, non-excluded
   minutes of the same pair with the same hybrid minute-of-week key, within 84 days before or after
   the shock and before 2025; each is faded against its own 1-min return with the same entry delay,
   H and stop distance (in price) as the trade it matches. d_i = trade net - mean of its placebos'
   net; reject if the day-clustered t of d is < 2.
Reported beside each, deciding nothing: n, shocks per year, MDE at t = 3 (`stats.min_detectable_pips`
with alpha matching t = 3), the break-even spread, each side, and the mean with the top 1% of trades
by |net| removed.

**Across pairs:** pooled, day-clustered across pairs, reported only. **What happens next (decided
now):** a USDJPY run of 007 is **proposed to Haru**, never run without Haru's approval, only if at least
two of the three pairs pass; otherwise 007 is rejected on USD pairs and USDJPY keeps its trial.

**Correction 2026-12-17, before any 007 statistic or real-data run (harness validation found it).**
The fill rule first written here ("a bar that opens through the stop fills at its open, otherwise at
the stop") is biased in favour of the strategy when price jumps through the stop inside one bar: the
synthetic null with discrete 1-minute jumps returned gross day-clustered t +5.5 from that rule alone,
because a jump against the position was filled at the stop while a jump in its favour was kept. A
1-minute shock is exactly such a jump. The stop now fills at the **worst of the stop level, the bar's
open and the bar's close**, which on the same null returns no edge. This changes no threshold,
parameter or criterion and was made on synthetic data only.

**Code:** `src/usdjpy/shock_fade.py`, `scripts/007_shock_fade.py`, `tests/test_shock_fade.py`. The
harness must, before reading any real result, recover a planted post-shock reversal on synthetic
minute bars and must not pass a synthetic null (`CLAUDE.md`, *Validate the harness*).

## Results

### 2026-12-17: USD-pair run (amendment 2026-12-17, as pre-registered) — **REJECTED on all three; USDJPY not proposed**

`python scripts/007_shock_fade.py` (HistData bid, `fix_dst=True` per `docs/DATA.md`); outputs
`results/007_usd_pairs_results.json`, `results/007_<pair>_trades_H<h>.csv`. Primary H = 60, 2015-2024,
net bp per trade, t clustered by UTC trade date.

| | Tradeable shocks | Trades (H=60) | Gross | Net Base | t (day) | Net PESS | 2015-19 / 2020-24 | Stopped | Placebo gross | Shock − placebo (t day) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD | 151,288 | 49,423 | −0.28 | −1.75 | −46.5 | <0 | −1.79 / −1.72 | 64% | −0.24 | −0.04 (+1.94) | reject (1, 3, 4) |
| GBPUSD | 184,838 | 54,856 | −0.32 | −1.63 | −40.7 | <0 | −1.57 / −1.70 | 65% | −0.30 | −0.02 (+2.51) | reject (1, 3) |
| AUDUSD | 159,082 | 52,742 | −0.45 | −2.52 | −50.0 | <0 | −2.45 / −2.61 | 65% | −0.38 | −0.07 (+1.49) | reject (1, 3, 4) |
| Pooled | | 157,021 | | −1.97 | −78.5 | | | | | | reported only |

H = 15 and 30 are negative on every pair as well (net −1.4 to −2.6 bp, gross −0.1 to −0.3 bp). The
break-even spread is negative everywhere (−0.6 to −1.1 pips): there is no gross reversal to pay any
spread. MDE at the t = 3 bar is 0.14-0.18 bp per trade, so this is a **well-powered null**: a gross
reversal of even 0.2 bp a trade would have been seen. The placebo difference is within ±0.07 bp (its
day-clustered t differs in sign from the naive t because day means weight quiet days equally; neither
is a reversal).

**Reading.** As specified (5 x the median |r| of the cell over 84 days, on HistData bid), the rule
fires on about 6% of minutes, roughly 15,000-18,000 shocks a year a pair, so it is a test of fading
any unusually large minute, not only rare cascades; the trades after them behave like trades after
ordinary minutes (the placebo). Larger thresholds were not tested and are not a free re-run: a
different k would be a new spec on these samples (trial 3).

**Decision (pre-declared):** 0 of 3 pairs pass, so 007 is rejected on USD pairs and a USDJPY run is
**not** proposed. Trial ledger: second spec on each of EURUSD, GBPUSD, AUDUSD 2007-2024; nothing spent
on USDJPY.
