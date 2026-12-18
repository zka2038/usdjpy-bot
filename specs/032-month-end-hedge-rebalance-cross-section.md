# Spec 032: Month-end equity-hedge rebalancing, cross-section of USD pairs (no yen)

**Author:** Claude (for Haru), strategy-ideas thread · **Date:** 2026-12-18 · **Status:** idea (not
run; no data looked at for it). It is the multi-pair, no-yen version of spec 015 (Haru's), which
`TRIAGE-006-018.md` routes "run elsewhere first". Spec 015 itself is unchanged and stays a USDJPY
spec.

## Hypothesis
Global equity funds hedge their foreign holdings' currency risk and reset the hedges at the
month-end WM/R 16:00 London fix. A country whose equities outperformed during the month has left
its foreign holders under-hedged: they sell that currency forward into the fix. The currency
therefore weakens from 15:00 to 16:00 London on the last trading day, in proportion to its equity
outperformance. The flow is forced by benchmark hedge ratios, it has a known time, and its sign is
known in advance from public equity closes. It is a cross-sectional effect, so it should be traded as
a portfolio across currencies. Breadth is the only thing that lowers the SE (`CLAUDE.md`).

## Why this, after the 2026-12-17 round
Every rejected idea so far was an every-day pattern of about 2 bp, and all of them came back gross ≈ 0
on post-2015 data (020, 021, 007, 010). This one differs on three counts. It is conditional: the
direction is chosen by a signal, so a time-of-day drift cannot fake it. It happens 12 times a year,
on a flow that is documented in dealer order flow. And the expected leg move, about 5 bp, is several
times the cost.

## Evidence
- Melvin & Prins, "Equity hedging and exchange rates at the London 4 p.m. fix", *J. Financial
  Markets* 22 (2015), 50-72 ([RePEc](https://ideas.repec.org/a/eee/finmar/v22y2015icp50-72.html);
  [ECB workshop version](https://www.ecb.europa.eu/events/pdf/conferences/131216/Third_FX_Workshop_MELVIN_PRINS_Equity%20hedging%20and%20exchange%20rates%20Nov%202013.pdf)).
  Ten currencies (USD, EUR, JPY, GBP, CAD, AUD, SEK, NOK, CHF, NZD), Apr 2004 to Dec 2012. Each
  country's equity and currency returns are **demeaned against the cross-sectional average**. The
  equity return runs from the first to the second-to-last day of the month. The currency return is
  5-minute TWAP from 15:00 to 16:00 London on the last day. Panel slope −0.0142 (p = 0.00, R² 0.03):
  10% relative outperformance is followed by 14 bp of depreciation. Non-bank month-end flow is
  significant for SEK (1%) and NOK (10%). No trading P&L is reported.
- Against: the Feb 2015 WM/R reform widened the fix to 5 minutes, and the FCA (OP 46, 2018) found
  post-fix reversals insignificant after it. That concerns the reversal, not the pre-fix flow, but
  the flow may now be spread more thinly. 2013-2024 is entirely post-paper. BIS Bulletin 123: hedge
  ratios shift by regime, so the size can change.
- JPY's own interaction term was insignificant in the paper (spec 015 *Evidence*), and the yen is
  USDJPY's sample. It is left out.

## Rules (exact, no discretion)
- **Currencies (9):** USD, EUR, GBP, CAD, AUD, NZD, CHF, NOK, SEK, traded through eight USD pairs:
  EURUSD, GBPUSD, AUDUSD, NZDUSD, USDCAD, USDCHF, USDNOK, USDSEK. No JPY.
- **Days:** last UK business day of each month, **2008-01 to 2024-12** (204 months; holdout excluded).
  The panel starts in 2008 because HistData has no 2007 for USDNOK/USDSEK (data-thread scouting,
  2026-12-18, before any data was fetched).
- **Signal E_i:** log total return of country i's broad equity index in local currency, from the last
  close of the previous month to the close of the second-to-last UK business day, **minus the mean
  over the nine countries**. Every input is a close published before 15:00 London on the trading day,
  so there is no look-ahead. The data source and index per country are named in an amendment before
  any FX price is read (*Data needed*).
- **Currency return R_i:** currency i against USD from 15:00 to 16:00 London (`quote_at`, bid,
  London clock with UK DST), positive = currency i strengthens, also demeaned over the nine (USD's
  own return is 0 before demeaning).
- **Primary test (confirmatory):** pooled panel regression R_i = a + b·E_i, errors clustered by month.
  Predicted b < 0. **Placebo:** the same regression on each of the five UK business days before the
  last one.
- **Trading rule (variants):**
  - **A (primary): rank portfolio.** At 15:00 London, go long the three currencies with the lowest
    E_i and short the three with the highest, equal weight, USD 100k a leg, executed through the USD
    pairs. If USD is in the top or bottom three, its leg is the net USD position. Exit 16:00 London
    (fill on the 15:59 bar, inside the post-2015 fix window).
  - **B:** A with exit at 15:57 London, before the post-2015 fix window opens.
  - **C:** linear weights w_i ∝ −E_i (sum zero, gross USD 600k), exit 16:00. Closer to the regression.
- Costs: spec 006's amendment per pair (Base 1.0-pip spread, 0.1-pip slippage a side, 0.2 bp
  commission; PESSIMISTIC 3.0 / 0.3 / 0.2), pip sizes per pair. NOK/SEK spreads need their own row,
  set before data. No night is held, so there is no financing.

## Data needed
- **HistData M1 bid for USDNOK and USDSEK, 2008-2024** (HistData starts in 2008; new fetch, Haru's
  go-ahead). The other six pairs are on the SSD. Before any return is read, apply `fix_dst=True` (trap 8)
  and check minute coverage per year at 15:00-16:00 London. A pair-year with less than 90% of those
  minutes on its month-end days is dropped for that year, and the drop is declared.
- **Daily equity index closes for nine countries, 2007-12 to 2024-12** (the data thread). The paper
  used Datastream Total Market indices, which are paid. Free candidates, to be checked for history
  length and gaps: S&P 500, Euro Stoxx 50 or DAX, FTSE 100, S&P/TSX, S&P/ASX 200, NZX 50, SMI, OBX or
  OSEBX, OMXS30. Price indices are acceptable: dividends add about 0.2% a month, which is common to all
  and mostly cancels in the demeaning. The choice is declared before any FX price is read.

## Sample (trial accounting)
One spec on each of the eight pairs: EURUSD, GBPUSD, AUDUSD go 3 → 4; NZDUSD, USDCAD, USDCHF 3 → 4;
USDNOK and USDSEK 0 → 1. USDJPY is not touched. (Spec 030 stopped at its Step 0 without reading a
signed return, so whether it counted is the backtesting thread's call. If it did, the six old pairs go
to 5.)

## Power (planning; recompute from the sample's own SE before reading the slope)
At the paper's R² of 0.03, a panel of 204 months × 9 currencies, discounted to about 8 effective
observations a month for the cross-sectional correlation, gives an expected t of about
√(1,632 × 0.03) ≈ 7. At half the paper's slope, about 3.6. The 2013-2024 post-paper slice (144
months) gives about 5.8 at full size and 2.9 at half. **A null here is informative**, unlike 030's.
Trading rule A, as a planning figure only: a top-minus-bottom spread in E of about 7% predicts about
10 bp per long-short pair of legs, about 5 bp per leg, against a Base round trip of about 1.5 bp per
leg.

## Kill criteria (decided BEFORE testing)
The spec passes only if all of these hold:
1. Panel slope b < 0, with clustered t ≤ −2, over 2008-2024.
2. b is more negative than the mean placebo-day slope (difference t ≥ 2).
3. b < 0 in both 2008-2015 and 2016-2024, **and** b < 0 with t ≤ −2 on 2013-2024 (post-paper).
4. Rule A (or B or C) mean net > 0 under Base **and** under `PESSIMISTIC`, with t ≥ 2 on the monthly
   portfolio returns.
5. `stats.deflated_sharpe` ≥ 0.95 on the monthly portfolio returns at N = 4 (or 5; see *Sample*).

**Tradeability bar, separate:** annual Sharpe ≥ 0.5 net of `PESSIMISTIC` (12 trades a year, so a
per-trade Sharpe of about 0.14). If the slope passes but the rule does not, log the result as "real,
not tradeable at retail cost". The MDE goes beside every null.

If 1-3 pass, a USDJPY follow-up is **not** implied: the paper's JPY term was insignificant, and any
USDJPY run spends spec 004's sample (Haru's decision).

## Parameters
None tuned. The window and signal dates are the paper's. Three legs a side and the 15:57 exit are
fixed here. Three variants (A, B, C).

## Results
_Pending._
