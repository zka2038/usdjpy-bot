"""Spec 010, round-number fade and breakout vs placebo levels, on any USD pair (bp of price).

Implements `specs/010-round-number-fade-breakout.md` as amended 2026-12-17 (USD-pair discovery
run). All prices are bid, handled internally in pips (price x 1e4, pip = 0.0001); the spread is
charged explicitly (`weekend_gap.GapCosts`), as in specs 006 and 007.

  levels   phase + k * 100 pips: phase 0 = x.xx00, 50 = x.xx50, placebo o or 50 + o, o in [10, 40].
  arming   any bar whose close is >= 15 pips from L; its side is the side armed from.
  approach first bar after an arming whose range (extended to the previous close, for gaps) comes
           within 1.5 pips of L. At most one approach per arming.
  orders   placed at the approach bar's close, live from the next bar; cancelled when a close is
           >= 15 pips from L, when the entry window / session ends, or when the fill condition is
           first met on an excluded bar.
  fade     from below: sell limit L - 1, stop L + 5, target entry - 5, time 30 min (mirror above).
  breakout from below: buy stop L + 2, stop L - 3, time exit 60 / 120 min (mirror above).
  fills    limits need a 1-tick trade-through and fill at the limit; stop-entries and protective
           stops fill at the worst of the level, the bar's open and its close; stop before target
           in one bar; an intrabar entry is stopped on its own bar if that bar reaches the stop.
  time     close of the last bar labelled <= fill bar + H; dropped if > 5 min older than that.
"""
from __future__ import annotations

import dataclasses

import numpy as np
import pandas as pd
from scipy.stats import norm
from scipy.stats import t as t_dist

from .config import HOLDOUT_START
from .stats import clustered_t, min_detectable_pips
from .weekend_gap import BASE, PESSIMISTIC, GapCosts

SPACING, ARM, BAND, TICK = 100.0, 15.0, 1.5, 0.1
FADE = dict(offset=1.0, stop=5.0, target=5.0, hold=30)
BRK = dict(offset=2.0, stop=3.0, holds=(60, 120))
EXIT_TOL_MIN = 5
X3 = GapCosts(spread_pips=3.0, slip_pips=0.3, commission_bp=0.6)
COSTS = {"base": BASE, "pess": PESSIMISTIC, "x3": X3}
N_SETS, SEED, OFF_LO, OFF_HI = 1000, 10, 10.0, 40.0
ALPHA = 0.05 / 4                                     # Bonferroni across the four primary rules
PRIMARY = ("fade_00", "fade_50", "b60_00", "b60_50")
DESCRIPTIVE = ("b120_00", "b120_50")
HOLDOUT_UTC = pd.Timestamp(HOLDOUT_START, tz="UTC")
_T = lambda s: pd.Timestamp(s, tz="UTC")  # noqa: E731
PERIODS = {"main": (_T("2015-01-01"), _T("2025-01-01")), "2015-2019": (_T("2015-01-01"), _T("2020-01-01")),
           "2020-2024": (_T("2020-01-01"), _T("2025-01-01")), "2022+": (_T("2022-01-01"), _T("2025-01-01")),
           "2007-2014": (_T("2007-01-01"), _T("2015-01-01"))}
ET = "America/New_York"


def placebo_offsets(n: int = N_SETS, seed: int = SEED) -> np.ndarray:
    """The 1,000 offsets o in [10, 40] pips, rounded to the 0.1-pip tick (shared by all pairs)."""
    o = np.random.default_rng(seed).uniform(OFF_LO, OFF_HI, n)
    return np.round(o, 1)


# ------------------------------------------------------------------------------ bar arrays

@dataclasses.dataclass
class Bars:
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    tmin: np.ndarray          # minutes since epoch (int64), bar label
    index: pd.DatetimeIndex
    excl: np.ndarray          # True: no fill allowed (+/-15 min around 08:30, 10:00, 14:00 ET)

    @property
    def n(self):
        return len(self.c)


