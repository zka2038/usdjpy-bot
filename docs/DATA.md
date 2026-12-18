# Data catalogue

Seeded 2026-11-24. All timestamps in processed files are **UTC**. Prices are USDJPY in JPY.
`data/` is git-ignored except `data/calendars/` and `data/README.md`; rebuild the rest with
`python scripts/build_github_data.py` (GitHub mirrors) and `python scripts/fetch_official.py` (official hosts).

Load everything through `usdjpy.datasets` — it handles sources, synthetic ask, and release lags.

**This file is the catalogue.** `data/README.md` used to carry a second copy of
every table below, and the two drifted: the HistData "Complete" claim was
corrected here and not there, while `dgs2.csv` and `jgbcme_all.csv` were
catalogued there and not here, so each file held one true fact and one stale one.
`data/README.md` now points here. Record provenance in this file only.

## Prices

| File | Coverage | Content | Source | Notes |
|---|---|---|---|---|
| `bars_1min/histdata_bid_2015_2025.parquet` | 2015-01 → 2025-04 | 1-min BID OHLC | HistData.com M1 via github.com/yukkiya/usd-jpy-data | **NOT complete**, despite claiming "Complete (~372k min/yr)" here until 2026-11-25: spec 005 found up to ~60% of minutes missing between 08:00 and 24:00 UTC from Feb to Jul 2023 (62 decision days lost in 2023 alone), which is where spec 004's 23:00 UTC prefix entry sits. Verify a year before relying on it. Timestamps are NY local time *with* DST (not fixed EST as HistData documents), **except that from 2019 HistData's raw clock changes on EU DST dates**: in the weeks where US and EU clocks disagree (2nd Sunday of March to last Sunday of March; last Sunday of October to 1st Sunday of November) the stored bar labelled T holds the true T+60 price. **Corrected in the loader** by `datasets.fix_histdata_dst` (2026-11-25); read the file through `load_minute`, never directly. Evidence, from `scripts/histdata_alignment_check.py` (pre-holdout only): every full EDT and EST month aligns at offset 0 against Dukascopy 2015-01..2023-03 (93 month-regime cells) and Eightcap 2024-06..2024-12 (7), so US summer itself is right; 75 dates align at +60, all inside a mismatch window, in 2019, 2021-23 (Dukascopy) and 2024 (Eightcap); 2015-2018 have none. 2020, Nov 2023 and Mar 2024 have no reference and were checked on the Sunday reopen label (20:00 UTC instead of 21:00) and the intraday |return| profile (best lag +60 in every 2019-2024 window, 0 in every 2015-2018 one), and against the Fed H.10 noon rate, an independent 12:00 New York print (every 2019-2024 window closest at +60, March 2020 3.9 pips against 13.8 as stored). After correction: 0 dates off, every window at lag 0. Mar 2025 is post-holdout and corrected by the same rule unchecked. The file on disk (mtime 2026-11-24 21:47) predates every committed version of `build_github_data.py`, so whether the EU-date switch is in HistData's raw stamps or in the uncommitted conversion that built this file is unverified. The fix is applied unconditionally: **after any rebuild, re-run the check script before trusting the fix**, since a file built differently could be shifted twice. |
| `bars_1min/dukascopy_bid_2007_2023.parquet` | 2007-01 → 2023-03 | 1-min BID OHLC + Dukascopy volume | Dukascopy export via github.com/EPSOFT/Database-Currency-Pair | **Gappy**: 2007–10 ≈ 85% complete; 2011–18 only 40–65%; **2020 missing**; 2023 ends 31 Mar. Use for 2007–2014 only. Volume = Dukascopy liquidity, not market volume. |
| `bars_1min/eightcap_bidask_2024_2026.parquet` | 2024-06-19 → 2026-06-05 | 1-min bid/ask close, bid OHLC, mean spread, tick count | Eightcap MT5 raw-spread account via github.com/rForex/ForexEightcapUSDJPYi_{2024,2025,2026} | **Real bid/ask.** Server time = NY + 7h (verified: spread spike at 17:00 NY rollover). Covers 2026-04-30 intervention. |
| `bars_1min/histdata_{eurusd,gbpusd,audusd}_bid_2007_2024.parquet` | 2007-01-02 → 2024-12-31 (pre-holdout years only) | 1-min BID OHLC | HistData.com MetaTrader M1 yearly zips (`fetch_official.py --no-official --histdata-pairs eurusd,gbpusd,audusd`, 2026-12-17); raw zips in `official/histdata/<pair>/` | Built 2026-12-17 on the SSD (`USDJPY_DATA_DIR`) for specs 006 and 007: 6,494,035 / 6,473,290 / 6,433,195 bars. Stamps as stored are NY local with DST and **carry CLAUDE.md trap 8** (EU-date clock switch from 2019). **Spec 006 Step 0 decision (2026-12-17): `fix_dst=True` for all three pairs.** Raw: 19 / 19 / 21 of the 21 2019+ US/EU-mismatch-window Sunday reopens at 20:00 UTC instead of 21:00 (EDT); after `datasets.fix_histdata_dst`: 0 at 20:00 in every pair (19 / 19 / 21 at 21:00, the rest later reopens, as outside the windows). Outside the windows 98.2-98.7% of reopens land on the expected hour. Weekends with both prints, 2015-2024: 97.3% / 96.9% / 97.3% (loss 2.7% / 3.1% / 2.7%, under the 10% exclusion bar); worst year 2023 (47 / 45 / 47 of 52, the same Feb-Jul 2023 HistData gap as USDJPY). Read through `datasets.load_histdata_bid(pair, fix_dst=True)` or the spec scripts, which apply the same fix. |
| `bars_1min/histdata_{nzdusd,usdcad,usdchf}_bid_2007_2024.parquet` | 2007-01-02 → 2024-12-31 | 1-min BID OHLC | HistData.com MetaTrader M1 yearly zips (`fetch_official.py --no-official --histdata-pairs nzdusd,usdcad,usdchf`, 2026-12-17, Haru's go-ahead 12:03 UTC) | Built 2026-12-17 for specs 020-022: 6,273,833 / 6,225,500 / 6,417,638 bars. Trap 8 present in all three. **Step 0 (`scripts/020_022_fresh_pairs.py step0`) decision: `fix_dst=True` for all three.** Raw: 19 / 20 / 19 of 21 2019+ mismatch-window Sunday reopens at 20:00 UTC; after `datasets.fix_histdata_dst`: 0. Outside the windows 98.2-98.5% of reopens on the expected hour. 2015-2024 weekends lost 3.1% / 3.1% / 2.7%; weekdays with no bar 0.2% each (all under the 10% exclusion bar). |
| `bars_1min/histdata_{usdnok,usdsek}_bid_2007_2024.parquet` | **2008-08-31** → 2024-12-31 (HistData has nothing earlier; the name keeps the `histdata_pair_path` convention) | 1-min BID OHLC | HistData.com MetaTrader M1 yearly zips (`fetch_official.py --no-official --histdata-pairs usdnok,usdsek`, 2026-12-18, Haru's standing OK; log `results/032_fetch.log`); raw zips in `official/histdata/<pair>/` | Built 2026-12-18 for spec 032: 5,929,056 / 5,953,435 bars. Trap 8 present. **Spec 032 Amendment 1 decision: `fix_dst=True`.** Raw: 17 / 18 of 21 2019+ mismatch-window Sunday reopens at 20:00 UTC; after `datasets.fix_histdata_dst`: 0. Outside the windows 95.0% / 95.5% on the expected hour. 15:00-16:00 London minute coverage on UK month-end days ≥ 0.96 a year except 2008 (0.33, partial year), 2020 (0.917, 2020-11-30 missing in every HistData pair) and 2023 (0.67 / 0.83, the Feb-Jul 2023 gap). |
| `bars_1min/histdata_bid_{usdnok,usdsek}_2008_2024.parquet` (+ `.json` sidecars) | 2008-08-31 → 2024-12-31 | 1-min BID OHLC, index `ts_raw` = **naive raw HistData clock** (not UTC) | HistData Generic ASCII M1 yearly zips via the `histdata` package, fetched 2026-12-18 by the data thread; raw zips + manifest in `histdata_m1_raw/<PAIR>/`; notes in `DATA_NOTES_spec032.md` on the SSD; scripts in `_tools/scripts/` | A second, independent build of the row above. Localised to America/New_York and converted to UTC it matches that file stamp for stamp with equal closes (checked 2026-12-18, spec 032 Amendment 1). Contains the trap-8 EU fall-back duplicates 2019-24 (360 per pair, last copy kept). Not read by any script; use the row above. |
| `bars_1min/histdata_{eurjpy,gbpjpy,audjpy}_bid_2007_2024.parquet` | 2007-01-02 → 2024-12-31 | 1-min BID OHLC | HistData.com MetaTrader M1 yearly zips (`fetch_official.py --no-official --histdata-pairs eurjpy,gbpjpy,audjpy`, 2026-12-18, under Haru's standing OK of 18:09 UTC) | Built 2026-12-18 for spec 019 (AUDJPY 6,253,243 bars). **Spec 019 Step 0 decision: `fix_dst=True` for all six pairs.** Raw: every 2019-2024 US/EU-mismatch cell has modal best offset +60 (shift 0 best on 0-5% of units), 2007-2018 cells at 0: trap 8, the declared case. With `--fix-dst`: Step 0 passes, 7,548 units in 249 cells, median identity residual 0.29-0.32 bp. |
| `ticks/eightcap/USDJPY_YYYYMM.parquet` | same | every quote update, bid/ask as int (price × 1000) | same | ~45M ticks. `datasets.load_ticks("202504")` returns JPY prices. |
| `dukascopy/USDJPY/m1/YYYY/USDJPY_m1_YYYYMM.parquet` (+ `.json` manifest) | 2003-05-04 → yesterday, once fetched | 1-min **bid AND ask** OHLC (int32 points, price = value × 0.001) + Dukascopy bid/ask volume; minute-open labels, UTC | Dukascopy daily `{BID,ASK}_candles_min_1.bi5` via `scripts/fetch_dukascopy.py m1` | **Real bid/ask; not yet downloaded.** Flat zero-volume filler minutes dropped. Candle field order verified on every file. `datasets.load_minute('dukascopy_bidask')`. Coverage per year: `scripts/fetch_dukascopy.py status`. |
| `dukascopy/USDJPY/ticks/YYYY/USDJPY_ticks_YYYYMM.parquet` (+ `.json`) | 2003-05-04 → yesterday, once fetched | every tick, bid/ask int32 points + volumes, UTC ns | Dukascopy hourly `HHh_ticks.bi5` via `scripts/fetch_dukascopy.py ticks` | **Not yet downloaded** (~8–14 h, ~3–4 GB). Weekend hours Fri 22:00 → Sun 20:00 UTC skipped and audited each month. Manifest lists empty weekday hours. `datasets.load_dukascopy_ticks(y, m)`. Separate from `download.py`'s per-day `USDJPY/` and `tokyo_hours/` trees. |
| `tokyo_hours/USDJPY/YYYY/YYYY-MM-DD.parquet` | being fetched from 2026-11-25 | Dukascopy ticks (bid, ask, volumes), **UTC hours 22, 23, 0, 1 only**, market hours only | datafeed.dukascopy.com via `scripts/download_gap_fill.py` | Spec 004 gap fill, option C in `specs/README.md` *Dukascopy fetch*. Stage 1: Feb–Jul 2023. Stage 2: a **sample** of 2015–2024 (first B and first C day of each month), so sparse there; a spread source, not a price source. Stage 3: every weekday 2007–2014. `_hours.json` records the hours; never mix with a full-day tree. |
| `USDJPY/YYYY/YYYY-MM-DD.parquet` | 15 days of 2003 | Dukascopy ticks, full day | `scripts/download.py` | Partial full-day download from 2026-11. Do not add hours-limited files (`_claim_tree` refuses). |
| `quarantine/getdata_2026_sample.parquet` | 2026-03 → 2026-09 | 1-min OHLC | getdata-finance GitHub sample | **Do not use.** Returns match (ρ=0.96) but levels drift ±50–150 pips vs two independent sources. |

**Cross-checks run:** Dukascopy vs HistData (2015-01 to 2023-03, month by month and day by day) and HistData vs Eightcap
(2024-06 to 2024-12): lag 0 after `fix_histdata_dst`, median level difference 0.0–0.2 pips. Before it, the US/EU DST
mismatch weeks from 2019 sat at lag +60 (see the HistData row). `scripts/histdata_alignment_check.py` reruns all of it. Intervention days land where reported (e.g. 2024-04-29
−331 pips by 04:34 UTC / 13:34 JST; 2024-07-11 −340 pips by 13:07 UTC right after US CPI).

**Spread profile (Eightcap, median pips by JST hour):** ~0.23–0.30 all session hours, 0.33–0.36
around 08:00–09:00, ~5.0 in the 06:00 hour alone (NY rollover), decaying to ~0.60 at 07:00 and ~0.36 by 08:00. Retail IBKR spreads will differ — log your own.

**Not obtained (blocked from the seeding environment):** Dukascopy bid/ask 2003→now
(`scripts/fetch_dukascopy.py`, rows above), Dukascopy full-day tick data beyond the two trees above
(`scripts/download.py`), HistData 2000–2014 and 2025-05→now (`fetch_official.py --histdata`),
TrueFX, CME 6J futures volume (paid: Databento/CME DataMine).

## Positioning

| File | Coverage | Content | Source |
|---|---|---|---|
| `positioning/cot_jpy_tff_weekly.csv` | 2010-01-05 → 2026-11-17 | CFTC Traders in Financial Futures, JPY: dealer / asset manager / leveraged funds / other, long-short-net, % OI | github.com/ForexiaPro/cot-data (auto-updated weekly from CFTC) |
| `positioning/cot_jpy_legacy_weekly.csv` | same | Legacy report: non-commercial / commercial / non-reportable | same |

Positions are as of **Tuesday**, released **Friday 15:30 ET**. Use `available_from` from
`datasets.cot()` to avoid look-ahead. Verify against CFTC with `fetch_official.py` (TFF zips).

## Equity indices

| File | Coverage | Content | Source |
|---|---|---|---|
| `equity_indices/<ticker>.csv` (^GSPC, ^STOXX50E, ^GDAXI, ^FTSE, ^GSPTSE, ^AXJO, ^NZ50, ^SSMI, OBX.OL, OSEBX.OL, ^OMX, ^OMXSPI) | 2007-12-03 → 2024-12 (^OMX from 2008-11-20; OSEBX.OL, ^OMXSPI from 2013-03-05) | Daily OHLC, `close` = price index (not total return), `adj_close`, volume | Yahoo Finance via yfinance 1.9.0, `auto_adjust=False`, fetched 2026-12-18 by the data thread. `manifest.json` beside them gives first/last date, rows, missing weekdays and longest gap per ticker (none over 5 business days). ^OSEAX returned no rows. Spec 032 Amendment 1 uses nine of them and records their SHA-256. |

## Macro

| File | Coverage | Content | Source |
|---|---|---|---|
| `macro/fred_daily_2000_2026H1.csv` | 2000-01 → 2026-06 | DEXJPUS, DGS10/20/30, VIXCLS, NIKKEI225 | FRED, via github.com/gourujeevan-cpu/japan-jgb-yield-regression |
| `macro/fred_h10_usdjpy_daily_1971_2026.csv` | 1971-01 → 2026-11-20 | Fed H.10 noon NY USDJPY | FRED via github.com/datasets/exchange-rates. Loader `datasets.h10_daily()` (drops the 572 holiday rows; stamps 12:00 New York). Identical to `DEXJPUS` in `fred_daily_2000_2026H1.csv` on all 6,635 dates that file quotes (max difference 0.0, checked 2026-11-26). |
| `macro/mof_jgb_yields_daily_1974_2026.csv` | 1974-09 → 2026-05 | MOF JGB yield curve 1y–40y | MOF jgbcm_all.csv via same GitHub repo |
| `dgs2.csv` | 2005-01 → 2026-11-24 | UST 2y CMT, FRED `DGS2` layout (`observation_date,DGS2`) | **Treasury** daily par-curve CSV, "2 Yr" column, per year 2005–2026 (FRED timed out from the seeding environment; same underlying series). At `DATA_DIR` root, not under `macro/`, because `rate_path_study.py` expects it there. Fetched 2026-11-24 for spec 003. |
| `jgbcme_all.csv` | 1974-09 → 2026-10-30 | MOF JGB curve 1Y–40Y, English edition | mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv (the URL in `rate_path_study.py` had 404'd). 2Y matches `macro/mof_jgb_yields…` exactly on 5,238 overlapping days. At `DATA_DIR` root, not under `macro/`. Fetched 2026-11-24. |
| `macro/boj_call_rate_monthly_1985_2026.csv` | 1985-07 → 2026-05 | Uncollateralised O/N call rate (EOM, avg) | BoJ time-series via same repo. Loader `rates.boj_call_rate()`: monthly average, stamped 10:00 JST on the first Japanese business day of the next month, when the BoJ publishes the month's last final daily rate ([BoJ call money data](https://www.boj.or.jp/en/statistics/market/short/mutan/index.htm): final results for the previous business day around 10:00). Until 2026-11-26 it was stamped 00:00 UTC on the 1st, a look-ahead of 1 h (median) to 145 h (Golden Week 2019); its effect is in `HANDOFF-2026-11-25-during-fetch.md` Task 5. |
| `macro/vix_daily_1990_2026.csv` | 1990 → 2026-09 | VIX OHLC | CBOE via github.com/datasets/finance-vix |

**`official/fred_daily.csv` holds DFF and DGS2 only** (fetched 2026-11-26 from fred.stlouisfed.org
`fredgraph.csv` through `fetch_official.fred()` restricted to those two series; DFF 1954-07-01 →
2026-11-24, DGS2 1976-06-01 → 2026-11-24; SHA-256 `a2559174…eba5`). Loaders `rates.fed_funds()` and
`rates.us_2y()`. FRED DGS2 equals the Treasury-sourced `dgs2.csv` on all 5,478 shared days. With it,
spec 005's first-run results (`51980ab`) reproduce exactly once the two later loader fixes are undone
(HistData DST, exec-hour spread), so this vintage is the one spec 005 first ran on; its restated
*Results* come from this file on current code. The full `fetch_official.py` run
(SOFR, VIX, SP500, the other FRED series, MOF, CFTC) has not been done and would overwrite this file
with more columns. Rows from 2025 are holdout: on disk is not use; the loaders' consumers enforce it.

## Calendars (tracked in git)

| File | Coverage | Source |
|---|---|---|
| `calendars/fomc_decisions.csv` | 2007 → 2027 (2027 tentative), incl. unscheduled calls; SEP flag | federalreserve.gov fomccalendars.htm + fomchistoricalYYYY.htm Column `statement_time_et` added 2026-12-17 (spec 030), scheduled meetings only: 14:15 to 2011-03; 12:30 at the eight press-conference meetings 2011-04-27..2012-12-12, 14:15 at the others; 14:00 from 2013-03-20 (Fed release 2013-03-13). Pre-2013 pages print no time; spec 030 Step 0 checks them on the bars. |
| `calendars/boj_mpm.csv` | 2010 → 2027 (start + decision day) | boj.or.jp mpmsche_minu past.htm + index.htm |
| `calendars/mof_intervention_transcribed.csv` | 1991-05 → 2026-08-03 | MOF foreign_exchange_intervention_operations.csv |
| `calendars/us_releases.csv` | 2007-01-05 → 2024-12-11: 216 NFP (BLS Employment Situation) + 216 CPI rows, 12 a year each; `time_et` 08:30 for all | Built 2026-12-18 for spec 008 by `scripts/build_us_releases.py` from the BLS archive index pages bls.gov/bls/news-release/empsit.htm and cpi.htm: each archived release is linked as `<key>_MMDDYYYY.(htm\|txt\|pdf)`, and that date is the release date. bls.gov returns 403 to scripted clients, so the index pages were read in a browser (2026-12-18) and their links fed to the builder. **Checked against the release text** (date line and "embargoed until 8:30 a.m."): all 26 releases of 2007 (and Jan 2008) automatically, plus 14 hand-picked 2008-2024 releases (CPI 2008-08-14, 2013-10-30, 2015-03-24, 2015-05-22, 2021-02-10, 2024-07-11; NFP 2013-10-22, 2013-11-08, 2019-04-05, 2020-01-10, 2020-07-02, 2024-03-08), 0 mismatches. Oddities, as published: the Oct 2013 shutdown moved NFP to Tue 2013-10-22 (Sep data) and Fri 2013-11-08 (Oct), CPI to 2013-10-30 and 2013-11-20; the Dec 2018-Jan 2019 shutdown did not touch BLS (NFP 2019-01-04, CPI 2019-01-11 on schedule); NFP is on a Thursday five times (July 4 weeks: 2008, 2009, 2014, 2015, 2020) and on a Tuesday once (2013-10-22). Read with `datasets.us_releases()`. |

The intervention file was **transcribed through a web reader**, not downloaded byte-for-byte. Totals
check out against MOF's published figures (e.g. 2026-04-28→05-27 = ¥11.735tn; 2026-07-30→08-03 =
¥15.40tn), but run `fetch_official.py` and diff against `data/official/mof_intervention_all.csv`
(Shift-JIS) before relying on pre-2010 rows. BoJ 2007–2009 meeting dates not yet included.
Gotobi days and holidays are computed in code (`usdjpy.calendars`).

US release dates for NFP and CPI 2007-2024: `calendars/us_releases.csv` (above). Other US releases are
not included.

## Official sources (run `scripts/fetch_official.py` on your machine → `data/official/`)

FRED (DGS2, DGS10, DGS3MO, DFF, SOFR, T10YIE, VIXCLS, SP500, NIKKEI225, DTWEXBGS, DEXJPUS, OECD Japan
rates) · MOF intervention (full history) · **MOF weekly portfolio flows** (week.csv, 2005→, Shift-JIS)
and monthly/by-investor flows · MOF JGB yields (all + current month) · CFTC TFF official zips 2010→ ·
optional HistData via `pip install histdata`.
