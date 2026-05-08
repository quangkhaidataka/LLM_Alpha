---
name: build-cross-sectional-signal
description: Use when the user wants to convert extracted LLM features (or VADER sentiment, or momentum) into the daily cross-sectional signal and the three portfolio-weight variants defined in the locked configuration. Trigger phrases include "build signal", "compute z-score", "make portfolio weights", "construct cross-sectional factor". Runs after extract-llm-features and before run-walk-forward-backtest.
---

# build-cross-sectional-signal

Implements the locked signal formula and the three portfolio-construction variants. This skill is feature-source agnostic — same code path for LLM features, VADER, and momentum.

## Pre-flight

1. Read `.claude/rules/locked-config.md` (signal formula, portfolio variants) and `.claude/rules/no-look-ahead.md` (timing rules).
2. Confirm inputs exist:
   - Per-article features: `data/extraction/llm_features.parquet` (or VADER output, or momentum signal)
   - PIT universe: `data/universe/sp100_pit.parquet`
   - Trading calendar via `pandas_market_calendars` (XNYS) — do not hand-roll.

## Step 1 — Per-(stock, day) raw signal

For each `(permno i, trading day t)`:

```
raw_signal[i, t] = mean over articles k in window [t - L + 1, t]:
                       polarity[k] * magnitude[k] * decay[k]
```

- **L** ∈ {1, 3, 5, 10} (use the locked value from hyperparameter tuning; do NOT search here).
- `magnitude` mapping: `minor → 0.33`, `moderate → 0.67`, `major → 1.0`.
- `decay[k] = λ ** (t - article_day[k])` with λ ∈ {0.5, 0.8, 0.95, 1.0} (locked).
- **Mean, not sum** — controls non-stationarity from news-volume drift.
- Apply the **+1 trading-day execution shift** for EDGAR `accepted_date` BEFORE forming the window.
- Apply min-news-count filter (locked value); set signal to NaN below threshold.

## Step 2 — Cross-sectional z-score

For each trading day `t` (using only firms in the PIT universe at `t`):

```
z[i, t] = (raw_signal[i, t] - mean_t) / std_t
```

- `mean_t`, `std_t` are cross-sectional across firms at `t`.
- Drop firms with fewer than the min-news-count threshold from the day's cross-section before computing the moments.

## Step 3 — Portfolio weights (compute all three variants)

1. **Primary — continuous**: `w[i, t] ∝ z[i, t]`, then enforce `sum(w) = 0` (dollar-neutral) and gross exposure = 1.
2. **Secondary — decile cap-weighted**: long top 10% by `z`, short bottom 10%, weight by market cap within each decile, dollar-neutral.
3. **Robustness — decile equal-weighted**: long top 10%, short bottom 10%, equal-weighted within each decile, dollar-neutral.

## Step 4 — GICS-sector neutralization

- Subtract sector-mean weight within each GICS sector at each `t` so each sector nets to zero exposure.
- Re-normalize gross to 1 after neutralization.

## Post-flight

- Output: `data/signals/{source}_{variant}.parquet` with `(date, permno, weight)`.
- Run a quick sanity check: at every `t`, confirm `abs(sum(w)) < 1e-6` and `sum(abs(w)) ≈ 1`.
- Hand off to `reviewer_agent` for the no-look-ahead spot check before `run-walk-forward-backtest`.
