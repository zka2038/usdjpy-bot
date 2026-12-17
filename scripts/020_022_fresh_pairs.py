"""Specs 020, 021, 022 on NZDUSD, USDCAD, USDCHF (amendments of 2026-12-17).

    python scripts/020_022_fresh_pairs.py step0
        Clock and coverage per pair (spec 006 Step 0 machinery); writes results/020_022_step0.json.
    python scripts/020_022_fresh_pairs.py run --fix-dst nzdusd=1,usdcad=1,usdchf=1
        The three pre-registered tests. --fix-dst has no default (decided from step0).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from usdjpy import session_trades as st  # noqa: E402
from usdjpy import weekend_gap as wg  # noqa: E402
from usdjpy.config import RESULTS_DIR  # noqa: E402
from usdjpy.datasets import fix_histdata_dst, histdata_pair_path  # noqa: E402

PAIRS = ("nzdusd", "usdcad", "usdchf")
STEP0 = RESULTS_DIR / "020_022_step0.json"
SHORT_USD = {"nzdusd": +1, "usdcad": -1, "usdchf": -1}     # side that is short USD
LEGS_020 = {"L": ("Europe/London", "16:00", "17:00", +1), "E": ("Europe/Berlin", "14:15", "15:15", +1),
            "P": ("Europe/London", "15:00", "15:59", -1)}  # +1 = short USD, -1 = long USD
WIN_021 = {"nzdusd": ("Pacific/Auckland", "12:00", "17:00", -1), "usdcad": ("America/Toronto", "08:00", "16:55", +1),
           "usdchf": ("Europe/Zurich", "08:00", "17:00", +1)}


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


def load(pair, fix):
    b = pd.read_parquet(histdata_pair_path(pair), columns=["open", "high", "low", "close"]).astype("float64")
    b = b[~b.index.duplicated(keep="last")].sort_index()
    return fix_histdata_dst(b) if fix else b


def step0():
    out = {}
    for pair in PAIRS:
        bars = load(pair, False)
        wk = wg.weekends(bars)
        table = wg.clock_check(bars.index)
        v = wg.clock_verdict(table)
        main = wk[(wk.index >= wg.MAIN[0]) & (wk.index <= wg.MAIN[1])]
        lost_wk = 1 - main["valid"].mean()
        days = pd.DatetimeIndex(bars.index[(bars.index >= "2015-01-01") & (bars.index < "2025-01-01")]
                                .tz_convert("UTC").normalize().unique())
        wd = pd.bdate_range("2015-01-01", "2024-12-31", tz="UTC")
        lost_days = 1 - wd.isin(days).mean()
        print(f"\n=== {pair.upper()} {bars.index[0]} .. {bars.index[-1]} ({len(bars):,} bars)")
        print(wg.coverage(wk).to_string())
        print(table.to_string(index=False))
        print(f"verdict {v}\n2015-2024 weekends lost {lost_wk:.1%}; weekdays with no bar {lost_days:.1%}")
        if v["suggest_fix_dst"]:
            v2 = wg.clock_verdict(wg.clock_check(load(pair, True).index))
            print(f"after fix_dst: {v2}")
            v["after_fix"] = v2
        out[pair] = {"bars": len(bars), "clock": j(table.to_dict(orient="records")), "verdict": j(v),
                     "weekends_lost": float(lost_wk), "weekdays_lost": float(lost_days),
                     "excluded": bool(max(lost_wk, lost_days) > 0.10)}
    RESULTS_DIR.mkdir(exist_ok=True)
    STEP0.write_text(json.dumps(j(out), indent=1))


def f(s):
    return (f"n {s['n']:>5} mean {s['mean_bp']:+7.2f} bp  t {s['t']:+5.2f}  sd {s['sd_bp']:6.1f}  "
            f"MDE {s['mde_bp']:5.2f}")


def show(name, ev):
    print(f"  {name:<10} BASE {f(ev['base'])}  gross {ev['gross']['mean_bp']:+.2f}")
    print(f"  {'':<10} PESS {f(ev['pessimistic'])}")
    for k, v in ev["halves"].items():
        print(f"  {'':<10} {k} {f(v)}")
    if "month_end" in ev:
        print(f"  {'':<10} month-end {f(ev['month_end'])}  missing {ev['missing']}")
    print(f"  {'':<10} -> {'PASS' if ev['passes'] else 'REJECT: ' + '; '.join(ev['reasons'])}")


def run(fix):
    s0 = json.loads(STEP0.read_text())
    res = {"020": {}, "021": {}, "022": {}}
    b020 = {k: {} for k in LEGS_020}
    b021, t022b, t022p = {}, {}, {}
    for pair in PAIRS:
        bars = load(pair, fix[pair])
        excl = s0[pair]["excluded"]
        print(f"\n=== {pair.upper()} fix_dst={fix[pair]}" + ("  [EXCLUDED by Step 0]" if excl else ""))
        print(" spec 020")
        for leg, (tz, a, b, s) in LEGS_020.items():
            side = s * SHORT_USD[pair]
            tb = st.window_trades(bars, tz, a, b, side)
            tp = st.window_trades(bars, tz, a, b, side, costs=wg.PESSIMISTIC)
            ev = st.evaluate(tb, tp)
            res["020"].setdefault(pair, {})[leg] = dict(ev, excluded=excl)
            b020[leg][pair] = tb
            tb.to_csv(RESULTS_DIR / f"020_{pair}_{leg}.csv", index=False)
            show(f"leg {leg}" + (" (prim)" if leg == "L" else ""), ev)
        print(" spec 021")
        tz, a, b, side = WIN_021[pair]
        tb = st.window_trades(bars, tz, a, b, side)
        tp = st.window_trades(bars, tz, a, b, side, costs=wg.PESSIMISTIC)
        ev = st.evaluate(tb, tp)
        res["021"][pair] = dict(ev, excluded=excl)
        b021[pair] = tb
        tb.to_csv(RESULTS_DIR / f"021_{pair}.csv", index=False)
        show("session", ev)
        import holidays
        hol = {"nzdusd": holidays.NZ(years=range(2015, 2025)),
               "usdcad": holidays.CA(subdiv="ON", years=range(2015, 2025)),
               "usdchf": holidays.CH(subdiv="ZH", years=range(2015, 2025))}[pair]
        is_hol = np.array([d in hol for d in pd.DatetimeIndex(tb["date"]).date], bool)
        ok = tb[(tb["status"] == "ok").to_numpy() & is_hol]
        hd = {"gross": st.stats(ok["gross_bp"]), "net": st.stats(ok["net_bp"])}
        res["021"][pair]["home_holiday_diagnostic"] = hd
        print(f"  holiday    gross {f(hd['gross'])}   (home market shut; report only)")
        wk = wg.add_signals(wg.weekends(bars))
        wk["side"] = -wk["side"]                                   # with the gap
        tb, tp = wg.trades(bars, wk, wg.BASE), wg.trades(bars, wk, wg.PESSIMISTIC)
        t022b[pair], t022p[pair] = tb, tp
        tb.to_csv(RESULTS_DIR / f"022_{pair}.csv", index=False)
        e = wg.evaluate(tb, tp, "A")
        res["022"][pair] = e
        print(f" spec 022 (per pair, exit A): mean {e['base']['mean_bp']:+.2f} bp t {e['base']['t']:+.2f} n {e['base']['n']} halves {e['halves']['2015-2019']['mean_bp']:+.2f}/{e['halves']['2020-2024']['mean_bp']:+.2f}")
    print("\n=== decisions")
    for leg in LEGS_020:
        p = st.pooled({k: v for k, v in b020[leg].items()})
        res["020"].setdefault("pooled", {})[leg] = p
        print(f"020 leg {leg} pooled: mean {p['mean']:+.2f} bp, t clustered {p['t_clustered']:+.2f} (n {p['n']})")
    n020 = sum(res["020"][p]["L"]["passes"] for p in PAIRS if not res["020"][p]["L"]["excluded"])
    res["020"]["next"] = (f"PROPOSE USDJPY London-fix test to Haru: {n020}/3 pass" if n020 >= 2
                          else f"REJECT 020 on fresh pairs: {n020}/3 pass on leg L")
    p = st.pooled(b021)
    res["021"]["pooled"] = p
    n021 = sum(res["021"][q]["passes"] for q in PAIRS if not res["021"][q]["excluded"])
    res["021"]["next"] = (f"PROPOSE USDJPY Tokyo-hours test to Haru: {n021}/3 pass" if n021 >= 2
                          else f"REJECT 021 on fresh pairs: {n021}/3 pass")
    print(f"021 pooled: mean {p['mean']:+.2f} bp, t clustered {p['t_clustered']:+.2f}")
    pe = wg.evaluate_pooled(t022b, t022p, "A")
    ct = pe["clustered"]
    r = []
    if not (pe["base"]["mean_bp"] > 0):
        r.append("pooled mean net <= 0")
    if not (np.isfinite(ct["t_clustered"]) and ct["t_clustered"] >= 3):
        r.append("clustered t < 3")
    h = [pe["halves"][k]["mean_bp"] for k in wg.HALVES]
    if not all(np.isfinite(h)) or np.sign(h[0]) != np.sign(h[1]):
        r.append("sign differs between halves")
    if not (pe["pessimistic"]["mean_bp"] > 0):
        r.append("PESSIMISTIC mean <= 0")
    res["022"]["pooled"] = dict(pe, reasons=r, passes=not r)
    print(f"022 pooled exit A: n {ct['n']} in {ct['n_clusters']} Mondays, mean {ct['mean']:+.2f} bp, "
          f"t clustered {ct['t_clustered']:+.2f}, PESS {pe['pessimistic']['mean_bp']:+.2f}, halves "
          f"{h[0]:+.2f}/{h[1]:+.2f}, MDE {pe['base']['mde_bp']:.1f} -> {'PASS' if not r else 'REJECT: ' + '; '.join(r)}")
    print(res["020"]["next"]); print(res["021"]["next"])
    (RESULTS_DIR / "020_022_results.json").write_text(json.dumps(j(res), indent=1, default=str))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["step0", "run"])
    ap.add_argument("--fix-dst")
    a = ap.parse_args()
    if a.what == "step0":
        step0()
    else:
        fx = {k: v == "1" for k, v in (x.split("=") for x in a.fix_dst.split(","))}
        assert set(fx) == set(PAIRS), "name every pair"
        run(fx)
