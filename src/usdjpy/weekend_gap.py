"""Spec 006, weekend-gap reversal, on any USD pair, in basis points.

Implements `specs/006-weekend-gap-reversal.md` as amended 2026-12-04 (USD-pair discovery run).
Pair-agnostic on purpose: `costs.CostModel` and `events.quote_at`'s callers assume USDJPY
(pip 0.01, JPY-per-USD commission), so this module prices everything in bp of price and
charges its own explicit costs (`GapCosts`).

Definitions (all from the spec; times are wall-clock in New York unless stated):
  F   Friday reference: price at Fri 16:55 ET = close of the last bar labelled before it.
      Valid only if that bar ends no more than 60 min before 16:55 ET.
  O   Reopen print: OPEN of the first bar labelled at or after Sun 17:00 ET.
      Valid only if that bar starts within 120 min of 17:00 ET.
  g   ln(O / F). Signal on the past-only 5% / 95% tails of the previous 260 valid weekends
      (from SEED_START), needing at least 52 of them.
  Entry Sun 23:00 UTC (Mon 08:00 JST). Exit A Mon 07:00 UTC (16:00 JST). Exit B Mon 16:50 ET.
  Price at time T follows events.quote_at: close of the last bar labelled <= T - 1 min, if no
  older than 5 min. Bid throughout; the spread is charged in `GapCosts`.
"""
from __future__ import annotations

import dataclasses

import numpy as np
import pandas as pd

from .config import HOLDOUT_START
from .datasets import HISTDATA_EU_DST_FROM, us_eu_dst_mismatch_windows
from .stats import clustered_t, min_detectable_pips

ET = "America/New_York"
HOLDOUT_UTC = pd.Timestamp(HOLDOUT_START, tz="UTC")
SEED_START = pd.Timestamp("2010-01-01")
MAIN = (pd.Timestamp("2015-01-01"), pd.Timestamp("2024-12-31"))
HALVES = {"2015-2019": (pd.Timestamp("2015-01-01"), pd.Timestamp("2019-12-31")),
          "2020-2024": (pd.Timestamp("2020-01-01"), pd.Timestamp("2024-12-31"))}
WINDOW, MIN_HIST, TAIL = 260, 52, 0.05
F_MAX_STALE = pd.Timedelta("60min")
O_MAX_DELAY = pd.Timedelta("120min")
QUOTE_TOL = pd.Timedelta("5min")
ONE_MIN = pd.Timedelta("1min")


@dataclasses.dataclass(frozen=True)
class GapCosts:
    """Round-trip cost in bp: one spread (bid-only data: buying pays it on entry, selling on exit)
    plus slippage on both sides, plus IBKR's 0.2 bp of notional per side."""
    spread_pips: float = 1.0
    slip_pips: float = 0.1
    commission_bp: float = 0.2
    pip: float = 1e-4

    def round_trip_bp(self, price: float) -> float:
        return (self.spread_pips + 2 * self.slip_pips) * self.pip / price * 1e4 + 2 * self.commission_bp


BASE = GapCosts()
PESSIMISTIC = GapCosts(spread_pips=3.0, slip_pips=0.3)


# ------------------------------------------------------------------------------- prices

def _local(day: pd.Timestamp, hhmm: str, tz: str) -> pd.Timestamp:
    return pd.Timestamp(f"{day.date()} {hhmm}").tz_localize(tz).tz_convert("UTC")


def price_at(bars: pd.DataFrame, ts: pd.Timestamp) -> float | None:
    """Close of the last bar labelled <= ts - 1 min, if that bar is at most 5 min old."""
    idx = bars.index
    pos = idx.searchsorted(ts - ONE_MIN, side="right") - 1
    if pos < 0 or ts - (idx[pos] + ONE_MIN) > QUOTE_TOL:
        return None
    return float(bars["close"].iat[pos])


# ----------------------------------------------------------------------------- weekends

