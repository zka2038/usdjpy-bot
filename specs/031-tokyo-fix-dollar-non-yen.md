# Spec 031: Tokyo-fix dollar run-up and reversal on AUDUSD and NZDUSD

**Author:** Claude (for Haru), strategy-ideas thread · **Date:** 2026-12-17 · **Status:** SKIPPED 2026-12-18
before data (Haru chose "Skip 031": same mechanism as 020, which found ~0 gross at every fix). No trial spent. A follow-up to spec 020, which left out the Tokyo leg because on
USDJPY it would spend spec 004's sample. Queued behind 020-022 and 030; the backtesting thread decides
the sample and when it runs.

## Hypothesis
Spec 020's mechanism, applied at the Tokyo fix: dealers who will fill client dollar purchases at the
09:55 JST fix buy dollars ahead of it to hedge, so the dollar rises into 09:55 and falls back after.
The fix is a dollar benchmark for many currencies, not only the yen, so the run-up should show on
non-yen pairs that trade actively in Tokyo hours. AUD and NZD are the most liquid of those.

## Evidence
- Krohn, Mueller & Whelan, *Journal of Finance* 79(1), 2024 (sources in spec 020). The largest
  per-currency swing they report is AUD before the Tokyo fix, about −7.7% a year annualised for AUD
  against USD (the dollar up). That is roughly 3 bp a day before costs, spread over the hours before the
  fix.
- Against: an unreviewed public replication found no fix effect on EURUSD at the ECB and London fixes
  in 2021-2026 (link in `IDEAS-2026-12-17-ranking.md`). It did not test the Tokyo fix or AUD.
- Cost: about 3 bp gross against a round trip of roughly 1-1.5 bp on AUDUSD in Tokyo hours. This is
  cost-bound, like 020.

## Rules (exact, no discretion)
JST has no DST, so the UTC times are fixed.
- **Days:** Japanese business days, 2007-2024 (holdout excluded). Days when the Tokyo fix is not
  published are skipped (`calendars`, JP holidays).
- **Variants (three, the maximum):**
  - **P (primary): pre-fix.** Long USD at 08:55 JST (23:55 UTC, previous calendar day). Exit at
    09:55 JST (00:55 UTC). This is one hour, the same length as 020's legs.
  - **R: post-fix reversal.** Short USD at 09:55 JST (00:55 UTC). Exit at 10:55 JST (01:55 UTC).
  - **W: wide pre-fix.** Long USD at 07:00 JST (22:00 UTC). Exit at 09:55 JST. This is closer to the
    paper's multi-hour pre-window. The 06:00-08:00 JST spread is DST-smeared (timestamp trap 7), so
    W's entry spread is keyed on (JST hour, NY DST flag).
- Pairs: AUDUSD and NZDUSD. "Long USD" means short AUDUSD and short NZDUSD. USD 100k each. Fills come
  from `events.quote_at`, bid with the explicit spread table.
- No night is held, so there is no financing.
- **Diagnostic, not a variant:** P split into Gotobi-proper (spec 004's group B) and other days. It is
  reported for context, and it **overlaps spec 019's dollar leg** (019 uses AUDUSD on B days). It
  cannot pass or rescue anything. If 019 has not run yet, the backtesting thread may prefer to drop
  this diagnostic so it does not pre-empt 019.

## Data needed
HistData M1 bid for AUDUSD (on the SSD) and NZDUSD (being fetched for 020-022). An AUD/NZD spread
table for JST hours 7-11.

## Sample (trial accounting)
One spec on AUDUSD (N 2 → 3, or 4 after 030) and one on NZDUSD (on top of 020-022 and 030). USDJPY is
not touched. If NZDUSD's count is too high by then, run on AUDUSD alone and declare that before
reading data.

## Kill criteria (decided BEFORE testing)
Confirmatory direction (published), as for 020. Each variant on each pair, and pooled with errors
clustered by date:
1. Mean net of Base costs > 0, with t ≥ 2.
2. Same sign in 2007-2015 and 2016-2024.
3. Mean net > 0 under `PESSIMISTIC`.
4. `stats.deflated_sharpe` ≥ 0.95 at the pair's count when the spec runs.

The MDE goes beside every null. Tradeability bar, stated separately: annual Sharpe ≥ 0.5 net of
`PESSIMISTIC`.

## Parameters
None tuned: fix time is published; window lengths are fixed here (one hour for P and R, matching 020;
W from 07:00 JST). Three variants.

## Results
_Pending._
