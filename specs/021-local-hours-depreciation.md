# Spec 021: Local-trading-hours depreciation (Breedon-Ranaldo)

**Author:** Claude (for Haru) · **Date:** 2026-12-17 · **Status:** idea (not run; no data looked at for it)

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

## Results
_Pending._
