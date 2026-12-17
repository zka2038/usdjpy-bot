"""Fixed-clock daily window trades on any USD pair, in bp (specs 020 and 021, amendments 2026-12-17).

One trade per local weekday: enter at `t_in` and exit at `t_out` on the clock `tz`, side +1 long the
pair / -1 short. Prices follow `weekend_gap.price_at` (close of the last bar labelled <= T - 1 min, at
most 5 min old); a missing price drops the trade (counted). Costs are `weekend_gap.GapCosts`.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import HOLDOUT_START
from .stats import clustered_t, min_detectable_pips
from .weekend_gap import BASE, GapCosts, price_at

MAIN = (pd.Timestamp("2015-01-01"), pd.Timestamp("2024-12-31"))
HALVES = {"2015-2019": (pd.Timestamp("2015-01-01"), pd.Timestamp("2019-12-31")),
          "2020-2024": (pd.Timestamp("2020-01-01"), pd.Timestamp("2024-12-31"))}
HOLDOUT_UTC = pd.Timestamp(HOLDOUT_START, tz="UTC")
SKIP_MMDD = {(12, 25), (1, 1)}


def window_trades(bars: pd.DataFrame, tz: str, t_in: str, t_out: str, side: int,
                  start=MAIN[0], end=MAIN[1], costs: GapCosts = BASE) -> pd.DataFrame:
    rows = []
    for d in pd.date_range(start, end, freq="D"):
        if d.day_of_week >= 5 or (d.month, d.day) in SKIP_MMDD:
            continue
        a = pd.Timestamp(f"{d.date()} {t_in}").tz_localize(tz).tz_convert("UTC")
        b = pd.Timestamp(f"{d.date()} {t_out}").tz_localize(tz).tz_convert("UTC")
        if b >= HOLDOUT_UTC:
            continue
        p_in, p_out = price_at(bars, a), price_at(bars, b)
        rec = {"date": d, "t_in": a, "t_out": b, "side": side, "p_in": p_in, "p_out": p_out}
        if p_in is None or p_out is None:
            rec["status"] = "missing price"
        else:
            g = 1e4 * np.log(p_out / p_in) * side
            c = costs.round_trip_bp(p_in)
            rec.update(status="ok", gross_bp=g, cost_bp=c, net_bp=g - c)
        rows.append(rec)
    return pd.DataFrame(rows)


def stats(x: pd.Series) -> dict:
    x = x.dropna()
    n = len(x)
    sd = x.std(ddof=1) if n > 1 else np.nan
    return {"n": n, "mean_bp": x.mean() if n else np.nan, "sd_bp": sd,
            "t": x.mean() / (sd / np.sqrt(n)) if n > 1 and sd > 0 else np.nan,
            "mde_bp": min_detectable_pips(sd, n) if n > 1 and np.isfinite(sd) else np.nan}


def _in(tr, a, b):
    d = pd.DatetimeIndex(tr["date"])
    return tr[(d >= a) & (d <= b)]


def evaluate(base: pd.DataFrame, pess: pd.DataFrame, t_bar: float = 2.0) -> dict:
    """Reject if mean net <= 0 or t < t_bar (Base); sign differs between halves; PESS mean <= 0."""
    b = _in(base[base["status"] == "ok"], *MAIN)
    p = _in(pess[pess["status"] == "ok"], *MAIN)
    out = {"base": stats(b["net_bp"]), "pessimistic": stats(p["net_bp"]), "gross": stats(b["gross_bp"]),
           "halves": {k: stats(_in(b, *v)["net_bp"]) for k, v in HALVES.items()},
           "missing": int((base["status"] != "ok").sum())}
    me = b[pd.DatetimeIndex(b["date"]).is_month_end | (pd.DatetimeIndex(b["date"]) + pd.offsets.BDay(1)).is_month_start]
    out["month_end"] = stats(me["net_bp"])
    r = []
    m, t = out["base"]["mean_bp"], out["base"]["t"]
    if not (np.isfinite(m) and m > 0):
        r.append("mean net <= 0 under BASE")
    if not (np.isfinite(t) and t >= t_bar):
        r.append(f"t < {t_bar:g} under BASE")
    h = [out["halves"][k]["mean_bp"] for k in HALVES]
    if not all(np.isfinite(h)) or np.sign(h[0]) != np.sign(h[1]):
        r.append("sign differs between halves")
    if not (np.isfinite(out["pessimistic"]["mean_bp"]) and out["pessimistic"]["mean_bp"] > 0):
        r.append("mean net <= 0 under PESSIMISTIC")
    out["reasons"], out["passes"] = r, not r
    return out


def pooled(base_by_pair: dict[str, pd.DataFrame]) -> dict:
    b = pd.concat([_in(d[d["status"] == "ok"], *MAIN) for d in base_by_pair.values()], ignore_index=True)
    return clustered_t(b["net_bp"].to_numpy(), b["date"].to_numpy(), max_gap_days=0)
