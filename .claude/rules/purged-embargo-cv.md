---
name: purged-embargo-cv
description: Critical rule. Walk-forward CV must purge and embargo around the test window to prevent label leakage. Apply to every fold split. Write a test for it.
---

# Purged-embargo cross-validation

With **5-day forward-return labels**, training samples in the last 5 days of any train window have labels that overlap the test window. This leaks the label.

## Required discipline (López de Prado 2018)

- **Purge**: drop the **last 5 trading days** of every train window.
- **Embargo**: insert a **5 trading day buffer** between train end and test start.
- **Total clean gap**: ≥ **10 trading days** between the last training observation and the first test observation, in every fold.

## Required test

At least one test must assert that the gap is ≥ 10 trading days in **every** fold of the walk-forward schedule.

## What you must NOT do

- Plain K-fold — leaks labels across time.
- Vanilla time-series K-fold without purge / embargo — also leaks because of the 5-day label horizon.
- A single aggregate Sharpe without per-window breakdown — always report per-fold metrics.

## Why

Label overlap is a silent Sharpe inflator. The 10-day clean gap is the minimum that respects the 5-day holding period plus a 5-day embargo buffer.
