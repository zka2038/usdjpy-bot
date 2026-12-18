# Spec 032: Month-end equity-hedge rebalancing, cross-section of USD pairs (no yen)

**Author:** Claude (for Haru), strategy-ideas thread · **Date:** 2026-12-18 · **Status:** run 2026-12-18 (bt2): **real, not tradeable at retail cost** (criteria 1-3 pass, 4-5 fail). It is the multi-pair, no-yen version of spec 015 (Haru's), which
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
- **Days:** last UK business day of each month, **2008-12 to 2024-12** (193 months; holdout
  excluded). *Amended 2026-12-18, before any FX return was read:* HistData USDNOK/USDSEK start on
  2008-08-31 and Sweden's ^OMX on 2008-11-20. December 2008 is the first month in which every input
  exists, including the previous month-end close.
- **Signal E_i:** log total return of country i's broad equity index in local currency, from the last
  close of the previous month to the close of the second-to-last UK business day, **minus the mean
  over the nine countries**. Every input is a close published before 15:00 London on the trading day,
  so there is no look-ahead. **Index set (fixed 2026-12-18, before any FX
  return was read; yfinance, data thread's `equity_indices/`):** US ^GSPC, Euro area ^STOXX50E, UK
  ^FTSE, Canada ^GSPTSE, Australia ^AXJO, NZ ^NZ50, Switzerland ^SSMI, Norway OBX.OL, Sweden ^OMX. The
  alternatives (^GDAXI, OSEBX.OL, ^OMXSPI) are not used. Each "close on date d" is the index's last
  close on or before d. If that close is more than 5 business days old (most likely for ^NZ50,
  which has more holes), that country drops out of that month, and the mean is taken over the
  rest.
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
- **HistData M1 bid for USDNOK and USDSEK, 2008-08-31 to 2024** (fetched 2026-12-18 by the data
  thread; notes in `/mnt/project-files/data/spec032-data-notes.md`; trap 8 duplicates present from
  2019). The other six pairs are on the SSD. Confirm that the NOK/SEK export shares the clock of the
  repo's other HistData files. Before any return is read, apply `fix_dst=True` (trap 8)
  and check minute coverage per year at 15:00-16:00 London. A pair-year with less than 90% of those
  minutes on its month-end days is dropped for that year, and the drop is declared.
- **Daily equity index closes for nine countries, 2007-12 to 2024-12** (the data thread). The paper
  used Datastream Total Market indices, which are paid. **Fetched 2026-12-18; set fixed under *Rules*.**
  These are price indices. Dividends add about 0.2% a month, which is common to all and mostly
  cancels in the demeaning.

## Sample (trial accounting)
One spec on each of the eight pairs: EURUSD, GBPUSD, AUDUSD go 3 → 4; NZDUSD, USDCAD, USDCHF 3 → 4;
USDNOK and USDSEK 0 → 1. USDJPY is not touched. (Spec 030 stopped at its Step 0 without reading a
signed return, so whether it counted is the backtesting thread's call. If it did, the six old pairs go
to 5.)

## Power (planning; recompute from the sample's own SE before reading the slope)
At the paper's R² of 0.03, a panel of 193 months × 9 currencies, discounted to about 8 effective
observations a month for the cross-sectional correlation, gives an expected t of about
√(1,544 × 0.03) ≈ 6.8. At half the paper's slope, about 3.4. The 2013-2024 post-paper slice (144
months) gives about 5.9 at full size and 2.9 at half. **A null here is informative**, unlike 030's.
Trading rule A, as a planning figure only: a top-minus-bottom spread in E of about 7% predicts about
10 bp per long-short pair of legs, about 5 bp per leg, against a Base round trip of about 1.5 bp per
leg.

## Kill criteria (decided BEFORE testing)
The spec passes only if all of these hold:
1. Panel slope b < 0, with clustered t ≤ −2, over 2008-12 to 2024-12.
2. b is more negative than the mean placebo-day slope (difference t ≥ 2).
3. b < 0 in both 2008-12 to 2015 and 2016-2024, **and** b < 0 with t ≤ −2 on 2013-2024 (post-paper).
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

## Amendment 1 (bt2 thread, 2026-12-18, before any FX return was read)

The text above is the ideas thread's final pre-registration (branch `claude/project-thread-qaavfi`
at 195089e), and it is **authoritative where it overlaps this amendment**: panel 2008-12 to 2024-12,
the index set, and the 5-business-day staleness rule. An earlier version of this amendment (bt2/032
ecb2e07) used an unbalanced panel from 2008-01 and a 5-calendar-day staleness rule; both are
withdrawn in favour of the text above. Everything below fills in what the text above leaves open.

