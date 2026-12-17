"""Specs 020/021 window-trade harness: a planted window drift is recovered, a null is not."""
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from usdjpy import session_trades as st  # noqa: E402
from usdjpy.weekend_gap import PESSIMISTIC  # noqa: E402


def synth(seed, drift_bp, tz="Europe/London", a="16:00", b="17:00"):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2015-01-01", "2024-12-31 23:59", freq="1min", tz="UTC")
    idx = idx[idx.day_of_week < 5]
    r = rng.normal(0, 0.5, len(idx))
    loc = idx.tz_convert(tz)
    m = loc.hour * 60 + loc.minute
    ha, hb = (int(x[:2]) * 60 + int(x[3:]) for x in (a, b))
    inside = (m >= ha - 1) & (m < hb - 1)
    r[inside] += drift_bp / (hb - ha)
    c = 0.7 * np.exp(np.cumsum(r) / 1e4)
    return pd.DataFrame({"open": c, "high": c, "low": c, "close": c}, index=idx)


def test_planted_drift_passes_null_fails():
    bars = synth(1, drift_bp=5.0)
    b = st.window_trades(bars, "Europe/London", "16:00", "17:00", +1)
    p = st.window_trades(bars, "Europe/London", "16:00", "17:00", +1, costs=PESSIMISTIC)
    ev = st.evaluate(b, p)
    assert ev["passes"], ev["reasons"]
    assert abs(ev["gross"]["mean_bp"] - 5.0) < 1.0
    bars0 = synth(2, drift_bp=0.0)
    b0 = st.window_trades(bars0, "Europe/London", "16:00", "17:00", +1)
    p0 = st.window_trades(bars0, "Europe/London", "16:00", "17:00", +1, costs=PESSIMISTIC)
    ev0 = st.evaluate(b0, p0)
    assert not ev0["passes"]
    assert abs(ev0["gross"]["t"]) < 3
    # side flips the sign exactly
    bs = st.window_trades(bars, "Europe/London", "16:00", "17:00", -1)
    assert np.allclose(bs["gross_bp"], -b["gross_bp"])
