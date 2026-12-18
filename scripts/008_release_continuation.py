"""Spec 008 (US release post-jump continuation) on EURUSD and GBPUSD: amendment of 2026-12-18.

    python scripts/008_release_continuation.py

Runs Step 0 (clock check, coverage) first and stops if it fails; then the two rules (exits A, B).
Uses fix_dst=True for both pairs (spec 006 Step 0, docs/DATA.md). Writes
results/008_<pair>_events.csv and results/008_usd_pairs_results.json.
"""
from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from usdjpy import release_continuation as rc  # noqa: E402
from usdjpy.config import HOLDOUT_START, RESULTS_DIR  # noqa: E402
from usdjpy.datasets import fix_histdata_dst, fomc, histdata_pair_path, us_releases  # noqa: E402

PAIRS = ("eurusd", "gbpusd")
FIX_DST = {"eurusd": True, "gbpusd": True}      # docs/DATA.md, spec 006 Step 0
RULES = ("A", "B")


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
    return b[b.index < pd.Timestamp(HOLDOUT_START, tz="UTC")]


def fmt(e):
    b = e["base"]
    return (f"n {b['n']:4}  net B/P/x3 {b['mean']:+7.2f} {e['pess']['mean']:+7.2f} {e['x3']['mean']:+7.2f}  "
            f"t {b['t']:+5.2f}  halves {e['2015-2019']['mean']:+6.2f}/{e['2020-2024']['mean']:+6.2f}  "
            f"22+ {e['2022+']['mean']:+6.2f}  non-signal {e['non_signal']['mean']:+6.2f}  MDE {b['mde']:.1f}  "
            f"{'PASS' if e['passes'] else 'reject ' + ','.join(r[:1] for r in e['reasons'])}")


def main():
    RESULTS_DIR.mkdir(exist_ok=True)
    cal = us_releases()
    fd = fomc().index
    res = {"pairs": {}, "step0": {}}
    evs = {}
    for pair in PAIRS:
        bars = load(pair)
        cc = rc.clock_check(bars, cal)
        ev = rc.events(bars, cal, fd)
        cov = rc.coverage(ev)
        res["step0"][pair] = {"clock": cc, "coverage": cov}
        print(f"{pair} step0: clock 08:30-08:34 share {cc['share_0830_0834']:.3f}, hour-off {cc['share_hour_off']:.3f} "
              f"ok={cc['ok']}; missing {cov['missing_share']:.3f} ok={cov['ok']}")
        if not cc["ok"]:
            (RESULTS_DIR / "008_usd_pairs_results.json").write_text(json.dumps(j(res), indent=1, default=str))
            sys.exit(f"STOP: Step 0 clock check failed on {pair}: {cc}")
        ev.to_csv(RESULTS_DIR / f"008_{pair}_events.csv", index=False)
        evs[pair] = ev
        res["pairs"][pair] = {"excluded": not cov["ok"], "diagnostic": rc.diagnostic(ev)}
        for r in RULES:
            e = rc.evaluate(ev, r)
            res["pairs"][pair][r] = e
            print(f"  {pair} exit {r}: {fmt(e)}")
    pooled_ev = pd.concat([e.assign(pair=p) for p, e in evs.items()], ignore_index=True)
    res["pooled"] = {r: rc.evaluate(pooled_ev, r) for r in RULES}
    for r in RULES:
        print(f"  POOLED exit {r}: {fmt(res['pooled'][r])}")
    counted = [p for p in PAIRS if not res["pairs"][p]["excluded"]]
    nxt = {}
    for r in RULES:
        both = all(res["pairs"][p][r]["passes"] for p in counted) and len(counted) == 2
        pooled = res["pooled"][r]["passes"]
        nxt[r] = ("PROPOSE a USDJPY run to Haru (not run)" if both or pooled else "REJECT on USD pairs") + \
            f": both pairs pass={both}, pooled pass={pooled}"
    res["next_step"] = nxt
    print(nxt)
    (RESULTS_DIR / "008_usd_pairs_results.json").write_text(json.dumps(j(res), indent=1, default=str))


if __name__ == "__main__":
    main()
