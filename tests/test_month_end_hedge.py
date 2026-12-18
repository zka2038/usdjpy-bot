import datetime as dt

import numpy as np
import pandas as pd

from usdjpy import month_end_hedge as meh


def test_schedule_last_uk_business_day_and_placebos():
    s = meh.schedule(dt.date(2019, 4, 1), dt.date(2019, 5, 31))
    d0 = s[s["k"] == 0].set_index("month")
    # 2019-05-31 is a Friday; 2019-04-30 Tuesday
    assert d0.loc[pd.Timestamp("2019-05-01"), "day"] == pd.Timestamp("2019-05-31")
    assert d0.loc[pd.Timestamp("2019-05-01"), "sig_end"] == pd.Timestamp("2019-05-30")
    assert d0.loc[pd.Timestamp("2019-05-01"), "sig_start"] == pd.Timestamp("2019-04-30")
    # May 2019: 27 May is the spring bank holiday, so the 5th placebo skips it
    may = s[s["month"] == pd.Timestamp("2019-05-01")].set_index("k")["day"]
    assert pd.Timestamp("2019-05-27") not in set(may)
    assert len(may) == 6


def test_stale_close_dropped():
    c = pd.Series([1.0, 2.0], index=pd.to_datetime(["2020-01-01", "2020-01-02"]))
    # 2020-01-02 (Thu) -> 2020-01-09 (Thu) is 5 business days; 01-10 is 6
    assert meh.close_on_or_before(c, pd.Timestamp("2020-01-09")) == 2.0
    assert meh.close_on_or_before(c, pd.Timestamp("2020-01-10")) is None


def test_fx_return_sign_and_timing():
    # USDCAD falls 15:00 -> 16:00 London: CAD strengthens, R > 0
    day = pd.Timestamp("2021-06-30")
    t = pd.date_range("2021-06-30 13:00", "2021-06-30 15:30", freq="1min", tz="UTC")  # BST = UTC+1
    close = np.where(t < pd.Timestamp("2021-06-30 14:30", tz="UTC"), 1.2500, 1.2400)
    bars = {"CAD": pd.DataFrame({"close": close}, index=t)}
    sched = pd.DataFrame({"month": [pd.Timestamp("2021-06-01")], "k": [0], "day": [day],
                          "sig_end": [day], "sig_start": [day]})
    R, P = meh.fx_returns(bars, sched)
    assert R["CAD"].iat[0] > 0 and R["USD"].iat[0] == 0
    assert abs(R["CAD"].iat[0] - np.log(1.25 / 1.24) * 1e4) < 1e-9
    assert np.isnan(R["EUR"].iat[0])
    R2, _ = meh.fx_returns(bars, sched, drop_years={"CAD": {2021}})
    assert np.isnan(R2["CAD"].iat[0])


def test_cluster_ols_matches_simple_case():
    rng = np.random.default_rng(1)
    x = rng.normal(size=500)
    y = 2 * x + rng.normal(size=500)
    b, se = meh.cluster_ols(y, np.column_stack([np.ones(500), x]), np.arange(500))
    assert abs(b[1] - 2) < 0.15 and 0.02 < se[1] < 0.08


def test_rule_weights():
    e = pd.Series([0.05, -0.02, 0.01, -0.04, 0.0, 0.03, -0.01], index=list("ABCDEFG"))
    w = meh.weights(e, "A")
    assert w.sum() == 0 and (w != 0).sum() == 6 and w["D"] == 1 and w["A"] == -1
    wc = meh.weights(e, "C")
    assert abs(wc.sum()) < 1e-12 and abs(wc.abs().sum() - 6) < 1e-12 and wc["A"] < 0


def test_planted_slope_recovered():
    E, R, P = meh.synthetic(b=-0.0142, seed=3, n_months=204)
    pan = meh.panel(E, R)
    s = meh.slope(pan[pan["k"] == 0])
    assert s["t"] <= -2 and -0.025 < s["b"] < -0.005
    pd_ = meh.placebo_diff(pan)
    assert pd_["t"] <= -2
    ra = meh.rule_returns(pan, P, "A", None)
    assert ra["gross"].mean() > 0


def test_null_rate_near_nominal():
    hits_slope, hits_diff, ts = 0, 0, []
    n = 120
    for seed in range(n):
        E, R, _ = meh.synthetic(b=0.0, seed=1000 + seed, n_months=120)
        pan = meh.panel(E, R)
        s = meh.slope(pan[pan["k"] == 0])
        ts.append(s["t"])
        hits_slope += s["t"] <= -2
        hits_diff += meh.placebo_diff(pan)["t"] <= -2
    assert hits_slope / n < 0.08 and hits_diff / n < 0.08
    assert 0.8 < np.std(ts) < 1.25
