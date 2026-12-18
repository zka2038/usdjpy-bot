"""Spec 032: month-end equity-hedge rebalancing cross-section.

    python scripts/032_month_end_hedge.py synthetic   # harness gate (null rate, planted recovery)
    python scripts/032_month_end_hedge.py run         # real data; refuses unless the gate passed

Rules as in specs/032 (final text + Amendment 1). Results JSON in results/032_*.json.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from usdjpy import month_end_hedge as meh  # noqa: E402
from usdjpy.config import DATA_DIR  # noqa: E402
from usdjpy.datasets import fix_histdata_dst, histdata_pair_path  # noqa: E402

RESULTS = ROOT / "results"
GATE = RESULTS / "032_synthetic.json"
OUT = RESULTS / "032_results.json"
START, END = dt.date(2008, 12, 1), dt.date(2024, 12, 31)
TICKERS = {"USD": "^GSPC", "EUR": "^STOXX50E", "GBP": "^FTSE", "CAD": "^GSPTSE", "AUD": "^AXJO",
           "NZD": "^NZ50", "CHF": "^SSMI", "NOK": "OBX.OL", "SEK": "^OMX"}
N_TRIALS = 5
COVERAGE_MIN = 0.90


def j(o):
    if isinstance(o, dict):
        return {str(k): j(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [j(v) for v in o]
    if isinstance(o, (np.floating, np.integer, np.bool_)):
        return o.item()
    return o


# ------------------------------------------------------------------------------ synthetic

def synthetic(n: int = 1000):
    out = {}
    designs = {"gauss": {}, "fat_t4_volregime": {"t_df": 4, "month_vol_sd": 0.5}}
    for name, kw in designs.items():
        ts, td, ta = [], [], []
        for seed in range(n):
            E, R, _ = meh.synthetic(b=0.0, seed=seed, **kw)
            pan = meh.panel(E, R)
            ts.append(meh.slope(pan[pan["k"] == 0])["t"])
            td.append(meh.placebo_diff(pan)["t"])
            ra = meh.rule_returns(pan, None, "A", None)["gross"]
            ta.append(ra.mean() / ra.std(ddof=1) * np.sqrt(len(ra)))
        ts, td, ta = map(np.array, (ts, td, ta))
        out[f"null_{name}"] = {"n": n, "slope_t_sd": ts.std(), "slope_share_t_le_-2": (ts <= -2).mean(),
                               "diff_share_t_le_-2": (td <= -2).mean(), "ruleA_share_t_ge_2": (ta >= 2).mean()}
        rec = {}
        for b in (-0.0142, -0.0071):
            hit_s, hit_d, hit_a, bs = 0, 0, 0, []
            m = 200
            for seed in range(m):
                E, R, _ = meh.synthetic(b=b, seed=50_000 + seed, **kw)
                pan = meh.panel(E, R)
                s = meh.slope(pan[pan["k"] == 0])
                bs.append(s["b"])
                hit_s += s["t"] <= -2
                hit_d += meh.placebo_diff(pan)["t"] <= -2
                ra = meh.rule_returns(pan, None, "A", None)["gross"]
                hit_a += ra.mean() / ra.std(ddof=1) * np.sqrt(len(ra)) >= 2
            rec[str(b)] = {"n": m, "b_mean": float(np.mean(bs)), "share_slope_t_le_-2": hit_s / m,
                           "share_diff_t_le_-2": hit_d / m, "share_ruleA_t_ge_2": hit_a / m}
        out[f"planted_{name}"] = rec
    g = out["null_gauss"]
    f = out["null_fat_t4_volregime"]
    p = out["planted_gauss"]["-0.0142"]
    # binomial 99% band around nominal 2.28% at n=1000 is about 1.1%-3.5%
    ok = all(x <= 0.035 for x in (g["slope_share_t_le_-2"], g["diff_share_t_le_-2"],
                                  f["slope_share_t_le_-2"], f["diff_share_t_le_-2"]))
    ok = ok and p["share_slope_t_le_-2"] >= 0.9 and abs(p["b_mean"] + 0.0142) < 0.002
    out["passes"] = bool(ok)
    RESULTS.mkdir(exist_ok=True)
    GATE.write_text(json.dumps(j(out), indent=1))
    print(json.dumps(j(out), indent=1))


# ------------------------------------------------------------------------------ real data

def load_bars(c: str) -> pd.DataFrame:
    pair = meh.PAIRS[c][0]
    b = pd.read_parquet(histdata_pair_path(pair), columns=["close"]).astype("float64")
    b = b[~b.index.duplicated(keep="last")].sort_index()
    return fix_histdata_dst(b)


def run():
    gate = json.loads(GATE.read_text()) if GATE.exists() else {}
    if not gate.get("passes"):
        raise SystemExit("synthetic gate has not passed: run `synthetic` first")
    sched = meh.schedule(START, END)
    closes = {c: pd.read_csv(DATA_DIR / "equity_indices" / f"{t}.csv", parse_dates=["date"])
              .set_index("date")["close"] for c, t in TICKERS.items()}
    E = meh.equity_signal(closes, sched)
    bars = {c: load_bars(c) for c in meh.PAIRS}
    # coverage over every month-end of each calendar year (2008 included in full), as Amendment 1's
    # table was computed; the panel itself starts 2008-12
    d0 = meh.schedule(dt.date(2008, 1, 1), END).query("k == 0")["day"]
    cov = pd.DataFrame({c: meh.coverage(bars[c], d0) for c in meh.PAIRS})
    drop = {c: set(int(y) for y in cov.index[cov[c] < COVERAGE_MIN]) for c in meh.PAIRS}
    print("coverage\n", cov.round(3).to_string(), "\ndropped pair-years", {c: sorted(v) for c, v in drop.items() if v})
    stale = E.isna() & ~E.isna().all(axis=0)
    print("equity stale drops by ccy (all day types):", E.isna().sum().to_dict())

    res = {"coverage": cov.to_dict(), "dropped": {c: sorted(v) for c, v in drop.items()},
           "equity_missing": E.isna().sum().to_dict(),
           "equity_missing_day0": E.xs(0, level="k").isna().sum().to_dict()}
    pans = {}
    for exit_ in ("16:00", "15:57"):
        R, P = meh.fx_returns(bars, sched, exit_hhmm=exit_, drop_years=drop)
        pans[exit_] = (meh.panel(E, R), P)
    pan, P = pans["16:00"]
    p0 = pan[pan["k"] == 0]
    res["panel"] = {"months_day0": int(p0["month"].nunique()), "obs_day0": len(p0),
                    "ccys_per_month": p0.groupby("month").size().value_counts().sort_index().to_dict()}
    yr = p0["month"].dt.year
    res["slope"] = {"full": meh.slope(p0),
                    "2008-12..2015": meh.slope(p0[yr <= 2015]),
                    "2016-2024": meh.slope(p0[yr >= 2016]),
                    "2013-2024": meh.slope(p0[yr >= 2013])}
    res["placebo"] = meh.placebo_diff(pan)
    res["rules"] = {}
    for rule, ex in (("A", "16:00"), ("B", "15:57"), ("C", "16:00")):
        pn, Pr = pans[ex]
        r = {}
        for cname in ("base", "pessimistic"):
            rr = meh.rule_returns(pn, Pr, rule, meh.COSTS[cname])
            r[cname] = meh.series_stats(rr["net"], N_TRIALS)
            r["gross"] = meh.series_stats(rr["gross"], N_TRIALS)
            r[f"cost_mean_{cname}"] = float(rr["cost"].mean())
            yrs = rr.index.year
            r[f"halves_{cname}"] = {"2008-12..2015": meh.series_stats(rr["net"][yrs <= 2015], N_TRIALS),
                                    "2016-2024": meh.series_stats(rr["net"][yrs >= 2016], N_TRIALS)}
        res["rules"][rule] = r
    s, pl = res["slope"], res["placebo"]
    k = {"1": s["full"]["b"] < 0 and s["full"]["t"] <= -2,
         "2": pl["delta"] < 0 and pl["t"] <= -2,
         "3": s["2008-12..2015"]["b"] < 0 and s["2016-2024"]["b"] < 0
              and s["2013-2024"]["b"] < 0 and s["2013-2024"]["t"] <= -2}
    k["4"] = {rl: bool(v["base"]["mean_bp"] > 0 and v["base"]["t"] >= 2 and v["pessimistic"]["mean_bp"] > 0
                       and v["pessimistic"]["t"] >= 2) for rl, v in res["rules"].items()}
    k["5"] = {rl: bool(v["base"]["dsr"] >= 0.95) for rl, v in res["rules"].items()}
    k["tradeable"] = {rl: bool(v["pessimistic"]["sr_annual"] >= 0.5) for rl, v in res["rules"].items()}
    res["criteria"] = k
    OUT.write_text(json.dumps(j(res), indent=1, default=str))
    show(res)


def show(res):
    print("\npanel", res["panel"])
    for kx, v in res["slope"].items():
        print(f"slope {kx:<14} b {v['b']:+.4f}  se {v['se']:.4f}  t {v['t']:+.2f}  months {v['months']}  n {v['n']}  MDE {v.get('mde', np.nan):.4f}")
    pl = res["placebo"]
    print(f"placebo: delta {pl['delta']:+.4f} t {pl['t']:+.2f}; pooled placebo b {pl['b_placebo_pooled']:+.4f}; "
          f"mean placebo b {pl['b_placebo_mean']:+.4f}; per k {({k: round(v, 4) for k, v in pl['per_k'].items()})}")
    for rl, v in res["rules"].items():
        g = v["gross"]
        print(f"rule {rl}: gross {g['mean_bp']:+.2f} bp t {g['t']:+.2f} | "
              f"BASE {v['base']['mean_bp']:+.2f} t {v['base']['t']:+.2f} DSR {v['base']['dsr']:.3f} (N4 {v['base']['dsr_n4']:.3f}) "
              f"MDE {v['base']['mde_bp']:.2f} | PESS {v['pessimistic']['mean_bp']:+.2f} t {v['pessimistic']['t']:+.2f} "
              f"SRann {v['pessimistic']['sr_annual']:+.2f} | cost {v['cost_mean_base']:.2f}/{v['cost_mean_pessimistic']:.2f} n {v['base']['n']}")
    print("criteria", res["criteria"])


if __name__ == "__main__":
    {"synthetic": synthetic, "run": run}[sys.argv[1]]()