def weekends(bars: pd.DataFrame) -> pd.DataFrame:
    """One row per weekend (indexed by the Monday's date) with F, O, g and Step 0 fields.

    bars: 1-min bid OHLC (columns open, high, low, close) on a sorted, unique UTC index.
    """
    idx = bars.index
    first, last = idx[0].tz_convert(ET).normalize(), idx[-1].tz_convert(ET).normalize()
    fridays = pd.date_range(first.tz_localize(None), last.tz_localize(None), freq="W-FRI")
    rows = []
    opens, closes = bars["open"].to_numpy(), bars["close"].to_numpy()
    for fri in fridays:
        sun, mon = fri + pd.Timedelta(days=2), fri + pd.Timedelta(days=3)
        f_cut = _local(fri, "16:55", ET)
        o_cut = _local(sun, "17:00", ET)
        pf = idx.searchsorted(f_cut, side="left") - 1
        po = idx.searchsorted(o_cut, side="left")
        f_ok = pf >= 0 and f_cut - (idx[pf] + ONE_MIN) <= F_MAX_STALE
        o_ok = po < len(idx) and idx[po] - o_cut <= O_MAX_DELAY
        sun_minutes = int(idx.searchsorted(_local(sun, "19:00", ET)) - po) if po < len(idx) else 0
        row = {"monday": mon, "F": closes[pf] if f_ok else np.nan, "O": opens[po] if o_ok else np.nan,
               "f_ts": idx[pf] if pf >= 0 else pd.NaT, "o_ts": idx[po] if po < len(idx) else pd.NaT,
               "f_ok": bool(f_ok), "o_ok": bool(o_ok), "sunday_17_19_minutes": max(sun_minutes, 0)}
        rows.append(row)
    wk = pd.DataFrame(rows).set_index("monday")
    wk["valid"] = wk["f_ok"] & wk["o_ok"]
    wk["g"] = np.where(wk["valid"], np.log(wk["O"] / wk["F"]), np.nan)
    return wk


def add_signals(wk: pd.DataFrame, seed_start: pd.Timestamp = SEED_START, window: int = WINDOW,
                min_hist: int = MIN_HIST, tail: float = TAIL) -> pd.DataFrame:
    """Past-only tail thresholds. side +1 (long) after a down gap, -1 (short) after an up gap."""
    wk = wk.copy()
    g = wk["g"].where(wk["valid"] & (wk.index >= seed_start))
    hist: list[float] = []
    lo_l, hi_l, n_l, side_l = [], [], [], []
    for val in g.to_numpy():
        h = hist[-window:]
        if len(h) >= min_hist and np.isfinite(val):
            lo, hi = np.quantile(h, tail), np.quantile(h, 1 - tail)
            side = 1 if val <= lo else (-1 if val >= hi else 0)
        else:
            lo = hi = np.nan
            side = 0
        lo_l.append(lo); hi_l.append(hi); n_l.append(len(h)); side_l.append(side)
        if np.isfinite(val):
            hist.append(float(val))
    wk["lo"], wk["hi"], wk["n_hist"], wk["side"] = lo_l, hi_l, n_l, side_l
    return wk


# ------------------------------------------------------------------------------- trades

def exit_times(monday: pd.Timestamp) -> dict[str, pd.Timestamp]:
    return {"A": _local(monday, "07:00", "UTC"), "B": _local(monday, "16:50", ET)}


