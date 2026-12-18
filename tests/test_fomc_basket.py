"""Spec 030 harness on synthetic bars: a planted pre-statement short-USD drift is recovered and
beats control; a null is not; Step 0 finds the statement spike at S; roll counting is right."""
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from usdjpy import fomc_basket as fb  # noqa: E402
from usdjpy.datasets import fomc  # noqa: E402

EV = fb.events(fomc())
EV = EV[(EV.index >= "2014-01-01") & (EV.index <= "2017-12-31")]


def synth(seed, drift_bp, pairs=("eurusd", "usdcad")):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2013-12-20", "2018-01-05", freq="1min", tz="UTC")
    idx = idx[idx.day_of_week < 5]
    out = {}
    for k, pair in enumerate(pairs):
        r = rng.normal(0, 0.4, len(idx))
        for day, row in EV.iterrows():
            a, _, _ = fb.windows(day, row["statement_time_et"])["A"]
            s = fb._et(day, row["statement_time_et"])
            m = (idx >= a - pd.Timedelta("1min")) & (idx < s - pd.Timedelta("6min"))
            r[m] += fb.SHORT_USD[pair] * drift_bp / m.sum()
            r[idx == s] += 30 * rng.choice([-1, 1])            # statement spike, random sign
        c = (1.1 if k == 0 else 1.3) * np.exp(np.cumsum(r) / 1e4)
        out[pair] = pd.DataFrame({"open": c, "high": c, "low": c, "close": c}, index=idx)
    return out


def run(bars):
    ctrl_days = fb.control_days(fomc())
    ctrl_days = ctrl_days[(ctrl_days >= "2014-01-01") & (ctrl_days <= "2017-12-31")]
    t = fb.day_returns(bars, EV.index, lambda d: EV.loc[d, "statement_time_et"], fb.BASE, fb.SKIM_BP["base"])
    tp = fb.day_returns(bars, EV.index, lambda d: EV.loc[d, "statement_time_et"], fb.PESSIMISTIC,
                        fb.SKIM_BP["pessimistic"])
    c = fb.day_returns(bars, ctrl_days, fb.control_s, fb.BASE, fb.SKIM_BP["base"])
    return fb.evaluate(t, tp, c, "A", n_trials=1), t


def test_planted_drift_recovered_and_null_not():
    ev, t = run(synth(1, drift_bp=15.0))
    assert abs(ev["gross"]["mean_bp"] - 15.0) < 2.5
    assert ev["vs_control"]["t"] > 3 and ev["base"]["t"] > 3
    ev0, _ = run(synth(2, drift_bp=0.0))
    assert abs(ev0["gross"]["t"]) < 3 and not ev0["passes"]
    assert (t["nights"][t["variant"].isin(["A", "B"])] == 1).all()
    assert (t["nights"][t["variant"] == "C"] == 0).all()


def test_step0_finds_statement_minute():
    cc = fb.clock_check(synth(3, 0.0), EV)
    assert cc["hit"].mean() > 0.95
