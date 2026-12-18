"""Spec 032: month-end equity-hedge rebalancing, cross-section of eight USD pairs (no yen).

Everything here works on plain inputs (daily equity closes per currency, minute bars per pair) so
the synthetic tests can drive the same code as the real run. Rules as in spec 032 Amendment 1.
"""
from __future__ import annotations

import datetime as dt

import holidays
import numpy as np
import pandas as pd

from . import stats
from .weekend_gap import GapCosts, price_at

LONDON = "Europe/London"
CCYS = ["USD", "EUR", "GBP", "CAD", "AUD", "NZD", "CHF", "NOK", "SEK"]
# currency -> (pair, +1 if the pair is CCYUSD, -1 if USDCCY)
PAIRS = {"EUR": ("eurusd", 1), "GBP": ("gbpusd", 1), "AUD": ("audusd", 1), "NZD": ("nzdusd", 1),
         "CAD": ("usdcad", -1), "CHF": ("usdchf", -1), "NOK": ("usdnok", -1), "SEK": ("usdsek", -1)}
STALE_DAYS = 5
MIN_CCYS = 6
N_PLACEBO = 5

COSTS = {
    "base": {**{c: GapCosts() for c in ("EUR", "GBP", "AUD", "NZD", "CAD", "CHF")},
             **{c: GapCosts(spread_pips=20.0, slip_pips=2.0) for c in ("NOK", "SEK")}},
    "pessimistic": {**{c: GapCosts(spread_pips=3.0, slip_pips=0.3)
                       for c in ("EUR", "GBP", "AUD", "NZD", "CAD", "CHF")},
                    **{c: GapCosts(spread_pips=60.0, slip_pips=6.0) for c in ("NOK", "SEK")}},
}


# ------------------------------------------------------------------------------- calendar

def uk_business_days(start: dt.date, end: dt.date) -> pd.DatetimeIndex:
    hol = pd.DatetimeIndex(sorted(holidays.country_holidays(
        "UK", years=range(start.year - 1, end.year + 2)).keys()))
    d = pd.bdate_range(start, end)
    return d[~d.isin(hol)]


def schedule(start: dt.date, end: dt.date) -> pd.DataFrame:
    """One row per (month, day type). day 0 = last UK business day (trade day), k = 1..5 placebo
    days k UK business days earlier. sig_end = UK business day before the day; sig_start = previous
    month's last UK business day."""
    bd = uk_business_days(dt.date(start.year, start.month, 1) - dt.timedelta(days=40), end)
    s = pd.Series(bd)
    months = s.groupby([s.dt.year, s.dt.month])
    lasts = months.max()
    rows = []
    keys = list(lasts.index)
    for j, (y, m) in enumerate(keys):
        if dt.date(y, m, 1) < dt.date(start.year, start.month, 1) or j == 0:
            continue
        day0 = lasts[(y, m)]
        prev_last = lasts[keys[j - 1]]
        p0 = bd.get_loc(day0)
        for k in range(N_PLACEBO + 1):
            day = bd[p0 - k]
            rows.append({"month": pd.Timestamp(y, m, 1), "k": k, "day": day,
                         "sig_end": bd[p0 - k - 1], "sig_start": prev_last})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------------- inputs

def close_on_or_before(closes: pd.Series, d: pd.Timestamp, stale_days: int = STALE_DAYS):
    """Last close on or before d; None if it is more than `stale_days` business days (Mon-Fri)
    older than d (spec 032 *Rules*)."""
    pos = closes.index.searchsorted(d, side="right") - 1
    if pos < 0:
        return None
    age = np.busday_count(closes.index[pos].date(), pd.Timestamp(d).date())
    if age > stale_days:
        return None
    return float(closes.iat[pos])


def equity_signal(closes: dict[str, pd.Series], sched: pd.DataFrame) -> pd.DataFrame:
    """Raw (not demeaned) log equity return per (month, k, ccy); NaN when a close is stale."""
    out = {}
    for c, s in closes.items():
        s = s.dropna().sort_index()
        vals = []
        for a, b in zip(sched["sig_start"], sched["sig_end"]):
            pa, pb = close_on_or_before(s, a), close_on_or_before(s, b)
            vals.append(np.log(pb / pa) if pa and pb else np.nan)
        out[c] = vals
    return pd.DataFrame(out, index=pd.MultiIndex.from_frame(sched[["month", "k"]]))