def trades(bars: pd.DataFrame, wk: pd.DataFrame, costs: GapCosts = BASE,
           allow_holdout: bool = False) -> pd.DataFrame:
    """One row per (signal weekend, exit). Skips weekends whose prices are missing (counted)."""
    rows = []
    for mon, w in wk[wk["side"] != 0].iterrows():
        t_in = _local(mon - pd.Timedelta(days=1), "23:00", "UTC")
        p_in = price_at(bars, t_in)
        for ex, t_out in exit_times(mon).items():
            if not allow_holdout and (t_out >= HOLDOUT_UTC or mon >= HOLDOUT_UTC.tz_localize(None)):
                continue
            p_out = price_at(bars, t_out)
            rec = {"monday": mon, "exit": ex, "side": int(w["side"]), "g_bp": 1e4 * w["g"],
                   "t_in": t_in, "t_out": t_out, "p_in": p_in, "p_out": p_out}
            if p_in is None or p_out is None:
                rec["status"] = "missing price"
                rows.append(rec)
                continue
            gross = 1e4 * np.log(p_out / p_in) * w["side"]
            path = bars.loc[t_in:t_out - ONE_MIN]
            worst = path["low"].min() if w["side"] > 0 else path["high"].max()
            rec.update({"status": "ok", "gross_bp": gross, "cost_bp": costs.round_trip_bp(p_in),
                        "net_bp": gross - costs.round_trip_bp(p_in),
                        "mae_bp": 1e4 * np.log(worst / p_in) * w["side"] if len(path) else np.nan,
                        "retraced_at_entry": (p_in - w["O"]) / (w["F"] - w["O"]) if w["F"] != w["O"] else np.nan})
            rows.append(rec)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------- statistics

def _stats(x: pd.Series) -> dict:
    x = x.dropna()
    n = len(x)
    sd = x.std(ddof=1) if n > 1 else np.nan
    return {"n": n, "mean_bp": x.mean() if n else np.nan, "sd_bp": sd,
            "t": x.mean() / (sd / np.sqrt(n)) if n > 1 and sd > 0 else np.nan,
            "mde_bp": min_detectable_pips(sd, n) if n > 1 and np.isfinite(sd) else np.nan}


def _period(tr: pd.DataFrame, a: pd.Timestamp, b: pd.Timestamp) -> pd.DataFrame:
    m = pd.DatetimeIndex(tr["monday"])
    return tr[(m >= a) & (m <= b)]


def evaluate(base: pd.DataFrame, pess: pd.DataFrame, exit: str = "B") -> dict:
    """Spec 006 (amended) kill criteria for one pair (or a pooled set) on one exit.

    Reject if: mean net <= 0 or t < 2 under BASE; different signs in 2015-19 and 2020-24;
    mean net <= 0 under PESSIMISTIC. Main window 2015-2024."""
    b = _period(base[(base["exit"] == exit) & (base["status"] == "ok")], *MAIN)
    p = _period(pess[(pess["exit"] == exit) & (pess["status"] == "ok")], *MAIN)
    out = {"exit": exit, "base": _stats(b["net_bp"]), "pessimistic": _stats(p["net_bp"]),
           "gross": _stats(b["gross_bp"]),
           "halves": {k: _stats(_period(b, *v)["net_bp"]) for k, v in HALVES.items()},
           "sides": {s: _stats(b[b["side"] == v]["net_bp"]) for s, v in (("long_after_down_gap", 1),
                                                                         ("short_after_up_gap", -1))},
           "retraced_at_entry_median": float(b["retraced_at_entry"].median()) if len(b) else np.nan,
           "mae_bp_median": float(b["mae_bp"].median()) if len(b) else np.nan}
    reasons = []
    m, t = out["base"]["mean_bp"], out["base"]["t"]
    if not (np.isfinite(m) and m > 0):
        reasons.append("mean net <= 0 under BASE")
    if not (np.isfinite(t) and t >= 2):
        reasons.append("t < 2 under BASE")
    h = [out["halves"][k]["mean_bp"] for k in HALVES]
    if not all(np.isfinite(h)) or np.sign(h[0]) != np.sign(h[1]):
        reasons.append("sign differs between 2015-2019 and 2020-2024")
    pm = out["pessimistic"]["mean_bp"]
    if not (np.isfinite(pm) and pm > 0):
        reasons.append("mean net <= 0 under PESSIMISTIC")
    out["reasons"], out["passes"] = reasons, not reasons
    return out


