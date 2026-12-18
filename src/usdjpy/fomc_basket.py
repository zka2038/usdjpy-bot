"""Spec 030: FOMC-day short-USD basket (pre-registered 2026-12-17), in bp, pair-agnostic.

Windows (ET): A 16:00 T-1 -> S-5min T (short USD); B 16:00 T-1 -> 16:00 T (short USD);
C S+5min -> 16:00 T (long USD). Prices by `weekend_gap.price_at`; costs `weekend_gap.GapCosts`
plus the IBKR skim per 17:00 New York roll crossed. Basket = mean over pairs with both prices.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar
from scipy.stats import kurtosis, skew

from .config import HOLDOUT_START
from .events import stratified_compare
from .stats import deflated_sharpe, min_detectable_pips
from .weekend_gap import BASE, PESSIMISTIC, GapCosts, price_at

ET = "America/New_York"
SHORT_USD = {"eurusd": 1, "gbpusd": 1, "audusd": 1, "nzdusd": 1, "usdcad": -1, "usdchf": -1}
SKIM_BP = {"base": 2.0 / 365 * 100, "pessimistic": 2.5 / 365 * 100}    # bp of notional a night
START, END = pd.Timestamp("2007-01-01"), pd.Timestamp("2024-12-31")
HALVES = {"2007-2015": (pd.Timestamp("2007-01-01"), pd.Timestamp("2015-12-31")),
          "2016-2024": (pd.Timestamp("2016-01-01"), pd.Timestamp("2024-12-31"))}
POST_PAPER = (pd.Timestamp("2011-01-01"), pd.Timestamp("2024-12-31"))
N_TRIALS = 4
BDAY = pd.offsets.CustomBusinessDay(calendar=USFederalHolidayCalendar())


def _et(day: pd.Timestamp, hhmm: str) -> pd.Timestamp:
    return pd.Timestamp(f"{pd.Timestamp(day).date()} {hhmm}").tz_localize(ET).tz_convert("UTC")


def control_s(day: pd.Timestamp) -> str:
    return "14:15" if day < pd.Timestamp("2013-03-20") else "14:00"


def windows(day: pd.Timestamp, s_hhmm: str) -> dict:
    prev = day - BDAY
    s = _et(day, s_hhmm)
    return {"A": (_et(prev, "16:00"), s - pd.Timedelta("5min"), +1),
            "B": (_et(prev, "16:00"), _et(day, "16:00"), +1),
            "C": (s + pd.Timedelta("5min"), _et(day, "16:00"), -1)}


def _nights(a: pd.Timestamp, b: pd.Timestamp) -> int:
    """17:00 New York rolls crossed between a and b."""
    n, d = 0, a.tz_convert(ET).tz_localize(None).normalize()
    while True:
        roll = _et(d, "17:00")
        if roll > b:
            return n
        if roll > a:
            n += 1
        d = d + pd.Timedelta(days=1)


def day_returns(bars_by_pair: dict, days, s_of_day, costs: GapCosts, skim_bp: float) -> pd.DataFrame:
    """Rows (day, variant): basket gross/net bp and pairs used. `s_of_day(day)` gives S as HH:MM."""
    rows = []
    holdout = pd.Timestamp(HOLDOUT_START, tz="UTC")
    for day in days:
        for v, (a, b, dirn) in windows(day, s_of_day(day)).items():
            if b >= holdout:
                continue
            nights = _nights(a, b)
            g, n_ = [], []
            for pair, bars in bars_by_pair.items():
                pa, pb = price_at(bars, a), price_at(bars, b)
                if pa is None or pb is None:
                    continue
                side = dirn * SHORT_USD[pair]
                gross = 1e4 * np.log(pb / pa) * side
                g.append(gross)
                n_.append(gross - costs.round_trip_bp(pa) - nights * skim_bp)
            if g:
                rows.append({"day": day, "variant": v, "gross_bp": float(np.mean(g)),
                             "net_bp": float(np.mean(n_)), "pairs": len(g), "nights": nights})
    return pd.DataFrame(rows)


def events(fomc: pd.DataFrame) -> pd.DataFrame:
    f = fomc.reset_index()
    f = f[(f["scheduled"] == 1) & (f["decision_date"] >= START) & (f["decision_date"] <= END)]
    return f.set_index("decision_date")[["statement_time_et", "sep"]]


def control_days(fomc: pd.DataFrame) -> pd.DatetimeIndex:
    bd = pd.date_range(START, END, freq=BDAY)
    bad = set()
    for d in pd.DatetimeIndex(fomc.index):
        for k in (-1, 0, 1):
            bad.add(d + k * BDAY)
    return bd[~bd.isin(list(bad))]


def _stats(x: pd.Series) -> dict:
    x = x.dropna()
    n, sd = len(x), x.std(ddof=1)
    return {"n": n, "mean_bp": float(x.mean()) if n else np.nan, "sd_bp": float(sd) if n > 1 else np.nan,
            "t": float(x.mean() / (sd / np.sqrt(n))) if n > 1 and sd > 0 else np.nan,
            "mde_bp": min_detectable_pips(sd, n) if n > 1 else np.nan}


def _between(df, a, b):
    d = pd.DatetimeIndex(df["day"])
    return df[(d >= a) & (d <= b)]


def evaluate(treat: pd.DataFrame, treat_p: pd.DataFrame, ctrl: pd.DataFrame, variant: str,
             t_bar: float = 2.0, n_trials: int = N_TRIALS, events_per_year: float = 8.0) -> dict:
    t = treat[treat["variant"] == variant]
    tp = treat_p[treat_p["variant"] == variant]
    c = ctrl[ctrl["variant"] == variant]
    out = {"variant": variant, "base": _stats(t["net_bp"]), "gross": _stats(t["gross_bp"]),
           "pessimistic": _stats(tp["net_bp"]), "control_gross": _stats(c["gross_bp"]),
           "halves": {k: _stats(_between(t, *v)["net_bp"]) for k, v in HALVES.items()},
           "post_paper": _stats(_between(t, *POST_PAPER)["net_bp"])}
    if len(t) > 2 and len(c) > 2:
        out["vs_control"] = stratified_compare(t.set_index(pd.DatetimeIndex(t["day"])),
                                               c.set_index(pd.DatetimeIndex(c["day"])), col="gross_bp")
    x = t["net_bp"].dropna().to_numpy()
    if len(x) > 3 and x.std(ddof=1) > 0:
        sr = x.mean() / x.std(ddof=1)
        out["dsr"] = deflated_sharpe(sr, len(x), float(skew(x)), float(kurtosis(x, fisher=False)), n_trials)
    xp = tp["net_bp"].dropna()
    out["annual_sharpe_pess"] = float(xp.mean() / xp.std(ddof=1) * np.sqrt(events_per_year)) if len(xp) > 2 else np.nan
    r = []
    m, tt = out["base"]["mean_bp"], out["base"]["t"]
    if not (np.isfinite(m) and m > 0 and np.isfinite(tt) and tt >= t_bar):
        r.append(f"1: mean net <= 0 or t < {t_bar:g}")
    vc = out.get("vs_control", {}).get("t", np.nan)
    if not (np.isfinite(vc) and vc >= 2):
        r.append("2: FOMC minus weekday-matched control t < 2")
    h = [out["halves"][k]["mean_bp"] for k in HALVES]
    if not (all(np.isfinite(h)) and np.sign(h[0]) == np.sign(h[1]) and out["post_paper"]["mean_bp"] > 0):
        r.append("3: halves differ in sign or 2011-2024 mean <= 0")
    if not (out["pessimistic"]["mean_bp"] > 0):
        r.append("4: mean net <= 0 under PESSIMISTIC")
    if not out.get("dsr", {}).get("dsr", 0) >= 0.95:
        r.append(f"5: deflated Sharpe < 0.95 at N={n_trials}")
    out["reasons"], out["passes"] = r, not r
    out["tradeable"] = bool(out["passes"] and out["annual_sharpe_pess"] >= 0.5)
    return out


def clock_check(bars_by_pair: dict, ev: pd.DataFrame, tol_min: int = 2) -> pd.DataFrame:
    """Step 0: per event and pair, the minute of the largest |1-min return| 12:00-15:30 ET;
    share within +/- tol of S, by statement time (regime). Unsigned only."""
    rows = []
    for day, row in ev.iterrows():
        a, b = _et(day, "12:00"), _et(day, "15:30")
        s = _et(day, row["statement_time_et"])
        for pair, bars in bars_by_pair.items():
            w = bars["close"].loc[a:b]
            if len(w) < 60:
                continue
            r = np.log(w).diff().abs()
            r = r[w.index.to_series().diff() == pd.Timedelta("1min")]
            if r.empty:
                continue
            at = r.idxmax()
            rows.append({"day": day, "pair": pair, "S": row["statement_time_et"],
                         "off_min": (at - s) / pd.Timedelta("1min")})
    df = pd.DataFrame(rows)
    df["hit"] = df["off_min"].abs() <= tol_min
    return df
