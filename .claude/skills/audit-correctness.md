---
name: audit-correctness
description: Use whenever backtest results look suspicious — Sharpe > 3, t-stat > 5, drawdown < 5%, or any metric outside the sanity ranges — OR before publishing any number externally. Runs the explicit no-look-ahead test, asserts ≥ 10 trading-day clean gap in every CV fold, verifies hyperparameter lock, and checks for survivorship bias in the universe. Trigger phrases include "audit results", "check leakage", "verify backtest", "results look too good", "Sharpe is too high".
---

# audit-correctness

The "stop and ask" workflow when the numbers look too good. The default hypothesis when results exceed sanity ranges is leakage — this skill stress-tests that hypothesis.

## Pre-flight

Read every file in `.claude/rules/` once. The whole skill is structured around them.

## Test 1 — Explicit no-look-ahead

For a random sample of 100 `(permno, date)` rows in the feature table:

1. Resolve every input that contributed to the row's value (article ids, fundamentals records, name records).
2. Assert each input timestamp ≤ row date, **after** applying the per-source shift:
   - EDGAR: `accepted_date + 1 trading day`
   - GDELT: `publish_time + 1 trading day`
   - Compustat: `rdq + 1 day`
   - CRSP names: row date within `[namedt, nameendt]`
3. Print PASS / FAIL with sample rows on FAIL.

## Test 2 — Purged-embargo gap

For every fold in the walk-forward schedule:

1. Compute trading-day gap = first test day index − last train day index.
2. Assert gap ≥ **10**.
3. Print PASS / FAIL with offending fold(s) on FAIL.

## Test 3 — PIT universe integrity

1. For 12 sample rebalance dates spaced through 2023–2025:
   - Confirm membership comes from `crsp.dsp500list` (not Wikipedia, not a static CSV).
   - Confirm membership count ≈ 100.
2. Spot-check 5 names that *de-listed* during 2022–2025:
   - They MUST appear in the universe before delisting and disappear after.
   - If they never appear, that's **survivorship bias** — hard fail.

## Test 4 — Hyperparameter lock

1. Open the frozen config file.
2. Confirm a single value for `L`, `λ`, and `min_news_count` — no per-quarter overrides.
3. Grep the codebase for any retuning logic active during 2023–2025; flag any hits.

## Test 5 — Cost realism

1. Confirm 5 bps round-trip cost is applied at every rebalance.
2. Recompute one quarter's net return from gross + observed turnover; confirm match.
3. Flag any zero-cost path.

## Test 6 — Sanity ranges

For every (variant × baseline × quarter):

- Sharpe ∈ [0.5, 2.0]?
- FF5 α ∈ [1, 10] bps/day?
- t-stat ∈ [1.5, 4.0]? (> 5 = hard audit)
- Max DD ∈ [5%, 25%]?
- Turnover ∈ [100%, 800%]/yr?
- Hit rate ∈ [50%, 60%]?

For each violation: print the metric, the range, and the affected window.

## Output format

```
## Audit verdict
PASS / PASS WITH FLAGS / FAIL — one line

## Test results
| Test                          | Result | Notes |
| ----------------------------- | ------ | ----- |
| 1. No look-ahead              | ✅/❌  |       |
| 2. Purge ≥ 10 trading days    | ✅/❌  |       |
| 3. PIT universe integrity     | ✅/❌  |       |
| 4. Hyperparameter lock        | ✅/❌  |       |
| 5. Cost realism               | ✅/❌  |       |
| 6. Sanity ranges              | ✅/❌  |       |

## Recommended action
<one of: report results / re-run with fix at <file:line> / stop and ask Khai>
```

## Rules

- **Never auto-fix.** Audit only — surface findings, hand off to user or `reviewer_agent`.
- **A FAIL on test 1, 2, or 3 means the backtest is invalidated.** Do not report numbers externally until fixed.
- **Honesty over success.** A failed audit that gets honestly documented is more valuable than a passed audit with hidden bugs.
