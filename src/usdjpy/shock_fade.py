"""Spec 007, no-news 1-minute shock fade, on any USD pair, in basis points.

Implements `specs/007-no-news-shock-fade.md` as amended 2026-12-17 (USD-pair discovery run).
Pair-agnostic, like `weekend_gap`: prices in bp of price, explicit costs (`weekend_gap.GapCosts`).

  r      1-min bid log return, only between bars exactly 1 min apart (`vol.minute_returns`).
  s_m    median |r| of the same "hybrid" minute-of-week cell over the previous 84 days, >= 8 obs.
  shock  |r| > K * s_m, s_m > 0, neither the shock bar nor the entry bar in an exclusion window.
  entry  close of the bar 1 min after the shock bar, against the shock (bid).
  stop   1.5 x |exp(r) - 1| x entry from entry, on bid low (longs) / high (shorts) from the bar
         after entry; fills at the worst of the stop, the bar's open and the bar's close (a jump
         through the stop inside one bar is not filled at the stop). Stop beats time exit.
  exit   close of the last bar labelled <= entry + H min, no more than 5 min older than that.
  One position at a time per pair and H.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

from .config import HOLDOUT_START
from .stats import clustered_t, min_detectable_pips
from .vol import minute_of_week_key, minute_returns, seasonal_baseline
from .weekend_gap import BASE, PESSIMISTIC, GapCosts  # noqa: F401  (re-exported)

K, STOP_MULT, HORIZONS, PRIMARY_H = 5.0, 1.5, (15, 30, 60), 60
LOOKBACK, MIN_OBS, CLOCK = "84D", 8, "hybrid"
EXIT_TOL = pd.Timedelta("5min")
MAIN = (pd.Timestamp("2015-01-01", tz="UTC"), pd.Timestamp("2025-01-01", tz="UTC"))
HALVES = {"2015-2019": (pd.Timestamp("2015-01-01", tz="UTC"), pd.Timestamp("2020-01-01", tz="UTC")),
          "2020-2024": (pd.Timestamp("2020-01-01", tz="UTC"), pd.Timestamp("2025-01-01", tz="UTC"))}
N_PLACEBO, PLACEBO_SEED, PLACEBO_SPAN = 10, 7, pd.Timedelta(days=84)
HOLDOUT_UTC = pd.Timestamp(HOLDOUT_START, tz="UTC")
ALPHA_T3 = 2 * (1 - norm.cdf(3.0))

# ------------------------------------------------------------------ exclusion windows
# (timezone, HH:MM, half-width minutes, weekdays local 0=Mon) -- point events
_ALL = [("America/New_York", t, 5, range(5)) for t in ("08:30", "10:00", "14:00")] + \
       [("Europe/London", "16:00", 5, range(5))]
_PAIR_POINTS = {
    "eurusd": [("Europe/Berlin", t, 5, range(5)) for t in ("08:00", "09:00", "10:00", "11:00")],
    "gbpusd": [("Europe/London", t, 5, range(5)) for t in ("07:00", "09:30", "12:00")],
    "audusd": [("Australia/Sydney", "11:30", 5, range(5)), ("Asia/Shanghai", "10:00", 5, range(5))],
}
# (timezone, start HH:MM, end HH:MM inclusive, weekday) -- ranges
_PAIR_RANGES = {
    "eurusd": [("Europe/Berlin", "13:40", "16:00", 3)],      # Thursdays: ECB
    "gbpusd": [("Europe/London", "11:55", "13:00", 3)],      # Thursdays: BoE
    "audusd": [("Australia/Sydney", "14:25", "15:30", 1)],   # Tuesdays: RBA
}


def _mins(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def excluded(index: pd.DatetimeIndex, pair: str, fomc_dates=()) -> np.ndarray:
    """True where a minute is inside one of the amendment's fixed exclusion windows."""
    idx = pd.DatetimeIndex(index)
    out = np.zeros(len(idx), bool)
    cache = {}

    def local(tz):
        if tz not in cache:
            loc = idx.tz_convert(tz)
            cache[tz] = (loc.hour.to_numpy() * 60 + loc.minute.to_numpy(), loc.day_of_week.to_numpy(),
                         loc.normalize().tz_localize(None))
        return cache[tz]

    for tz, t, w, days in _ALL + _PAIR_POINTS[pair]:
        m, dow, _ = local(tz)
        out |= (np.abs(m - _mins(t)) <= w) & np.isin(dow, list(days))
    for tz, a, b, day in _PAIR_RANGES[pair]:
        m, dow, _ = local(tz)
        out |= (m >= _mins(a)) & (m <= _mins(b)) & (dow == day)
    m, dow, d = local("America/New_York")
    out |= (m >= _mins("16:55")) & (m <= _mins("17:10"))                       # NY roll
    if len(fomc_dates):
        fd = pd.DatetimeIndex(pd.to_datetime(list(fomc_dates))).normalize()
        out |= d.isin(fd) & (m >= _mins("13:55"))                              # FOMC afternoon
    out |= idx.tz_convert("UTC").day_of_week.to_numpy() == 6                   # Sunday session
    return out