Written after the clock and coverage checks. Those read bar timestamps, and for the clock
cross-check one-minute returns over all hours, with no signal attached (data alignment, as the
process rule allows). No 15:00-16:00 month-end return and no signal-return pairing has been
looked at.

**FX data.** HistData M1 bid for USDNOK and USDSEK fetched with `fetch_official.py --no-official
--histdata-pairs usdnok,usdsek`: 5,929,056 / 5,953,435 bars. Both **start 2008-08-31 21:00 UTC**,
not 2008-01 (HistData's 2008 file starts in September; 2007 does not exist). Other six pairs as in
`docs/DATA.md`. The data thread built a second copy from HistData's Generic ASCII export
(`histdata_bid_<pair>_2008_2024.parquet`, raw naive clock). Localised to New York and converted to
UTC it matches the copy built here **stamp for stamp (5,929,056 / 5,953,435 of 5,929,056 /
5,953,435) with equal closes**. That copy also carries the trap-8 duplicates at the 2019-24 EU
fall-back Sundays, so both exports share a clock. The run reads the copy built here, which follows
the repo's convention for the other six pairs.

**Shared clock with the other HistData files.** After `fix_dst=True`, the correlation of one-minute
log returns with EURUSD (same pipeline) peaks at lag 0 in every period: USDNOK −0.74 / −0.61 /
−0.53 and USDSEK −0.75 / −0.70 / −0.62 (2009-12 / 2015-18 / 2019-24). At ±1 min it is ≤ 0.03 and
at ±60 min ≤ 0.004.

**Trap 8 / `fix_dst`.** `weekend_gap.clock_verdict` on the raw stamps: 17 / 18 of the 21 2019+
US/EU-mismatch-window Sunday reopens at 20:00 UTC (USDNOK / USDSEK); after
`datasets.fix_histdata_dst` 0 at 20:00 and 17 / 18 at 21:00. Outside the windows 95.0% / 95.5% of
reopens land on the expected hour. **Decision: `fix_dst=True` for all eight pairs.**

**Equity source.** As fixed above. Yahoo Finance daily closes via yfinance 1.9.0
(`auto_adjust=False`, price index, the `close` column), fetched by the data thread on 2026-12-18 into
`equity_indices/` on the SSD with a `manifest.json`; read-only here. SHA-256 of each file used is
recorded so a later change is detectable:

| Currency | Index | File | First date | SHA-256 (first 12) |
|---|---|---|---|---|
| USD | S&P 500 | `^GSPC.csv` | 2007-12-03 | 5d51d7ffe313 |
| EUR | Euro Stoxx 50 (chosen over DAX: euro-area wide) | `^STOXX50E.csv` | 2007-12-03 | d6bfa4c78ffc |
| GBP | FTSE 100 | `^FTSE.csv` | 2007-12-03 | 5c13efd9d1ee |
| CAD | S&P/TSX Composite | `^GSPTSE.csv` | 2007-12-03 | 739ae4df5073 |
| AUD | S&P/ASX 200 | `^AXJO.csv` | 2007-12-03 | 98ae1e8eb013 |
| NZD | S&P/NZX 50 | `^NZ50.csv` | 2007-12-03 | bd5b8fa7f48b |
| CHF | SMI | `^SSMI.csv` | 2007-12-03 | 43c970cf8a30 |
| NOK | OBX (OSEBX starts 2013) | `OBX.OL.csv` | 2007-12-03 | 3dacd723c074 |
| SEK | OMXS30 (OMXSPI starts 2013) | `^OMX.csv` | **2008-11-20** | 902e47bccf28 |

No gap over 5 business days in any file (manifest). Each close is taken as the last close **on or
before** the calendar date. Staleness as fixed above: more than 5 business days (Mon-Fri,
`numpy.busday_count`) between the close used and its target date drops the country for that
cross-section. This applies to both ends of the signal (the previous month-end close and the
signal-end close). Drops are counted in *Results*.

**Days.** UK calendar = `holidays.country_holidays("UK")` (as `calendars.last_business_days`).
Trade day = last UK business day; signal end = the UK business day before it; signal start = last
close on or before the previous month's last UK business day. Placebo day k (k = 1..5 UK business
days before the trade day) uses the same construction shifted: signal end = the UK business day
before the placebo day, same signal start.

