# Queue review after the 2026-12-17 round (2026-12-18)

**Author:** Claude, strategy-ideas thread (for Haru). A proposal for the backtesting thread, which
owns the ledger and every run. No data was looked at for this note.

## What the round says
Six specs were rejected in one day: 006, 007, 010, 020, 021 and 022. 030 stopped at Step 0. Every
rejected idea was an **unconditional time-of-day or calendar pattern of about 2 bp**, and on
2015-2024 bars each came back with a gross effect near zero. So on HistData-era majors the published
intraday patterns are gone or were never larger than the spread. Two consequences for the queue:
- **Drop every-day pattern ideas whose published size is ≤ 3 bp.** The Base cost (1-pip spread) needs
  about 1.5 bp gross just to break even, and none of them showed even that.
- **Prefer conditional rules**, where a signal known in advance sets the direction, on flows that
  are documented in order-flow data, and **pool across pairs** for power.

## Recommendations, in order
| # | Spec | Recommendation | Why |
|---|---|---|---|
| 1 | **032 month-end hedge rebalancing, cross-section** (new) | **Run next** | Conditional, a forced flow at a known time, about 5 bp per leg expected against about 1.5 bp cost, and expected t ≈ 7 at the paper's size (a null would be informative). Needs USDNOK/USDSEK HistData and nine daily equity indices |
| 2 | **019 yen/dollar split** (no trade) | **Fetch EURJPY/GBPJPY/AUDJPY; run Steps 0-1** (free); Stage 2 is Haru's decision | The most useful study left for spec 004, the project's only surviving effect. Its fetch was gated on the Dukascopy stage 3, which Haru has since called abandoned. Steps 0-1 spend no trial; Stage 2 spends USDJPY's 6th |
| 3 | 008 NFP/CPI post-jump continuation | Second trading candidate; run on USDNOK/USDSEK (or pooled) after 032 | Conditional on the release's own jump, with large per-event moves. Exploratory (t ≥ 3) and the literature leans against it (fast absorption). Needs the BLS release calendar |
| — | **031 Tokyo-fix on AUD/NZD** | **Drop** | Same paper and mechanism as 020, which was gross ≈ 0 at every fix (MDE 0.7 bp). It would cost AUD's and NZD's 4th trial for an expected null |
| — | 030 FOMC-day short | Dropped (Haru, 2026-12-18) | Step 0 failed as declared |
| — | 015 (USDJPY version) | Hold; superseded for discovery by 032 | Only worth a USDJPY trial if 032 passes, and the paper's JPY term was insignificant |
| — | 011 Treasury auction cycle | Park | Its own author expects a null; low single-digit pips; it would spend a USDJPY trial |
| — | 009 BoJ press-conference reversal | Park | Self-described weakest; yen-only, so USDJPY trial; ~40-60 events |
| — | 012, 013, 014, 016 | Park (as triaged) | Multi-day spot holds pay financing past any effect; tiny samples (013); they need an MJY cost and roll model first |
| — | 017 risk overlays | Park | Nothing to overlay until a strategy passes |
| — | 018 expected-null battery | Do not run | As triaged |

## Considered and not written this time
- **Norges Bank's monthly FX-conversion announcement (EURNOK).** At 10:00 on the last business day,
  Norges Bank announces next month's daily NOK purchases or sales for the government
  ([FAQ](https://norges-bank.no/en/topics/liquidity-and-markets/Faq-foreign-exchange-transactions)).
  A known flow, but it is priced at the announcement. A post-announcement drift test has about 140
  events and an MDE of about 12 bp. No study supports it. Low prior.
- Earlier list (`IDEAS-2026-12-17-ranking.md`): small-bank decision drift, oil/gold lead-lag,
  US-hours carry, quarter-end squeeze, BoJ-day premium. Still not recommended.