# ------------------------------------------------------------------------- detection
def detect(bars: pd.DataFrame, pair: str, fomc_dates=(), k: float = K) -> pd.DataFrame:
    """All minutes with their return, baseline, shock flag and exclusion flag."""
    r = minute_returns(bars["close"])
    a = r.abs()
    s = seasonal_baseline(a, CLOCK, LOOKBACK, MIN_OBS)
    df = pd.DataFrame({"r": r, "s": s})
    df["excl"] = excluded(df.index, pair, fomc_dates)
    nxt = df.index + pd.Timedelta("1min")
    pos = bars.index.get_indexer(nxt)
    has_next = pos >= 0
    excl_next = np.zeros(len(df), bool)
    excl_next[has_next] = excluded(nxt[has_next], pair, fomc_dates)
    df["entry_ok"] = has_next & ~excl_next
    df["shock"] = (df["r"].abs() > k * df["s"]) & (df["s"] > 0)
    df["key"] = minute_of_week_key(df.index, CLOCK)
    return df


# ------------------------------------------------------------------------ simulation
class _Arrays:
    def __init__(self, bars: pd.DataFrame):
        self.t = bars.index.as_unit("ns").asi8                     # ns
        self.o = bars["open"].to_numpy(float)
        self.h = bars["high"].to_numpy(float)
        self.l = bars["low"].to_numpy(float)
        self.c = bars["close"].to_numpy(float)


_MIN_NS = 60 * 10**9


def _simulate(A: _Arrays, shock_ns: int, side: int, H: int, stop_dist: float | None = None,
              stop_frac: float | None = None):
    """One trade entered at the close of the bar 1 min after `shock_ns`. The stop is `stop_dist`
    in price, or `stop_frac` x the entry price. Returns (entry_ns, exit_ns, p_in, p_out, how,
    stop_dist) or None if unpriceable."""
    i = np.searchsorted(A.t, shock_ns + _MIN_NS)
    if i >= len(A.t) or A.t[i] != shock_ns + _MIN_NS:
        return None
    p_in, e_ns = A.c[i], A.t[i]
    if stop_dist is None:
        stop_dist = stop_frac * p_in
    target = e_ns + H * _MIN_NS
    j = np.searchsorted(A.t, target, side="right") - 1          # last bar labelled <= target
    if j <= i or A.t[j] < target - EXIT_TOL.value:
        return None
    lo, hi = i + 1, j + 1
    if side > 0:
        stop = p_in - stop_dist
        hit = np.nonzero(A.l[lo:hi] <= stop)[0]
        if len(hit):
            b = lo + hit[0]
            return e_ns, A.t[b], p_in, min(A.o[b], stop, A.c[b]), "stop", stop_dist
    else:
        stop = p_in + stop_dist
        hit = np.nonzero(A.h[lo:hi] >= stop)[0]
        if len(hit):
            b = lo + hit[0]
            return e_ns, A.t[b], p_in, max(A.o[b], stop, A.c[b]), "stop", stop_dist
    return e_ns, A.t[j], p_in, A.c[j], "time", stop_dist


