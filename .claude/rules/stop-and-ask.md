---
name: stop-and-ask
description: Conditions under which Claude Code must pause and ask Khai before continuing. Apply continuously; check whenever results, costs, or scope shift.
---

# Stop and ask

Pause and ask Khai before proceeding when any of the following happens:

- Pilot LLM extraction shows **JSON validity rate < 95%**.
- LLM features show **no relationship** to forward returns in the 2022 dev set.
- Backtest produces **Sharpe > 3** or **t-stat > 5** — likely look-ahead or label leakage. Cross-check against `no-look-ahead.md` and `purged-embargo-cv.md` first.
- Any backtest metric falls outside the sanity ranges in `truthfulness-and-sanity-ranges.md`.
- WRDS parquet files in `data/wrds_cache/` appear malformed or missing.
- API budget threatens to exceed **$20** mid-extraction.
- Tests fail and the root cause is not obvious within ~15 minutes of investigation.
- **Scope creep** is tempting — e.g. "should I add a transformer model on top?", "should I switch to Sonnet?", "should I also model intraday?" — stop and ask before starting.

The penalty for asking is small. The penalty for silently shipping a leaky backtest, a $200 batch run, or a scope-crept side quest is large.