**Prices.** Entry `weekend_gap.price_at(bars, 15:00 London)` (close of the 14:59 bar); exit A/C
`price_at(16:00)` (the 15:59 bar), exit B `price_at(15:57)`. A missing price (`None`, last bar more
than 5 min old) drops that currency for that day. R in bp, log, positive = currency strengthens
against USD (sign flipped for USDCAD, USDCHF, USDNOK, USDSEK). USD's R is 0.

**Coverage rule (as in *Data needed*, applied as written).** Share of 15:00-16:00 London minutes
present on the 12 last-UK-business-days of each year, per pair (timestamps only, fixed clock):
all pair-years ≥ 0.96 except **2008 USDNOK 0.33, USDSEK 0.33** (data start in September), **2020
0.917 for every pair** (2020-11-30 has no bar in the window in any file; kept, ≥ 0.90; that day drops out on missing prices), and **2023: EURUSD 0.67,
AUDUSD 0.75, NZDUSD 0.83, USDCAD 0.83, USDCHF 0.75, USDNOK 0.67, USDSEK 0.83** (the known
Feb-Jul 2023 HistData gap; GBPUSD 0.917 kept). Those nine pair-years are dropped for every day type
(trade and placebo). Declared consequences: 2023 has only USD and GBP, so it leaves the panel (rule
below); in December 2008, the panel's first month, NOK and SEK are absent, so they enter from
2009-01.

**Panel rule.** A (month, day) cross-section enters the regression and the rules only if at least
**6 of the 9 currencies, including USD,** have both E and R. E and R are demeaned over the
currencies present that day. Rules A/B: long the 3 lowest E, short the 3 highest. Rule C:
w_i = −E_i (demeaned) scaled to Σ|w| = 6.

**Accounting.** Monthly rule return in bp per USD 100k unit of leg: (1/6) Σ s_i R_i (USD's R = 0).
Cost per month = (1/6) Σ over non-USD legs |s_i| × the pair's round trip in bp
(`GapCosts.round_trip_bp` at the entry price). USD's leg is the net of the others and pays nothing.

**Costs.** Six old pairs as spec 006's amendment (Base 1.0 / 0.1 / 0.2 bp, PESSIMISTIC
3.0 / 0.3 / 0.2, pip 0.0001). **USDNOK and USDSEK, set here before data: Base spread 20 pips,
slippage 2 pips a side, 0.2 bp commission; PESSIMISTIC 60 / 6 / 0.2; pip 0.0001.** At a price of
about 9-10 that is about 2.5 bp Base and 7 bp PESS round trip, against about 1.3 bp / 3.4 bp for
EURUSD: the same 3× Base→PESS ratio as the other pairs, with a Scandi spread about twice EURUSD's
in bp.

**Statistics, fixed here.**
- Slope: pooled OLS of demeaned R on demeaned E (with intercept), CR1 cluster-robust SE by month.
- Criterion 2: stacked regression over the trade day and the five placebo days,
  R = a_day + b_P·E + δ·(trade day × E), clustered by month. δ is the trade-day slope minus the pooled
  placebo slope (a precision-weighted mean of the five). Passes if δ < 0 with t ≤ −2. The plain mean of
  the five placebo slopes is reported beside it.
