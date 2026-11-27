"""Spec 003: rate-path revision.

    python scripts/rate_path_study.py            # runs the harness check only
    python scripts/rate_path_study.py --data     # adds the real-data regression
    python scripts/rate_path_study.py --follow-ups   # spec 003 *Follow-ups 2026-11-27* (reported only)

Layer-1 test is a PREDICTIVE REGRESSION, not a trade simulation. Trade rules are
in the spec and must not be built until this passes.

Two things this script enforces, both of which cost real power if ignored:

1. HARNESS CHECK FIRST. It builds a series with a known predictive link and
   confirms the regression recovers it, and that a null does NOT pass. During
   calibration a simulator that built the correlation between x_t and y_t, then
   regressed y_{t+1} on x_t, returned power = size in every cell -- an apparent
   null from a harness with no signal in it. Same error class as pairing FRED's
   noon DEXJPUS snapshot with a US close.

2. TEST AND ESTIMATE ARE DIFFERENT REGRESSIONS.
     standardised spec -> correct size (3.7% at rho=0) and high power. USE TO TEST.
     raw spec          -> unbiased rho (recovers 0.030/0.050/0.080 as
                          0.0296/0.0504/0.0816). USE TO SIZE. On real data the sizing
                          regressor is `fixed_notional_signal` (no vol scaling); before
                          2026-11-27 the "raw" column used the vol-scaled signal and was
                          not a fixed-notional Sharpe.
   Dividing both sides by the same vol series introduces a shared divisor that
   inflates the measured correlation 2.2-2.8x. Reading the standardised rho as the
   tradeable correlation turns a Sharpe-0.47 effect into an apparent 1.30 -- the
   difference between "not tradeable" and "clears the bar".

DATA (--data mode). Place these in DATA_DIR:
  dgs2.csv        FRED DGS2            https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2
  jgbcme_all.csv  MOF JGB curve        https://www.mof.go.jp/policy/international_policy/reference/interest_rate/jgbcme_all.csv
USDJPY comes from datasets.load_minute('combined'), as in specs 001/004. Do NOT substitute DEXJPUS.
FRED unreachable? dgs2.csv can be assembled from Treasury's daily par-curve CSV ('2 Yr'),
which is the same series; keep the observation_date,DGS2 layout. MOF's English file has moved to
  https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv
"""
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from usdjpy.config import DATA_DIR, HOLDOUT_START, RESULTS_DIR, SYMBOL  # noqa: E402
from usdjpy.signals import (build_spread, daily_last, ewma_vol, fixed_notional_signal,  # noqa: E402
                            forward_return, implied_sharpe, predictive_regression,
                            rate_path_signal, stale_close, synthetic_check)

pd.set_option("display.width", 150, "display.float_format", "{:.4f}".format)

N_LOOKBACK = 5          # pre-declared, not searched
LAM = 0.94              # pre-declared
HORIZONS = (1, 3, 5, 10)
BONF_T = 2.81           # 4 horizons, Bonferroni at 5%
TRADEABILITY_SR = 0.67  # t=3 hurdle on 20y; below this -> "exists, not tradeable"


def harness_check() -> bool:
    print("=" * 78)
    print("HARNESS CHECK — required by spec 003 before any null is trusted")
    print("=" * 78)
    print(f"{'true rho':>9} {'raw t_hc':>9} {'raw SEr':>8} {'std t_hc':>9} {'std SEr':>8} {'recovers':>9}")
    ok = True
    for rho in (0.0, 0.03, 0.05, 0.08):
        r = synthetic_check(true_rho=rho, seed=11)
        raw, std = r["raw"], r["standardised"]
        print(f"{rho:>9.3f} {raw['t_hc']:>+9.2f} {raw['se_ratio']:>8.2f} "
              f"{std['t_hc']:>+9.2f} {std['se_ratio']:>8.2f} {str(r['passes']):>9}")
        if rho == 0.0 and r["passes"]:
            ok = False
            print("  !! NULL CASE PASSED — the harness has a look-ahead leak. STOP.")
        if rho >= 0.03 and not r["passes"]:
            ok = False
            print(f"  !! failed to recover a true rho of {rho} — harness underpowered or broken")
    print(f"\n  harness {'OK' if ok else 'FAILED'}\n")
    return ok


