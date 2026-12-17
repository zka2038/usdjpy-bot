"""Spec 007 harness on synthetic minute bars: a planted post-shock reversal must pass the
amendment's criteria, a null must not, and the mechanics (entry delay, stop, one position at a
time, exclusions) must do what the spec says."""
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from usdjpy import shock_fade as sf  # noqa: E402

MAIN = (pd.Timestamp("2015-04-01", tz="UTC"), pd.Timestamp("2016-01-01", tz="UTC"))
HALVES = {"a": (MAIN[0], pd.Timestamp("2015-08-15", tz="UTC")),
          "b": (pd.Timestamp("2015-08-15", tz="UTC"), MAIN[1])}


def synth(seed: int, reversal: float, shock_rate=1 / 100, shock_sd=40.0, sd_bp=0.4, revert_min=30):
    """Weekday minute bars for 2015 with a fat-tailed random walk. Shocks of ~shock_sd x the
    minute sd occur at random; `reversal` of each shock is retraced linearly over the next
    `revert_min` minutes."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2015-01-05", "2015-12-31", freq="1min", tz="UTC")
    idx = idx[idx.day_of_week < 5]
    n = len(idx)
    r = rng.normal(0, sd_bp, n)
    shocks = np.nonzero(rng.random(n) < shock_rate)[0]
    for s in shocks:
        size = shock_sd * sd_bp * rng.choice([-1, 1])
        r[s] += size
        e = min(n, s + 2 + revert_min)
        r[s + 2:e] += -reversal * size / revert_min
    c = 1.10 * np.exp(np.cumsum(r) / 1e4)
    o = np.r_[c[0], c[:-1]]
    wig = np.abs(rng.normal(0, sd_bp / 2, n)) / 1e4 * c
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) + wig, "low": np.minimum(o, c) - wig,
                         "close": c}, index=idx)


def run(bars, H=60):
    det = sf.detect(bars, "eurusd")
    b = sf.trades(bars, det, H, sf.BASE)
    p = sf.trades(bars, det, H, sf.PESSIMISTIC)
    plc = sf.placebo(bars, det, b, H, n=5)
    return sf.evaluate(b, p, plc, main=MAIN, halves=HALVES), b


def test_planted_reversal_passes_and_null_fails():
    ev, b = run(synth(1, reversal=0.6))
    assert ev["passes"], ev["reasons"]
    assert ev["placebo"]["diff"]["t_day"] > 2
    ev0, _ = run(synth(2, reversal=0.0))
    assert not ev0["passes"]
    assert abs(ev0["gross"]["t_day"]) < 3


def test_mechanics():
    bars = synth(3, reversal=0.6)
    det = sf.detect(bars, "eurusd")
    b = sf.trades(bars, det, 30)
    assert len(b)
    # entry one bar after the shock, at that bar's close
    assert ((b["entry_time"] - b["shock_time"]) == pd.Timedelta("1min")).all()
    assert np.allclose(b["p_in"], bars["close"].reindex(pd.DatetimeIndex(b["entry_time"])).to_numpy())
    # one position at a time
    assert (b["shock_time"].iloc[1:].to_numpy() > b["exit_time"].iloc[:-1].to_numpy()).all()
    # time exits at most H minutes after entry; side opposes the shock
    assert ((b["exit_time"] - b["entry_time"]) <= pd.Timedelta("30min")).all()
    assert (np.sign(b["r_bp"]) == -b["side"]).all()
    # stops lose about the stop distance (or more, through a gap)
    st = b[b["how"] == "stop"]
    if len(st):
        loss = (st["p_out"] - st["p_in"]) * st["side"]
        assert (loss <= -st["stop_dist"] + 1e-12).all()


def test_exclusions():
    ts = pd.DatetimeIndex(["2015-06-05 12:30", "2015-06-05 12:40", "2015-06-07 22:00",
                           "2015-06-04 12:00", "2015-06-03 12:00"], tz="UTC")
    x = sf.excluded(ts, "eurusd", fomc_dates=[])
    # 08:30 EDT = 12:30 UTC excluded; 12:40 not; Sunday excluded; Thu 14:00 Berlin (ECB) excluded;
    # Wed 14:00 Berlin not
    assert list(x) == [True, False, True, True, False]
    g = sf.excluded(pd.DatetimeIndex(["2015-06-04 11:30", "2015-06-03 11:30"], tz="UTC"), "gbpusd")
    assert list(g) == [True, False]     # 12:30 London: inside the Thursday BoE window, outside every Wednesday window
