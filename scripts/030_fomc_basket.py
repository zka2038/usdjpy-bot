"""Spec 030: FOMC-day short-USD basket on six USD pairs (pre-registered 2026-12-17).

    python scripts/030_fomc_basket.py step0   # statement-time clock check, unsigned returns only
    python scripts/030_fomc_basket.py run     # refuses unless step0 passed (>= 70% in every regime)
"""
from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from usdjpy import fomc_basket as fb  # noqa: E402
from usdjpy.config import RESULTS_DIR  # noqa: E402
from usdjpy.datasets import fix_histdata_dst, fomc, histdata_pair_path  # noqa: E402

PAIRS = tuple(fb.SHORT_USD)                       # fix_dst=True for all six (docs/DATA.md)
STEP0 = RESULTS_DIR / "030_step0.json"


def load():
    out = {}
    for p in PAIRS:
        b = pd.read_parquet(histdata_pair_path(p), columns=["open", "high", "low", "close"]).astype("float64")
        out[p] = fix_histdata_dst(b[~b.index.duplicated(keep="last")].sort_index())
    return out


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


def step0():
    ev = fb.events(fomc())
    cc = fb.clock_check(load(), ev)
    tab = cc.groupby("S")["hit"].agg(["mean", "size"])
    print(tab.to_string())
    print(cc.groupby(["S", "pair"])["hit"].mean().unstack().round(2).to_string())
    ok = bool((tab["mean"] >= 0.70).all())
    print("STEP 0", "PASS" if ok else "FAIL: stop and report")
    RESULTS_DIR.mkdir(exist_ok=True)
    STEP0.write_text(json.dumps({"by_regime": j(tab.reset_index().to_dict(orient="records")), "pass": ok}, indent=1))


def f(s):
    return f"n {s['n']:>4} mean {s['mean_bp']:+7.2f} bp  t {s['t']:+5.2f}  sd {s['sd_bp']:6.1f}  MDE {s['mde_bp']:5.2f}"


def run():
    if not STEP0.exists() or not json.loads(STEP0.read_text())["pass"]:
        raise SystemExit("Step 0 has not passed: run step0 first.")
    bars = load()
    fm = fomc()
    ev = fb.events(fm)
    s_of = lambda d: ev.loc[d, "statement_time_et"]  # noqa: E731
    t = fb.day_returns(bars, ev.index, s_of, fb.BASE, fb.SKIM_BP["base"])
    tp = fb.day_returns(bars, ev.index, s_of, fb.PESSIMISTIC, fb.SKIM_BP["pessimistic"])
    c = fb.day_returns(bars, fb.control_days(fm), fb.control_s, fb.BASE, fb.SKIM_BP["base"])
    t.to_csv(RESULTS_DIR / "030_events_base.csv", index=False)
    res = {}
    for v in ("A", "B", "C"):
        e = fb.evaluate(t, tp, c, v, t_bar=3.0 if v == "C" else 2.0)
        res[v] = e
        vc = e.get("vs_control", {})
        print(f"\nVariant {v}{' (primary)' if v == 'A' else ''}")
        print(f"  BASE  {f(e['base'])}   gross {e['gross']['mean_bp']:+.2f}")
        print(f"  PESS  {f(e['pessimistic'])}   annual Sharpe (PESS) {e['annual_sharpe_pess']:+.2f}")
        print(f"  control gross {e['control_gross']['mean_bp']:+.2f} (n {e['control_gross']['n']}); "
              f"FOMC - matched control {vc.get('diff', np.nan):+.2f} bp, t {vc.get('t', np.nan):+.2f}")
        for k, s in e["halves"].items():
            print(f"  {k}  {f(s)}")
        print(f"  2011-2024 {f(e['post_paper'])}")
        d = e.get("dsr", {})
        print(f"  DSR {d.get('dsr', np.nan):.3f} at N={fb.N_TRIALS} (SR/event {d.get('sr', np.nan):+.3f})")
        print(f"  -> {'PASS' if e['passes'] else 'REJECT: ' + '; '.join(e['reasons'])}"
              + ("  TRADEABLE" if e["tradeable"] else ""))
    # diagnostics only
    diag = {}
    for p in PAIRS:
        tt = fb.day_returns({p: bars[p]}, ev.index, s_of, fb.BASE, fb.SKIM_BP["base"])
        diag[p] = fb._stats(tt[tt["variant"] == "A"]["net_bp"])
    an = fb.day_returns({k: bars[k] for k in ("audusd", "nzdusd")}, ev.index, s_of, fb.BASE, fb.SKIM_BP["base"])
    diag["aud_nzd"] = fb._stats(an[an["variant"] == "A"]["net_bp"])
    ta = t[t["variant"] == "A"].set_index("day")
    sep = ev["sep"].reindex(ta.index).fillna(0) == 1
    diag["sep_meetings"], diag["non_sep"] = fb._stats(ta["net_bp"][sep]), fb._stats(ta["net_bp"][~sep])
    print("\nDiagnostics (variant A, no decision):")
    for k, s in diag.items():
        print(f"  {k:<13} {f(s)}")
    res["diagnostics"] = diag
    (RESULTS_DIR / "030_results.json").write_text(json.dumps(j(res), indent=1, default=str))


if __name__ == "__main__":
    {"step0": step0, "run": run}[sys.argv[1]]()
