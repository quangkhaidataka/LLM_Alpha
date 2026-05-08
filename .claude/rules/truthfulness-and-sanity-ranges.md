---
name: truthfulness-and-sanity-ranges
description: Critical rule. Never invent metrics; report failures honestly; audit any result outside the sanity ranges. Apply to every README/CV/Medium/dashboard claim.
---

# Truthfulness and sanity ranges

## Truthfulness

- CV bullets, README headlines, and Medium claims keep `X.XX` placeholders **until the backtest produces real numbers**.
- **Never invent or estimate metrics for documentation.**
- Failed strategies are documented honestly — frame as ablation findings, not buried.
- A single aggregate Sharpe is not enough; always include per-window (per-quarter) breakdown.

## Sanity ranges (red flag if outside)

| Metric                     | Realistic range          |
|----------------------------|--------------------------|
| Annualized Sharpe (OOS)    | 0.5 — 2.0                |
| FF5 alpha (bps/day)        | 1 — 10                   |
| t-stat on alpha            | 1.5 — 4.0 (>5 = audit)   |
| Max drawdown               | 5% — 25%                 |
| Annual turnover            | 100% — 800%              |
| Hit rate                   | 50% — 60%                |

## What to do if results land outside the range

If any metric exceeds its upper bound, suspect — in this order — **look-ahead bias**, **label leakage** (purge / embargo violation), or **survivorship bias** (point-in-time universe broken). Audit before claiming. See also `stop-and-ask.md`.
