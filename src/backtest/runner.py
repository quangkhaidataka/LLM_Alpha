"""BacktestRunner -- thin orchestration around AlphaStrategy.

Loads all data once. For each strategy passed in:
    1. attach() -- inject the data namespace appropriate for that alpha
    2. compute_shared_feature() -> compute_unique_feature() (raw signal panel)
    3. signal_to_weights() -> long-format weight DataFrame
    4. backtest_panel() -> daily PnL series via the engine scheme on the strategy
    5. quarter_metrics + ff5_alpha_newey_west -> per-fold rows

Results are returned as a tidy DataFrame (one row per (signal, variant,
fold)) plus a saved daily-PnL parquet per (signal, variant) for audit and
for the v3 ablation comparison framework.

This class supersedes scripts/run_backtest_sweep.py.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
import pandas_market_calendars as mcal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.alpha.base import AlphaStrategy
from src.backtest.engine import (
    backtest_panel, load_returns, slice_fold, FoldDef,
)
from src.backtest.metrics import (
    quarter_metrics, ff5_alpha_newey_west, load_ff5,
)


class BacktestRunner:
    """One-stop orchestration. Build with `BacktestRunner.from_paths()`."""

    def __init__(
        self,
        returns_long: pd.DataFrame,
        universe_long: pd.DataFrame,
        adj_prc_wide: pd.DataFrame,
        mcap_lag_wide: pd.DataFrame,
        mcap_panel_long: pd.DataFrame,
        sector_panel_long: pd.DataFrame,
        ff5: pd.DataFrame,
        folds: list[FoldDef],
        trading_days: pd.DatetimeIndex,
        articles_llm: pd.DataFrame,
        articles_vader: pd.DataFrame,
        daily_dir: Path,
    ):
        self.returns_long      = returns_long
        self.universe_long     = universe_long
        self.adj_prc_wide      = adj_prc_wide
        self.mcap_lag_wide     = mcap_lag_wide
        self.mcap_panel_long   = mcap_panel_long
        self.sector_panel_long = sector_panel_long
        self.ff5               = ff5
        self.folds             = folds
        self.trading_days      = trading_days
        self.articles_llm      = articles_llm
        self.articles_vader    = articles_vader
        self.daily_dir         = daily_dir

    # ------------------------------------------------------------------
    # Loader: build all wide / long data panels once
    # ------------------------------------------------------------------
    @classmethod
    def from_paths(cls) -> "BacktestRunner":
        print("Loading inputs ...", flush=True)
        # CRSP returns (long)
        returns_long = load_returns()

        # PIT universe (long, date+permno only) -- already saved upstream
        u_long = pd.read_parquet(ROOT / "data" / "universe" / "sp100_pit.parquet")
        u_long["date"] = pd.to_datetime(u_long.date).dt.normalize()
        u_long = u_long[["date", "permno"]].sort_values(["date", "permno"]).reset_index(drop=True)

        # Adj price wide (for momentum + benchmark mcap)
        dsf = pd.read_parquet(
            ROOT / "data" / "wrds_cache" / "dsf.parquet",
            columns=["permno", "date", "prc", "shrout", "cfacpr"],
        )
        dsf["date"] = pd.to_datetime(dsf.date).dt.normalize()
        dsf["adj_prc"] = dsf.prc.abs() / dsf.cfacpr.replace(0, np.nan)
        dsf["mcap"] = dsf.prc.abs() * dsf.shrout * 1000.0
        # Lag mcap by 1 trading day per permno (no look-ahead for cap weighting)
        dsf = dsf.sort_values(["permno", "date"]).reset_index(drop=True)
        dsf["mcap_lag"] = dsf.groupby("permno")["mcap"].shift(1)

        # Wide mcap_lag, masked to PIT universe
        mcap_lag_long = u_long.merge(
            dsf[["date", "permno", "mcap_lag"]], on=["date", "permno"], how="left"
        )
        mcap_lag_wide = mcap_lag_long.pivot(
            index="date", columns="permno", values="mcap_lag"
        )

        # Wide adj_prc -- NOT masked to universe (momentum needs full history
        # for shifts back to 1 year ago, even if firm just entered)
        adj_prc_wide = (
            dsf.dropna(subset=["adj_prc"])
            .pivot_table(index="date", columns="permno", values="adj_prc")
        )

        # Mcap panel for decile_cap weighting (long format, what
        # legacy decile_weights expects)
        mcap_panel_long = (
            dsf.dropna(subset=["mcap"])[["date", "permno", "mcap"]].copy()
        )

        # Sector panel (long, with PATCHES applied via existing helper)
        from src.signal.sector_neutral import load_sector_panel
        sector_panel_long = load_sector_panel()

        # FF5
        ff5 = load_ff5()

        # Folds
        folds_df = pd.read_csv(
            ROOT / "results" / "folds.csv",
            parse_dates=["test_start", "test_end"],
        )
        folds = [
            FoldDef(int(r.fold_id), str(r.quarter), r.test_start, r.test_end)
            for _, r in folds_df.iterrows()
        ]

        # Trading days (XNYS, full project range)
        xnys = mcal.get_calendar("XNYS")
        trading_days = pd.DatetimeIndex(
            xnys.valid_days(start_date="2019-01-01", end_date="2025-06-30")
        ).tz_localize(None).normalize()

        # Pre-scored article files
        articles_llm = pd.read_parquet(ROOT / "data" / "signals" / "article_scored.parquet")
        articles_vader = pd.read_parquet(
            ROOT / "data" / "signals" / "article_scored_vader.parquet"
        )

        # Rich article DataFrame (with raw LLM fields novelty, specificity,
        # tense, event_type, industry_relevance) used by the v6 alphas.
        # Inner-join llm_features (raw fields) with article_scored (permno +
        # available_idx) so each row has all metadata in one table.
        llm_features = pd.read_parquet(
            ROOT / "data" / "extraction" / "llm_features.parquet"
        )
        llm_features = llm_features[llm_features.valid == True].copy()
        articles_rich = articles_llm.merge(
            llm_features[["article_id", "novelty", "specificity",
                          "tense", "event_type", "industry_relevance"]],
            on="article_id", how="inner",
        )

        daily_dir = ROOT / "data" / "results"
        daily_dir.mkdir(exist_ok=True)

        runner = cls(
            returns_long=returns_long,
            universe_long=u_long,
            adj_prc_wide=adj_prc_wide,
            mcap_lag_wide=mcap_lag_wide,
            mcap_panel_long=mcap_panel_long,
            sector_panel_long=sector_panel_long,
            ff5=ff5,
            folds=folds,
            trading_days=trading_days,
            articles_llm=articles_llm,
            articles_vader=articles_vader,
            daily_dir=daily_dir,
        )
        runner.articles_rich = articles_rich
        return runner

    # ------------------------------------------------------------------
    # Inject the data namespace a strategy needs
    # ------------------------------------------------------------------
    def attach(self, strategy: AlphaStrategy) -> AlphaStrategy:
        strategy.data.universe_long     = self.universe_long
        strategy.data.adj_prc           = self.adj_prc_wide
        strategy.data.mcap_lag_wide     = self.mcap_lag_wide
        strategy.data.mcap_panel_long   = self.mcap_panel_long
        strategy.data.sector_panel_long = self.sector_panel_long
        strategy.data.trading_days      = self.trading_days

        # Article-based strategies opt in via `articles_source`
        src = getattr(strategy, "articles_source", None)
        if src == "llm":
            strategy.data.articles = self.articles_llm
        elif src == "rich":
            strategy.data.articles = self.articles_rich
        elif src == "vader":
            strategy.data.articles = self.articles_vader
        return strategy

    # ------------------------------------------------------------------
    # Run one strategy through the full backtest
    # ------------------------------------------------------------------
    def run(self, strategy: AlphaStrategy,
            scheme: str | None = None,
            save_daily: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
        scheme = scheme or strategy.engine_scheme
        self.attach(strategy)
        strategy.compute_shared_feature()
        raw_wide = strategy.compute_unique_feature()
        weights_long = strategy.signal_to_weights(raw_wide)

        # Engine
        daily = backtest_panel(weights_long, self.returns_long, scheme=scheme)
        if save_daily:
            daily.to_parquet(
                self.daily_dir / f"daily_{strategy.portfolio}_{strategy.name}.parquet",
                index=False,
            )

        # Per-fold + pooled metrics
        rows = []
        for fd in self.folds:
            fd_daily = slice_fold(daily, fd)
            qm = quarter_metrics(fd_daily)
            fa = ff5_alpha_newey_west(fd_daily, self.ff5, lags=5)
            rows.append({
                "fold_id": fd.fold_id, "quarter": fd.quarter,
                "signal": strategy.name, "variant": strategy.portfolio,
                **qm, **fa,
            })
        pooled = daily[
            (daily.date >= self.folds[0].test_start) &
            (daily.date <= self.folds[-1].test_end)
        ]
        qm_p = quarter_metrics(pooled)
        fa_p = ff5_alpha_newey_west(pooled, self.ff5, lags=5)
        rows.append({
            "fold_id": 0, "quarter": "POOLED",
            "signal": strategy.name, "variant": strategy.portfolio,
            **qm_p, **fa_p,
        })
        return daily, pd.DataFrame(rows)

    # ------------------------------------------------------------------
    # Sweep many strategies x variants and assemble a summary
    # ------------------------------------------------------------------
    def sweep(self, strategies: Iterable[AlphaStrategy],
              variants: Iterable[str] | None = None) -> pd.DataFrame:
        """For each strategy, run all requested portfolio variants. If a
        strategy has `portfolio` already pinned (e.g. long_only benchmark),
        only that one runs."""
        all_rows = []
        for s in strategies:
            run_variants = (
                [s.portfolio] if s.portfolio == "long_only" else
                (list(variants) if variants is not None
                 else ["continuous", "decile_cap", "decile_equal"])
            )
            for var in run_variants:
                # Re-instantiate with overridden portfolio so each run is independent
                cls = type(s)
                inst = cls(**vars(s.p))
                inst.portfolio = var
                print(f"\n[{inst.name} / {var} / scheme={inst.engine_scheme}]")
                _, rows = self.run(inst)
                all_rows.append(rows)
        return pd.concat(all_rows, ignore_index=True)
