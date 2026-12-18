"""Spec 008 harness on synthetic release-day bars: a planted post-release continuation must pass the
amendment's criteria, a null must not, the signal must be past-only, and the null's t must be sized."""
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from usdjpy import release_continuation as rc  # noqa: E402
from usdjpy.datasets import us_releases  # noqa: E402

CAL = us_releases()


def synth(seed, cont=0.0, jump_bp=15.0, sd_bp=0.8, df=3, cal=CAL):
    """Minute bid bars 07:55-16:30 ET on each release day. Fat-tailed (Student-t) minute returns,
    a release jump of ~N(0, jump_bp) on the bar labelled 08:30, and `cont` x the jump added as a
    linear drift from 08:35 to 16:00 ET."""
    rng = np.random.default_rng(seed)
    frames = []
    for d in pd.to_datetime(cal["date"]):
        idx = pd.date_range(rc.et(d, "07:55"), rc.et(d, "16:30"), freq="1min")
        n = len(idx)
        r = rng.standard_t(df, n) * sd_bp / np.sqrt(df / (df - 2))
        loc = idx.tz_convert(rc.ET)
        hm = loc.hour * 60 + loc.minute
        j = rng.normal(0, jump_bp)
        r[hm == 8 * 60 + 30] += j
        win = (hm >= 8 * 60 + 35) & (hm < 16 * 60)
        r[win] += cont * j / win.sum()
        c = 1.10 * np.exp(np.cumsum(r) / 1e4)
        o = np.r_[c[0], c[:-1]]
        frames.append(pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c},
                                   index=idx))
    return pd.concat(frames)


def test_planted_continuation_passes_and_null_fails():
    ev = rc.events(synth(1, cont=2.0), CAL)
    for rule in ("A", "B"):
        e = rc.evaluate(ev, rule)
        assert e["passes"], (rule, e["reasons"])
    ev0 = rc.events(synth(2, cont=0.0), CAL)
    for rule in ("A", "B"):
        assert not rc.evaluate(ev0, rule)["passes"]


def test_signal_is_past_only_and_mechanics():
    ev = rc.events(synth(3), CAL)
    # the 13th NFP is the first eligible one; its threshold uses the 12 before it only
    nfp = ev[ev["release"] == "NFP"].reset_index(drop=True)
    assert nfp["thr"].iloc[:12].isna().all() and np.isfinite(nfp["thr"].iloc[12])
    assert np.isclose(nfp["thr"].iloc[12], 2 * nfp["abs_r5"].iloc[:12].median())
    # a change in a later r5 cannot move an earlier threshold
    assert np.isclose(nfp["thr"].iloc[20], 2 * nfp["abs_r5"].iloc[8:20].median())
    # side follows r5, gross is in bp of the entry price
    row = ev[ev["signal"]].iloc[0]
    assert row["side"] == np.sign(row["r5"])
    assert np.isclose(row["gross_A"], 1e4 * np.log(row["p_A"] / row["p0835"]) * row["side"])
    # exit B skipped on FOMC days, exit A kept
    d = ev["date"].iloc[30]
    ev2 = rc.events(synth(3), CAL, fomc_dates=[d])
    assert np.isnan(ev2.loc[30, "gross_B"]) and np.isfinite(ev2.loc[30, "gross_A"])


def test_clock_check_and_coverage():
    bars = synth(4)
    cc = rc.clock_check(bars, CAL)
    assert cc["ok"] and cc["share_0830_0834"] > 0.6 and cc["share_hour_off"] < 0.05
    # an hour-shifted clock is caught
    shifted = bars.copy()
    shifted.index = shifted.index + pd.Timedelta("60min")
    assert not rc.clock_check(shifted, CAL)["ok"]
    assert rc.coverage(rc.events(bars, CAL))["ok"]


def test_null_size_of_criterion_1():
    """Gross t over many null samples (fat tails, release jumps): the share at t >= 2 must be near
    its one-sided nominal 2.3%, and t >= 3 must be rare (nominal 0.13%)."""
    ts = []
    for seed in range(100, 160):
        ev = rc.events(synth(seed), CAL)
        for rule in ("A", "B"):
            ts.append(rc.evaluate(ev, rule)["gross"]["t"])
    ts = np.array(ts)
    assert np.mean(ts >= 2) <= 0.07, np.mean(ts >= 2)
    assert np.sum(ts >= 3) <= 1, np.sort(ts)[-5:]
    assert 0.7 < np.std(ts) < 1.3, np.std(ts)
