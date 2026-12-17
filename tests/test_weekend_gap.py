"""Spec 006 harness on synthetic weekends: a planted reversal must pass, a null must not,
the trap-8 clock fault must be detected and removed, and thresholds must be past-only."""
import pathlib
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from usdjpy import weekend_gap as wg  # noqa: E402
from usdjpy.datasets import fix_histdata_dst, us_eu_dst_mismatch_windows  # noqa: E402

ET = "America/New_York"


def synth(seed: int, reversal: float, start="2010-01-01", end="2021-12-31", eu_clock_fault=False,
          base=1.10, minute_sd_bp=0.5, gap_scale_bp=20.0) -> pd.DataFrame:
    """Bid OHLC around each weekend: Fri 15:30-16:59 ET, then Sun 17:00 ET -> Mon 17:30 ET.
    The reopen gaps by g (fat-tailed); `reversal` of the gap is retraced linearly by Mon 07:00 UTC
    and then held. eu_clock_fault relabels bars inside the 2019+ US/EU mismatch windows 60 min
    early, as HistData's raw clock does (CLAUDE.md trap 8)."""
    rng = np.random.default_rng(seed)
    parts = []
    for fri in pd.date_range(start, end, freq="W-FRI"):
        f_idx = pd.date_range(pd.Timestamp(f"{fri.date()} 15:30", tz=ET), periods=90, freq="1min").tz_convert("UTC")
        sun = fri + pd.Timedelta(days=2)
        s0 = pd.Timestamp(f"{sun.date()} 17:00", tz=ET)
        s_idx = pd.date_range(s0, pd.Timestamp(f"{(sun + pd.Timedelta(days=1)).date()} 17:30", tz=ET),
                              freq="1min", inclusive="left").tz_convert("UTC")
        lvl = base * np.exp(rng.normal(0, 0.02))
        f_close = lvl * np.exp(np.cumsum(rng.normal(0, minute_sd_bp, len(f_idx))) / 1e4)
        F = f_close[-1]
        g = rng.standard_t(3) * gap_scale_bp / 1e4
        O = F * np.exp(g)
        t_rev_end = pd.Timestamp(f"{(sun + pd.Timedelta(days=1)).date()} 07:00", tz="UTC")
        frac = np.clip((s_idx - s_idx[0]) / (t_rev_end - s_idx[0]), 0, 1)
        drift = -reversal * g * np.asarray(frac, float)
        noise = np.cumsum(rng.normal(0, minute_sd_bp, len(s_idx))) / 1e4
        s_close = O * np.exp(drift + noise)
        close = np.concatenate([f_close, s_close])
        idx = f_idx.append(s_idx)
        opn = np.concatenate([[f_close[0]], f_close[:-1], [O], s_close[:-1]])
        hi = np.maximum(opn, close) * (1 + 2e-5)
        lo = np.minimum(opn, close) * (1 - 2e-5)
        parts.append(pd.DataFrame({"open": opn, "high": hi, "low": lo, "close": close}, index=idx))
    bars = pd.concat(parts).sort_index()
    if eu_clock_fault:
        idx = bars.index
        mask = np.zeros(len(idx), bool)
        for a, b in us_eu_dst_mismatch_windows(range(2019, idx[-1].year + 1)):
            mask |= (idx >= a) & (idx < b)
        bars.index = idx.where(~mask, idx - pd.Timedelta(minutes=60))
        bars = bars.sort_index()
    return bars


def run_pair(bars):
    wk = wg.add_signals(wg.weekends(bars))
    return wk, wg.trades(bars, wk, wg.BASE), wg.trades(bars, wk, wg.PESSIMISTIC)


def test_costs_in_bp():
    # 1.0 pip spread + 2 x 0.1 pip slippage at 1.10 = 1.2e-4/1.1 = 1.0909 bp, + 0.4 bp commission
    assert wg.BASE.round_trip_bp(1.10) == pytest.approx(1.2 / 1.1 + 0.4)
    assert wg.PESSIMISTIC.round_trip_bp(0.70) == pytest.approx(3.6 / 0.7 + 0.4)


def test_price_at_uses_last_bar_before_and_rejects_stale():
    idx = pd.date_range("2024-01-08 10:00", periods=3, freq="1min", tz="UTC")
    bars = pd.DataFrame({"open": [1, 2, 3.], "high": [1, 2, 3.], "low": [1, 2, 3.], "close": [1, 2, 3.]}, index=idx)
    assert wg.price_at(bars, pd.Timestamp("2024-01-08 10:02", tz="UTC")) == 2.0
    assert wg.price_at(bars, pd.Timestamp("2024-01-08 11:00", tz="UTC")) is None