def fx_returns(bars: dict[str, pd.DataFrame], sched: pd.DataFrame, exit_hhmm: str = "16:00",
               drop_years: dict[str, set] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Raw log return of each currency vs USD in bp, 15:00 -> exit London (positive = currency
    strengthens), and the entry price (for costs). USD = 0. NaN on a missing price or a dropped
    pair-year."""
    drop_years = drop_years or {}
    R, P = {"USD": np.zeros(len(sched))}, {}
    for c, (pair, sgn) in PAIRS.items():
        if c not in bars:
            R[c] = np.full(len(sched), np.nan)
            P[c] = R[c].copy()
            continue
        b = bars[c]
        r, p = [], []
        for day in sched["day"]:
            if day.year in drop_years.get(c, set()):
                r.append(np.nan); p.append(np.nan); continue
            t0 = pd.Timestamp(f"{day.date()} 15:00").tz_localize(LONDON).tz_convert("UTC")
            t1 = pd.Timestamp(f"{day.date()} {exit_hhmm}").tz_localize(LONDON).tz_convert("UTC")
            a, z = price_at(b, t0), price_at(b, t1)
            if a is None or z is None:
                r.append(np.nan); p.append(np.nan); continue
            r.append(sgn * np.log(z / a) * 1e4); p.append(a)
        R[c], P[c] = np.array(r), np.array(p)
    idx = pd.MultiIndex.from_frame(sched[["month", "k"]])
    return pd.DataFrame(R, index=idx)[CCYS], pd.DataFrame(P, index=idx)


def coverage(bars: pd.DataFrame, days) -> pd.Series:
    """Share of 15:00-16:00 London minutes present, by year, over the given days (timestamps only)."""
    idx = bars.index
    out = {}
    for d in days:
        a = pd.Timestamp(f"{pd.Timestamp(d).date()} 15:00").tz_localize(LONDON).tz_convert("UTC")
        n = idx.searchsorted(a + pd.Timedelta("60min")) - idx.searchsorted(a)
        out.setdefault(pd.Timestamp(d).year, []).append(n / 60)
    return pd.Series({y: float(np.mean(v)) for y, v in out.items()})


# ---------------------------------------------------------------------------------- panel

def panel(E: pd.DataFrame, R: pd.DataFrame) -> pd.DataFrame:
    """Long panel of demeaned E and R over currencies with both, keeping cross-sections with at
    least MIN_CCYS currencies including USD. Columns month, k, ccy, E, R, E_raw, R_raw."""
    E, R = E[CCYS], R.reindex(index=E.index)[CCYS]
    ok = E.notna() & R.notna()
    keep = (ok.sum(axis=1) >= MIN_CCYS) & ok["USD"]
    Ek, Rk, okk = E[keep].where(ok[keep]), R[keep].where(ok[keep]), ok[keep]
    Ed = Ek.sub(Ek.mean(axis=1), axis=0)
    Rd = Rk.sub(Rk.mean(axis=1), axis=0)
    out = pd.DataFrame({"E": Ed.stack(), "R": Rd.stack(), "E_raw": Ek.stack(), "R_raw": Rk.stack()})
    out.index.names = ["month", "k", "ccy"]
    out = out.dropna(subset=["E", "R"])
    return out.reset_index()[["month", "k", "ccy", "E", "R", "E_raw", "R_raw"]]


def cluster_ols(y, X, groups) -> tuple[np.ndarray, np.ndarray]:
    """OLS with CR1 cluster-robust SEs. Returns (beta, se)."""
    y, X = np.asarray(y, float), np.asarray(X, float)
    n, p = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    beta = XtX_inv @ X.T @ y
    u = y - X @ beta
    g = pd.factorize(np.asarray(groups))[0]
    G = g.max() + 1
    S = np.zeros((G, p))
    np.add.at(S, g, X * u[:, None])
    meat = S.T @ S
    c = G / (G - 1) * (n - 1) / (n - p)
    V = c * XtX_inv @ meat @ XtX_inv
    return beta, np.sqrt(np.clip(np.diag(V), 0, None))


def slope(df: pd.DataFrame) -> dict:
    """Pooled slope of demeaned R (as a return, R_bp / 1e4) on demeaned E (log return) with
    intercept, clustered by month. Same units as the paper's -0.0142."""
    if len(df) < 10 or df["month"].nunique() < 3:
        return {"b": np.nan, "se": np.nan, "t": np.nan, "months": int(df["month"].nunique()), "n": len(df)}
    X = np.column_stack([np.ones(len(df)), df["E"].to_numpy()])
    b, se = cluster_ols(df["R"].to_numpy() / 1e4, X, df["month"].to_numpy())
    return {"b": float(b[1]), "se": float(se[1]), "t": float(b[1] / se[1]),
            "months": int(df["month"].nunique()), "n": len(df), "mde": float(2.80 * se[1])}


def placebo_diff(df: pd.DataFrame) -> dict:
    """Stacked regression R = a_k + b_P E + delta (k==0) E, clustered by month."""
    ks = sorted(df["k"].unique())
    D = [(df["k"] == k).to_numpy(float) for k in ks]
    X = np.column_stack(D + [df["E"].to_numpy(), (df["k"] == 0).to_numpy(float) * df["E"].to_numpy()])
    b, se = cluster_ols(df["R"].to_numpy() / 1e4, X, df["month"].to_numpy())
    per_k = {int(k): slope(df[df["k"] == k])["b"] for k in ks}
    placebo = [v for k, v in per_k.items() if k != 0]
    return {"delta": float(b[-1]), "se": float(se[-1]), "t": float(b[-1] / se[-1]),
            "b_placebo_pooled": float(b[-2]), "b_placebo_mean": float(np.nanmean(placebo)),
            "per_k": per_k}


# ---------------------------------------------------------------------------------- rules

def weights(e: pd.Series, rule: str) -> pd.Series:
    """Signed leg units (USD 100k each) on demeaned E for one cross-section."""
    if rule in ("A", "B"):
        o = e.sort_values(kind="mergesort")
        w = pd.Series(0.0, index=e.index)
        w[o.index[:3]] = 1.0
        w[o.index[-3:]] = -1.0
        return w
    if rule == "C":
        w = -(e - e.mean())
        s = w.abs().sum()
        return w * (6.0 / s) if s > 0 else w * 0
    raise ValueError(rule)


def rule_returns(pan: pd.DataFrame, prices: pd.DataFrame | None, rule: str,
                 costs: dict[str, GapCosts] | None) -> pd.DataFrame:
    """Monthly rule return (bp per USD 100k leg unit) on the trade day: gross and net of `costs`.
    pan must hold k == 0 rows with R_raw from the rule's exit time."""
    rows = []
    for m, g in pan[pan["k"] == 0].groupby("month"):
        g = g.set_index("ccy")
        w = weights(g["E"], rule)
        gross = float((w * g["R_raw"]).sum() / 6.0)
        cost = 0.0
        if costs is not None:
            for c, wi in w.items():
                if c == "USD" or wi == 0:
                    continue
                cost += abs(wi) * costs[c].round_trip_bp(float(prices.loc[(m, 0), c]))
            cost /= 6.0
        rows.append({"month": m, "gross": gross, "net": gross - cost, "cost": cost})
    return pd.DataFrame(rows).set_index("month")


def series_stats(x: pd.Series, n_trials: int) -> dict:
    x = x.dropna()
    n = len(x)
    sd = float(x.std(ddof=1))
    sr = float(x.mean() / sd) if sd > 0 else np.nan
    skew = float(((x - x.mean()) ** 3).mean() / x.std(ddof=0) ** 3)
    kurt = float(((x - x.mean()) ** 4).mean() / x.std(ddof=0) ** 4)
    return {"n": n, "mean_bp": float(x.mean()), "sd_bp": sd, "t": sr * np.sqrt(n) if n else np.nan,
            "sr_month": sr, "sr_annual": sr * np.sqrt(12), "skew": skew, "kurt": kurt,
            "dsr": stats.deflated_sharpe(sr, n, skew, kurt, n_trials)["dsr"],
            "dsr_n4": stats.deflated_sharpe(sr, n, skew, kurt, 4)["dsr"],
            "mde_bp": stats.min_detectable_pips(sd, n)}


# ---------------------------------------------------------------------------- synthetic

def synthetic(n_months: int = 193, b: float = 0.0, seed: int = 0, e_sd: float = 0.03,
              r_sd: float = 15.0, usd_sd: float = 10.0, missing: float = 0.03,
              t_df: float | None = None, month_vol_sd: float = 0.0):
    """Synthetic (E, R) at day types 0..5. R in bp = b*1e4*E_dm on day 0 only + currency noise +
    a common USD factor; E in log units. Returns E, R, prices (all 1.0) as fx_returns would."""
    rng = np.random.default_rng(seed)
    months = pd.date_range("2008-01-01", periods=n_months, freq="MS")
    idx = pd.MultiIndex.from_product([months, range(N_PLACEBO + 1)], names=["month", "k"])
    E = pd.DataFrame(rng.normal(0.0, e_sd, (len(idx), len(CCYS))) + rng.normal(0, e_sd, (len(idx), 1)),
                     index=idx, columns=CCYS)
    usd = rng.normal(0.0, usd_sd, (len(idx), 1))
    if t_df:  # fat tails, unit variance
        z = rng.standard_t(t_df, (len(idx), len(CCYS))) / np.sqrt(t_df / (t_df - 2))
    else:
        z = rng.normal(0.0, 1.0, (len(idx), len(CCYS)))
    # month-level volatility regimes (shared by all currencies and day types of a month)
    mv = np.exp(rng.normal(0.0, month_vol_sd, n_months)).repeat(N_PLACEBO + 1)[:, None]
    R = pd.DataFrame(r_sd * z * mv + usd * mv, index=idx, columns=CCYS)
    k0 = (idx.get_level_values("k") == 0)
    Edm = E.sub(E.mean(axis=1), axis=0)
    R.loc[k0] = R.loc[k0] + b * 1e4 * Edm.loc[k0]
    # R so far is each currency's move against a world numeraire; measure it against USD instead
    R = R.sub(R["USD"], axis=0)
    R = R.where(rng.random(R.shape) > missing)
    R["USD"] = 0.0
    P = pd.DataFrame(1.0, index=idx, columns=list(PAIRS))
    return E, R, P
