"""Spec 008, US release (NFP/CPI) post-jump continuation, on any USD pair, in basis points.

Implements `specs/008-us-release-post-jump-continuation.md` as amended 2026-12-18 (EURUSD/GBPUSD
discovery run). Bid prices, explicit costs (`weekend_gap.GapCosts`), as specs 006, 007 and 010.

  P(T)    close of the last bar labelled <= T - 1 min, at most 5 min old (`weekend_gap.price_at`).
  r5      ln(P(08:35 ET) / P(08:29 ET)) on each release day.
  signal  |r5| > 2 x median |r5| of the same release's previous 12 valid occurrences (same pair).
  trade   enter at P(08:35 ET) in r5's direction; exit A at P(10:00 ET), exit B at P(16:00 ET).
          Exit B is skipped on FOMC decision days.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import binomtest, norm

from .stats import clustered_t, min_detectable_pips
from .weekend_gap import BASE, PESSIMISTIC, GapCosts, price_at

ET = "America/New_York"
MULT, LOOKBACK = 2.0, 12
EXITS = {"A": "10:00", "B": "16:00"}
X3 = GapCosts(spread_pips=3.0, slip_pips=0.3, commission_bp=0.6)
COSTS = {"base": BASE, "pess": PESSIMISTIC, "x3": X3}
T_BAR = 3.0
ALPHA_T3 = 2 * (1 - norm.cdf(T_BAR))
_D = lambda s: pd.Timestamp(s)  # noqa: E731
PERIODS = {"main": (_D("2015-01-01"), _D("2025-01-01")), "2015-2019": (_D("2015-01-01"), _D("2020-01-01")),
           "2020-2024": (_D("2020-01-01"), _D("2025-01-01")), "2022+": (_D("2022-01-01"), _D("2025-01-01")),
           "2007-2014": (_D("2007-01-01"), _D("2015-01-01"))}


def et(day: pd.Timestamp, hhmm: str) -> pd.Timestamp:
    return pd.Timestamp(f"{pd.Timestamp(day).date()} {hhmm}").tz_localize(ET).tz_convert("UTC")


def events(bars: pd.DataFrame, cal: pd.DataFrame, fomc_dates=()) -> pd.DataFrame:
    """One row per release: r5, signal, side, entry and exit prices, gross bp per exit."""
    fd = {pd.Timestamp(d).date() for d in fomc_dates}
    rows = []
    for _, r in cal.sort_values("date").iterrows():
        d = pd.Timestamp(r["date"])
        p0, p1 = price_at(bars, et(d, "08:29")), price_at(bars, et(d, "08:35"))
        pre = price_at(bars, et(d, "08:00"))
        row = {"date": d, "release": r["release"], "p0829": p0, "p0835": p1, "p0800": pre,
               "r5": np.log(p1 / p0) if p0 and p1 else np.nan, "fomc": d.date() in fd}
        for k, hh in EXITS.items():
            row[f"p_{k}"] = price_at(bars, et(d, hh))
        rows.append(row)
    ev = pd.DataFrame(rows)
    ev["abs_r5"] = ev["r5"].abs()
    # past-only median of the same release's previous 12 valid |r5|
    ev["thr"] = np.nan
    for rel, g in ev.groupby("release"):
        a = g["abs_r5"]
        med = a.dropna().rolling(LOOKBACK, min_periods=LOOKBACK).median().shift(1)
        ev.loc[med.index, "thr"] = MULT * med
    ev["eligible"] = ev["r5"].notna() & ev["thr"].notna()
    ev["signal"] = ev["eligible"] & (ev["abs_r5"] > ev["thr"])
    ev["side"] = np.sign(ev["r5"]).fillna(0).astype(int)
    for k in EXITS:
        ok = ev["p0835"].notna() & ev[f"p_{k}"].notna() & (ev["side"] != 0)
        if k == "B":
            ok &= ~ev["fomc"]
        g = 1e4 * np.log(ev[f"p_{k}"] / ev["p0835"]) * ev["side"]
        ev[f"gross_{k}"] = np.where(ok, g, np.nan)
        for name, cm in COSTS.items():
            ev[f"net_{name}_{k}"] = ev[f"gross_{k}"] - [cm.round_trip_bp(p) if p == p else np.nan
                                                        for p in ev["p0835"]]
    ev["pre_sign"] = np.sign(np.log(ev["p0829"] / ev["p0800"]))
    return ev


def _period(ev: pd.DataFrame, per: str) -> pd.DataFrame:
    a, b = PERIODS[per]
    return ev[(ev["date"] >= a) & (ev["date"] < b)]


def _st(x: pd.Series, dates: pd.Series) -> dict:
    m = x.notna()
    x, dates = x[m], dates[m]
    n = len(x)
    if n < 2:
        return {"n": n, "mean": float(x.mean()) if n else np.nan, "t": np.nan, "mde": np.nan, "sd": np.nan}
    ct = clustered_t(x.to_numpy(), pd.to_datetime(dates).to_numpy(), 0)
    day = pd.Series(x.to_numpy(), index=pd.to_datetime(dates.to_numpy())).groupby(level=0).mean()
    return {"n": n, "n_dates": ct["n_clusters"], "mean": float(x.mean()), "t": float(ct["t_clustered"]),
            "sd": float(day.std(ddof=1)),
            "mde": min_detectable_pips(float(day.std(ddof=1)), ct["n_clusters"], alpha=ALPHA_T3)}


def evaluate(ev: pd.DataFrame, rule: str) -> dict:
    """Amendment criteria for one rule (exit 'A' or 'B') on one pair's (or pooled) events."""
    m = _period(ev, "main")
    s = m[m["signal"]]
    ns = m[m["eligible"] & ~m["signal"]]
    out = {"rule": rule}
    for c in ("base", "pess", "x3"):
        out[c] = _st(s[f"net_{c}_{rule}"], s["date"])
    out["gross"] = _st(s[f"gross_{rule}"], s["date"])
    for per in ("2015-2019", "2020-2024", "2022+", "2007-2014"):
        e = _period(ev, per)
        e = e[e["signal"]]
        out[per] = _st(e[f"net_base_{rule}"], e["date"])
    out["non_signal"] = _st(ns[f"net_base_{rule}"], ns["date"])
    out["by_release"] = {r: _st(g[f"net_base_{rule}"], g["date"]) for r, g in s.groupby("release")}
    out["signals"] = int(len(s))
    skip = s["fomc"] if rule == "B" else pd.Series(False, index=s.index)
    out["missing_price"] = int((s[f"gross_{rule}"].isna() & ~skip).sum())
    out["fomc_skipped"] = int(skip.sum())
    px = float(s["p0835"].median()) if len(s) else np.nan
    slip_comm = BASE.round_trip_bp(px) - BASE.spread_pips * BASE.pip / px * 1e4
    out["break_even_spread_pips"] = (out["gross"]["mean"] - slip_comm) * px / 1e4 / BASE.pip
    r = []
    if not (out["base"]["mean"] > 0 and out["base"]["t"] >= T_BAR):
        r.append(f"1: Base mean {out['base']['mean']:+.2f} bp, t {out['base']['t']:+.2f} (< {T_BAR})")
    if not (out["2015-2019"]["mean"] > 0 and out["2020-2024"]["mean"] > 0):
        r.append("2: <= 0 in a half")
    if not (out["pess"]["mean"] > 0 and out["x3"]["mean"] > 0):
        r.append("3: <= 0 under PESSIMISTIC or x3")
    if not (out["2022+"]["mean"] > 0):
        r.append("4: <= 0 in 2022+")
    if not (out["base"]["mean"] > out["non_signal"]["mean"]):
        r.append("5: filtered does not beat unfiltered")
    out["reasons"], out["passes"] = r, not r
    return out


