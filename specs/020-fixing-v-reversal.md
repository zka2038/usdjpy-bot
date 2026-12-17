# Spec 020: Benchmark-fix V-reversal (dollar into the fix, out after it)

**Author:** Claude (for Haru) · **Date:** 2026-12-17 · **Status:** rejected on NZDUSD, USDCAD, USDCHF (2026-12-17)

## Hypothesis
Asset managers and corporates execute large dollar purchases at the benchmark fixes (Tokyo 09:55 JST,
ECB 14:15 CET, WM/R London 16:00). Dealers who will fill those orders at the fix price buy dollars
ahead of it to hedge, pushing the dollar up into the fix; after the fix the hedge inventory is
unwound and the dollar falls back. The forced traders are the fix-order clients (benchmark-tracking
mandates must deal at the fix) and the dealers hedging them.

## Evidence
- Krohn, Mueller & Whelan, "Foreign exchange fixings and returns around the clock", *Journal of
  Finance* 79(1), 2024, 541-578 ([RePEc](https://econpapers.repec.org/RePEc:bla:jfinan:v:79:y:2024:i:1:p:541-578);
  working version [Bank of Canada SWP 2021-48](https://www.bankofcanada.ca/wp-content/uploads/2021/10/swp2021-48.pdf)).
  G10 against USD, 1999-2019: a W-shaped intraday dollar path, dollar up before each fix, down after;
  "pervasive and highly statistically significant". Working versions put the swings at about 2 bp a
  day for a G9 basket; per currency, e.g. AUD about −2.8 bp before and +1.9 bp after the Tokyo fix
  ([BIS slides](https://www.bis.org/events/221213_bis_bdi_ecb_exchange_rates/mueller.pdf)).
- Evans, "Forex trading and the WMR Fix" (J. Banking & Finance 2018): price reversal after the 16:00
  London fix. FCA Occasional Paper 46 (2018) on trading around the fix 2012-2017, after the 2015
  methodology change (window widened to 5 minutes).
- Relation to this repo: the Tokyo-fix leg on USDJPY is the same window as specs 001/004 (Gotobi /
  Tokyo 09:55) and would count against USDJPY 2007-2024. The London and ECB legs are not yen-specific.
- Weakness: effect ~2 bp per fix against ~1.2-1.5 bp round-trip cost; fix windows have tighter than
  average spreads, which helps, but this is cost-bound unless sized per fix with no other spread.

## Rules (exact, no discretion)
- Days: every weekday, 2015-2024 main test.
- Legs (each a separate variant, at most three): (L) London: short USD at 16:00 London (the fix),
  close at 17:00 London; (E) ECB: short USD at 14:15 Frankfurt, close at 15:15; (P) pre-London: long
  USD at 15:00 London, close at 15:59 London. Prices via `quote_at` (bar one minute before).
- Pairs: a fresh USD-pair sample (proposed NZDUSD, USDCAD, USDCHF; see *Sample*), signs set so "short
  USD" is long the foreign currency.
- Filters: none (no news filter: the effect is meant to be every day). Month-end London fix reported
  separately (larger flows), not excluded.
- Size: USD 100k per pair.

## Data needed
HistData M1 bid for the chosen pairs 2007-2024 (new fetch; needs Haru's go-ahead). Spread: explicit
cost table as in spec 006's amendment.

## Sample (trial accounting)
Not USDJPY (the Tokyo leg would be). EURUSD/GBPUSD/AUDUSD have spent two specs each (006, 007);
fresh pairs start at trial 1. Declare the pairs in an amendment before their data is fetched.

## Kill criteria (decided BEFORE testing)
Confirmatory (published rule), t >= 2 per leg per pair, clustered by date across pairs when pooled:
mean net <= 0 under Base or t < 2; different sign 2015-2019 vs 2020-2024; mean net <= 0 under
PESSIMISTIC. Two of three pairs, or the pooled clustered result, must pass before any USDJPY test is
proposed. Report the MDE beside every null.

## Parameters
Fix times (published), one-hour windows (fixed now, not tuned). Three legs = the three variants.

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

**Rules (governing where they differ from above).** Every weekday (London), not 25 Dec or 1 Jan.
"Short USD" = long NZDUSD, short USDCAD, short USDCHF (r = 10,000 x ln(exit/entry) x side).
- **L (primary):** short USD at 16:00 London, exit 17:00 London.
- **E:** short USD at 14:15 Frankfurt, exit 15:15 Frankfurt.
- **P:** long USD at 15:00 London, exit 15:59 London.
Each leg is one trade a day; legs are evaluated separately.

**Kill criteria per pair, leg L** (confirmatory, t >= 2; t clustered by nothing, one trade a day):
reject if mean net <= 0 under Base or t < 2; different sign in the halves; mean net <= 0 under
PESSIMISTIC. E and P are reported under the same tests and cannot rescue L. Pooled across pairs,
clustered by date (`stats.clustered_t`, max_gap_days=0): reported. **Next (decided now):** only if >= 2
of 3 pairs pass on L is a USDJPY London-fix test proposed to Haru (never run without approval).
Reported beside each: n, MDE (`stats.min_detectable_pips`), each half, month-end days separately.

## Results

### 2026-12-17: NZDUSD, USDCAD, USDCHF (as pre-registered) — **REJECTED; no USDJPY proposal**

`python scripts/020_022_fresh_pairs.py run --fix-dst nzdusd=1,usdcad=1,usdchf=1`; `results/020_<pair>_<leg>.csv`,
`results/020_022_results.json`. Net bp per trade, 2015-2024, Base; one trade a day.

| Leg | NZDUSD net (t) | USDCAD net (t) | USDCHF net (t) | Gross (N/C/C) | Pooled net, t clustered by date |
|---|---|---|---|---|---|
| **L** (primary, short USD 16:00-17:00 London) | −2.25 (−7.56) | −1.04 (−3.95) | −1.56 (−6.16) | −0.05 / +0.27 / +0.11 | −1.62, −7.41 |
| E (short USD 14:15-15:15 Frankfurt) | −2.56 (−5.36) | −2.01 (−5.62) | −1.48 (−3.95) | −0.36 / −0.70 / +0.18 | −2.02, −5.93 |
| P (long USD 15:00-15:59 London) | −2.26 (−5.48) | −1.34 (−3.58) | −1.21 (−3.32) | −0.06 / −0.02 / +0.46 | −1.60, −5.05 |

n ≈ 2,480 a leg a pair. MDE 0.7-0.8 bp (leg L): a **well-powered null**. The gross is within ±0.5 bp of
zero in every cell, against working-paper per-currency swings of ~2 bp (1999-2019): on these pairs,
2015-2024, the post-fix reversal is not there to trade, and the cost (~1.2-1.8 bp) is all that is left.
Month-end London fixes reported: −6.6 / −0.7 / −6.3 bp (n ≈ 95; decides nothing). **0/3 pass on L:
020 rejected on fresh pairs; no USDJPY test proposed.**
