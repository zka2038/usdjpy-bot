# Spec 021: Local-trading-hours depreciation (Breedon-Ranaldo)

**Author:** Claude (for Haru) · **Date:** 2026-12-17 · **Status:** rejected on NZDUSD, USDCAD, USDCHF (2026-12-17)

## Hypothesis
Market participants are net buyers of foreign currency during their own trading hours (importers,
investors and hedgers act when their home market is open), so a currency tends to depreciate while its
home market is open and recover outside it. For this repo it matters twice: it is a candidate
non-Gotobi explanation for spec 004's Tokyo-morning USDJPY rise (yen weakens in Tokyo hours), and,
on other pairs, a strategy of its own.

## Evidence
- Breedon & Ranaldo, "Intraday patterns in FX returns and order flow", *Journal of Money, Credit and
  Banking* 45(5), 2013, 953-965 ([RePEc](https://econpapers.repec.org/RePEc:wly:jmoncb:v:45:y:2013:i:5:p:953-965);
  [SNB WP 2011-04](https://www.snb.ch/en/mmr/papers/id/working_paper_2011_04)): a significant tendency
  for currencies to depreciate during local trading hours, across currencies and time zones; present in
  order flow and in one market maker's data; the working paper says a simple EURUSD strategy is
  profitable (not checked against the published version).
- Krohn, Mueller & Whelan (spec 020) find a related W-shaped dollar pattern and argue the fixes set
  the turning points; the two papers disagree on mechanism, which a fresh-sample test can separate
  (local-hours windows vs fix-anchored windows).

## Rules (exact, no discretion)
- Pairs and windows (home-hours of the non-USD currency, local clock): EURUSD and USDCHF 08:00-17:00
  Frankfurt/Zurich; GBPUSD 08:00-16:30 London; AUDUSD and NZDUSD 09:00-17:00 Sydney/Wellington;
  USDCAD 08:00-17:00 Toronto. Position: short the home currency at the window open, close at the
  window close (one session, no night held).
- Days: every weekday 2015-2024; home-market holidays skipped.
- Size: USD 100k.

## Data needed
HistData M1 bid for the pairs chosen (fresh pairs need a fetch and Haru's go-ahead).

## Sample (trial accounting)
On USDJPY it would be a direct competitor explanation for spec 004 and would count against USDJPY
2007-2024; do not run it there without Haru's approval. Proposed discovery sample: NZDUSD, USDCAD,
USDCHF (fresh). If it passes there, a USDJPY Tokyo-hours test (JST 09:00-15:00, every day, against
spec 004's B days) is proposed as a counted run.

## Kill criteria (decided BEFORE testing)
Confirmatory direction (published), t >= 2 per pair, same sign in both halves, mean net > 0 under
PESSIMISTIC; pooled clustered by date reported. MDE beside every null.

## Parameters
Window per currency (from local business hours, fixed now). One variant per pair.

## Amendment 2026-12-17: pre-registration on NZDUSD, USDCAD, USDCHF (before any of their data exists)

**Data.** HistData M1 bid, `histdata_<pair>_bid_2007_2024.parquet` for NZDUSD, USDCAD, USDCHF, built by
`fetch_official.py --no-official --histdata-pairs nzdusd,usdcad,usdchf` (not fetched when this was written).
Clock: spec 006's Step 0 (reopen hour by DST regime and US/EU mismatch window, `weekend_gap.clock_check`)
is run on each pair first; `fix_dst=True` if 2019+ mismatch-window reopens land at 20:00 UTC, and it
must then show none there; recorded in `docs/DATA.md`. A pair losing > 10% of 2015-2024 weekdays (020,
021) or weekends (022) is reported and excluded from the decision. Bid throughout; costs per trade, bp
of price, exactly spec 006's amendment (Base: 1.0-pip spread + 0.1 pip slippage a side + 0.2 bp
commission a side; PESSIMISTIC 3.0 / 0.3 / 0.2; pip 0.0001). Prices at time T: close of the last bar
labelled <= T − 1 min, at most 5 min old (`weekend_gap.price_at`); a trade with a missing price is
counted and dropped. Main test 2015-01-01 -> 2024-12-31; halves 2015-2019 / 2020-2024.

**Trial accounting.** Specs 020, 021 and 022 are pre-registered together on the same three fresh pairs,
so after this run each of NZDUSD, USDCAD, USDCHF 2007-2024 has N = 3. Nothing is spent on USDJPY.

**Rules (governing where they differ from above).** One trade per local weekday (not 25 Dec or 1 Jan),
short the home currency over its home session:
- **NZDUSD:** short NZDUSD 12:00 -> 17:00 Wellington. (The paper's full local day would cross the 17:00
  New York roll, which falls at 09:00-11:00 Wellington; the window starts after it, so no night is held.)
- **USDCAD:** long USDCAD 08:00 -> 16:55 Toronto (exit before the 17:00 roll).
- **USDCHF:** long USDCHF 08:00 -> 17:00 Zurich.
One variant per pair. Home-market holidays other than 25 Dec / 1 Jan are not skipped (no holiday
calendar for these markets exists in the repo; a holiday dilutes, it cannot create, the effect).

**Kill criteria per pair** (confirmatory, t >= 2): reject if mean net <= 0 under Base or t < 2;
different sign in the halves; mean net <= 0 under PESSIMISTIC. Pooled, clustered by date: reported.
**Next (decided now):** only if >= 2 of 3 pairs pass is a USDJPY Tokyo-hours test proposed to Haru (a
counted run, never without approval). MDE beside every result.

## Amendment 2026-12-17 (2): home-holiday diagnostic (written after the pairs' files were built, before any was opened or any 021 statistic computed)

Suggested by the ideas thread. Reported, no pass/fail role, costs no trial: the same 021 window and side
on days the **home market is shut** while the others are open, using the `holidays` package
(version 0.109): NZDUSD `holidays.NZ()` national; USDCAD `holidays.CA(subdiv="ON")`; USDCHF
`holidays.CH(subdiv="ZH")`; weekdays only, 25 Dec and 1 Jan excluded as in the main rule. If the effect
is home-hours order flow it should be absent (mean near zero) on those days. Those days stay in the
main test unchanged (the rule above does not skip home holidays). Reported: n, mean gross and net bp,
t, beside the main result.

## Results

### 2026-12-17: NZDUSD, USDCAD, USDCHF (as pre-registered) — **REJECTED; no USDJPY proposal**

`results/021_<pair>.csv`, `results/020_022_results.json`. Short the home currency over its session.

| | n | Gross | Net Base (t) | Net PESS | 2015-19 / 2020-24 | MDE | Home-holiday gross (n, t) |
|---|---|---|---|---|---|---|---|
| NZDUSD 12:00-17:00 Wellington | 2,522 | −2.03 | −4.23 (−6.79) | −7.84 | −3.70 / −4.79 | 1.75 | −3.21 (82, −0.98) |
| USDCAD 08:00-16:55 Toronto | 2,488 | −0.58 | −1.90 (−2.50) | −3.73 | −1.72 / −2.09 | 2.12 | +0.17 (67, +0.05) |
| USDCHF 08:00-17:00 Zurich | 2,536 | +0.02 | −1.65 (−1.77) | −4.18 | −1.56 / −1.74 | 2.62 | −4.24 (57, −1.07) |
| Pooled (t clustered by date) | | | −2.59 (−5.39) | | | | |

No pair shows local-hours depreciation; NZD if anything **appreciates** in its afternoon (gross −2.0 bp
for the short-NZD trade). The holiday diagnostic has nothing to explain (n 57-82, MDE ~9-11 bp).
**0/3 pass: 021 rejected on fresh pairs; the USDJPY Tokyo-hours test is not proposed.** For spec 004
this removes nothing: the yen was not tested, and these pairs say nothing about it.