def diagnostic(ev: pd.DataFrame) -> dict:
    m = _period(ev, "main")
    m = m[m["r5"].notna() & m["pre_sign"].notna() & (m["r5"] != 0) & (m["pre_sign"] != 0)]
    k = int((np.sign(m["r5"]) == m["pre_sign"]).sum())
    n = len(m)
    return {"n": n, "hit_rate": k / n if n else np.nan,
            "binom_p": binomtest(k, n, 0.5).pvalue if n else np.nan}


def clock_check(bars: pd.DataFrame, cal: pd.DataFrame) -> dict:
    """Step 0 (revised 2026-12-18, after the original check failed and before any return): ET label
    of the largest |close - open| bar in 07:20-09:44 ET on each release day. Accepted if it falls in
    08:30-08:34 ET on >= 50% of release days with bars, and in 07:30-07:34 or 09:30-09:34 ET (where a
    one-hour clock fault would put it) on <= 10%."""
    labels = []
    for d in pd.to_datetime(cal["date"]):
        a, b = et(d, "07:20"), et(d, "09:44")
        w = bars.loc[(bars.index >= a) & (bars.index <= b)]
        if len(w) == 0:
            continue
        i = (w["close"] - w["open"]).abs().idxmax()
        labels.append(i.tz_convert(ET).strftime("%H:%M"))
    lab = pd.Series(labels, dtype=object)
    share = float(lab.between("08:30", "08:34").mean()) if len(lab) else 0.0
    off = float((lab.between("07:30", "07:34") | lab.between("09:30", "09:34")).mean()) if len(lab) else 0.0
    return {"n_days": len(labels), "share_0830_0834": share, "share_hour_off": off,
            "top": lab.value_counts(normalize=True).head(5).round(3).to_dict(),
            "ok": share >= 0.50 and off <= 0.10}


def coverage(ev: pd.DataFrame) -> dict:
    m = _period(ev, "main")
    miss = m["p0835"].isna() | m["p0829"].isna() | m["p_A"].isna() | m["p_B"].isna()
    return {"releases": int(len(m)), "missing_share": float(miss.mean()), "ok": float(miss.mean()) <= 0.10}