def trades(bars: pd.DataFrame, det: pd.DataFrame, H: int, costs: GapCosts = BASE,
           allow_holdout: bool = False) -> pd.DataFrame:
    """Shock-fade trades for one horizon, one position at a time."""
    A = _Arrays(bars)
    sh = det[det["shock"] & ~det["excl"] & det["entry_ok"]]
    if not allow_holdout:
        sh = sh[sh.index < HOLDOUT_UTC - pd.Timedelta(minutes=H + 2)]
    rows, busy_until = [], -1
    for ts, row in zip(sh.index.as_unit("ns").asi8, sh.itertuples()):
        if ts <= busy_until:
            continue
        side = -int(np.sign(row.r))
        res = _simulate(A, ts, side, H, stop_frac=STOP_MULT * abs(np.expm1(row.r)))
        if res is None:
            continue
        e_ns, x_ns, p_in, p_out, how, stop_dist = res
        busy_until = x_ns
        gross = 1e4 * np.log(p_out / p_in) * side
        cost = costs.round_trip_bp(p_in)
        rows.append({"shock_time": pd.Timestamp(ts, tz="UTC"), "entry_time": pd.Timestamp(e_ns, tz="UTC"),
                     "exit_time": pd.Timestamp(x_ns, tz="UTC"), "side": side, "r_bp": 1e4 * row.r,
                     "ratio": abs(row.r) / row.s, "key": row.key, "stop_dist": stop_dist,
                     "p_in": p_in, "p_out": p_out, "how": how,
                     "gross_bp": gross, "cost_bp": cost, "net_bp": gross - cost})
    return pd.DataFrame(rows)


def placebo(bars: pd.DataFrame, det: pd.DataFrame, tr: pd.DataFrame, H: int,
            n: int = N_PLACEBO, seed: int = PLACEBO_SEED, span: pd.Timedelta = PLACEBO_SPAN) -> pd.Series:
    """Mean gross bp of `n` placebo fades per trade (index aligned with `tr`): same hybrid key,
    non-shock, non-excluded, nonzero-return minutes within +/- span, before the holdout; faded
    against their own return with the trade's H and stop distance. Costs are identical for a
    trade and its placebos, so the difference of gross equals the difference of net."""
    A = _Arrays(bars)
    rng = np.random.default_rng(seed)
    cand = det[~det["shock"] & ~det["excl"] & det["entry_ok"] & det["r"].notna() & (det["r"] != 0)
               & (det.index < HOLDOUT_UTC - pd.Timedelta(minutes=H + 2))]
    by_key = {k: (g.index.as_unit("ns").asi8, np.sign(g["r"].to_numpy())) for k, g in cand.groupby("key")}
    out = np.full(len(tr), np.nan)
    sp = span.value
    for q, row in enumerate(tr.itertuples()):
        g = by_key.get(row.key)
        if g is None:
            continue
        ts = row.shock_time.value
        a, b = np.searchsorted(g[0], ts - sp), np.searchsorted(g[0], ts + sp, side="right")
        if b <= a:
            continue
        pick = rng.choice(np.arange(a, b), size=min(n, b - a), replace=False)
        vals = []
        for p in pick:
            side = -int(g[1][p])
            res = _simulate(A, int(g[0][p]), side, H, stop_dist=row.stop_dist)
            if res is not None:
                vals.append(1e4 * np.log(res[3] / res[2]) * side)
        if vals:
            out[q] = np.mean(vals)
    return pd.Series(out, index=tr.index, name="placebo_gross_bp")