def excluded(index: pd.DatetimeIndex) -> np.ndarray:
    loc = pd.DatetimeIndex(index).tz_convert(ET)
    m = loc.hour.to_numpy() * 60 + loc.minute.to_numpy()
    wd = loc.day_of_week.to_numpy() < 5
    out = np.zeros(len(m), bool)
    for t in (8 * 60 + 30, 10 * 60, 14 * 60):
        out |= np.abs(m - t) <= 15
    return out & wd


def make_bars(df: pd.DataFrame) -> Bars:
    """df: bid OHLC in price units with a UTC DatetimeIndex (sorted, unique)."""
    idx = pd.DatetimeIndex(df.index)
    assert idx.is_monotonic_increasing and idx.is_unique
    p = {k: np.round(df[k].to_numpy(float) * 1e4, 1) for k in ("open", "high", "low", "close")}
    tmin = (idx.as_unit("s").asi8 // 60).astype(np.int64)
    return Bars(p["open"], p["high"], p["low"], p["close"], tmin, idx, excluded(idx))


def session(bars: Bars, window: str) -> np.ndarray:
    """Session id per bar (-1 = outside the entry window). 'main': weekdays 00:00-17:00 UTC
    (id = UTC day); 'ny_pm': weekdays 12:00-16:00 New York (id = NY day)."""
    if window == "main":
        idx = bars.index
        m = idx.hour.to_numpy() * 60 + idx.minute.to_numpy()
        ok = (idx.day_of_week.to_numpy() < 5) & (m < 17 * 60)
        day = bars.tmin // 1440
    elif window == "ny_pm":
        loc = bars.index.tz_convert(ET)
        m = loc.hour.to_numpy() * 60 + loc.minute.to_numpy()
        ok = (loc.day_of_week.to_numpy() < 5) & (m >= 12 * 60) & (m < 16 * 60)
        day = (loc.tz_localize(None).as_unit("s").asi8 // 60) // 1440
    else:
        raise ValueError(window)
    return np.where(ok, day, -1).astype(np.int64)


# ------------------------------------------------------------------------------ approaches

def approaches(bars: Bars, phase: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(bar index, level in pips, side armed from: +1 below / -1 above) of every approach."""
    c, h, l = bars.c, bars.h, bars.l
    n = len(c)
    kc = np.rint((c - phase) / SPACING).astype(np.int64)
    band_k = np.where(np.abs(c - (phase + kc * SPACING)) < ARM, kc, np.iinfo(np.int64).min)
    # run starts of band_k
    chg = np.r_[True, band_k[1:] != band_k[:-1]]
    run_start = np.maximum.accumulate(np.where(chg, np.arange(n), 0))
    # touches: [min(l, c_prev) - BAND, max(h, c_prev) + BAND] contains a level
    cp = np.r_[c[0], c[:-1]]
    lo = np.minimum(l, cp) - BAND
    hi = np.maximum(h, cp) + BAND
    k_lo = np.ceil((lo - phase) / SPACING).astype(np.int64)
    k_hi = np.floor((hi - phase) / SPACING).astype(np.int64)
    cnt = np.maximum(k_hi - k_lo + 1, 0)
    cnt[0] = 0
    t = np.repeat(np.arange(n), cnt)
    if len(t) == 0:
        e = np.array([], np.int64)
        return e, np.array([], float), e
    first = np.repeat(np.cumsum(cnt) - cnt, cnt)
    k = k_lo[t] + (np.arange(len(t)) - first)
    # last bar s < t whose close arms level k (band_k[s] != k)
    prev_in = band_k[t - 1] == k
    s = np.where(prev_in, run_start[t - 1] - 1, t - 1)
    # previous touch of the same level
    order = np.lexsort((t, k))
    ts, ks = t[order], k[order]
    prev_touch = np.full(len(t), -1, np.int64)
    same = np.r_[False, ks[1:] == ks[:-1]]
    pt = np.where(same, np.r_[-1, ts[:-1]], -1)
    prev_touch[order] = pt
    ok = (s >= 0) & (s > prev_touch)
    t, k, s = t[ok], k[ok], s[ok]
    L = phase + k * SPACING
    side = np.where(c[s] < L, 1, -1)
    o = np.argsort(t, kind="stable")
    return t[o], L[o], side[o]


# ------------------------------------------------------------------------------ simulation

def _first_true(m: np.ndarray) -> np.ndarray:
    """Column index of the first True per row, or -1."""
    any_ = m.any(axis=1)
    return np.where(any_, m.argmax(axis=1), -1)


def _orders(bars: Bars, sess: np.ndarray, t: np.ndarray, L: np.ndarray, side: np.ndarray,
            rule: str, W: int = 240):
    """Fill bar index (-1: no fill) and fill price for each approach. rule 'fade' or 'brk'.
    Trade direction: fade = -side (sell from below), breakout = +side."""
    n = bars.n
    fill_i = np.full(len(t), -1, np.int64)
    fill_p = np.full(len(t), np.nan)
    todo = np.arange(len(t))
    start = t + 1
    alive_prev = np.ones(len(t), bool)          # no cancellation before `start`
    while len(todo):
        tt, LL, sd, st = t[todo], L[todo], side[todo], start[todo]
        j = st[:, None] + np.arange(W)[None, :]
        valid = j < n
        jj = np.minimum(j, n - 1)
        win = valid & (sess[jj] == sess[tt][:, None])
        far = np.abs(bars.c[jj] - LL[:, None]) >= ARM
        # alive at column m: all columns <= m in window, no far close in columns < m
        dead = ~win | np.c_[np.zeros((len(todo), 1), bool), np.cumsum(far, axis=1)[:, :-1] > 0]
        alive = np.cumsum(dead, axis=1) == 0
        hh, ll, oo, cc = bars.h[jj], bars.l[jj], bars.o[jj], bars.c[jj]
        if rule == "fade":
            P = (LL - sd * FADE["offset"])[:, None]
            cond = np.where(sd[:, None] > 0, hh >= P + TICK - 1e-9, ll <= P - TICK + 1e-9)
            price = np.broadcast_to(P, cond.shape)
        else:
            T = (LL + sd * BRK["offset"])[:, None]
            cond = np.where(sd[:, None] > 0, hh >= T - 1e-9, ll <= T + 1e-9)
            price = np.where(sd[:, None] > 0, np.maximum(np.maximum(T, oo), cc),
                             np.minimum(np.minimum(T, oo), cc))
        f = _first_true(cond & alive)
        rows = np.arange(len(todo))
        got = f >= 0
        gi = jj[rows[got], f[got]]
        ok = ~bars.excl[gi]
        fill_i[todo[got][ok]] = gi[ok]
        fill_p[todo[got][ok]] = price[rows[got], f[got]][ok]
        # unresolved: still alive at the last column and inside data
        unres = ~got & alive[:, -1] & valid[:, -1]
        todo = todo[unres]
        start[todo] = start[todo] + W
    return fill_i, fill_p


def _trades(bars: Bars, fi: np.ndarray, fp: np.ndarray, d: np.ndarray, stop: np.ndarray,
            target: np.ndarray | None, H: int):
    """Exit price, exit bar index and reason for each filled trade (direction d = +1 long)."""
    n = bars.n
    m = len(fi)
    if m == 0:
        e = np.array([], float)
        return e, np.array([], np.int64), np.array([], object), np.array([], bool)
    j = fi[:, None] + 1 + np.arange(H)[None, :]
    valid = j < n
    jj = np.minimum(j, n - 1)
    tgt_time = bars.tmin[fi] + H
    valid &= bars.tmin[jj] <= tgt_time[:, None]
    hh, ll, oo, cc = bars.h[jj], bars.l[jj], bars.o[jj], bars.c[jj]
    S = stop[:, None]
    long_ = d[:, None] > 0
    s_hit = valid & np.where(long_, ll <= S + 1e-9, hh >= S - 1e-9)
    s_px = np.where(long_, np.minimum(np.minimum(S, oo), cc), np.maximum(np.maximum(S, oo), cc))
    if target is not None:
        G = target[:, None]
        g_hit = valid & np.where(long_, hh >= G + TICK - 1e-9, ll <= G - TICK + 1e-9)
    else:
        g_hit = np.zeros_like(s_hit)
    fs, fg = _first_true(s_hit), _first_true(g_hit)
    BIG = H + 10
    fs_, fg_ = np.where(fs < 0, BIG, fs), np.where(fg < 0, BIG, fg)
    rows = np.arange(m)
    # time exit: last valid column
    nvalid = valid.sum(axis=1)
    last_col = nvalid - 1
    exit_px = np.full(m, np.nan)
    exit_i = np.full(m, -1, np.int64)
    reason = np.full(m, "time", dtype=object)
    has_last = last_col >= 0
    li = np.where(has_last, jj[rows, np.maximum(last_col, 0)], fi)
    stale = (bars.tmin[li] < tgt_time - EXIT_TOL_MIN) | ~has_last
    exit_px[:] = bars.c[li]
    exit_i[:] = li
    st = (fs_ <= fg_) & (fs_ < BIG)
    exit_px[st] = s_px[rows[st], fs[st]]
    exit_i[st] = jj[rows[st], fs[st]]
    reason[st] = "stop"
    gt = (fg_ < fs_)
    if target is not None:
        exit_px[gt] = target[gt]
    exit_i[gt] = jj[rows[gt], fg[gt]]
    reason[gt] = "target"
    # entry bar: intrabar fill and the bar reaches the stop -> stopped at worse of stop and close
    intrabar = fp != bars.c[fi]
    eb = intrabar & np.where(d > 0, bars.l[fi] <= stop + 1e-9, bars.h[fi] >= stop - 1e-9)
    exit_px[eb] = np.where(d[eb] > 0, np.minimum(stop[eb], bars.c[fi[eb]]), np.maximum(stop[eb], bars.c[fi[eb]]))
    exit_i[eb] = fi[eb]
    reason[eb] = "stop_entry_bar"
    dropped = stale & (reason == "time")
    return exit_px, exit_i, reason, dropped


def simulate(bars: Bars, phase: float, sess: np.ndarray, appr=None) -> dict[str, pd.DataFrame]:
    """Trades of fade, B60 and B120 at levels phase + k*100 pips, for one entry window."""
    t, L, side = approaches(bars, phase) if appr is None else appr
    ok = sess[t] >= 0
    t, L, side = t[ok], L[ok], side[ok]
    out = {}
    fi, fp = _orders(bars, sess, t, L, side, "fade")
    g = fi >= 0
    d = -side[g]
    stop = L[g] + side[g] * FADE["stop"]
    tgt = fp[g] + d * FADE["target"]
    ex, ei, rs, dr = _trades(bars, fi[g], fp[g], d, stop, tgt, FADE["hold"])
    out["fade"] = _frame(bars, fi[g], fp[g], ex, ei, rs, dr, d, L[g])
    fi, fp = _orders(bars, sess, t, L, side, "brk")
    g = fi >= 0
    d = side[g]
    stop = L[g] - side[g] * BRK["stop"]
    for H in BRK["holds"]:
        ex, ei, rs, dr = _trades(bars, fi[g], fp[g], d, stop, None, H)
        out[f"b{H}"] = _frame(bars, fi[g], fp[g], ex, ei, rs, dr, d, L[g])
    return out


def _frame(bars, fi, fp, ex, ei, rs, dr, d, L) -> pd.DataFrame:
    gross = 1e4 * np.log(ex / fp) * d
    df = pd.DataFrame({"entry_time": bars.index[fi], "exit_time": bars.index[ei], "side": d,
                       "level": L / 1e4, "entry": fp / 1e4, "exit": ex / 1e4, "reason": rs,
                       "gross_bp": gross})
    df = df[~dr].reset_index(drop=True)
    df.attrs["dropped"] = int(dr.sum())
    for name, cm in COSTS.items():
        df[f"net_{name}"] = df["gross_bp"] - (cm.spread_pips + 2 * cm.slip_pips) / df["entry"] - 2 * cm.commission_bp
    return df


# ------------------------------------------------------------------------------ aggregation

def period_sums(tr: pd.DataFrame, periods=PERIODS) -> dict[str, tuple[int, float]]:
    """(n, sum of Base net bp) per period, by entry time."""
    out = {}
    for k, (a, b) in periods.items():
        m = (tr["entry_time"] >= a) & (tr["entry_time"] < b)
        out[k] = (int(m.sum()), float(tr.loc[m, "net_base"].sum()))
    a, b = periods["main"]
    m = tr[(tr["entry_time"] >= a) & (tr["entry_time"] < b)]
    q = m["entry_time"].dt.tz_convert(None).dt.to_period("Q").astype(str)
    g = m.groupby(q)["net_base"].agg(["size", "sum"])
    out["Q"] = {k: (int(r["size"]), float(r["sum"])) for k, r in g.iterrows()}
    return out


def quarter_diff_t(tr: pd.DataFrame, plc: dict, offsets: np.ndarray, periods=PERIODS) -> dict:
    """Round-minus-placebo by calendar quarter of the main period: d_q = round mean in q minus the
    mean over placebo sets of their q means; one-sided t of mean(d_q) over quarters (quarters are
    the independent blocks; the placebo sets are not)."""
    rq = period_sums(tr, periods)["Q"]
    d = []
    for q, ns in rq.items():
        ms = [plc[float(o)]["Q"][q][1] / plc[float(o)]["Q"][q][0] for o in offsets
              if q in plc[float(o)]["Q"] and plc[float(o)]["Q"][q][0] > 0]
        if ns[0] > 0 and ms:
            d.append(ns[1] / ns[0] - float(np.mean(ms)))
    d = np.asarray(d)
    k = len(d)
    t = d.mean() / (d.std(ddof=1) / np.sqrt(k)) if k > 2 and d.std(ddof=1) > 0 else np.nan
    return {"k": k, "mean": float(d.mean()) if k else np.nan, "t": float(t),
            "t_crit": float(t_dist.ppf(1 - ALPHA, k - 1)) if k > 1 else np.nan,
            "sd": float(d.std(ddof=1)) if k > 1 else np.nan}


def rule_key(rule: str, lv: str) -> str:
    return f"{rule}_{lv}"


def run_pair(bars: Bars, offsets: np.ndarray, window: str = "main", periods=PERIODS, progress=None):
    """Round-level trades and placebo period sums for every rule.
    Returns (round_trades {rule_lv: DataFrame}, placebo {rule_lv: {phase: period sums}})."""
    sess = session(bars, window)
    round_tr = {}
    for lv, ph in (("00", 0.0), ("50", 50.0)):
        for r, df in simulate(bars, ph, sess).items():
            round_tr[rule_key(r, lv)] = df
    plc = {k: {} for k in round_tr}
    uniq = np.unique(offsets)
    for i, o in enumerate(uniq):
        for lv, base in (("00", 0.0), ("50", 50.0)):
            for r, df in simulate(bars, base + o, sess).items():
                plc[rule_key(r, lv)][float(o)] = period_sums(df, periods)
        if progress and (i + 1) % 25 == 0:
            progress(i + 1, len(uniq))
    return round_tr, plc


def _mean(ns):
    n, s = ns
    return s / n if n else np.nan


def evaluate(tr: pd.DataFrame, plc: dict, offsets: np.ndarray, periods=PERIODS, alpha=ALPHA) -> dict:
    """Spec 010 amendment criteria for one rule on one pair (or pooled, see `pool`)."""
    res = {"n": {}, "round_mean": {}, "placebo_mean": {}, "diff": {}}
    sums = period_sums(tr, periods)
    for p in periods:
        set_means = np.array([_mean(plc[float(o)][p]) for o in offsets])
        rm = _mean(sums[p])
        res["n"][p] = sums[p][0]
        res["round_mean"][p] = rm
        res["placebo_mean"][p] = float(np.nanmean(set_means)) if np.isfinite(set_means).any() else np.nan
        res["diff"][p] = rm - res["placebo_mean"][p]
        if p == "main":
            fin = set_means[np.isfinite(set_means)]
            res["p_boot"] = float(np.mean(fin >= rm)) if len(fin) and np.isfinite(rm) else np.nan
            res["placebo_sd"] = float(np.std(fin, ddof=1)) if len(fin) > 1 else np.nan
            res["placebo_n_mean"] = float(np.mean([plc[float(o)][p][0] for o in offsets]))
    a, b = periods["main"]
    m = tr[(tr["entry_time"] >= a) & (tr["entry_time"] < b)]
    for c in ("gross_bp", "net_base", "net_pess", "net_x3"):
        res[f"mean_{c}"] = float(m[c].mean()) if len(m) else np.nan
    if len(m) > 1:
        ct = clustered_t(m["net_base"].to_numpy(), m["entry_time"].dt.tz_convert(None).dt.normalize(), 0)
        res["t_day"] = ct["t_clustered"]
        res["n_days"] = ct["n_clusters"]
        sd_day = m.groupby(m["entry_time"].dt.tz_convert(None).dt.normalize())["net_base"].mean().std(ddof=1)
        res["mde_zero_bp"] = min_detectable_pips(sd_day, ct["n_clusters"], alpha=2 * alpha)
        res["reasons_exit"] = m["reason"].value_counts(normalize=True).round(3).to_dict()
    else:
        res["t_day"] = np.nan
    res["mde_diff_bp"] = (norm.ppf(1 - alpha) + norm.ppf(0.80)) * res.get("placebo_sd", np.nan)
    reasons = []
    if not (res["p_boot"] < alpha):
        reasons.append(f"1: bootstrap p {res['p_boot']:.3f} >= {alpha}")
    for c, lab in (("net_base", "Base"), ("net_pess", "PESSIMISTIC"), ("net_x3", "Base x3")):
        if not (res[f"mean_{c}"] > 0):
            reasons.append(f"2: mean net <= 0 under {lab}")
    if not (res["diff"]["2015-2019"] > 0 and res["diff"]["2020-2024"] > 0):
        reasons.append("3: round-minus-placebo <= 0 in a half")
    if not (res["round_mean"]["2022+"] > 0 and res["diff"]["2022+"] > 0):
        reasons.append("4: absent in 2022+")
    res["reasons"] = reasons
    res["passes"] = not reasons
    res["modifier"] = bool(res["p_boot"] < alpha)
    return res


def pool(trs: dict[str, pd.DataFrame], plcs: dict[str, dict], offsets: np.ndarray):
    """Pool pairs: set j's period sums add across pairs at the same offset."""
    tr = pd.concat([t.assign(pair=p) for p, t in trs.items()], ignore_index=True)
    plc = {}
    for o in np.unique(offsets):
        o = float(o)
        plc[o] = {}
        for per in PERIODS:
            n = sum(plcs[p][o][per][0] for p in plcs)
            s = sum(plcs[p][o][per][1] for p in plcs)
            plc[o][per] = (n, s)
        qs = set().union(*(plcs[p][o]["Q"].keys() for p in plcs))
        plc[o]["Q"] = {q: (sum(plcs[p][o]["Q"].get(q, (0, 0.0))[0] for p in plcs),
                           sum(plcs[p][o]["Q"].get(q, (0, 0.0))[1] for p in plcs)) for q in qs}
    return tr, plc


def apply_quarter_criterion(ev: dict) -> dict:
    """Criterion 1b (correction 2026-12-17, before any real data): the round-minus-placebo
    difference must also clear a one-sided t over calendar quarters at alpha = 0.0125. Added
    because the across-set bootstrap p rejects ~8x too often on a synthetic null (the 1,000 sets
    are strongly correlated with each other and give only a few independent comparisons)."""
    qt = ev["quarter_t"]
    if not (qt["t"] >= qt["t_crit"]):
        ev["reasons"] = ev["reasons"] + [f"1b: quarter t {qt['t']:+.2f} < {qt['t_crit']:.2f}"]
    ev["passes"] = not ev["reasons"]
    ev["modifier"] = bool(ev["p_boot"] < ALPHA and qt["t"] >= qt["t_crit"])
    ev["mde_quarter_bp"] = (t_dist.ppf(1 - ALPHA, qt["k"] - 1) + norm.ppf(0.80)) * qt["sd"] / np.sqrt(qt["k"]) \
        if qt["k"] > 1 else np.nan
    return ev
