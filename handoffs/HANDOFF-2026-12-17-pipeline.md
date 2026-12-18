# Handoff — 2026-12-17: data, specs 006 and 007 on USD pairs, new ideas

Session on Haru's Mac (`/Users/haruishizaka/Documents/Projects/usdjpy-bot`, data on the SSD via
`USDJPY_DATA_DIR`). Work committed on `claude/project-thread-z5fzd9` (pushed; worktree
`../usdjpy-bot-wt-z5fzd9`), not merged to `main`. Numbers live in the specs and `docs/DATA.md`; this
file points to them.

## 1. Data obtained
- **HistData M1 bid, EURUSD / GBPUSD / AUDUSD, 2007-2024**: 54 yearly zips, three parquet files on the
  SSD. Trap 8 (EU-date clock from 2019) present in all three; `fix_dst=True`. Record: `docs/DATA.md`
  (Prices). `fetch_official.py` fixed to skip exFAT `._*` AppleDouble zips.
- **Dukascopy real bid/ask: none.** Haru decided (2026-12-17 11:51 UTC) the collaborator's gap-fill
  fetch "is not going to happen" and asked for it to be done here (spec 004 *Gap fill*, dated note).
  First probe from this Mac with `feature/dukascopy-fetch`'s `fetch_dukascopy.py probe`: **HTTP 429 on
  all four files**, internet up. Nothing more sent that day. Next: one probe on a later day; on 200,
  `fetch_dukascopy.py m1 --start YYYY-01-01 --end YYYY-12-31 --workers 1 --rate 0.5`, 2024 first then
  backwards, stop for the day on any 429. Before spec 004 uses it, its *Gap fill* section needs a dated
  amendment on reading the m1 tree instead of `tokyo_hours/`.

## 2. Verdicts
| Spec | Sample | Verdict | Where |
|---|---|---|---|
| 006 weekend-gap reversal | EUR/GBP/AUD HistData 2015-24 | **rejected**, 0/3 pass; pooled exit B −2.3 bp (clustered t −0.93). Not informative below ~15-25 bp (MDE) | spec 006 *Results* |
| 007 no-news shock fade | same | **rejected**, 0/3; H=60 net −1.6 to −2.5 bp, gross ≈ −0.3 bp, like placebo; well-powered (MDE ~0.15 bp) | spec 007 *Results* |

Spec 007's amendment was corrected once before any real data: the stop fill now takes the worst of
stop/open/close (the first rule was biased in favour of fades on jump paths; found by the harness).

**Later the same day (after Haru's "yes, run 020-022 and merge", 12:03 UTC):** HistData NZDUSD /
USDCAD / USDCHF 2007-2024 fetched (`fix_dst=True` for all three, `docs/DATA.md`); specs 020-022
pre-registered on them before any data was opened, then run:

| Spec | Verdict | Where |
|---|---|---|
| 020 fix V-reversal | **rejected**, 0/3 on leg L; gross ≈ 0 everywhere, MDE 0.7 bp | spec 020 *Results* |
| 021 local-hours depreciation | **rejected**, 0/3; pooled −2.6 bp; holiday diagnostic uninformative | spec 021 *Results* |
| 022 gap continuation | **rejected**, pooled −1.3 bp t −0.61 (MDE 6.5): 006's exit-A pattern did not replicate | spec 022 *Results* |

**Evening (second backtest thread, bt2):** spec 010 (round-number fade/breakout) **rejected** on
EURUSD/GBPUSD/AUDUSD: every rule loses 3-5 bp a trade net; the two pair-rules that clear the
statistical bars (GBP and AUD 50-level breakouts) lose net and fail 2022+. USDJPY not proposed.
Spec 030 (FOMC-day dollar short): Step 0 timing check failed (42-65% vs 70%); **dropped by Haru
2026-12-18 before testing, not counted as a trial.**

**2026-12-18 (Haru's standing OK for all runs, 18:09 UTC):** EURJPY/GBPJPY/AUDJPY fetched
(`fix_dst=True`); spec 019 (yen/dollar split of spec 004's B-day move) run: **unresolved**. No test
reaches 2.5; the yen-leg primary is +0.09 pips (t 0.10, MDE 3.1); the dollar leg is +1.22 (t 2.21).
Point estimates say the prefix move is dollar-side, not Gotobi-yen-side, but nothing clears the bar.
Same day, bt2: spec 008 (US release continuation) **rejected** on EURUSD/GBPUSD, an uninformative null
(MDE 14-30 bp). Its Step 0 failed as pre-registered and was replaced by a dated amendment (75bbb38)
before any return was computed: the opposite choice from spec 030, which Haru dropped in the same spot.
Then spec 033 (BoJ-day yen premium, Mueller et al. 2017): **rejected**, all three variants; BoJ minus
weekday-matched control −3.1 bp (t −0.44), so the paper's +17 bp is excluded at ~3 SE for 2007-2024.
bt2: spec 032 (month-end equity-hedge rebalancing, 8 USD pairs + NOK/SEK) — **the first effect outside
spec 004 that is statistically real**: panel slope t −3.70, both halves, post-paper t −3.78, beats
placebo (t −3.39). **Not tradeable at retail cost**: best rule +3.0 bp gross, +1.1 Base (t 1.57),
−2.0 PESSIMISTIC, DSR 0.65. Its coverage check was rerun once with the runner aligned to Amendment 1's
full-year 2008 table (disclosed in the spec; verdicts identical). Worth a cost-side look (MJY/futures
or institutional spreads), not a retail spot trade.

## 3. Trial ledger
- USDJPY 2007-2024: **N = 7** (019 and 033, 2026-12-18, Haru's standing OK). Spec 004 still clears its DSR hurdle at 7 (limits 17 / 10 / 11).
- EURUSD, GBPUSD 2007-2024: **N = 5 each** (006, 007, 010, 008, 032); AUDUSD **N = 4** (006, 007, 010, 032).
- NZDUSD, USDCAD, USDCHF 2007-2024: **N = 4 each** (020, 021, 022, 032).
- USDNOK, USDSEK 2008-2024: **N = 1 each** (032).
- USD majors 2001-2008-11 (new sample): **N = 0**; spec 034 (bt2) will make it 1.

## 4. New ideas (specs, status idea, not run)
020 benchmark-fix V-reversal (Krohn-Mueller-Whelan, JF 2024); 021 local-hours depreciation
(Breedon-Ranaldo, JMCB 2013; also a rival explanation for spec 004's Tokyo-morning rise); 022
weekend-gap continuation (from 006's exit A, pooled −11 bp t −3.3 for the *reversal* trade:
observation only, needs an unseen sample). All three propose fresh pairs (NZDUSD, USDCAD, USDCHF).

## 5. Decisions needed from Haru
1. ~~Fetch NZDUSD/USDCAD/USDCHF; run 020-022~~ done (all rejected).
2. Threads split 2026-12-17 (Haru): this thread backtests; a data thread owns Dukascopy and any other
   bid/ask source (the Dukascopy retry in §1 moved there); an ideas thread writes new specs from 030.
3. **USDJPY runs (each spends one of spec 004's ~5 trials)**, none proposed by today's rules; candidates
   if wanted: spec 019 Stage 2 (yen/dollar split; needs the six-pair fetch), 021's Tokyo-hours test
   (only if 021 passes elsewhere).
4. ~~Branch housekeeping~~ done: `main` includes the Dukascopy downloader; merged branches deleted.
5. ~~Merge this branch into `main`~~ done on Haru's "and merge".
