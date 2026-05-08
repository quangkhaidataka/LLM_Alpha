"""AlphaStrategy base class with operator helpers.

Inspired by Khai's Alpha-Nest template: one base class carries a library of
time-series and cross-sectional operators; each concrete alpha subclasses
this and overrides `compute_unique_feature()` to declare its idea in one
method.

Wide-format convention everywhere
    DataFrame indexed by trading-day date, columns = PERMNO. NaN where the
    firm is not in the PIT universe at that date. All operators are pandas-
    native and respect this layout.

The base class has two responsibilities:
    1. Operator library (ts_*, cs_*, math, normalization).
    2. Pipeline orchestration: `signal_to_weights` runs the standard
       cross-section -> portfolio variant -> sector-neutral chain by wrapping
       the existing src/signal/* functions, so the OOP layer reproduces the
       legacy results bit-for-bit.

Subclasses override `compute_unique_feature` (mandatory) and optionally
`compute_shared_feature` and `signal_to_weights` (e.g. for long-only
benchmarks).
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Optional

import numpy as np
import pandas as pd


class AlphaStrategy:
    """Base class. Subclass and override `compute_unique_feature()`."""

    # --- Class-level metadata (override in subclass) ---
    name: str = "base"
    direction: int = +1                # +1 = long high signal, -1 = long low
    portfolio: str = "continuous"      # continuous|decile_cap|decile_equal|long_only
    sector_neutral: bool = True
    engine_scheme: str = "v2_block30"  # v1_jt5|v2_block30|bh_block
    params: dict = {}                  # default hyperparameters

    def __init__(self, **overrides):
        merged = {**self.params, **overrides}
        self.p = SimpleNamespace(**merged)
        self.data = SimpleNamespace()  # populated by Runner.attach()

    # ------------------------------------------------------------------
    # Time-series operators (rolling along the date axis, per column)
    # ------------------------------------------------------------------
    def ts_mean(self, df: pd.DataFrame, window: int) -> pd.DataFrame:
        return df.rolling(window).mean()

    def ts_std(self, df: pd.DataFrame, window: int) -> pd.DataFrame:
        return df.rolling(window, min_periods=2).std(ddof=1)

    def ts_rank(self, df: pd.DataFrame, window: int) -> pd.DataFrame:
        """Percentile rank of the latest value within the trailing window."""
        return df.rolling(window).apply(
            lambda s: s.rank(pct=True).iloc[-1], raw=False
        )

    def ts_zscore(self, df: pd.DataFrame, window: int) -> pd.DataFrame:
        return (df - self.ts_mean(df, window)) / self.ts_std(df, window)

    def ts_decay_exp(self, df: pd.DataFrame, window: int,
                     lam: float) -> pd.DataFrame:
        """Exponentially-weighted MA. weights = lam**i over [t-window+1, t],
        normalized to sum to 1.
        """
        weights = np.array([lam ** i for i in range(window)])
        weights /= weights.sum()
        return df.rolling(window, min_periods=1).apply(
            lambda x: np.dot(weights[: len(x)], x[::-1]), raw=True
        )

    def ts_delta(self, df: pd.DataFrame, period: int = 1) -> pd.DataFrame:
        return df.diff(period)

    # ------------------------------------------------------------------
    # Cross-sectional operators (per row)
    # ------------------------------------------------------------------
    def cs_zscore(self, df: pd.DataFrame, min_firms: int = 5,
                  sigma_eps: float = 1e-8) -> pd.DataFrame:
        """Per-row z-score across firms. Rows with fewer than min_firms valid
        observations or vanishing std are returned as all-NaN."""
        n_valid = df.notna().sum(axis=1)
        mu = df.mean(axis=1)
        sigma = df.std(axis=1, ddof=1)
        z = df.sub(mu, axis=0).div(sigma, axis=0)
        bad = (n_valid < min_firms) | (sigma < sigma_eps)
        z.loc[bad] = np.nan
        return z

    def cs_rank(self, df: pd.DataFrame) -> pd.DataFrame:
        """Per-row percentile rank (NA-safe)."""
        return df.rank(axis=1, pct=True)

    def cs_demean(self, df: pd.DataFrame) -> pd.DataFrame:
        return df.sub(df.mean(axis=1), axis=0)

    # ------------------------------------------------------------------
    # Math operators
    # ------------------------------------------------------------------
    def signed_power(self, df: pd.DataFrame, p: float) -> pd.DataFrame:
        return np.sign(df) * np.abs(df) ** p

    def winsorize(self, df: pd.DataFrame, k: float = 3.0) -> pd.DataFrame:
        """Clip each row to the +/- k cross-sectional sigma band."""
        mu = df.mean(axis=1)
        sigma = df.std(axis=1, ddof=1)
        lo = (mu - k * sigma).values[:, None]
        hi = (mu + k * sigma).values[:, None]
        return df.clip(lower=pd.Series(lo.ravel(), index=df.index), axis=0).clip(
            upper=pd.Series(hi.ravel(), index=df.index), axis=0
        )

    # ------------------------------------------------------------------
    # Normalization helpers
    # ------------------------------------------------------------------
    @staticmethod
    def normalize_gross_one(df: pd.DataFrame) -> pd.DataFrame:
        """Each row -> w / sum(|w|), so gross exposure = 1 per day."""
        gross = df.abs().sum(axis=1)
        gross = gross.where(gross > 1e-12, np.nan)
        return df.div(gross, axis=0).fillna(0.0)

    @staticmethod
    def normalize_long_only(df: pd.DataFrame) -> pd.DataFrame:
        """Each row -> w / sum(w), assuming positive entries (long-only)."""
        s = df.sum(axis=1)
        s = s.where(s > 1e-12, np.nan)
        return df.div(s, axis=0).fillna(0.0)

    # ------------------------------------------------------------------
    # Wide<->long format helpers (long format is the engine's native input)
    # ------------------------------------------------------------------
    @staticmethod
    def wide_to_long(df: pd.DataFrame, value_name: str) -> pd.DataFrame:
        """Wide (date x permno) -> long (date, permno, <value>)."""
        out = df.stack(future_stack=False).rename(value_name).reset_index()
        out.columns = ["date", "permno", value_name]
        out["date"] = pd.to_datetime(out.date).dt.normalize()
        return out

    @staticmethod
    def long_to_wide(df: pd.DataFrame, value: str) -> pd.DataFrame:
        return df.pivot(index="date", columns="permno", values=value)

    # ------------------------------------------------------------------
    # Pipeline hooks -- override in subclasses
    # ------------------------------------------------------------------
    def compute_shared_feature(self) -> None:
        """Optional. Precompute features shared across portfolio variants.
        Default: no-op."""
        pass

    def compute_unique_feature(self) -> pd.DataFrame:
        """REQUIRED. Returns a wide DataFrame (date x permno) of raw alpha
        signal. Universe filter is applied in `signal_to_weights`, so
        subclasses do NOT need to mask non-PIT firms here -- but doing so is
        harmless."""
        raise NotImplementedError(
            f"{self.__class__.__name__} must override compute_unique_feature()"
        )

    def signal_to_weights(self, raw_signal_wide: pd.DataFrame) -> pd.DataFrame:
        """Default pipeline:
            wide raw -> direction -> universe mask -> long format ->
            (long-only normalize | cs zscore -> portfolio variant ->
             sector neutralize) -> long DataFrame with `weight_sn` column
             ready for the engine.
        Override for custom portfolio construction."""
        from src.signal.zscore import add_zscore
        from src.signal.portfolios import (
            continuous_weights, decile_weights,
        )
        from src.signal.sector_neutral import sector_neutralize

        # --- wide -> long, universe-filtered, direction-applied
        # The PIT universe lives at self.data.universe_long, columns date+permno
        u = self.data.universe_long
        raw_long = self.wide_to_long(raw_signal_wide, "raw_signal")
        merged = u.merge(raw_long, on=["date", "permno"], how="left")
        merged["raw_signal"] = merged.raw_signal * self.direction

        if self.portfolio == "long_only":
            # Sum each day to 1; raw should already be non-negative (e.g. mcap).
            merged["weight"] = merged.raw_signal.fillna(0.0)
            sum_per_day = merged.groupby("date").weight.transform("sum")
            sum_per_day = sum_per_day.where(sum_per_day > 1e-12, np.nan)
            merged["weight_sn"] = (merged.weight / sum_per_day).fillna(0.0)
            return merged[["date", "permno", "weight_sn"]]

        if self.portfolio == "rank_weighted":
            # Standard quant-finance rank-weighted L/S construction (Alpha101 /
            # Kakushadze 2016). For each day t:
            #   rank_i = cs percentile rank in [0, 1]
            #   centered_i = rank_i - 0.5
            #   w_i = centered_i / sum_j |centered_j|
            # Result: Σw = 0, Σ|w| = 1, dollar-neutral gross-1.
            df = merged[["date", "permno", "raw_signal"]].copy()
            valid_mask = df.raw_signal.notna()
            df["rank_cs"] = np.nan
            df.loc[valid_mask, "rank_cs"] = (
                df.loc[valid_mask].groupby("date")["raw_signal"]
                .rank(method="average", pct=True)
            )
            df["centered"] = (df.rank_cs - 0.5).fillna(0.0)
            abs_sum = df.groupby("date")["centered"].transform(lambda s: s.abs().sum())
            df["weight"] = (df.centered / abs_sum.replace(0, np.nan)).fillna(0.0)

            if self.sector_neutral:
                sn = sector_neutralize(
                    df[["date", "permno", "weight"]],
                    self.data.sector_panel_long,
                )
                return sn[["date", "permno", "weight_sn"]]
            return df[["date", "permno", "weight"]].rename(columns={"weight": "weight_sn"})

        # Dollar-neutral L/S path -- delegate to legacy pipeline for
        # bit-for-bit regression match.
        merged["n_articles"] = 1   # placeholder; add_zscore reads n_articles
                                   # only as a passthrough column
        z_panel = add_zscore(merged[["date", "permno", "raw_signal", "n_articles"]])

        if self.portfolio == "continuous":
            wdf = continuous_weights(z_panel)
        elif self.portfolio == "decile_cap":
            wdf = decile_weights(z_panel, self.data.mcap_panel_long, "cap")
        elif self.portfolio == "decile_equal":
            wdf = decile_weights(z_panel, self.data.mcap_panel_long, "equal")
        else:
            raise ValueError(f"unknown portfolio: {self.portfolio!r}")

        if self.sector_neutral:
            sn = sector_neutralize(wdf, self.data.sector_panel_long)
            return sn[["date", "permno", "weight_sn"]]
        # Skip sector neutralization -- map weight column directly
        out = wdf[["date", "permno", "weight"]].rename(columns={"weight": "weight_sn"})
        return out