def test_weekend_prints_and_stale_friday():
    bars = synth(1, 0.0, "2016-01-01", "2016-03-31")
    wk = wg.weekends(bars)
    assert wk["valid"].all()
    w = wk.iloc[0]
    assert w["o_ts"] == pd.Timestamp(f"{(wk.index[0] - pd.Timedelta(days=1)).date()} 17:00", tz=ET).tz_convert("UTC")
    # a Friday with no bars after 15:00 ET is stale (> 60 min before 16:55 ET) -> weekend lost
    fri = wk.index[0] - pd.Timedelta(days=3)
    cut = pd.Timestamp(f"{fri.date()} 15:40", tz=ET).tz_convert("UTC")
    nxt = pd.Timestamp(f"{fri.date()} 23:59", tz=ET).tz_convert("UTC")
    gappy = bars[~((bars.index >= cut) & (bars.index < nxt))]
    assert not wg.weekends(gappy).iloc[0]["valid"]


def test_planted_reversal_is_recovered_and_passes():
    res, base, pess = {}, {}, {}
    for k, seed in zip(("p1", "p2", "p3"), (11, 12, 13)):
        bars = synth(seed, reversal=0.5)
        _, base[k], pess[k] = run_pair(bars)
        res[k] = wg.evaluate(base[k], pess[k], "B")
        assert res[k]["passes"], res[k]["reasons"]
        assert res[k]["gross"]["mean_bp"] > 5
    pooled = wg.evaluate_pooled(base, pess, "B")
    assert pooled["passes"] and pooled["clustered"]["n_clusters"] < pooled["clustered"]["n"]
    assert wg.next_step(res, pooled).startswith("RUN USDJPY")


def test_null_does_not_pass():
    res, base, pess = {}, {}, {}
    for k, seed in zip(("p1", "p2", "p3"), (21, 22, 23)):
        _, base[k], pess[k] = run_pair(synth(seed, reversal=0.0))
        res[k] = wg.evaluate(base[k], pess[k], "B")
    pooled = wg.evaluate_pooled(base, pess, "B")
    assert sum(r["passes"] for r in res.values()) < 2 and not pooled["passes"]
    assert wg.next_step(res, pooled).startswith("REJECT")


def test_thresholds_are_past_only():
    bars = synth(3, 0.0, "2010-01-01", "2013-12-31")
    wk = wg.add_signals(wg.weekends(bars))
    cut = wk.index[150]
    wk2 = wg.weekends(bars)
    wk2.loc[wk2.index > cut, "g"] = wk2.loc[wk2.index > cut, "g"] * 50   # wreck the future
    wk2 = wg.add_signals(wk2)
    assert (wk.loc[:cut, "side"] == wk2.loc[:cut, "side"]).all()
    assert (wk["n_hist"] <= wg.WINDOW).all() and (wk.loc[wk["side"] != 0, "n_hist"] >= wg.MIN_HIST).all()


def test_eu_clock_fault_detected_and_fixed():
    clean = synth(5, 0.0, "2018-01-01", "2021-12-31")
    faulty = synth(5, 0.0, "2018-01-01", "2021-12-31", eu_clock_fault=True)
    assert not wg.clock_verdict(wg.clock_check(clean.index))["suggest_fix_dst"]
    v = wg.clock_verdict(wg.clock_check(faulty.index))
    assert v["suggest_fix_dst"] and v["window_share_at_20"] > 0.9
    fixed = fix_histdata_dst(faulty)
    v2 = wg.clock_verdict(wg.clock_check(fixed.index))
    assert v2["window_share_at_20"] == 0 and v2["outside_share_at_expected_hour"] == 1.0
    assert fixed.index.equals(clean.index)


def test_holdout_weekends_never_traded():
    bars = synth(7, 0.5, "2023-01-01", "2025-03-31")
    wk = wg.add_signals(wg.weekends(bars), seed_start=pd.Timestamp("2023-01-01"), min_hist=20)
    tr = wg.trades(bars, wk)
    assert len(tr) and (pd.DatetimeIndex(tr["monday"]) < pd.Timestamp("2025-01-01")).all()
