"""Spec 010 harness on synthetic minute bars: a planted round-level effect (a stall that reverses
approaches to figures; a continuation after crossing them) must be recovered against placebo levels,
and a null random walk with jumps must not pass. Mechanics of arming, approach and fills checked."""
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from usdjpy import round_levels as rl  # noqa: E402

T = lambda s: pd.Timestamp(s, tz="UTC")  # noqa: E731
PER = {"main": (T("2015-01-01"), T("2017-01-01")), "2015-2019": (T("2015-01-01"), T("2016-01-01")),
       "2020-2024": (T("2016-01-01"), T("2017-01-01")), "2022+": (T("2016-07-01"), T("2017-01-01")),
       "2007-2014": (T("2014-01-01"), T("2015-01-01"))}
OFFS = rl.placebo_offsets(200, seed=3)


def synth(seed, fade=0.0, cont=0.0, sd=0.6, jump_rate=1 / 400, jump_sd=8.0):
    """Weekday minute bars, 2015-2016, in pips: random walk + jumps. `fade` (pips/min) pushes
    price back for 15 min after it comes within 1 pip of an armed x.xx00 level; `cont` pushes it
    on for 60 min after it crosses an armed x.xx00 level by 2 pips."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2015-01-05", "2016-12-30 23:59", freq="1min", tz="UTC")
    idx = idx[idx.day_of_week < 5]
    n = len(idx)
    eps = rng.normal(0, sd, n) + (rng.random(n) < jump_rate) * rng.normal(0, jump_sd, n)
    x = np.empty(n)
    x0 = 11037.0
    drift_left, drift = 0, 0.0
    armed = {}                      # level -> side (+1 below / -1 above)
    for i in range(n):
        x0 = x0 + eps[i] + (drift if drift_left > 0 else 0.0)
        drift_left -= 1
        L = round(x0 / 100) * 100
        d = x0 - L
        if abs(d) >= 15:
            armed[L] = 1 if d < 0 else -1
        side = armed.get(L)
        if side is not None:
            if fade and abs(d) <= 1.0:
                drift, drift_left = -side * fade, 15
                armed.pop(L)
            elif cont and side * d >= 2.0:
                drift, drift_left = side * cont, 60
                armed.pop(L)
        x[i] = x0
    o = np.r_[x[0], x[:-1]]
    wig = np.abs(rng.normal(0, sd / 2, n))
    df = pd.DataFrame({"open": o, "high": np.maximum(o, x) + wig, "low": np.minimum(o, x) - wig, "close": x},
                      index=idx) / 1e4
    return rl.make_bars(df)


def evaluate(bars):
    tr, plc = rl.run_pair(bars, OFFS, periods=PER)
    out = {}
    for k in rl.PRIMARY:
        ev = rl.evaluate(tr[k], plc[k], OFFS, periods=PER)
        ev["quarter_t"] = rl.quarter_diff_t(tr[k], plc[k], OFFS, periods=PER)
        out[k] = rl.apply_quarter_criterion(ev)
    return out, tr


def test_planted_fade_recovered():
    ev, _ = evaluate(synth(1, fade=1.0))
    f = ev["fade_00"]
    assert f["p_boot"] < rl.ALPHA and f["diff"]["main"] > 1.0, (f["p_boot"], f["diff"])
    assert f["quarter_t"]["t"] > f["quarter_t"]["t_crit"], f["quarter_t"]
    # the planted stall is recovered against placebo; a 5-pip target cannot pay PESSIMISTIC's
    # 3-pip spread, so only the cost criteria may fail
    assert all(r.startswith("2:") for r in f["reasons"]), f["reasons"]
    assert ev["fade_50"]["p_boot"] > rl.ALPHA          # nothing planted at half-figures


def test_planted_breakout_recovered():
    ev, _ = evaluate(synth(2, cont=0.4))
    b = ev["b60_00"]
    assert b["p_boot"] < rl.ALPHA, (b["p_boot"], b["diff"])
    assert b["quarter_t"]["t"] > b["quarter_t"]["t_crit"], b["quarter_t"]
    assert b["passes"], b["reasons"]


def test_null_does_not_pass():
    ps, mods = [], []
    for seed in (11, 12, 13):
        ev, tr = evaluate(synth(seed))
        for k, v in ev.items():
            assert not v["passes"], (seed, k)
            ps.append(v["p_boot"])
            mods.append(v["modifier"])
            # the fill model must not manufacture gross edge on a null with jumps: the mean over
            # 200 placebo sets (low variance) must be at or below zero gross, i.e. net <= -cost
            cost = rl.BASE.round_trip_bp(tr[k]["entry"].mean())
            assert v["placebo_mean"]["main"] + cost < 0.3, (seed, k, v["placebo_mean"]["main"] + cost)
    # the across-set bootstrap p alone is too liberal on a null (see the spec's correction); the
    # combined criterion 1 + 1b may fire at most once in these 12 rule-samples (alpha 0.0125 each;
    # 1 of 96 on 10-year nulls in the validation run)
    assert sum(mods) <= 1, mods


def _bars(closes, highs=None, lows=None, start="2015-01-06 01:00"):
    c = np.asarray(closes, float)
    h = c if highs is None else np.asarray(highs, float)
    lo = c if lows is None else np.asarray(lows, float)
    o = np.r_[c[0], c[:-1]]
    idx = pd.date_range(start, periods=len(c), freq="1min", tz="UTC")
    return rl.make_bars(pd.DataFrame({"open": o, "high": np.maximum(h, np.maximum(o, c)),
                                      "low": np.minimum(lo, np.minimum(o, c)), "close": c}, index=idx) / 1e4)


def test_arming_and_single_approach():
    # below 1.1000 by 20 pips (armed from below), approach, wander near, approach again: one approach
    c = [10980, 10990, 10999, 10995, 10999, 10990, 10980, 10999]
    t, L, side = rl.approaches(_bars(c), 0.0)
    assert list(t) == [2, 7] and set(L) == {11000.0} and list(side) == [1, 1]
    # never 15 pips away: no approach
    t, _, _ = rl.approaches(_bars([10990, 10999, 10995]), 0.0)
    assert len(t) == 0


def test_fade_fill_needs_trade_through_and_stop_first():
    sess_ok = lambda b: rl.session(b, "main")  # noqa: E731
    # approach at bar 1 (10999), limit 10999.0; bar 2 high exactly 10999.0 -> no fill; bar 3 trades through
    c = [10980, 10999, 10998.5, 10998.5, 10994, 10990]
    h = [10980, 10999, 10999.0, 10999.2, 10998.5, 10990]
    b = _bars(c, highs=h)
    out = rl.simulate(b, 0.0, sess_ok(b))["fade"]
    assert len(out) == 1 and round(out["entry"].iloc[0] * 1e4, 1) == 10999.0
    assert out["entry_time"].iloc[0] == b.index[3]
    # target 10994 needs low <= 10993.9: bar 5 low 10990 -> target
    assert out["reason"].iloc[0] == "target" and round(out["exit"].iloc[0] * 1e4, 1) == 10994.0
    # stop and target in the same bar -> stop (fill at worst of stop, open, close)
    c = [10980, 10999, 10998.5, 10998.5, 10998.0]
    h = [10980, 10999, 10999.0, 10999.2, 11006.0]
    lo = [10980, 10999, 10998.5, 10998.5, 10990.0]
    b = _bars(c, highs=h, lows=lo)
    out = rl.simulate(b, 0.0, sess_ok(b))["fade"]
    assert out["reason"].iloc[0] == "stop" and round(out["exit"].iloc[0] * 1e4, 1) == 11005.0


def test_breakout_fill_worst_of_and_exclusion():
    # approach from below, then a bar jumping through 11002 and closing at 11008: filled at the close
    c = [10980, 10999, 11008] + [11008] * 70
    b = _bars(c)
    out = rl.simulate(b, 0.0, rl.session(b, "main"))
    assert round(out["b60"]["entry"].iloc[0] * 1e4, 1) == 11008.0
    assert out["b60"]["reason"].iloc[0] == "time"
    # same path inside the 08:30 ET +/-15 min window (13:30 UTC in January): no trade
    b = _bars(c, start="2015-01-06 13:28")
    out = rl.simulate(b, 0.0, rl.session(b, "main"))
    assert len(out["b60"]) == 0
    # outside the 00:00-17:00 UTC window: no trade
    b = _bars(c, start="2015-01-06 18:00")
    assert len(rl.simulate(b, 0.0, rl.session(b, "main"))["b60"]) == 0


def test_placebo_offsets():
    o = rl.placebo_offsets()
    assert len(o) == 1000 and o.min() >= 10 and o.max() <= 40
    assert np.allclose(o, np.round(o, 1))
