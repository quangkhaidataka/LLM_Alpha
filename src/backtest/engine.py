"""Backtest engine for a sector-neutral L/S portfolio.

Two schemes are supported (selected via `scheme` argument):

  v1_jt5  -- Jegadeesh-Titman 5-day overlapping. actual_w[t] = MA-5 of
             signal weights, evaluated daily. Mathematically each day's
             portfolio is the equal-weighted mean of 5 sub-portfolios each
             held 5 days, so per-position holding period = 5. Daily
             rebalancing distributes turnover evenly across all trading
             days. Original Phase 4 v1 implementation. Retained for
             reference / ablation.

  v2_block30 -- 30-day MA on signal weights, sampled at the FIRST XNYS
             trading day of each ISO week (Monday or first non-holiday
             post-Monday). Weight is held flat through the rest of the
             week (Tue-Fri). All turnover is concentrated on the
             rebalance day. Per-position holding period remains 5 days
             (Mon-Fri) per locked-config; the 30-day window applies to
             SIGNAL smoothing only. This is the v2 spec amendment of
             2026-05-07 (Khai authorized -- Option B2 in the
             escalation), introduced to bring annual two-way turnover
             into the [100%, 800%] sanity range.

Returns (both schemes)
    gross_ret[t]  =  sum_i  actual_w[i, t] * r[i, t]
    delta_w[t]    =  sum_i  |actual_w[i, t] - actual_w[i, t-1]|
    cost[t]       =  (round_trip_bps / 2) * delta_w[t]    in decimal
    net_ret[t]    =  gross_ret[t] - cost[t]

The 1/2 in the cost formula comes from convention: round-trip bps is the cost
of fully turning over a unit of gross exposure, but delta_w double-counts
(sells the old, buys the new). One-way turnover = delta_w / 2; cost = bps *
one-way turnover.

The +1-day "available_idx" shift is already baked into the signal weights
upstream (src/signal/score_articles.py), so weight[t] is information at t and
return[t] is realized return on day t -- no further lag needed.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DSF = ROOT / "data" / "wrds_cache" / "dsf.parquet"

# v1 (legacy) holding params
V1_HOLDING_DAYS = 5

# v2 (current locked spec, 2026-05-07) parameters
V2_SMOOTHING_DAYS = 30      # MA window applied to weight_sn
# Per-position holding remains 5 trading days (Mon-Fri block) per locked-config.

COST_BPS_RT = 5.0           # 5 bps round-trip
COST_PER_UNIT_DELTA_W = 0.00025  # = (5 bps round-trip) * 0.5

DEFAULT_SCHEME = "v2_block30"


@dataclass
class FoldDef:
    fold_id: int
    quarter: str
    test_start: pd.Timestamp
    test_end: pd.Timestamp


def load_returns() -> pd.DataFrame:
    """(date, permno, ret) sorted by (permno, date)."""
    dsf = pd.read_parquet(DSF, columns=["permno", "date", "ret"])
    dsf["date"] = pd.to_datetime(dsf.date).dt.normalize()
    dsf = dsf.dropna(subset=["ret"]).sort_values(["permno", "date"]).reset_index(drop=True)
    dsf["ret"] = dsf.ret.astype(float)
    return dsf


def _v1_actual_weights(weights: pd.DataFrame,
                       hold: int = V1_HOLDING_DAYS) -> pd.DataFrame:
    """v1 scheme: actual_w[t] = trailing-K-day mean of weight_sn per permno
    (Jegadeesh-Titman overlapping). Returns df sorted by (permno, date)
    with actual_w column appended.
    """
    df = weights[["date", "permno", "weight_sn"]].copy()
    df["date"] = pd.to_datetime(df.date).dt.normalize()
    df = df.sort_values(["permno", "date"]).reset_index(drop=True)
    df["actual_w"] = (
        df.groupby("permno")["weight_sn"]
        .transform(lambda s: s.rolling(hold, min_periods=1).mean())
    )
    return df


def _weekly_rebal_dates(all_dates: pd.DatetimeIndex) -> set:
    """First XNYS trading day of each ISO week. Returns a set of dates.

    A week is identified by (iso_year, iso_week). Within each week the
    minimum trading-day index is the rebalance day. This handles Monday
    holidays (Tuesday becomes the rebalance day in those weeks).
    """
    iso = all_dates.isocalendar()
    df = pd.DataFrame({"date": all_dates,
                       "wkid": iso.year.values * 100 + iso.week.values})
    rebal = df.groupby("wkid").date.min()
    return set(pd.to_datetime(rebal.values))


def _v2_actual_weights(weights: pd.DataFrame,
                       smoothing: int = V2_SMOOTHING_DAYS) -> pd.DataFrame:
    """v2 scheme: 30-day MA of weight_sn per permno, sampled at the first
    XNYS trading day of each ISO week, held flat through the week.

    actual_w[t] = ma_w[last_rebalance_day]   for t in [last_rebal, next_rebal)

    Returns df sorted by (permno, date) with actual_w column appended.
    """
    df = weights[["date", "permno", "weight_sn"]].copy()
    df["date"] = pd.to_datetime(df.date).dt.normalize()
    df = df.sort_values(["permno", "date"]).reset_index(drop=True)

    # Daily MA-30 of sector-neutral weights
    df["ma_w"] = (
        df.groupby("permno")["weight_sn"]
        .transform(lambda s: s.rolling(smoothing, min_periods=1).mean())
    )

    # Identify rebalance dates from the panel's date axis
    all_dates = pd.DatetimeIndex(sorted(df.date.unique()))
    rebal_set = _weekly_rebal_dates(all_dates)
    df["is_rebal"] = df.date.isin(rebal_set)

    # On rebal day -> actual_w = ma_w; otherwise NaN; ffill within permno.
    df["actual_w"] = np.where(df.is_rebal, df.ma_w, np.nan)
    df["actual_w"] = (
        df.groupby("permno")["actual_w"].transform(lambda s: s.ffill())
    )
    df["actual_w"] = df.actual_w.fillna(0.0)
    return df.drop(columns=["is_rebal"])


def _bh_actual_weights(weights: pd.DataFrame) -> pd.DataFrame:
    """Buy-and-hold scheme: weights sampled at the first XNYS day of each ISO
    week and held flat through the week. NO smoothing -- the input weight_sn
    is taken as-is. Intended for benchmark portfolios (cap-weighted /
    equal-weighted long-only) where the input weights already reflect the
    intended position (no signal-driven smoothing makes sense).
    """
    df = weights[["date", "permno", "weight_sn"]].copy()
    df["date"] = pd.to_datetime(df.date).dt.normalize()
    df = df.sort_values(["permno", "date"]).reset_index(drop=True)

    all_dates = pd.DatetimeIndex(sorted(df.date.unique()))
    rebal_set = _weekly_rebal_dates(all_dates)
    df["is_rebal"] = df.date.isin(rebal_set)

    df["actual_w"] = np.where(df.is_rebal, df.weight_sn, np.nan)
    df["actual_w"] = (
        df.groupby("permno")["actual_w"].transform(lambda s: s.ffill())
    )
    df["actual_w"] = df.actual_w.fillna(0.0)
    return df.drop(columns=["is_rebal"])


def actual_weights(weights: pd.DataFrame,
                   scheme: str = DEFAULT_SCHEME) -> pd.DataFrame:
    """Dispatcher. Returns df with 'actual_w' column added.

    scheme == 'v1_jt5'     -> 5-day JT-overlapping MA (legacy)
    scheme == 'v2_block30' -> 30-day MA, weekly Monday-block (current spec)
    scheme == 'bh_block'   -> weekly Monday-block, NO smoothing (benchmarks)
    """
    if scheme == "v1_jt5":
        return _v1_actual_weights(weights, hold=V1_HOLDING_DAYS)
    if scheme == "v2_block30":
        return _v2_actual_weights(weights, smoothing=V2_SMOOTHING_DAYS)
    if scheme == "bh_block":
        return _bh_actual_weights(weights)
    raise ValueError(f"unknown scheme: {scheme!r}")


def backtest_panel(weights: pd.DataFrame,
                   returns: pd.DataFrame,
                   scheme: str = DEFAULT_SCHEME,
                   cost_per_unit: float = COST_PER_UNIT_DELTA_W,
                   ) -> pd.DataFrame:
    """Compute daily gross/net portfolio returns for the FULL panel.

    Caller filters to test window after this; doing the rolling mean over the
    full panel keeps the smoothing-window boundary clean at test_start.

    Output columns: date, gross_ret, net_ret, turnover, gross_exp, n_long, n_short.
    """
    actual = actual_weights(weights, scheme=scheme)

    # Lagged actual_w for turnover
    actual["actual_w_lag"] = actual.groupby("permno")["actual_w"].shift(1)
    actual["delta_w"] = (actual.actual_w - actual.actual_w_lag.fillna(0.0)).abs()

    merged = actual.merge(returns[["date", "permno", "ret"]],
                          on=["date", "permno"], how="left")
    merged["ret"] = merged.ret.fillna(0.0)
    merged["weighted_ret"] = merged.actual_w * merged.ret

    daily = merged.groupby("date").agg(
        gross_ret=("weighted_ret", "sum"),
        turnover=("delta_w", "sum"),
        gross_exp=("actual_w", lambda x: x.abs().sum()),
        n_long=("actual_w", lambda x: (x > 0).sum()),
        n_short=("actual_w", lambda x: (x < 0).sum()),
    ).reset_index()
    daily["cost"] = cost_per_unit * daily.turnover
    daily["net_ret"] = daily.gross_ret - daily.cost
    return daily.sort_values("date").reset_index(drop=True)


def slice_fold(daily: pd.DataFrame, fold: FoldDef) -> pd.DataFrame:
    return daily[(daily.date >= fold.test_start) &
                 (daily.date <= fold.test_end)].reset_index(drop=True)
