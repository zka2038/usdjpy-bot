# Spec 006: Weekend-gap reversal

**Author:** Haru · **Date:** 2026-11-24 · **Status:** rejected on EURUSD, GBPUSD, AUDUSD (2026-12-17); USDJPY not run, by the pre-declared rule

## Hypothesis
Weekend news piles up while FX is shut. At the Sunday 17:00 ET reopen (Wellington/Sydney, the thinnest
hour of the week) a handful of market-makers set the first prints, and gap-triggered stop and
risk-reduction orders have to be filled against them. The largest gaps therefore overshoot. As Tokyo and
then London liquidity arrives, the dealers who absorbed that flow rebuild their inventory and price
partly retraces. The bet is **not** on gap direction (which is a coin flip) but on partial reversal of
the largest 5% of gaps.

## Evidence
- Dao et al., "A calendar effect: weekend overreaction (and subsequent reversal) in spot FX rates"
  ([NTU IRep](https://irep.ntu.ac.uk/id/eprint/35555/1/13113_Dao.pdf)). 16 USD pairs, daily Bloomberg,
  2002-01 → 2014-05; weekend return = ln(Mon open / Fri close); signal = top/bottom 5%. 15 of 16 pairs
  show significant reversal. Thresholds estimated 2002–2006, **out-of-sample 2007-01 → 2014-05**;
  after 0.08% round-trip cost and interest differentials, majors' alpha ≈ 0.05–0.06%/week; max
  drawdowns 2.3–24.1% across pairs.
- Yen (labelled "JPY/USD" in the paper): down gaps average −0.444% and retrace +0.148% by the European
  open, +0.183% by the US open, **+0.322% by the US close, +0.634% at 3 days (1% level)**. Up gaps
  average +0.537%, reverse −0.299% by the first US close (5% level), insignificant at 3 days
  (−0.163%), continuation (+0.135%) by one week.
- Size vs cost: 0.32% ≈ 50 pips, ~40× the repo's ~1.1-pip round trip.
- Weaknesses: (1) the quote convention may flip the asymmetry, so both sides are one pooled
  hypothesis; (2) Bloomberg "Monday opens" are indicative prints from the illiquid open, and Eightcap
  spreads are ~5 pips at 06:00–07:00 JST vs ~0.33 at 08:00 JST, so part of the gap may be gone by the
  time we can trade; (3) only ≈26 signals per side in 2015–2024; at an assumed 0.6–0.8% per-trade s.d.
  t = 2 needs ~15–25 trades, so a halved effect is undetectable; (4) event gaps can trend for months
  (Oct 2014 BoJ gap near 112.50 took ~1.5 years to fill, [Moneypost](https://www.moneypost.jp/225396/3/)).
  Retail "73% fill in 24 h" claims (FXNX) have no method and are ignored.
- 2015–2024 HistData is fully post-publication, so this is a clean out-of-sample test.

## Rules (exact, no discretion)
- Days: every weekend with a valid Friday reference and a reopen print.
  - Friday reference F = last mid at or before Fri 16:55 ET (21:55 UTC EST / 20:55 UTC EDT;
    Sat 06:55 / 05:55 JST).
  - Reopen print O = first mid after Sun 17:00 ET (22:00 / 21:00 UTC Sun; Mon 07:00 / 06:00 JST).
  - g = ln(O / F). Signal if g ≤ 5th or ≥ 95th percentile of the previous 260 weekends' g (past data
    only; seed the distribution with Dukascopy 2010–2014 weekends that have both prints; require
    ≥ 52 weekends before the first signal).
- Entry: down gap → **long**, up gap → **short**, market order at **Mon 08:00 JST (Sun 23:00 UTC)**.
- Exit (three pre-declared variants): (A) Mon 16:00 JST (07:00 UTC); (B) Mon 16:50 ET (20:50 UTC EDT /
  21:50 UTC EST; Tue 05:50 / 06:50 JST); (C) Thu 16:50 ET (same UTC/JST offsets). Stop: none in the
  event study (matches the paper); record MAE per trade. Live, a disaster stop is set separately.
- Filters / skip conditions: skip if the 08:00 JST spread > 1.0 pip (log count); skip if Monday falls
  in T+1…T+6 after a MOF intervention day (spec 017 rule). Weekends with known political events
  (elections, G7) are **flagged and reported separately, not excluded**.
- Size: USD 100k. On a Monday gotobi day, net against spec 001's 08:00–09:55 long; cap combined
  exposure at USD 100k.
- Always log the share of the gap already retraced at 08:00 JST: (mid₀₈₀₀ − O) / (F − O).

## Data needed
- `datasets.load_minute('histdata')` 2015-01 → 2024-12 (main test); `datasets.load_minute('dukascopy')`
  2010–2014 only to seed the threshold distribution; `datasets.load_minute('eightcap')` 2024-06-19 →
  2024-12-31 for real Monday-open spreads; `datasets.interventions()`.
- **Check first:** Sunday 17:00–19:00 ET bar coverage in HistData (often sparse). Also check HistData
  UTC alignment in US summer: docs/DATA.md says raw stamps are NY local *with* DST, while
  `scripts/build_github_data.py` applies a fixed +5 h. A 1-hour error moves the reopen print.
- Missing (holdout only): bars after 2026-06-05 via `scripts/download.py`.

## Kill criteria (decided BEFORE testing)
Confirmatory (rule and threshold come from Dao et al.), so t ≥ 2. Primary statistic: pooled contrarian
trades (both sides), exit B, 2015-01-01 → 2024-12-31. Reject if any of:
- Mean net pips ≤ 0 under base `CostModel()`, or t < 2;
- Pooled mean has a different sign in 2015–2019 and 2020–2024 (rare-event variant, replacing
  "effect present in 2022+": 2022–24 holds only ~8 signals per side);
- Mean net ≤ 0 under `PESSIMISTIC`;
- Exit C mean net ≤ 0 after overnight financing (short side pays carry, roughly 1.5–2 pips/night at an
  assumed 4% differential; use measured IBKR rates).
Report each side separately, but do not accept a single side unless it alone passes all of the above.
The 2025–26 holdout plus forward paper trading is the confirmation step.

## Parameters
Tail = 5% (from paper, not tuned); window = 260 weekends; entry 08:00 JST; exits A/B/C (the only three
variants). 10%/15% tails may be reported as robustness but play no part in the decision.

## Implementation notes
- Exit A fits `events.window_trades(bars, mondays, "08:00", "16:00", side)` with per-side date lists.
- Exits B and C span days and are anchored to ET, which `window_trades` cannot express (it rolls the
  exit at most one day). Add a small helper taking explicit UTC entry/exit timestamps and reusing
  `quote_at`. It must skip dates ≥ `HOLDOUT_START` the way `window_trades` does.
- F and O need custom lookups (last bar before / first bar after), not `quote_at`'s 5-min tolerance.
- `costs.py` has no financing; add a per-night carry term for B/C.
- `summarize()` periods (2005–14/2015–21/2022+) do not match the 2015–19/2020–24 split; compute it directly.

## Amendment 2026-12-04: discovery sample is EURUSD, GBPUSD, AUDUSD (written before any of their data exists)

Haru's decision (2026-12-01), following `TRIAGE-006-018.md` as accepted on 2026-11-27: spec 006 runs
first on three USD pairs, **not on USDJPY**. Each pair starts its own spec count (triage sign-off), so
this is trial 1 on each of the three samples and spends nothing of USDJPY 2007-2024's budget. Where
this section and the text above disagree, this section governs. Nothing below has been looked at in data.

**Why these pairs.** Dao et al. test 16 USD pairs and report reversal in 15; the mechanism (thin
Wellington/Sydney reopen, gap-triggered flow, dealers rebuilding inventory) is not yen-specific.

**Data.** HistData 1-min **bid** OHLC, 2007-2024, via
`scripts/fetch_official.py --no-official --histdata-pairs eurusd,gbpusd,audusd`. Holdout years are not
downloaded. Timing: the fetch rule in `TRIAGE-006-018.md` *Fetches* exists so that no second fetch can
draw rate-limiting onto the Dukascopy gap-fill fetch. HistData is a different host and this runs on a
different machine from that fetch, so it cannot; Haru gave the go-ahead on 2026-12-01.

**Step 0 (before any return is computed; reports only counts and clock checks):**
1. Bar coverage, per pair and year: weekends with a Friday reference F and a reopen print O (both
   defined above); weekends lost; Sunday 17:00-19:00 ET minutes present.
2. Clock: the UTC hour of each reopen print, split by NY DST regime and by the US/EU DST mismatch
   windows (`datasets.us_eu_dst_mismatch_windows`). Correct stamps put the reopen at 21:00 UTC under
   EDT and 22:00 UTC under EST. If, from 2019, mismatch-window reopens land one hour off (`CLAUDE.md`
   trap 8), load that pair with `load_histdata_bid(pair, fix_dst=True)` and re-run the check, which must
   then show no window off; otherwise `fix_dst=False`. Record the choice per pair in `docs/DATA.md`.
3. If any pair loses more than 10% of 2015-2024 weekends, it is reported but excluded from the decision.

**Rules: changes to the text above.**
- Prices are **bid** throughout (F, O, fills), following spec 007's bid decision. The spread is
  charged explicitly (below), not through a synthetic ask: `datasets` keys that ask on USDJPY's
  Eightcap profile, which does not apply to these pairs.
- Threshold seed: each pair's **own** HistData weekends 2010-2014 (not Dukascopy USDJPY). The rolling
  260-weekend past-only percentile and the 52-weekend minimum are unchanged. **Main test
  2015-01-01 -> 2024-12-31 unchanged** (post-publication). 2008-2014 is reported descriptively only:
  it overlaps the paper's own out-of-sample window and decides nothing.
- **Exits A and B only. Exit C is dropped** (three nights of spot financing; triage). Neither A nor B
  crosses the 17:00 New York roll (entry Sun 23:00 UTC is after the Sunday reopen; exit B is Mon
  16:50 ET), so no financing is charged.
- **Dropped filters:** the 1.0-pip spread filter (a spread is not observable in bid-only data; the
  PESSIMISTIC run replaces it); the MOF-intervention skip and the gotobi netting (USDJPY-specific).
  Political-event weekends: flagged and reported separately, as above.
- **Units:** returns in basis points of price, r = 10,000 x ln(exit / entry) x side. Pip = 0.0001 for
  all three pairs; 1 pip = 1/price bp (EURUSD ~0.9 bp, GBPUSD ~0.75 bp, AUDUSD ~1.4 bp).
- **Costs** (round trip, deducted per trade), not tuned on these data:

  | | Spread paid (pips, once per round trip) | Slippage (pips per side) | Commission |
  |---|---|---|---|
  | Base | 1.0 | 0.1 | 0.2 bp per side |
  | PESSIMISTIC | 3.0 | 0.3 | 0.2 bp per side |

  The Sunday 23:00 UTC entry is in the Wellington/Sydney session, where spreads are wider than the
  London-hours 0.1-0.5 pips; 1.0 pip all-in for both legs is a deliberate overestimate for London
  exits and an estimate for the entry. If real per-pair spreads become available they are reported
  alongside, not substituted.

**Kill criteria: per pair**, applied to that pair alone. Primary statistic: pooled contrarian trades
(both sides), **exit B**, 2015-2024, net bp under Base. The pair's result is **rejected** if any of:
- mean net <= 0 under Base, or t < 2;
- the mean has a different sign in 2015-2019 and 2020-2024;
- mean net <= 0 under PESSIMISTIC.
Exit A is reported under the same three tests but cannot rescue a pair whose exit B fails. Each side is
reported separately; a single side is not accepted unless it alone passes all three.
Report beside every result: n, MDE (`stats.min_detectable_pips` applied in bp: same formula), share
of the gap retraced at entry, and MAE.

**Across pairs (pooled; trades on the same weekend are clustered, `stats.clustered_t` on the Monday
date):** reported for every run. It decides only what happens next, not any pair's verdict.

**What happens next (decided now):**
- **USDJPY is run** (spec 006 as originally written, exits A and B, counted against USDJPY 2007-2024)
  **only if** at least two of the three pairs pass, **or** the pooled clustered result passes all three
  criteria above with clustered t >= 2.
- Otherwise spec 006 is **rejected on USD pairs** and USDJPY is **not** run, which keeps its trial.
- Either way, nothing is traded on this result: a pass leads to the USDJPY run and, after it, the
  2025-26 holdout and forward paper trading, as above.

**Code.** `scripts/006_weekend_gap.py` with a pair-agnostic helper in `src/usdjpy/weekend_gap.py`,
tested on synthetic data with a planted reversal (must be recovered) and a null (must not pass)
before it touches real data (`CLAUDE.md`, *Validate the harness*).

**Implementation details fixed with the code (2026-12-04, still before any pair data exists).**
`src/usdjpy/weekend_gap.py`, `scripts/006_weekend_gap.py`, `tests/test_weekend_gap.py`.
- F is the close of the last bar labelled before Fri 16:55 ET and is valid only if that bar ends at
  most 60 min before 16:55 ET. O is the OPEN of the first bar labelled at or after Sun 17:00 ET and is
  valid only if it starts within 120 min of 17:00 ET. A weekend failing either is lost (Step 0 counts).
- Thresholds: `numpy.quantile` (linear) of the previous <= 260 valid weekends from 2010-01-01;
  the current weekend never enters its own threshold (tested).
- Prices at entry and exit follow `events.quote_at`: close of the last bar labelled <= T - 1 min,
  at most 5 min old; a trade with a missing price is counted and dropped, never filled late.
- Harness validation on synthetic weekends (before real data): no effect, 0 of 40 samples pass;
  15% of the gap retraced (~9 bp gross), 73% of 30 pass; 50% retraced (~30 bp), 20 of 20 pass.
  A simulated trap-8 EU-clock fault is flagged by Step 0 and removed by `fix_histdata_dst`.

## Results

### 2026-12-17: USD-pair discovery run (amendment 2026-12-04, as pre-registered) — **REJECTED; USDJPY not run**

Data: `histdata_<pair>_bid_2007_2024.parquet`, fetched 2026-12-17; Step 0 chose `fix_dst=True` for all
three pairs (trap 8 present in each; record and coverage in `docs/DATA.md`). Command:
`python scripts/006_weekend_gap.py run --fix-dst eurusd=1,gbpusd=1,audusd=1`; outputs
`results/006_step0.json`, `results/006_usd_pairs_results.json`, `results/006_<pair>_trades_base.csv`.
Net bp per trade, 2015-2024, Base costs unless stated; t naive per pair, clustered on the Monday pooled.

| | Signals | n (B) | Exit B mean | t | PESS mean | 2015-19 / 2020-24 | MDE (B) | Exit A mean | t | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD | 47 | 45 | +2.97 | +0.36 | +0.80 | +9.37 / −2.63 | 22.8 | −4.12 | −0.92 | reject (t; sign flips) |
| GBPUSD | 54 | 52 | −18.98 | −2.08 | −20.86 | −22.23 / −12.86 | 25.6 | −18.16 | −3.62 | reject (wrong sign) |
| AUDUSD | 48 | 46 | +11.51 | +1.27 | +8.10 | +11.81 / +11.29 | 25.4 | −9.44 | −1.67 | reject (t < 2) |
| Pooled | | 143 (99 Mondays) | −2.27 | −0.93 cl. | | | 14.5 | −10.97 | −3.31 cl. | reject |

Missing-price trades: 3 / 2 / 3. Median share of the gap already retraced at the 08:00 JST entry:
0.23 / 0.28 / 0.36. Median MAE at exit B: −37 / −54 / −39 bp.

**Decision (pre-declared rule): 0 of 3 pairs pass and the pooled result fails, so spec 006 is
rejected on USD pairs and USDJPY is NOT run.** USDJPY 2007-2024 keeps its trial. Trial ledger: one
spec spent on each of EURUSD, GBPUSD and AUDUSD 2007-2024.

**What the null can and cannot say.** The per-pair MDE at exit B (23-26 bp; pooled 14.5 bp) is far
above Dao et al.'s majors' alpha of 5-6 bp a week, so this does not rule out an effect of the
published size on majors; it rules out the yen-sized reversal the spec quoted (+32 bp by the US close)
on these three pairs. Not an informative null for small effects.

**Observed, not tested (no decision; a new hypothesis if ever pursued):** exit A (Mon 16:00 JST) is
negative on all three pairs, pooled −10.97 bp, clustered t −3.31: through the Tokyo session the
largest gaps tended to *continue*, not reverse. This was not a declared hypothesis; reading it as one
now would be a choice made on results. It could only be tested on a sample not yet looked at
(another pair set or period), pre-registered first, and on spot it is a one-session hold with no
financing. Listed for Haru, not specced.
