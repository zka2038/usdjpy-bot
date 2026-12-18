"""Spec 033: BoJ-day yen premium (pre-registered 2026-12-18). python scripts/033_boj_day.py"""
from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from usdjpy import boj_day as bd  # noqa: E402
from usdjpy.config import RESULTS_DIR  # noqa: E402
from usdjpy.datasets import boj, interventions, load_histdata_bid, load_minute  # noqa: E402


def f(s):
    return f"n {s['n']:>4} mean {s['mean_bp']:+7.2f} bp  t {s['t']:+5.2f}  sd {s['sd_bp']:6.1f}  MDE {s['mde_bp']:5.2f}"


def j(x):
    if isinstance(x, dict):
        return {str(k): j(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [j(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 4)
    if isinstance(x, (np.integer, np.bool_)):
        return x.item()
    return x


def main():
    uj = load_minute("combined")
    bars = {"usdjpy": pd.DataFrame({"close": uj["bid"].astype("float64")})}
    for p in ("eurjpy", "gbpjpy", "audjpy"):
        s = load_histdata_bid(p, fix_dst=True)
        bars[p] = pd.DataFrame({"close": s})
    B = boj()
    mof = interventions().index.unique()
    ev, cd = bd.events(B, mof), bd.control_days(B, mof)
    print(f"events {len(ev)} ({ev.min().date()}..{ev.max().date()}), control days {len(cd)}")
    t = bd.day_returns(bars, ev, bd.BASE, bd.SKIM_BP["base"])
    tp = bd.day_returns(bars, ev, bd.PESSIMISTIC, bd.SKIM_BP["pessimistic"])
    c = bd.day_returns(bars, cd, bd.BASE, bd.SKIM_BP["base"])
    t.to_csv(RESULTS_DIR / "033_events_base.csv", index=False)
    print("legs per event (A):", t[t.variant == "A"]["legs"].value_counts().to_dict())
    res = {}
    for v in ("A", "B", "C"):
        e = bd.evaluate(t, tp, c, v, t_bar=3.0 if v == "C" else 2.0)
        res[v] = e
        vc = e.get("vs_control", {})
        print(f"\nVariant {v}{' (primary)' if v == 'A' else ''}")
        print(f"  BASE  {f(e['base'])}   gross {e['gross']['mean_bp']:+.2f}")
        print(f"  PESS  {f(e['pessimistic'])}   annual Sharpe (PESS) {e['annual_sharpe_pess']:+.2f}")
        print(f"  control gross {e['control_gross']['mean_bp']:+.2f} (n {e['control_gross']['n']}); "
              f"BoJ - matched control {vc.get('diff', np.nan):+.2f} bp, SE {vc.get('se', np.nan):.2f}, "
              f"t {vc.get('t', np.nan):+.2f}")
        for k, s in e["halves"].items():
            print(f"  {k}  {f(s)}")
        print(f"  2011-2024 {f(e['post_paper'])}")
        d = e.get("dsr", {})
        print(f"  DSR {d.get('dsr', np.nan):.3f} at N={bd.N_TRIALS}")
        print(f"  -> {'PASS' if e['passes'] else 'REJECT: ' + '; '.join(e['reasons'])}"
              + ("  TRADEABLE" if e["tradeable"] else ""))
    (RESULTS_DIR / "033_results.json").write_text(json.dumps(j(res), indent=1, default=str))


if __name__ == "__main__":
    main()
