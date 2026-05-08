---
name: run-walk-forward-backtest
description: Use when the user wants to run the 12-quarter walk-forward out-of-sample backtest with purged-embargo CV across all three portfolio variants and the full baseline ladder (random / momentum / VADER / LLM). Computes per-window Sharpe, FF5 alpha + t-stat, max drawdown, turnover, and hit rate. Trigger phrases include "run backtest", "walk-forward", "OOS evaluation", "compute Sharpe", "evaluate strategy". Runs after build-cross-sectional-signal.
---

# run-walk-forward-backtest

Executes the locked evaluation protocol: 12 quarterly OOS windows from Q1 2023 through Q4 2025, with purged-embargo CV, across 3 portfolio variants × 4 baselines.

## Pre-flight

1. Read `.claude/rules/locked-config.md`, `.claude/rules/purged-embargo-cv.md`, `.claude/rules/hyperparameter-lock.md`, `.claude/rules/truthfulness-and-sanity-ranges.md`.
2. Confirm signals exist for all three variants × all baselines:
   - `data/signals/llm_continuous.parquet`, `_decile_cap.parquet`, `_decile_equal.parquet`
   - Same for `vader_*`, `momentum_*`, `random_*`.
3. Confirm hyperparameters are **frozen** in a config file. If they are not, **stop**.
4. Confirm trading calendar uses `pandas_market_calendars` XNYS.

## Step 1 — Define folds

For each OOS quarter Q (12 total):

- Train window: `[2022-01-01, Q.start - 11 trading days]` (expanding).
- **Purge**: drop the last 5 trading days of train (overlap with 5-day labels).
- **Embargo**: insert 5 trading days between train end and `Q.start`.
- Test window: Q (one calendar quarter).
- **Assert**: clean gap between last train obs and first test obs ≥ **10 trading days**. Fail loudly if not.

## Step 2 — Per-quarter execution

For each quarter Q × (variant × baseline) combo:

1. Apply the frozen weights to actual returns from `crsp.dsf` over Q.
2. **Hold for 5 trading days**, rebalance on day 6 (per locked config).
3. Apply **5 bps round-trip** cost on each rebalance turnover.
4. Compute daily portfolio return series.

## Step 3 — Per-quarter metrics

For each (variant, baseline, quarter):

- Annualized Sharpe (sqrt(252) scaling).
- Cumulative return.
- Max drawdown.
- Turnover.
- Hit rate (% of days with positive return).
- FF5 alpha regression: `r_p,t = α + β1·MKT + β2·SMB + β3·HML + β4·RMW + β5·CMA + ε_t`. Report α (bps/day) and t-stat (Newey-West, 5 lags).

## Step 4 — Aggregate

For each (variant × baseline):

- Pooled OOS Sharpe across all 12 quarters.
- Per-quarter table (12 rows) — **always include this**, never collapse to a single number.
- Pooled FF5 alpha + t-stat over the full 2023–2025 OOS series.

## Step 5 — Sanity check

Compare every metric against `.claude/rules/truthfulness-and-sanity-ranges.md`. If any metric exceeds its upper bound:

- Annualized Sharpe > 2.0
- FF5 alpha > 10 bps/day
- t-stat > 4.0 (audit) or > 5.0 (hard stop)
- Max drawdown < 5%
- Hit rate > 60%

→ **Hand off to `reviewer_agent` and run `audit-correctness` before reporting any number externally.**

## Post-flight

- Output: `data/results/backtest_{variant}_{baseline}.parquet` (daily returns) and `results/summary.parquet` (per-quarter metrics).
- Print the 12-row per-quarter table for the primary variant × LLM features.
- Save plots: cumulative return curves, rolling Sharpe.
- Numbers persist to `results/` (committed) but raw inputs stay in `data/` (gitignored).