- Criterion 3 halves: 2008-2015 and 2016-2024 by trade date; post-paper slice 2013-2024.
- Criteria 4/5 on the monthly rule series. t = mean / (sd/√n), since months do not overlap. DSR:
  `stats.deflated_sharpe` with the series' own skew and Pearson kurtosis. **N = 5**: after spec 008,
  EURUSD and GBPUSD stand at 4 and go to 5 with this spec; AUDUSD, NZDUSD, USDCAD, USDCHF 3 → 4;
  USDNOK, USDSEK 0 → 1. Spec 030 was dropped and not counted. The largest count wins. N = 4 is
  reported beside it.
- MDE: `stats.min_detectable_pips` on the monthly series at alpha 0.05, power 0.8 (bp in place of
  pips). For the slope: 2.80 × clustered SE.
- Tradeability: annual Sharpe = monthly SR × √12 under PESSIMISTIC.

**Harness gate.** The runner refuses real data until a synthetic test passes. A planted
b = −0.0142 (the paper's slope) on a 193 × 9 panel with a common USD factor must be recovered with
t ≤ −2. The null t ≤ −2 rate over many panels must sit within binomial error of nominal (≈ 2.3%).

## Amendment 2 (2026-12-18, backtest thread, before any spread was seen): pending measured-spread re-cost

Mirrors spec 004's pending criterion 5. **No trial; the trial count does not change.**
- **Data:** real bid/ask (Dukascopy ticks; owned by the data thread) for the eight 032 pairs on every
  month-end trade day 2015-2024, London 14:55-15:05 and 15:55-16:05.
- **Rule:** per pair and year, the median quoted spread over the minute before 15:00 and the minute
  before 16:00 London is "measured Base"; the 90th percentile is "measured PESSIMISTIC". Slippage and
  commission as in the spec. Rule A is re-costed with both, and criteria 4-5 are applied unchanged.
- **Reading:** pass → 032 goes to the holdout / paper-trading path as specified; fail → stays "real,
  not tradeable at retail cost". One venue's quote is not an IBKR fill: that caveat goes with any pass.
- Status: **pending the data thread's bid/ask source.** Proposed in spec 034's attachment.

## Results

**Run 2026-12-18, bt2 thread**, `scripts/032_month_end_hedge.py run` at the commit that adds this
section. Data and rules as committed before any return was read: final text + Amendment 1 at
a90b562, harness at 1b1a97b. Output in `results/032_results.json` and `032_run.log` (git-ignored).
**Verdict: the flow is real, but not tradeable at retail cost.** Criteria 1-3 pass and 4-5 fail,
which is the case the spec names "real, not tradeable at retail cost".

**Harness gate (synthetic, before real data).** 1,000 null panels of 193 months × 9 currencies, in two
designs: Gaussian, and Student-t(4) with month-level volatility regimes. Share of slope t ≤ −2:
2.5% / 2.1% (nominal 2.3%), with sd(t) 1.01 / 1.00. Placebo-difference t ≤ −2: 2.5% / 1.9%. Rule A
gross t ≥ 2: 3.1% / 2.4%. The paper's slope of −0.0142, planted, is recovered at a mean of
−0.0142, and t ≤ −2 in 100% of 200 panels. At half that slope, t ≤ −2 in 100% / 98%. (Harness
recovery is not power. The sample's own MDE is below.)

**Sample.** 180 trade-day cross-sections, 2008-12 to 2024-12. The coverage rule removes all of
2023, as declared, and 2020-11-30, which has no bars in any file. 179 months have all 9 currencies,
and 2008-12 has 7 (NOK and SEK out, as declared). The 5-business-day staleness rule dropped no
equity close. Implementation note, disclosed: the first run measured each year's coverage only over
the panel's own month-ends. For 2008 that is December alone, which dropped NZD 2008 (0.88) and kept
NOK/SEK. Amendment 1's table and its declared consequences use all twelve 2008 month-ends (NZD 0.96
kept; NOK/SEK 0.33 dropped), so the runner was aligned to the amendment and rerun. The difference
is one cross-section. The first run gave b −0.0115 (t −3.66) and rule A Base +1.23 bp (t +1.62),
with the same verdict on every criterion.

**Panel slope (R on E, both demeaned, clustered by month; MDE = 2.8 × SE):**

| Slice | b | SE | t | Months | MDE |
|---|---|---|---|---|---|
| 2008-12 to 2024-12 | **−0.0108** | 0.0029 | **−3.70** | 180 | 0.0082 |
| 2008-12 to 2015 | −0.0111 | 0.0043 | −2.58 | 85 | 0.0121 |
| 2016-2024 | −0.0105 | 0.0039 | −2.65 | 95 | 0.0111 |
| 2013-2024 (post-paper) | **−0.0137** | 0.0036 | **−3.78** | 131 | 0.0102 |

10% of relative equity outperformance is followed by about 11 bp of relative currency weakness from
15:00 to 16:00 London on the last UK business day. That is close to Melvin & Prins's −0.0142, and
the post-paper slice is as strong as the paper.

**Placebo.** The slope on each of the five UK business days before the last is −0.0033, −0.0005,
+0.0042, +0.0002 and +0.0010 (k = 1..5). Pooled placebo b is +0.0003; the mean of the five is
+0.0003. Trade day minus pooled placebo: δ = −0.0111, t −3.39. The effect is specific to month-end.

**Trading rules (monthly, bp per USD 100k leg unit, n = 180; DSR at N = 5, with N = 4 in brackets):**

| Rule | Gross | t | Base net | t | DSR | MDE | PESS net | t | Annual SR (PESS) | Cost Base / PESS |
|---|---|---|---|---|---|---|---|---|---|---|
| A (rank, exit 16:00) | +3.02 | +4.32 | +1.10 | +1.57 | 0.65 (0.70) | 1.97 | −2.02 | −2.84 | −0.73 | 1.92 / 5.03 |
| B (rank, exit 15:57) | +1.36 | +2.44 | −0.55 | −0.99 | 0.02 (0.02) | 1.57 | −3.67 | −6.44 | −1.66 | 1.92 / 5.03 |
| C (linear, exit 16:00) | +2.61 | +3.72 | +0.67 | +0.94 | 0.40 (0.45) | 1.99 | −2.49 | −3.44 | −0.89 | 1.94 / 5.10 |

By half, rule A Base net is +1.34 (t +1.27) in 2008-12 to 2015 and +0.88 (t +0.94) in 2016-2024;
PESS is −2.01 / −2.02. Rule A's Base annual Sharpe is 0.40 (skew +1.07, Pearson kurtosis 6.4).
Exiting at 15:57 rather than 16:00 halves the gross (3.02 → 1.36). So about half the move lands
inside the post-2015 five-minute fix window, where a retail order cannot get the fix price.

**Kill criteria:**
1. b < 0 with t ≤ −2 over 2008-12 to 2024-12: **pass** (−0.0108, t −3.70).
2. Trade-day slope more negative than placebo, difference t ≥ 2: **pass** (δ −0.0111, t −3.39).
3. b < 0 in both halves, and t ≤ −2 on 2013-2024: **pass** (−0.0111 / −0.0105; −0.0137 at t −3.78).
4. A, B or C net > 0 under Base and PESS with t ≥ 2: **fail**. The best Base result is A at t +1.57,
   and every rule loses under PESS (t −2.8 to −6.4).
5. DSR ≥ 0.95: **fail** (best 0.65 at N = 5, 0.70 at N = 4).
Tradeability (annual SR ≥ 0.5 under PESS): **fail** (A −0.73).

**Reading.** This is the first result in the repo that clears both its own bars and a placebo: a
conditional, month-end-specific, signed effect, stable across halves and post-paper. Gross, it is
about 3 bp per leg a month, against about 1.9 bp of Base cost and about 5 bp under PESS. It is
**real, not tradeable at retail cost** in this form. The cost that kills it is the per-leg spread on
six legs. NOK and SEK are picked about as often as the others but carry about 40% of rule A's Base
cost (attribution at typical prices, not the run's own). Any follow-up is a new spec with its own trial, for
example fewer, cheaper legs, or an entry earlier than 15:00. Tuning on this result is ruled out. As
the spec says, no USDJPY follow-up is implied (the paper's JPY term was insignificant).

**Trials spent:** EURUSD and GBPUSD 4 → 5; AUDUSD, NZDUSD, USDCAD and USDCHF 3 → 4; USDNOK and
USDSEK 0 → 1. USDJPY is untouched.
