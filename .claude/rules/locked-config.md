---
name: locked-config
description: Frozen design parameters (universe, period, CV, signal formula, hyperparameter search, portfolio variants, baselines). Do not deviate without explicit user instruction.
---

# Locked configuration (FROZEN)

All values below are frozen by the project spec. Do not change without explicit instruction from Khai.

## Universe and period

- **Universe**: point-in-time S&P 100 — top 100 by market cap from `crsp.dsp500list` at each rebalance date. **Never** use the current Wikipedia S&P list.
- **Full period**: 2020-07-01 → 2024-12-31 (54 months). [**Path D revision 2026-05-05**: window shifted one year earlier — Khai's WRDS CRSP subscription is truncated at 2024-12-31; the original 12 OOS quarters preserved by sliding the entire window backwards.]
- **Feature buffer**: 2020-07 → 2020-12 (6 months for rolling-feature warm-up).
- **Development set**: 2021-01 → 2021-12 (12 months) — for hyperparameter tuning only.
- **OOS evaluation**: 2022-01 → 2024-12 — 12 quarterly windows (Q1 2022 → Q4 2024).

## Methodology

- **Path**: Path A — pure factor portfolio. **No model fitting, no ML training.**
- **Walk-forward**: expanding window for feature construction (rolling stats need history).
- **CV**: Purged 5-day + Embargo 5-day (López de Prado 2018). See `purged-embargo-cv.md`.
- **Holding period**: 5 trading days (Mon–Fri block; rebalance at the **first XNYS day of each ISO week**, hold to the last XNYS day of that week).
- **Signal smoothing**: 30-trading-day moving average **on the per-permno raw_signal panel**, applied immediately after `aggregate()` and BEFORE cross-sectional z-score / portfolio construction / sector-neutralization. Engine-side rebalance is weekly Monday-block (no further smoothing on the weight panel — `bh_block` scheme). **[v5 amendment 2026-05-08, Khai authorized]** — corrects the v2 implementation, which placed the 30-day MA on the post-construction sector-neutral weight panel. Khai's original intent (and the standard quant-finance convention — Alpha101 / Kakushadze 2016, Bouchaud-Potters style alpha-smoothing) is to smooth the alpha signal itself before z-scoring, so the cross-sectional moments and sector demeaning operate on a noise-reduced signal. v2 retained for ablation as `*_v4` snapshots in `data/results/`. The 5-trading-day per-position holding period is preserved (Mon–Fri block).
- **Industry neutralization**: GICS sector, dollar-neutral.
- **Transaction cost**: 5 bps round-trip, applied as `cost_t = 0.00025 × Σ_i |Δactual_w_{i,t}|` (one-way turnover charged at each rebalance).
- **Trading calendar**: XNYS via `pandas_market_calendars`. Do **not** hand-roll.

## Signal construction

Per `(stock i, day t)`:

```
raw_signal_{i,t} = SIGNAL_DIRECTION * mean over articles k in window [t-L+1, t] of:
                       polarity_k * magnitude_k * decay_k

# v5 amendment 2026-05-08 (Khai authorized): MA-30 smoothing applied here,
# BEFORE z-score / portfolio variant / sector demean.
smoothed_signal_{i,t} = mean over u in [t-29, t] of raw_signal_{i,u}    (per permno, NaN-skipping)

z_{i,t} = (smoothed_signal_{i,t} - μ_t) / σ_t
```

`μ_t`, `σ_t` are **cross-sectional** mean / std at day `t`. **Mean** (not sum) controls non-stationarity from news-volume drift. Cross-sectional z-score gives weak stationarity under regime shifts.

**Signal direction** [v3 amendment 2026-05-08, Khai authorized]: `SIGNAL_DIRECTION = -1` for **news-based signals** (LLM, VADER) — the **mean-reversion hypothesis** (Engelberg-McLean-Pontiff 2018; long bottom-z = bad-news firms expected to bounce back, short top-z = good-news firms expected to drift down). The original v1/v2 spec used `SIGNAL_DIRECTION = +1` (Tetlock 2007 directional). After v2 OOS results showed contrarian behaviour consistent with PEAD reversal in liquid mega-caps (LLM continuous Sharpe `−0.66`, FF5 α t-stat `−1.40`), the project switched to mean-reversion. Price-based baselines (12-1 momentum, random) remain at `SIGNAL_DIRECTION = +1`.

**Multi-field article score** [v4 amendment 2026-05-08, Khai authorized]: per-article score is extended from `polarity * magnitude` to a 5-field multiplicative product using the locked LLM schema fields. Concretely:

```
score_k = SIGNAL_DIRECTION * polarity_k * magnitude_k
          * specificity_k                                # native [0, 1]
          * RELEVANCE_MULT[industry_relevance_k]         # see table below
          * TENSE_MULT[tense_k]
          * EVENT_MULT[event_type_k]
```

| Field | Multiplier values (FROZEN priors) | Citation |
|---|---|---|
| `industry_relevance` | `company_specific=1.0`, `industry_wide=0.5`, `macro=0.0` | Tetlock 2007 (firm-specific news predicts) |
| `tense` | `past=0.5`, `present=1.0`, `forward=1.5`, `future=1.5` | Fang-Peress 2009 (forward-looking news premium) |
| `event_type` | `earnings_beat / earnings_miss / guidance_raise / guidance_cut = 1.5`; `mna_target = 1.3`; `product_launch = 1.2`; `mna_acquirer / regulatory / litigation / restructuring = 1.0`; `exec_change = 0.7`; `partnership = 0.5`; `other = 0.3` | Engelberg 2018 (event-type predictability heterogeneity) |

These multipliers are **frozen priors** — NOT tuned on dev/OOS data (would violate `hyperparameter-lock.md`). VADER gets the same multiplier maps (joined with LLM-extracted metadata for the same article-set) so LLM-vs-VADER isolates polarity-extraction quality only.

## Hyperparameter search space (tune on 2021 dev only)

| Hyperparameter        | Search space            | Notes |
|-----------------------|-------------------------|-------|
| Lookback window `L`   | {1d, 3d, 5d, 10d}       | aggregate window |
| Decay `λ`             | {0.5, 0.8, 0.95, 1.0}   | within-aggregate decay |
| Min news count        | {1, 3, 5}               | filter on n_articles |
| Smoothing window      | **30** (LOCKED)         | v5 — fixed at 30, not tuned |

- **Selection criterion**: Information Ratio on 2021 H1, validate IR ≥ 0 on 2021 H2.
- After tuning: **freeze** a single config. See `hyperparameter-lock.md`.
- Smoothing window is FROZEN at 30 trading days per v5 amendment — not part of the search space, since "smooth the signal" is a structural design choice (analogous to Alpha101 `decay_linear(.., 30)`) not a learned hyperparameter.

## Portfolio variants (report all three)

1. **Primary — continuous**: weight ∝ z-score; dollar-neutral (Σw = 0); gross exposure normalized to 1.
2. **Secondary — decile cap-weighted**: long top 10% & short bottom 10%, cap-weighted within decile.
3. **Robustness — decile equal-weighted**: long top 10% & short bottom 10%, equal-weighted within decile.

## Baseline ladder (ablation)

1. Random portfolio — sanity check, should be ~0 Sharpe.
2. Price momentum (12-1) — standard cross-sectional momentum.
3. VADER sentiment — rule-based NLP baseline.
4. LLM features — strategy under test.
