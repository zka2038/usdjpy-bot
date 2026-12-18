"""Spec 033: BoJ-day yen premium (pre-registered 2026-12-18), in bp.

Long JPY crosses (USDJPY, EURJPY, GBPJPY, AUDJPY) over windows anchored on the JST decision date T:
A/B 16:50 ET on the previous US business day -> 16:50 ET on T's date; C same entry -> 11:00 JST on T.
Prices `weekend_gap.price_at`; costs `weekend_gap.GapCosts` with JPY pip; IBKR skim per 17:00 NY roll.
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar
from scipy.stats import kurtosis, skew

from .calendars import jp_business_days
from .config import HOLDOUT_START
from .events import stratified_compare
from .fomc_basket import SKIM_BP, _nights, _stats
from .stats import deflated_sharpe
from .weekend_gap import GapCosts, price_at

ET, JST = "America/New_York", "Asia/Tokyo"
LEGS = ("usdjpy", "eurjpy", "gbpjpy", "audjpy")
BASE = GapCosts(pip=0.01)
PESSIMISTIC = GapCosts(spread_pips=3.0, slip_pips=0.3, pip=0.01)
START, END = pd.Timestamp("2007-01-01"), pd.Timestamp("2024-12-31")
HALVES = {"2007-2015": (pd.Timestamp("2007-01-01"), pd.Timestamp("2015-12-31")),
          "2016-2024": (pd.Timestamp("2016-01-01"), pd.Timestamp("2024-12-31"))}
POST_PAPER = (pd.Timestamp("2011-01-01"), pd.Timestamp("2024-12-31"))
N_TRIALS = 7
US_BDAY = pd.offsets.CustomBusinessDay(calendar=USFederalHolidayCalendar())


def _at(day, hhmm, tz):
    return pd.Timestamp(f"{pd.Timestamp(day).date()} {hhmm}").tz_localize(tz).tz_convert("UTC")


def windows(T: pd.Timestamp) -> dict:
    prev_us = pd.Timestamp(T) - US_BDAY            # latest US business day strictly before T
    a = _at(prev_us, "16:50", ET)
    return {"A": (a, _at(T, "16:50", ET)), "C": (a, _at(T, "11:00", JST))}


def day_returns(bars: dict, days, costs: GapCosts, skim_bp: float, legs=LEGS) -> pd.DataFrame:
    """Rows (day, variant): basket (A, C) and USDJPY alone (B = window A on usdjpy)."""
    rows, hold = [], pd.Timestamp(HOLDOUT_START, tz="UTC")
    for T in days:
        for v, (a, b) in windows(T).items():
            if b >= hold:
                continue
            nights = _nights(a, b)
            per = {}
            for leg in legs:
                if leg not in bars:
                    continue
                pa, pb = price_at(bars[leg], a), price_at(bars[leg], b)
                if pa is None or pb is None:
                    continue
                g = 1e4 * np.log(pb / pa)
                per[leg] = (g, g - costs.round_trip_bp(pa) - nights * skim_bp)
            if per:
                rows.append({"day": T, "variant": v, "gross_bp": np.mean([x[0] for x in per.values()]),
                             "net_bp": np.mean([x[1] for x in per.values()]), "legs": len(per), "nights": nights})
            if v == "A" and "usdjpy" in per:
                rows.append({"day": T, "variant": "B", "gross_bp": per["usdjpy"][0],
                             "net_bp": per["usdjpy"][1], "legs": 1, "nights": nights})
    return pd.DataFrame(rows)


def events(boj: pd.DataFrame, mof_days) -> pd.DatetimeIndex:
    b = boj.reset_index()
    b = b[(b["scheduled"] == 1) & (b["decision_date"] >= START) & (b["decision_date"] <= END)]
    return pd.DatetimeIndex(sorted(set(b["decision_date"]) - _mof_excl(mof_days)))


def _mof_excl(mof_days) -> set:
    jb = jp_business_days(START.date(), (END + pd.Timedelta(days=10)).date())
    out = set()
    for d in pd.DatetimeIndex(mof_days):
        out.add(d)
        nxt = jb[jb > d]
        if len(nxt):
            out.add(nxt[0])
    return out


def control_days(boj: pd.DataFrame, mof_days) -> pd.DatetimeIndex:
    jb = jp_business_days(START.date(), END.date())
    bad = set(_mof_excl(mof_days))
    for d in pd.DatetimeIndex(boj.index):
        i = jb.searchsorted(d)
        for k in (i - 1, i, i + 1):
            if 0 <= k < len(jb):
                bad.add(jb[k])
        bad.add(d)
    return jb[~jb.isin(list(bad))]


def _between(df, a, b):
    d = pd.DatetimeIndex(df["day"])
    return df[(d >= a) & (d <= b)]


def evaluate(t: pd.DataFrame, tp: pd.DataFrame, c: pd.DataFrame, variant: str, t_bar: float = 2.0,
             n_trials: int = N_TRIALS) -> dict:
    t, tp = t[t["variant"] == variant], tp[tp["variant"] == variant]
    c = c[c["variant"] == variant]
    out = {"variant": variant, "base": _stats(t["net_bp"]), "gross": _stats(t["gross_bp"]),
           "pessimistic": _stats(tp["net_bp"]), "control_gross": _stats(c["gross_bp"]),
           "halves": {k: _stats(_between(t, *v)["net_bp"]) for k, v in HALVES.items()},
           "post_paper": _stats(_between(t, *POST_PAPER)["net_bp"])}
    if len(t) > 2 and len(c) > 2:
        out["vs_control"] = stratified_compare(t.set_index(pd.DatetimeIndex(t["day"])),
                                               c.set_index(pd.DatetimeIndex(c["day"])), col="gross_bp")
    x = t["net_bp"].dropna().to_numpy()
    if len(x) > 3 and x.std(ddof=1) > 0:
        out["dsr"] = deflated_sharpe(x.mean() / x.std(ddof=1), len(x), float(skew(x)),
                                     float(kurtosis(x, fisher=False)), n_trials)
    xp = tp["net_bp"].dropna()
    yrs = (END - START).days / 365.25
    out["annual_sharpe_pess"] = (float(xp.mean() / xp.std(ddof=1) * np.sqrt(len(xp) / yrs))
                                 if len(xp) > 2 else np.nan)
    r = []
    m, tt = out["base"]["mean_bp"], out["base"]["t"]
    if not (np.isfinite(m) and m > 0 and np.isfinite(tt) and tt >= t_bar):
        r.append(f"1: mean net <= 0 or t < {t_bar:g}")
    if not out.get("vs_control", {}).get("t", -np.inf) >= 2.5:
        r.append("2: BoJ minus weekday-matched control t < 2.5")
    h = [out["halves"][k]["mean_bp"] for k in HALVES]
    if not (all(np.isfinite(h)) and np.sign(h[0]) == np.sign(h[1]) and out["post_paper"]["mean_bp"] > 0):
        r.append("3: halves differ in sign or 2011-2024 mean <= 0")
    if not out["pessimistic"]["mean_bp"] > 0:
        r.append("4: mean net <= 0 under PESSIMISTIC")
    if not out.get("dsr", {}).get("dsr", 0) >= 0.95:
        r.append(f"5: deflated Sharpe < 0.95 at N={n_trials}")
    out["reasons"], out["passes"] = r, not r
    out["tradeable"] = bool(out["passes"] and out["annual_sharpe_pess"] >= 0.5)
    return out
