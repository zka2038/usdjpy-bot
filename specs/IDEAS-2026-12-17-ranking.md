# Strategy ideas: what to test first on the fresh pairs (2026-12-17)

**Author:** Claude, strategy-ideas thread (for Haru). A proposal for the backtesting thread, which
owns specs 001-022, the trial ledger and every run. Nothing here has been run, and no price data was
looked at.

## The constraint every idea has to clear
- Intraday or one night at most: spot financing is about 0.88 pips (USDJPY) or about 0.55 bp (USD
  pairs) per night, and nothing this repo has found exceeds 2.3 pips.
- Per-trade effect well above a round trip of about 1-1.5 bp. Effects of about 2 bp (020, 021) are
  cost-bound, and 007 died exactly there (gross ≈ −0.3 bp, net −1.6 to −2.5 bp).
- A fresh sample: NZDUSD, USDCAD and USDCHF start at N = 0; EURUSD, GBPUSD and AUDUSD are at N = 2;
  USDJPY has about five specs of headroom left for spec 004.

## Ranking
| Rank | Spec | Why here | Per-trade effect vs cost | Prior |
|---|---|---|---|---|
| 1 | **030 FOMC-day dollar short** (new) | Largest published per-event effect in the queue, about ten times cost; a dollar effect, so a six-pair basket buys power | 9-17 bp vs ~1.5 bp, plus ~0.55 bp financing | Published (JF 2017), confirmatory; risk is post-2010 decay |
| 2 | **021 local-hours depreciation** | Also a rival explanation for spec 004, so it pays twice | ~2-3 bp per session vs ~1.5 bp | Published (JMCB 2013) |
| 3 | 020 fix V-reversal | Cost-bound. An unreviewed public replication (EURUSD 2021-2026, [repo](https://github.com/talalmalikllc-debug/market-anomaly-replications)) found gross −0.43 / +0.04 pips a day at the ECB / London fix and no year with abs(t) > 1.4. Weak evidence, but it points the same way as the cost arithmetic | ~2 bp vs ~1.5 bp | Published, but fragile after costs |
| 4 | 022 weekend-gap continuation | Born from an observation in 006's data, so exploratory (t ≥ 3); ~50 events a pair per decade | large per event, few events | Own observation only |

**Recommendation:** run 030 and 021 first, and stop there for this round. Each spec run on NZDUSD,
USDCAD or USDCHF raises the Deflated Sharpe hurdle for every later result on that pair, so running
all four would make even a true 030 result harder to accept. 020 and 022 wait until 030 and 021 have
results.

## Suggested amendments to existing specs (the backtesting thread's call)
- **021: a home-holiday check, declared before the run.** If the effect is home-hours order flow, it
  should vanish on days when the home market is shut and the others are open (UK bank holidays for
  GBP, Canadian holidays for CAD, Swiss holidays for CHF). 021 already skips those days. Reporting the
  same window on them as a separate diagnostic, without trading it, tests the mechanism and costs no
  extra trial.
- **020: a Tokyo-fix leg on non-yen pairs.** 020 left out the Tokyo leg because on USDJPY it would
  count against spec 004's sample. On AUDUSD or NZDUSD it does not, and Krohn-Mueller-Whelan's
  largest per-currency swing is AUD pre-Tokyo (−7.7% a year). Swapping it in for leg P keeps 020 at
  three variants. It overlaps spec 019's dollar leg only on Gotobi days.

## Considered and not written (with reasons)
- **Small-bank decision-day drift (RBA, RBNZ, BoC, SNB):** Mueller et al. find no announcement-day
  effect outside the FOMC and BoJ. No evidence to build on.
- **Oil→CAD and gold→AUD intraday lead-lag (HistData has WTI and XAU minute bars):** Ferraro, Rogoff &
  Rossi ([NBER w17998](https://www.nber.org/papers/w17998)) find the lagged daily link
  "ephemeral". At minute horizons it is a latency race. A low prior, and it would spend a fresh pair's
  first trial.
- **Carry held only in US hours** (Krohn-Mueller-Whelan: about 75% of carry is earned intraday):
  about 1.3 bp a day gross against a daily round trip on four or more pairs. Dead on cost, as the
  authors say themselves.
- **Quarter-end dollar funding squeeze in spot:** about 72 quarter-ends in 2007-2024 and no measured
  spot effect to size against. Too little power to be worth a trial.
- **BoJ-day yen premium** (Mueller et al.: 18.16 bp on BoJ days, 1998-2010): yen-specific, so it would
  spend one of USDJPY's ~5 remaining trials. Already in spec 018 as N3. Worth Haru's attention only as
  a deliberate USDJPY spend.

## More fresh samples, if the first round passes
HistData also has USDNOK, USDSEK, EURGBP, EURCHF and AUDNZD free. NOK and SEK are G10 dollar pairs
(in both papers above) and would widen 030's basket at N = 0. The non-USD crosses fit 021 better than
030.
