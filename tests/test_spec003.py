"""Spec 003 follow-ups (2026-11-27): the fixed-notional sizing column, the daily-close
staleness flag (CLAUDE.md timestamp trap 9) and the block-phase diagnostic."""
import importlib.util
import pathlib
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from usdjpy.signals import (daily_last, expanding_z, fixed_notional_signal,  # noqa: E402
                            implied_sharpe, predictive_regression, rate_path_signal,
                            stale_close)


def _rps():
    spec = importlib.util.spec_from_file_location("rps", ROOT / "scripts" / "rate_path_study.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_daily_last_reports_when_the_close_printed():
    # Mon 2024-01-08 complete; Tue's bars stop at 07:30 UTC; Wed's last minute is NaN.
    idx = pd.date_range("2024-01-08 00:00", "2024-01-10 23:59", freq="1min", tz="UTC")
    s = pd.Series(np.arange(len(idx), dtype=float), index=idx)
    s = s[~((s.index.day == 9) & (s.index.hour * 60 + s.index.minute > 7 * 60 + 30))]
    s.iloc[-1] = np.nan
    d = daily_last(s)
    assert d.loc[pd.Timestamp("2024-01-08", tz="UTC"), "close_hours"] == pytest.approx(23 + 59 / 60)
    assert d.loc[pd.Timestamp("2024-01-09", tz="UTC"), "close_hours"] == pytest.approx(7.5)
    assert d.loc[pd.Timestamp("2024-01-09", tz="UTC"), "px"] == s[pd.Timestamp("2024-01-09 07:30", tz="UTC")]
    assert d.loc[pd.Timestamp("2024-01-10", tz="UTC"), "close_hours"] == pytest.approx(23 + 58 / 60)  # NaN skipped
    # same prices as the old construction
    assert d["px"].equals(s.resample("1D").last().dropna().rename("px"))


def test_stale_close_rule():
    ix = pd.to_datetime(["2024-01-08", "2024-01-09", "2024-01-12", "2024-01-12", "2024-01-13"])
    hours = pd.Series([22.5, 23.5, 20.0, 18.0, 1.0], index=ix)   # Mon, Tue, Fri, Fri, Sat
    assert stale_close(hours).tolist() == [True, False, False, True, False]


def test_fixed_notional_signal_has_no_vol_scaling():
    rng = np.random.default_rng(3)
    ix = pd.bdate_range("2010-01-01", periods=800)
    spread = pd.Series(np.cumsum(rng.normal(0, 0.02, len(ix))), index=ix)
    fn = fixed_notional_signal(spread, n=5)
    assert fn.equals(expanding_z(spread.diff(5), 252).rename("signal_fn_n5"))
    vol = pd.Series(np.exp(rng.normal(0, 0.5, len(ix))), index=ix)
    vs = rate_path_signal(spread, vol, n=5)
    assert not np.allclose(fn.dropna(), vs.dropna())        # the old "raw" regressor differs
    flat = rate_path_signal(spread, pd.Series(1.0, index=ix), n=5)
    pd.testing.assert_series_equal(flat, fn, check_names=False)   # equal under constant vol


def test_phase_selects_rows_and_defaults_to_the_declared_test():
    rng = np.random.default_rng(5)
    ix = pd.RangeIndex(600)
    x, y = pd.Series(rng.normal(size=600), index=ix), pd.Series(rng.normal(size=600), index=ix)
    assert predictive_regression(x, y, 5) == predictive_regression(x, y, 5, phase=0)
    r2 = predictive_regression(x, y, 5, phase=2)
    manual = predictive_regression(x.iloc[2::5].reset_index(drop=True),
                                   y.iloc[2::5].reset_index(drop=True), 1)
    assert r2 == manual
    with pytest.raises(ValueError):
        predictive_regression(x, y, 5, phase=5)


def test_regress_sizes_with_the_fixed_notional_signal(monkeypatch):
    rps = _rps()
    rng = np.random.default_rng(7)
    ix = pd.bdate_range("2008-01-01", periods=1500)
    us = pd.Series(2 + np.cumsum(rng.normal(0, 0.03, len(ix))), index=ix)
    jp = pd.Series(0.2 + np.cumsum(rng.normal(0, 0.01, len(ix))), index=ix)
    px = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.006, len(ix)))), index=ix)
    monkeypatch.setattr(rps, "load_yields", lambda: (us, jp))
    df = rps.regress(px)
    sig, sig_fn, vol = rps.signals_for(px)
    for r in df.itertuples():
        y_raw = rps.forward_return(px, r.h)
        assert r.fn_rho == predictive_regression(sig_fn, y_raw, r.h)["rho"]
        assert r.sharpe_fn == implied_sharpe(r.fn_rho, r.h)
        assert r.vsraw_rho == predictive_regression(sig, y_raw, r.h)["rho"]
        assert r.std_t_hc == predictive_regression(sig, rps.forward_return(px, r.h, vol), r.h)["t_hc"]
    assert rps.t3_bar(df) == pytest.approx(3 / np.sqrt(df["std_n"].iloc[0] / 252))
