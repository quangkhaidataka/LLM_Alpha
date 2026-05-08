---
name: hyperparameter-lock
description: Critical rule. Tune hyperparameters once on the 2021 dev set, then freeze for all OOS quarters. Apply whenever you tune, refit, or sweep parameters.
---

# Hyperparameter lock

## Discipline

1. **Tune once** on the 2021 development set (search space in `locked-config.md`).
2. **Validate** the chosen config on 2021 H2 (IR ≥ 0).
3. **Freeze** a single config.
4. Use that **identical** config for all 12 OOS quarters (Q1 2022 → Q4 2024).

## What you must NOT do

- Retune on any 2022–2024 quarter.
- Cherry-pick the best variant per quarter.
- Use OOS performance feedback to revisit the search space.
- Maintain "live" hyperparameters that drift over time.

## Why

Retuning on OOS data converts an out-of-sample test into an in-sample fit. The whole point of the 12 quarterly windows is to measure stability of one frozen config across regimes.
