"""Spec 033 harness on synthetic bars: a planted BoJ-day yen weakening is recovered and beats
weekday-matched control; a null does not pass; windows and rolls are right."""
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from usdjpy import boj_day as bd  # noqa: E402
from usdjpy.datasets import boj  # noqa: E402

B = boj()
EV = bd.events(B, [])
EV = EV[(EV >= "2012-01-01") & (EV <= "2016-12-31")]


def synth(seed, effect_bp):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2011-12-25", "2017-01-05", freq="1min", tz="UTC")
    idx = idx[idx.day_of_week < 5]
    common = rng.normal(0, 0.5, len(idx))
    out = {}
    for k, leg in enumerate(bd.LEGS):
        r = common + rng.normal(0, 0.3, len(idx))
        for T in EV:
            a, b = bd.windows(T)["A"]
            m = (idx >= a) & (idx < b - pd.Timedelta("2min"))
            r[m] += effect_bp / m.sum()
        c = (100 + 30 * k) * np.exp(np.cumsum(r) / 1e4)
        out[leg] = pd.DataFrame({"close": c}, index=idx)
    return out


def run(bars):
    cd = bd.control_days(B, [])
    cd = cd[(cd >= "2012-01-01") & (cd <= "2016-12-31")]
    t = bd.day_returns(bars, EV, bd.BASE, bd.SKIM_BP["base"])
    tp = bd.day_returns(bars, EV, bd.PESSIMISTIC, bd.SKIM_BP["pessimistic"])
    c = bd.day_returns(bars, cd, bd.BASE, bd.SKIM_BP["base"])
    return t, tp, c


def test_planted_and_null():
    t, tp, c = run(synth(1, 25.0))
    e = bd.evaluate(t, tp, c, "A", n_trials=1)
    assert abs(e["gross"]["mean_bp"] - 25.0) < 6 and e["vs_control"]["t"] > 2.5
    assert bd.evaluate(t, tp, c, "B", n_trials=1)["vs_control"]["t"] > 2.5
    t0, tp0, c0 = run(synth(2, 0.0))
    e0 = bd.evaluate(t0, tp0, c0, "A", n_trials=1)
    assert abs(e0["vs_control"]["t"]) < 2.5 and not e0["passes"]
    assert (t["nights"][t["variant"].isin(["A", "B"])] >= 1).all()   # Mon T or US holiday: 3 nights
    nc = t[t["variant"] == "C"].set_index("day")["nights"]
    na = t[t["variant"] == "A"].set_index("day")["nights"]
    assert (nc <= na.reindex(nc.index)).all() and (nc == 1).mean() > 0.9   # C holds across the 17:00 roll 10 min after entry


def test_windows_and_calendar():
    a, b = bd.windows(pd.Timestamp("2016-01-29"))["A"]      # Friday JST; previous US bday Thursday
    assert a == pd.Timestamp("2016-01-28 21:50", tz="UTC") and b == pd.Timestamp("2016-01-29 21:50", tz="UTC")
    a, b = bd.windows(pd.Timestamp("2016-01-29"))["C"]
    assert b == pd.Timestamp("2016-01-29 02:00", tz="UTC")
    ev = bd.events(B, [])
    assert pd.Timestamp("2008-09-18") not in ev and pd.Timestamp("2010-05-10") not in ev
    assert pd.Timestamp("2007-01-18") in ev and ((ev.year == 2011).sum() == 14)