def load_yields():
    us_p, jp_p = DATA_DIR / "dgs2.csv", DATA_DIR / "jgbcme_all.csv"
    missing = [p.name for p in (us_p, jp_p) if not p.exists()]
    if missing:
        raise SystemExit(f"missing {missing} in {DATA_DIR} — see the docstring for URLs")

    us = pd.read_csv(us_p)
    us.columns = [c.strip().lower() for c in us.columns]
    dc = us.columns[0]
    us[dc] = pd.to_datetime(us[dc])
    us2y = pd.Series(pd.to_numeric(us[us.columns[1]], errors="coerce").values,
                     index=us[dc], name="us2y").dropna()

    raw = jp_p.read_bytes()
    for enc in ("utf-8", "shift_jis", "cp932"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    jp = pd.read_csv(pd.io.common.StringIO(text), skiprows=1)
    jp.columns = [str(c).strip() for c in jp.columns]
    jp[jp.columns[0]] = pd.to_datetime(jp.iloc[:, 0], errors="coerce")  # column assign: pandas 3 str dtype
    col2y = next((c for c in jp.columns if c in ("2", "2.0", "2Y")), None)
    if col2y is None:
        raise SystemExit(f"could not find the 2Y column in jgbcme_all.csv; columns: {list(jp.columns)[:12]}")
    jgb2y = pd.Series(pd.to_numeric(jp[col2y], errors="coerce").values,
                      index=jp.iloc[:, 0], name="jgb2y").dropna()
    return us2y, jgb2y


def daily_prices(source: str = "combined") -> tuple[pd.Series, pd.Series, pd.Series]:
    """Pre-holdout daily mid closes, the stale-close flag (CLAUDE.md timestamp trap 9) and
    the hour (UTC) each close bar printed.

    One decision timestamp per day: 00:00 UTC, matching build_spread's convention. The
    label-D value is the last bar of UTC day D, i.e. ~00:00 UTC D+1 on a complete day, but
    hours earlier on a gappy one, which is what `stale` flags. The main table keeps those
    days as declared; --follow-ups reports what dropping them does.
    """
    from usdjpy.datasets import load_minute
    bars = load_minute(source)
    d = daily_last((bars["bid"] + bars["ask"]) / 2)
    # Business days only: resample("1D") also emits a Sunday stub from the ~3h of
    # Sunday-evening UTC trading, which would make n=5 and h count 6-day weeks.
    d = d[d.index.day_of_week < 5]
    d.index = d.index.tz_localize(None)   # yields are naive dates; tz-aware reindexes to NaN
    stale = stale_close(d["close_hours"])
    # Truncate BEFORE building forward returns: filtering on t alone lets the last
    # h days of 2024 reach into holdout prices at t+h.
    keep = d.index < pd.Timestamp(HOLDOUT_START)
    return d["px"][keep], stale[keep], d["close_hours"][keep]


def signals_for(px: pd.Series):
    """The test signal, the fixed-notional sizing signal, and EWMA vol, on px's index."""
    us2y, jgb2y = load_yields()
    sp = build_spread(us2y, jgb2y)
    sp = sp.reindex(px.index).ffill(limit=3)
    fresh = (sp["us_stale"] <= 3) & (sp["jp_stale"] <= 3)
    rets = np.log(px.dropna()).diff()
    vol = ewma_vol(rets.dropna(), LAM).reindex(px.index).ffill()
    sig = rate_path_signal(sp["spread"], vol, n=N_LOOKBACK).where(fresh)
    sig_fn = fixed_notional_signal(sp["spread"], n=N_LOOKBACK).where(fresh)
    return sig, sig_fn, vol


def regress(px: pd.Series) -> pd.DataFrame:
    """Spec 003's table. TEST: standardised forward return on the vol-scaled signal.
    SIZE: raw forward return on the fixed-notional signal; its rho gives the Sharpe.
    `vsraw_*` is the superseded "raw" column (raw return on the vol-scaled signal), kept in
    the CSV only so the pre-2026-11-27 figures stay reproducible."""
    sig, sig_fn, vol = signals_for(px)
    rows = []
    for h in HORIZONS:
        y_std = forward_return(px, h, vol)
        y_raw = forward_return(px, h)
        std = predictive_regression(sig, y_std, h)
        fn = predictive_regression(sig_fn, y_raw, h)
        vsraw = predictive_regression(sig, y_raw, h)
        sr = implied_sharpe(fn["rho"], h) if np.isfinite(fn["rho"]) else np.nan
        if not np.isfinite(std["t_hc"]):
            v = "insufficient data"
        elif abs(std["t_hc"]) < BONF_T:
            v = "null (kill 1)"
        elif abs(sr) < TRADEABILITY_SR:
            v = "exists, NOT tradeable"
        else:
            v = "SURVIVES -> Layer 2"
        # MDE on rho at 80% power against the pre-declared |t| > BONF_T bar
        # SE(rho) is se_ratio/sqrt(n), not 1/sqrt(n): the HC sandwich is the SE the
        # test uses, so the MDE must come from it or the null looks better powered
        # than it is.
        mde_rho = ((BONF_T + 0.8416) * std["se_ratio"] / np.sqrt(std["n"])
                   if std["n"] else np.nan)
        rows.append({"h": h, **{f"std_{k}": v2 for k, v2 in std.items()},
                     **{f"fn_{k}": v2 for k, v2 in fn.items()},
                     "sharpe_fn": sr,
                     **{f"vsraw_{k}": v2 for k, v2 in vsraw.items()},
                     "sharpe_vsraw": implied_sharpe(vsraw["rho"], h),
                     "mde_rho": mde_rho, "mde_sharpe": mde_rho * np.sqrt(252 / h), "verdict": v})
    return pd.DataFrame(rows)


def t3_bar(df: pd.DataFrame) -> float:
    """The t=3 Sharpe bar 3/sqrt(years), with years = n/252 from the h=1 regression: the
    observations actually used, not the calendar span (the gaps make them differ)."""
    return 3 / np.sqrt(df.loc[df["h"] == 1, "std_n"].iloc[0] / 252)


def print_table(df: pd.DataFrame) -> None:
    print(f"{'h':>3} {'n':>6} {'std rho':>9} {'std t_hc':>9} {'SEr':>6} | "
          f"{'fn rho':>9} {'fn t_hc':>8} {'SR(fn)':>7} | {'MDE rho':>8} {'MDE SR':>7} {'verdict':>22}")
    for r in df.itertuples():
        print(f"{r.h:>3} {r.std_n:>6} {r.std_rho:>+9.4f} {r.std_t_hc:>+9.2f} {r.std_se_ratio:>6.2f} | "
              f"{r.fn_rho:>+9.4f} {r.fn_t_hc:>+8.2f} {r.sharpe_fn:>+7.2f} | "
              f"{r.mde_rho:>8.4f} {r.mde_sharpe:>7.2f} {r.verdict:>22}")


def run_real():
    px, stale, _ = daily_prices("combined")
    sig, _, _ = signals_for(px)
    print("=" * 78)
    print(f"REAL DATA — pre-holdout only ({px.index[0].date()} to {HOLDOUT_START})")
    print(f"  {len(px):,} daily observations, signal non-null on {int(sig.notna().sum()):,}; "
          f"{int(stale.sum())} stale closes kept (see --follow-ups)")
    print("=" * 78)
    df = regress(px)
    print_table(df)
    RESULTS_DIR.mkdir(exist_ok=True)
    df.to_csv(RESULTS_DIR / "003_rate_path_regression.csv", index=False)

    print(f"\n  Bonferroni threshold |t_hc| > {BONF_T} (4 horizons), on the standardised spec")
    print(f"  Tradeability bar: |SR(fn)| >= {TRADEABILITY_SR} as declared; 3/sqrt(years) for this "
          f"sample (n/252 years) is {t3_bar(df):.2f} (spec 003 *Results*)")
    print("  SR(fn): raw forward return on the n-day spread change z-scored WITHOUT vol scaling,")
    print("  i.e. a fixed-notional position. Sign consistency across h is kill criterion 2.")
    print(f"\n  SE ratio note: expect 5-7 on a raw spec if signal vol co-moves with")
    print(f"  FX vol, and ~1 on the STANDARDISED spec. A large ratio on the")
    print(f"  standardised spec means the standardisation failed.")


def run_follow_ups():
    """Spec 003 *Follow-ups 2026-11-27*: reported only; none changes a kill criterion."""
    print("=" * 78)
    print("FOLLOW-UPS (spec 003, 2026-11-27) — reported, not tested; the verdict stands")
    print("=" * 78)
    stale_rows, phase_rows = [], []
    for src in ("combined", "histdata"):
        px, stale, close_h = daily_prices(src)
        for drop in (False, True):
            p = px.where(~stale) if drop else px
            tag = f"{src}, stale closes {'dropped' if drop else 'kept'}"
            df = regress(p)
            print(f"\n--- {tag}: n/252 = {df['std_n'].iloc[0] / 252:.1f} y; t=3 bar {t3_bar(df):.2f}")
            print_table(df)
            df.insert(0, "source", src); df.insert(1, "stale_dropped", drop)
            stale_rows.append(df)
            sig, _, vol = signals_for(p)
            for h in HORIZONS[1:]:
                y = forward_return(p, h, vol)
                for k in range(h):
                    phase_rows.append({"source": src, "stale_dropped": drop, "h": h, "phase": k,
                                       "std_t_hc": predictive_regression(sig, y, h, phase=k)["t_hc"]})
        mt = close_h.index.day_of_week < 4
        print(f"\n  {src}: {int(stale.sum())} stale closes of {len(px):,} days "
              f"(Mon-Thu close before 23:00 UTC or Friday before 19:00); "
              f"Mon-Thu before 12:00 UTC: {int((mt & (close_h < 12)).sum())}, "
              f"before 08:00: {int((mt & (close_h < 8)).sum())}")
    RESULTS_DIR.mkdir(exist_ok=True)
    pd.concat(stale_rows).to_csv(RESULTS_DIR / "003_follow_ups_tables.csv", index=False)
    ph = pd.DataFrame(phase_rows)
    ph.to_csv(RESULTS_DIR / "003_follow_ups_phase.csv", index=False)
    print("\nPhase sensitivity of the standardised t_hc over every block start (phase 0 is the test):")
    summ = ph.groupby(["source", "stale_dropped", "h"])["std_t_hc"].agg(
        phase0=lambda s: s.iloc[0], lo="min", hi="max")
    print(summ.round(2).to_string())
    print(f"\n  largest |t_hc| over every configuration, horizon and phase: "
          f"{max(ph['std_t_hc'].abs().max(), max(d_['std_t_hc'].abs().max() for d_ in stale_rows)):.2f} "
          f"vs the {BONF_T} bar")


if __name__ == "__main__":
    ok = harness_check()
    if not ok:
        raise SystemExit("harness check failed — fix before running on real data")
    if "--data" in sys.argv:
        run_real()
    if "--follow-ups" in sys.argv:
        run_follow_ups()
    if not {"--data", "--follow-ups"} & set(sys.argv):
        print("harness only. re-run with --data once dgs2.csv and jgbcme_all.csv are in place.")
