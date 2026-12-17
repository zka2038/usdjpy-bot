"""Spec 010 (round-number fade and breakout vs placebo levels) on EURUSD, GBPUSD, AUDUSD:
amendment of 2026-12-17.

    python scripts/010_round_levels.py

Uses fix_dst=True for all three pairs (spec 006 Step 0, docs/DATA.md). Writes
results/010_<pair>_<window>_<rule>.csv (round-level trades) and results/010_usd_pairs_results.json.
"""
from __future__ import annotations

import json
import pathlib
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from usdjpy import round_levels as rl  # noqa: E402
from usdjpy.config import RESULTS_DIR  # noqa: E402
from usdjpy.datasets import fix_histdata_dst, histdata_pair_path  # noqa: E402

PAIRS = ("eurusd", "gbpusd", "audusd")
FIX_DST = {"eurusd": True, "gbpusd": True, "audusd": True}   # docs/DATA.md, spec 006 Step 0
WINDOWS = ("main", "ny_pm")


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
    return b[b.index < rl.HOLDOUT_UTC]


def work(args):
    pair, window = args
    t0 = time.time()
    bars = rl.make_bars(load(pair))
    tr, plc = rl.run_pair(bars, rl.placebo_offsets(), window)
    print(f"{pair} {window}: {bars.n} bars, {time.time() - t0:.0f}s", flush=True)
    return pair, window, tr, plc


def evaluate_all(tr, plc, offs, rules):
    out = {}
    for k in rules:
        ev = rl.evaluate(tr[k], plc[k], offs)
        ev["quarter_t"] = rl.quarter_diff_t(tr[k], plc[k], offs)
        out[k] = rl.apply_quarter_criterion(ev)
    return out


def main():
    RESULTS_DIR.mkdir(exist_ok=True)
    offs = rl.placebo_offsets()
    with Pool(min(6, len(PAIRS) * len(WINDOWS))) as p:
        runs = p.map(work, [(pr, w) for pr in PAIRS for w in WINDOWS])
    R = {(pr, w): (tr, plc) for pr, w, tr, plc in runs}
    res = {"pairs": {}, "pooled": {}}
    for pr in PAIRS:
        res["pairs"][pr] = {}
        for w in WINDOWS:
            tr, plc = R[(pr, w)]
            for k, df in tr.items():
                df.to_csv(RESULTS_DIR / f"010_{pr}_{w}_{k}.csv", index=False)
            rules = rl.PRIMARY + rl.DESCRIPTIVE if w == "main" else tuple(tr)
            res["pairs"][pr][w] = evaluate_all(tr, plc, offs, rules)
    for w in WINDOWS:
        rules = rl.PRIMARY + rl.DESCRIPTIVE if w == "main" else tuple(R[(PAIRS[0], w)][0])
        res["pooled"][w] = {}
        for k in rules:
            tr, plc = rl.pool({pr: R[(pr, w)][0][k] for pr in PAIRS}, {pr: R[(pr, w)][1][k] for pr in PAIRS}, offs)
            res["pooled"][w][k] = evaluate_all({k: tr}, {k: plc}, offs, (k,))[k]
    nxt = {}
    for k in rl.PRIMARY:
        n_pass = sum(res["pairs"][pr]["main"][k]["passes"] for pr in PAIRS)
        pooled = res["pooled"]["main"][k]["passes"]
        nxt[k] = (f"PROPOSE a USDJPY run of {k} to Haru (not run): {n_pass}/3 pairs pass, pooled "
                  f"{'passes' if pooled else 'fails'}" if (n_pass >= 2 or pooled)
                  else f"REJECT {k} on USD pairs; USDJPY not proposed ({n_pass}/3 pass, pooled fails)")
    res["next_step"] = nxt
    res["modifier"] = {pr: [k for k in rl.PRIMARY if res["pairs"][pr]["main"][k]["modifier"]
                            and not any(res["pairs"][pr]["main"][q]["passes"] for q in rl.PRIMARY)] for pr in PAIRS}
    (RESULTS_DIR / "010_usd_pairs_results.json").write_text(json.dumps(j(res), indent=1, default=str))
    for pr in PAIRS + ("POOLED",):
        for k in rl.PRIMARY + rl.DESCRIPTIVE:
            e = res["pooled"]["main"][k] if pr == "POOLED" else res["pairs"][pr]["main"][k]
            print(f"{pr:7} {k:8} n {e['n']['main']:6}  net B/P/x3 {e['mean_net_base']:+6.2f} {e['mean_net_pess']:+6.2f} "
                  f"{e['mean_net_x3']:+6.2f}  gross {e['mean_gross_bp']:+6.2f}  plc {e['placebo_mean']['main']:+6.2f}  "
                  f"p {e['p_boot']:.3f}  qt {e['quarter_t']['t']:+5.2f}  halves {e['diff']['2015-2019']:+5.2f}/"
                  f"{e['diff']['2020-2024']:+5.2f}  22+ {e['round_mean']['2022+']:+5.2f}  "
                  f"{'PASS' if e['passes'] else 'reject ' + ','.join(r[:2] for r in e['reasons'])}")
    for k, v in nxt.items():
        print(v)


if __name__ == "__main__":
    main()
