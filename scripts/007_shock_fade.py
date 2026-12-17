"""Spec 007 (no-news 1-minute shock fade) on EURUSD, GBPUSD, AUDUSD: amendment of 2026-12-17.

    python scripts/007_shock_fade.py

Uses the per-pair fix_dst recorded from spec 006's Step 0 in docs/DATA.md (all three: True).
Writes results/007_<pair>_trades_H<h>.csv and results/007_usd_pairs_results.json.
"""
from __future__ import annotations

import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from usdjpy import shock_fade as sf  # noqa: E402
from usdjpy.config import RESULTS_DIR  # noqa: E402
from usdjpy.datasets import fix_histdata_dst, fomc, histdata_pair_path  # noqa: E402

PAIRS = ("eurusd", "gbpusd", "audusd")
FIX_DST = {"eurusd": True, "gbpusd": True, "audusd": True}   # docs/DATA.md, spec 006 Step 0
LOAD_FROM = pd.Timestamp("2014-09-01", tz="UTC")              # 84-day baseline warm-up before 2015


def j(x):
    if isinstance(x, dict):
        return {str(k): j(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [j(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 4)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


def load(pair):
    b = pd.read_parquet(histdata_pair_path(pair), columns=["open", "high", "low", "close"]).astype("float64")
    b = b[~b.index.duplicated(keep="last")].sort_index()
    b = fix_histdata_dst(b) if FIX_DST[pair] else b
    return b[b.index >= LOAD_FROM]


def fmt(s):
    return (f"n {s['n']:>6}  mean {s['mean_bp']:+6.2f} bp  t_day {s['t_day']:+6.2f}  "
            f"(naive {s['t_naive']:+6.2f}, {s['n_days']} days)  MDE@t3 {s['mde_bp_t3']:.2f}")


def main():
    fd = fomc().index
    out, base_primary = {}, {}
    RESULTS_DIR.mkdir(exist_ok=True)
    for pair in PAIRS:
        t0 = time.time()
        bars = load(pair)
        det = sf.detect(bars, pair, fd)
        m = (det.index >= sf.MAIN[0]) & (det.index < sf.MAIN[1])
        n_sh = int((det["shock"] & ~det["excl"] & det["entry_ok"] & m).sum())
        print(f"\n=== {pair.upper()}  shocks (tradeable) 2015-2024: {n_sh}  baseline coverage "
              f"{det.loc[m, 's'].notna().mean():.1%}  [{time.time() - t0:.0f}s]")
        out[pair] = {"tradeable_shocks": n_sh}
        for H in sf.HORIZONS:
            b = sf.trades(bars, det, H, sf.BASE)
            p = sf.trades(bars, det, H, sf.PESSIMISTIC)
            plc = sf.placebo(bars, det, b, H) if H == sf.PRIMARY_H else None
            b.to_csv(RESULTS_DIR / f"007_{pair}_trades_H{H}.csv", index=False)
            ev = sf.evaluate(b, p, plc)
            out[pair][f"H{H}"] = ev
            if H == sf.PRIMARY_H:
                base_primary[pair] = b
            print(f" H={H:<3} BASE  {fmt(ev['base'])}   gross {ev['gross']['mean_bp']:+.2f}  "
                  f"stops {ev['stop_share']:.0%}  {ev['trades_per_year']:.0f}/yr")
            print(f"        PESS  {fmt(ev['pessimistic'])}")
            for k, v in ev["halves"].items():
                print(f"        {k}  {fmt(v)}")
            for k, v in ev["sides"].items():
                print(f"        {k:<22} {fmt(v)}")
            print(f"        trimmed top 1%: {fmt(ev['trimmed_top1pct'])}   break-even spread "
                  f"{ev['break_even_spread_pips']:+.2f} pips")
            if "placebo" in ev:
                pl = ev["placebo"]
                print(f"        placebo gross {pl['mean_placebo_gross_bp']:+.2f} bp (coverage {pl['coverage']:.0%}); "
                      f"diff {fmt(pl['diff'])}")
            tag = "PRIMARY" if H == sf.PRIMARY_H else "(reported; cannot rescue)"
            print(f"        -> {'PASS' if ev['passes'] else 'REJECT: ' + '; '.join(ev['reasons'])}  {tag}")
    pooled = sf.evaluate_pooled(base_primary)
    n_pass = sum(out[p][f"H{sf.PRIMARY_H}"]["passes"] for p in PAIRS)
    nxt = (f"PROPOSE a USDJPY run to Haru (not run): {n_pass}/3 pass" if n_pass >= 2
           else f"REJECT spec 007 on USD pairs; USDJPY not proposed: {n_pass}/3 pass")
    print(f"\nPOOLED H={sf.PRIMARY_H} (reported only): {fmt(pooled)}")
    print(f"NEXT STEP (pre-declared): {nxt}")
    (RESULTS_DIR / "007_usd_pairs_results.json").write_text(
        json.dumps(j({"pairs": out, "pooled_primary": pooled, "next_step": nxt}), indent=1, default=str))


if __name__ == "__main__":
    main()