def evaluate_pooled(base_by_pair: dict[str, pd.DataFrame], pess_by_pair: dict[str, pd.DataFrame],
                    exit: str = "B") -> dict:
    """Pooled across pairs; trades on the same Monday form one cluster (stats.clustered_t)."""
    base = pd.concat([d.assign(pair=k) for k, d in base_by_pair.items()], ignore_index=True)
    pess = pd.concat([d.assign(pair=k) for k, d in pess_by_pair.items()], ignore_index=True)
    out = evaluate(base, pess, exit)
    b = _period(base[(base["exit"] == exit) & (base["status"] == "ok")], *MAIN)
    ct = clustered_t(b["net_bp"].to_numpy(), b["monday"].to_numpy())
    out["clustered"] = ct
    reasons = [r for r in out["reasons"] if r != "t < 2 under BASE"]
    if not (np.isfinite(ct["t_clustered"]) and ct["t_clustered"] >= 2):
        reasons.append("clustered t < 2 under BASE")
    out["reasons"], out["passes"] = reasons, not reasons
    return out


def next_step(pair_results: dict[str, dict], pooled: dict) -> str:
    """The amendment's pre-declared rule for whether USDJPY is run."""
    n_pass = sum(r["passes"] for r in pair_results.values())
    if n_pass >= 2 or pooled["passes"]:
        return (f"RUN USDJPY (counted): {n_pass}/3 pairs pass; pooled "
                f"{'passes' if pooled['passes'] else 'fails'}")
    return f"REJECT spec 006 on USD pairs; do NOT run USDJPY: {n_pass}/3 pairs pass, pooled fails"


# -------------------------------------------------------------------------------- Step 0

def clock_check(bars_index: pd.DatetimeIndex) -> pd.DataFrame:
    """Sunday reopen hour (UTC) by NY DST regime and by US/EU mismatch window from 2019.
    Correct stamps: 21 under EDT, 22 under EST. The trap-8 fault shows as 20 in the windows."""
    idx = bars_index
    gaps = (idx[1:] - idx[:-1]) > pd.Timedelta("24h")
    reopen = idx[1:][gaps]
    reopen = reopen[reopen.day_of_week == 6]
    years = range(max(idx[0].year, HISTDATA_EU_DST_FROM), idx[-1].year + 1)
    win = np.zeros(len(reopen), dtype=bool)
    for a, b in us_eu_dst_mismatch_windows(years):
        win |= (reopen >= a) & (reopen < b)
    edt = np.array([bool(t.tz_convert(ET).dst()) for t in reopen])
    df = pd.DataFrame({"hour_utc": reopen.hour, "regime": np.where(edt, "EDT", "EST"),
                       "window": np.where(win, "US/EU mismatch (2019+)", "outside")})
    return df.groupby(["window", "regime", "hour_utc"]).size().rename("reopens").reset_index()


def clock_verdict(table: pd.DataFrame) -> dict:
    """fix_dst suggestion: the fault puts most mismatch-window reopens at 20:00 UTC."""
    w = table[table["window"] != "outside"]
    o = table[table["window"] == "outside"]
    expected = np.where(o["regime"] == "EDT", 21, 22)
    share_out = (o["reopens"] * (o["hour_utc"].to_numpy() == expected)).sum() / max(o["reopens"].sum(), 1)
    n_w = int(w["reopens"].sum())
    share_w_20 = float(w.loc[w["hour_utc"] == 20, "reopens"].sum() / n_w) if n_w else np.nan
    share_w_21 = float(w.loc[w["hour_utc"] == 21, "reopens"].sum() / n_w) if n_w else np.nan
    return {"outside_share_at_expected_hour": float(share_out), "window_reopens": n_w,
            "window_share_at_20": share_w_20, "window_share_at_21": share_w_21,
            "suggest_fix_dst": bool(n_w and share_w_20 > 0.5)}


def coverage(wk: pd.DataFrame) -> pd.DataFrame:
    y = pd.DatetimeIndex(wk.index).year
    return pd.DataFrame({"weekends": wk.groupby(y).size(), "F_ok": wk["f_ok"].groupby(y).sum(),
                         "O_ok": wk["o_ok"].groupby(y).sum(), "both": wk["valid"].groupby(y).sum(),
                         "sun_17_19_min_median": wk["sunday_17_19_minutes"].groupby(y).median()})
