# Spec 020: Benchmark-fix V-reversal (dollar into the fix, out after it)

**Author:** Claude (for Haru) · **Date:** 2026-12-17 · **Status:** idea (not run; no data looked at for it)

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

## Results
_Pending._
