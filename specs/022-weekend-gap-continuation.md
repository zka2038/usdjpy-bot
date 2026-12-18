# Spec 022: Weekend-gap continuation through the Asian session

**Author:** Claude (for Haru) · **Date:** 2026-12-17 · **Status:** rejected on NZDUSD, USDCAD, USDCHF (2026-12-17)

## Hypothesis
After the largest weekend gaps, the information that moved price over the weekend keeps being
absorbed as Asian and then European liquidity arrives, so the gap continues for the first session
rather than reversing (the opposite of spec 006).

## Evidence
- **Observation only:** in spec 006's 2026-12-17 run, exit A (entry Mon 08:00 JST, exit 16:00 JST)
  of the *contrarian* trade was negative on EURUSD, GBPUSD and AUDUSD, pooled −10.97 bp, clustered t
  −3.31 (2015-2024). That sample is now spent for this idea: it generated the hypothesis and cannot
  test it.
- Literature points both ways: Dao et al. (spec 006) report reversal by the US close on daily data;
  continuation within the first session is consistent with slow incorporation of weekend news.

## Rules (exact, no discretion)
Spec 006's amended rules exactly (F, O, g, 5%/95% past-only tails over 260 weekends, entry Sun 23:00
UTC), but trade **with** the gap, exit A only (Mon 07:00 UTC). Bid, explicit costs as spec 006.

## Sample (trial accounting)
Must be data not used in spec 006's decision: fresh pairs (NZDUSD, USDCAD, USDCHF, 2015-2024) or
EURUSD/GBPUSD/AUDUSD 2007-2014 (never examined in that run; but a third spec on those pairs' count).
Not USDJPY without Haru's approval.

## Kill criteria (decided BEFORE testing)
Exploratory (sign chosen after seeing data elsewhere): t >= 3 pooled clustered by Monday, positive
under PESSIMISTIC, same sign in both halves of the sample.

## Parameters
None new (all from spec 006).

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

**Rules.** Spec 006's amended machinery unchanged (`weekend_gap.weekends`, `add_signals`: F, O, g,
5% / 95% past-only tails of the previous 260 valid weekends from 2010, >= 52 needed), entry Sun 23:00
UTC, **exit A only** (Mon 07:00 UTC), but the side is **with** the gap (up gap -> long, down gap ->
short): the negative of spec 006's trade.

**Kill criteria** (exploratory, sign chosen from another sample): the decision is on the **pooled**
trades of the three pairs, clustered by Monday (`stats.clustered_t`): reject if pooled mean net <= 0
under Base or clustered t < 3; different sign in the halves; mean net <= 0 under PESSIMISTIC.
Per pair reported. **Next (decided now):** a pass leads only to a proposal to Haru (USDJPY would be
counted), nothing traded.

## Results

### 2026-12-17: NZDUSD, USDCAD, USDCHF (as pre-registered) — **REJECTED**

`results/022_<pair>.csv`, `results/020_022_results.json`. Exit A, with the gap.

| | n | Net Base | t | Halves 2015-19 / 2020-24 |
|---|---|---|---|---|
| NZDUSD | 38 | +0.39 | +0.07 | +8.04 / −5.80 |
| USDCAD | 45 | −1.60 | −0.49 | −0.16 / −4.21 |
| USDCHF | 56 | −2.13 | −0.61 | +1.74 / −5.03 |
| **Pooled** (102 Mondays) | 139 | −1.27 | −0.61 clustered | +2.48 / −5.07; PESS −3.90; MDE 6.5 |

Rejected on every criterion. The pooled MDE (6.5 bp) is below the ~11 bp continuation seen in spec
006's exit A on EUR/GBP/AUD, so that observation **did not replicate** on fresh pairs: read it as noise
in the sample that suggested it.
