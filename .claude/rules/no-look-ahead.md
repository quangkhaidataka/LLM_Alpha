---
name: no-look-ahead
description: Critical rule. Feature at time t may use only information available at or before t. Apply to every feature, join, and timestamp decision. Write a test for it.
---

# No look-ahead bias

**Feature at time `t` MUST only use information available at or before `t`.** This is non-negotiable.

## Source-specific timing rules

- **EDGAR 8-K**: use `accepted_date` (NOT press-release time). Shift **+1 trading day** before the feature is usable for execution.
- **GDELT**: use the article publish timestamp; shift +1 trading day for execution.
- **S&P 100 membership**: use the **point-in-time** roster from `crsp.dsp500list` at each rebalance. Never use the current Wikipedia list.
- **PERMNO ↔ ticker mapping**: use as-of date from `crsp.dsenames`, respecting `namedt` / `nameendt` windows.
- **Compustat fundamentals (`comp.fundq`)**: lag by **report date `rdq` + 1 day** for PIT alignment.

## Required test

There must be at least one explicit test that asserts: for every feature row at time `t`, the underlying inputs all have timestamps `≤ t` (after the per-source shift above).

## Why

Look-ahead inflates Sharpe and t-stats catastrophically in cross-sectional strategies. If backtest results land outside the sanity ranges in `truthfulness-and-sanity-ranges.md`, the first hypothesis is look-ahead — audit before claiming.
