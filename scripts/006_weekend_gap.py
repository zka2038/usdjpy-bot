"""Spec 006 (weekend-gap reversal) on EURUSD, GBPUSD, AUDUSD: amendment of 2026-12-04.

    python scripts/006_weekend_gap.py step0
        Coverage and clock checks only: no returns are computed. Prints, per pair, the weekends
        with a valid Friday reference and reopen print by year, and the Sunday reopen hour by
        NY DST regime and by US/EU mismatch window (CLAUDE.md trap 8), with a fix_dst suggestion.
        Writes results/006_step0.json. Record the per-pair fix_dst choice in docs/DATA.md.

    python scripts/006_weekend_gap.py run --fix-dst eurusd=0,gbpusd=0,audusd=0
        The pre-registered test. --fix-dst has no default: give 1 for a pair whose Step 0 showed
        the fault, else 0. Refuses to run without results/006_step0.json, re-checks the clock
        after any fix (must show no mismatch-window reopen at 20:00 UTC), then applies the
        per-pair and pooled kill criteria and the rule for whether USDJPY is run.

Data: data/bars_1min/histdata_<pair>_bid_2007_2024.parquet, built by
    python scripts/fetch_official.py --no-official --histdata-pairs eurusd,gbpusd,audusd
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from usdjpy import weekend_gap as wg  # noqa: E402
from usdjpy.config import RESULTS_DIR  # noqa: E402
from usdjpy.datasets import fix_histdata_dst, histdata_pair_path  # noqa: E402

PAIRS = ("eurusd", "gbpusd", "audusd")
STEP0 = RESULTS_DIR / "006_step0.json"


def load(pair: str, fix_dst: bool) -> pd.DataFrame:
    path = histdata_pair_path(pair)
    if not path.exists():
        raise SystemExit(f"{path} is missing. Build it with:\n  python scripts/fetch_official.py "
                         f"--no-official --histdata-pairs {','.join(PAIRS)}")
    bars = pd.read_parquet(path, columns=["open", "high", "low", "close"]).astype("float64")
    bars = bars[~bars.index.duplicated(keep="last")].sort_index()
    if bars.index.tz is None:
        raise SystemExit(f"{path}: index is not tz-aware UTC")
    return fix_histdata_dst(bars) if fix_dst else bars


def j(x):
    if isinstance(x, dict):
        return {str(k): j(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [j(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 4)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def step0() -> None:
    out = {}
    for pair in PAIRS:
        bars = load(pair, fix_dst=False)
        wk = wg.weekends(bars)
        cov = wg.coverage(wk)
        table = wg.clock_check(bars.index)
        verdict = wg.clock_verdict(table)
        main = wk[(wk.index >= wg.MAIN[0]) & (wk.index <= wg.MAIN[1])]
        lost = 1 - main["valid"].mean()
        print(f"\n=== {pair.upper()}  {bars.index[0]} .. {bars.index[-1]}  ({len(bars):,} bars)")
        print(cov.to_string())
        print("\nSunday reopen hour (UTC):")
        print(table.to_string(index=False))
        print(f"\nverdict: {verdict}")
        print(f"2015-2024 weekends lost: {lost:.1%}" + ("  -> EXCLUDED from the decision (> 10%)" if lost > 0.10 else ""))
        out[pair] = {"bars": len(bars), "first": str(bars.index[0]), "last": str(bars.index[-1]),
                     "coverage": j(cov.reset_index().to_dict(orient="records")),
                     "clock": j(table.to_dict(orient="records")), "verdict": j(verdict),
                     "main_weekends_lost_share": round(float(lost), 4), "excluded": bool(lost > 0.10)}
    RESULTS_DIR.mkdir(exist_ok=True)
    STEP0.write_text(json.dumps(out, indent=1))
    print(f"\nwrote {STEP0}. Next: record fix_dst per pair in docs/DATA.md, then run with --fix-dst.")


def parse_fix(s: str) -> dict[str, bool]:
    got = {}
    for part in s.split(","):
        k, _, v = part.partition("=")
        if k.strip().lower() not in PAIRS or v.strip() not in ("0", "1"):
            raise SystemExit(f"bad --fix-dst item {part!r}; use e.g. eurusd=0,gbpusd=0,audusd=1")
        got[k.strip().lower()] = v.strip() == "1"
    missing = set(PAIRS) - set(got)
    if missing:
        raise SystemExit(f"--fix-dst must name every pair; missing {sorted(missing)}")
    return got


def fmt(st: dict) -> str:
    return (f"n {st['n']:>3}  mean {st['mean_bp']:+7.2f} bp  t {st['t']:+5.2f}  "
            f"sd {st['sd_bp']:6.1f}  MDE {st['mde_bp']:5.1f}")


def run(fix: dict[str, bool]) -> None:
    if not STEP0.exists():
        raise SystemExit(f"Run step0 first ({STEP0} missing): the clock decision precedes any result.")
    s0 = json.loads(STEP0.read_text())
    base, pess, results = {}, {}, {}
    for pair in PAIRS:
        bars = load(pair, fix[pair])
        if fix[pair]:
            v = wg.clock_verdict(wg.clock_check(bars.index))
            if v["window_reopens"] and v["window_share_at_20"] > 0:
                raise SystemExit(f"{pair}: after fix_dst, {v['window_share_at_20']:.0%} of mismatch-window "
                                 "reopens are still at 20:00 UTC; the fix did not take. Stop.")
        wk = wg.add_signals(wg.weekends(bars))
        base[pair], pess[pair] = wg.trades(bars, wk, wg.BASE), wg.trades(bars, wk, wg.PESSIMISTIC)
        RESULTS_DIR.mkdir(exist_ok=True)
        base[pair].to_csv(RESULTS_DIR / f"006_{pair}_trades_base.csv", index=False)
        n_sig = int((wk.loc[wg.MAIN[0]:wg.MAIN[1], "side"] != 0).sum())
        n_missing = int((base[pair]["status"] != "ok").sum())
        results[pair] = {ex: wg.evaluate(base[pair], pess[pair], ex) for ex in ("B", "A")}
        results[pair]["signals_2015_2024"], results[pair]["missing_price_trades"] = n_sig, n_missing
        results[pair]["excluded_by_step0"] = bool(s0.get(pair, {}).get("excluded", False))
        results[pair]["fix_dst"] = fix[pair]
    pooled = {ex: wg.evaluate_pooled(base, pess, ex) for ex in ("B", "A")}

    for pair in PAIRS:
        r = results[pair]
        print(f"\n=== {pair.upper()}  signals 2015-2024: {r['signals_2015_2024']}  "
              f"missing-price trades: {r['missing_price_trades']}  fix_dst={r['fix_dst']}"
              + ("  [EXCLUDED by Step 0]" if r["excluded_by_step0"] else ""))
        for ex in ("B", "A"):
            e = r[ex]
            print(f" exit {ex}  BASE  {fmt(e['base'])}   gross {e['gross']['mean_bp']:+.2f} bp")
            print(f"          PESS  {fmt(e['pessimistic'])}")
            for k, v in e["halves"].items():
                print(f"          {k}  {fmt(v)}")
            for k, v in e["sides"].items():
                print(f"          {k:<20} {fmt(v)}")
            print(f"          retraced at entry (median) {e['retraced_at_entry_median']:.2f}  "
                  f"MAE median {e['mae_bp_median']:+.1f} bp")
            print(f"          -> {'PASS' if e['passes'] else 'REJECT: ' + '; '.join(e['reasons'])}"
                  + ("" if ex == "B" else "  (exit A cannot rescue a failed exit B)"))
    for ex in ("B", "A"):
        p = pooled[ex]
        c = p["clustered"]
        print(f"\nPOOLED exit {ex}: n {c['n']} in {c['n_clusters']} weekend clusters, mean {c['mean']:+.2f} bp, "
              f"t naive {c['t_naive']:+.2f}, t clustered {c['t_clustered']:+.2f}  -> "
              f"{'PASS' if p['passes'] else 'REJECT: ' + '; '.join(p['reasons'])}")

    decided = {k: v["B"] for k, v in results.items() if not v["excluded_by_step0"]}
    for k in decided:
        decided[k] = dict(decided[k], passes=decided[k]["passes"])
    verdict = wg.next_step(decided, pooled["B"])
    print(f"\nNEXT STEP (pre-declared rule, exit B): {verdict}")
    (RESULTS_DIR / "006_usd_pairs_results.json").write_text(
        json.dumps(j({"pairs": results, "pooled": pooled, "next_step": verdict}), indent=1, default=str))
    print(f"wrote {RESULTS_DIR / '006_usd_pairs_results.json'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["step0", "run"])
    ap.add_argument("--fix-dst", default=None)
    a = ap.parse_args()
    if a.what == "step0":
        step0()
    else:
        if not a.fix_dst:
            raise SystemExit("run needs --fix-dst for every pair (no default), decided from step0")
        run(parse_fix(a.fix_dst))