# ------------------------------------------------------------------------ statistics
def _day_stats(x: pd.Series, when: pd.Series) -> dict:
    m = x.notna().to_numpy()
    x, when = x[m], when[m]
    n = len(x)
    if n < 2:
        return {"n": n, "mean_bp": x.mean() if n else np.nan, "t_day": np.nan, "t_naive": np.nan,
                "n_days": n, "mde_bp_t3": np.nan}
    d = pd.DatetimeIndex(when).tz_convert("UTC").tz_localize(None).normalize()
    ct = clustered_t(x.to_numpy(), d, max_gap_days=0)
    cl = pd.Series(x.to_numpy()).groupby(d.to_numpy()).mean()
    return {"n": n, "mean_bp": float(x.mean()), "sd_bp": float(x.std(ddof=1)), "t_naive": ct["t_naive"],
            "t_day": ct["t_clustered"], "n_days": ct["n_clusters"],
            "mde_bp_t3": min_detectable_pips(cl.std(ddof=1), len(cl), alpha=ALPHA_T3) if len(cl) > 1 else np.nan}


def _in(tr: pd.DataFrame, a, b) -> pd.DataFrame:
    return tr[(tr["shock_time"] >= a) & (tr["shock_time"] < b)]


def evaluate(base: pd.DataFrame, pess: pd.DataFrame, plc: pd.Series | None,
             main=MAIN, halves=HALVES, costs: GapCosts = BASE) -> dict:
    """The amendment's per-pair kill criteria on one horizon's trades."""
    b, p = _in(base, *main), _in(pess, *main)
    out = {"base": _day_stats(b["net_bp"], b["shock_time"]),
           "pessimistic": _day_stats(p["net_bp"], p["shock_time"]),
           "gross": _day_stats(b["gross_bp"], b["shock_time"]),
           "halves": {k: _day_stats(_in(b, *v)["net_bp"], _in(b, *v)["shock_time"]) for k, v in halves.items()},
           "sides": {nm: _day_stats(b[b["side"] == s]["net_bp"], b[b["side"] == s]["shock_time"])
                     for nm, s in (("long_after_down_shock", 1), ("short_after_up_shock", -1))},
           "stop_share": float((b["how"] == "stop").mean()) if len(b) else np.nan}
    years = (main[1] - main[0]).days / 365.25
    out["trades_per_year"] = len(b) / years
    if len(b):
        cut = b["net_bp"].abs().quantile(0.99)
        tb = b[b["net_bp"].abs() <= cut]
        out["trimmed_top1pct"] = _day_stats(tb["net_bp"], tb["shock_time"])
        px = float(b["p_in"].median())
        slip_comm = costs.round_trip_bp(px) - costs.spread_pips * costs.pip / px * 1e4
        out["break_even_spread_pips"] = (out["gross"]["mean_bp"] - slip_comm) * px / 1e4 / costs.pip
    reasons = []
    m, t = out["base"]["mean_bp"], out["base"]["t_day"]
    if not (np.isfinite(m) and m > 0):
        reasons.append("mean net <= 0 under BASE")
    if not (np.isfinite(t) and t >= 3):
        reasons.append("day-clustered t < 3 under BASE")
    h = [out["halves"][k]["mean_bp"] for k in halves]
    if not all(np.isfinite(h)) or np.sign(h[0]) != np.sign(h[1]):
        reasons.append("sign differs between halves")
    pm = out["pessimistic"]["mean_bp"]
    if not (np.isfinite(pm) and pm > 0):
        reasons.append("mean net <= 0 under PESSIMISTIC")
    if plc is not None:
        pl = plc.loc[b.index]
        d = b["gross_bp"] - pl
        out["placebo"] = {"mean_placebo_gross_bp": float(pl.mean()), "coverage": float(pl.notna().mean()),
                          "diff": _day_stats(d, b["shock_time"])}
        td = out["placebo"]["diff"]["t_day"]
        if not (np.isfinite(td) and td >= 2):
            reasons.append("placebo difference day-clustered t < 2")
    out["reasons"], out["passes"] = reasons, not reasons
    return out


def evaluate_pooled(base_by_pair: dict, main=MAIN) -> dict:
    b = pd.concat([_in(d, *main).assign(pair=k) for k, d in base_by_pair.items()], ignore_index=True)
    return _day_stats(b["net_bp"], b["shock_time"])
