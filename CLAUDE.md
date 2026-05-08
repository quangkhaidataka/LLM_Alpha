# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository status

Greenfield as of 2026-05-05. Only `project_description.docx` (full spec), `.env`, `.gitignore`. No code, no `data/`, no tests yet. Read `project_description.docx` for the full brief; the rule files imported below are the load-bearing summary.

## Project mission

Long-short cross-sectional factor portfolio on a **point-in-time S&P 100** universe (2020-07 → 2024-12, **Path D revision** of 2026-05-05 — original 2022–2025 spec was rescoped one year earlier when Khai's WRDS CRSP subscription was found truncated at 2024-12-31). Alpha signal is built from structured features extracted by **Anthropic Claude Haiku 4.5** (`claude-haiku-4-5-20251001`) from EDGAR 8-K filings + GDELT 2.0 news. Compared against price-momentum and VADER-sentiment baselines, after transaction costs and FF5 exposures. **Path A — pure factor portfolio, no model fitting / no ML training.**

## Rules

Each rule below is a single-topic file in `.claude/rules/`. They are auto-loaded into context via the `@`-imports.

### Engineering posture
- @.claude/rules/no-over-engineering.md — minimal-everything principle for this 2-day project
- @.claude/rules/secrets-and-env.md — `.env` contents (`ANTHROPIC_API_KEY`, `WRDS_USERNAME`, `WRDS_PASSWORD`) and handling

### Frozen design
- @.claude/rules/locked-config.md — universe, period, CV, signal formula, hyperparameter search, portfolio variants, baselines

### Critical correctness rules (write tests for these)
- @.claude/rules/no-look-ahead.md — feature at `t` uses only data ≤ `t`
- @.claude/rules/purged-embargo-cv.md — purge 5d + embargo 5d, ≥ 10 trading-day clean gap per fold
- @.claude/rules/wrds-license.md — raw WRDS never leaves Khai's machine; Claude Code reads `data/wrds_cache/`
- @.claude/rules/truthfulness-and-sanity-ranges.md — no invented metrics; sanity ranges with red-flag thresholds
- @.claude/rules/hyperparameter-lock.md — tune once on 2022 dev, freeze for all 12 OOS quarters

### Pipelines
- @.claude/rules/data-sources.md — EDGAR 8-K (≤10 req/s), GDELT BigQuery (1 TB/mo), Fama-French CSVs
- @.claude/rules/llm-extraction.md — Haiku 4.5 + Batch API, JSON schema, $20 budget ceiling

### Operating norms
- @.claude/rules/stop-and-ask.md — escalation triggers (validity, leakage signals, scope creep, budget)
- @.claude/rules/author-context.md — Khai's background; Vietnamese chat, English deliverables
- @.claude/rules/deliverables.md — GitHub repo, README, Streamlit, Medium, CV, LinkedIn

---

## Implementation plan (approved 2026-05-05)

Full plan with sub-step breakdowns, suggested 2-day execution order, hard gates, and verification criteria lives at `~/.claude/plans/ok-now-before-moving-prancy-feigenbaum.md`. The summary tables below are the load-bearing reference during execution.

**Size tag convention:** 🟢 Light = 1 prompt, ≤ 100 LOC. 🟡 Medium = 1–2 prompts, bounded judgment. 🔴 Heavy = split across multiple prompts (cause noted: long-running, cost-gated, or broad logic surface).

### Phase overview

| # | Phase | Skill | Agent gate | Overall mức |
|---|-------|-------|-----------|-------------|
| 1 | Data pipeline | `setup-data-pipeline` | `data_validator` | 🔴 Heavy (EDGAR + GDELT) |
| 2 | LLM extraction | `extract-llm-features` | `prompt_engineer`, `data_validator` | 🔴 Heavy (cost-gate + Batch overnight) |
| 3 | Cross-sectional signal | `build-cross-sectional-signal` | `reviewer_agent` | 🟡 Medium |
| 4 | Walk-forward backtest | `run-walk-forward-backtest` | `reviewer_agent` | 🔴 Heavy (144 runs) |
| 5 | Audit correctness | `audit-correctness` | `reviewer_agent` | 🟡 Medium |
| 6 | Deliverables | `prepare-deliverables` | `reviewer_agent` | 🔴 Heavy (5 artifacts) |

### Phase 1 — Data pipeline

| Step | Mức | Notes |
|------|-----|-------|
| 1.1 Verify `data/wrds_cache/` (8 tables) + `.env` keys | 🟢 | Hard stop if missing |
| 1.2 Build PIT S&P 100 (`dsp500list` × `dsf` mcap, respect `dsenames` windows) | 🟡 | As-of join logic |
| 1.3 EDGAR 8-K pull (~25K filings, ≤10 req/s) | 🔴 | 30–60 min wall, resume-on-rerun. Split: (a) CIK resolution; (b) batch pull script in background; (c) coverage check |
| 1.4 GDELT BigQuery pull | 🟡 | Bytes-scan check first; cache per-day |
| 1.5 FF5 + Momentum CSV download | 🟢 | Public URL |
| 1.6 Coverage summary + `data_validator` agent | 🟢 | Stop if any source < 80% |

**Outputs:** `data/universe/sp100_pit.parquet`, `data/edgar/{cik}/*.json`, `data/gdelt/by_date/*.parquet`, `data/factors/ff5_mom_daily.parquet`, `requirements.txt`.

### Phase 2 — LLM extraction

| Step | Mức | Notes |
|------|-----|-------|
| 2.1 Stratified pilot 50–200 articles (source × length × sector × month) | 🟡 | `prompt_engineer` measures validity / per-field error / enum coverage / polarity dist |
| 2.2 Prompt iteration to ≥ 95% JSON validity | 🔴 | Cost-gated, one-change-per-iter, 2–4 vòng. Stop-and-ask if unreachable |
| 2.3 Cost extrapolation for full ~6.5K articles | 🟢 | Stop-and-ask if > $20 |
| 2.4 Submit Batch API job (record batch ID) | 🔴 | Long-running 1–8h (SLA 24h), submit end-of-Day-1 |
| 2.5 Poll, parse, re-validate full output | 🟡 | Stop if full-run validity < 90% |

**Outputs:** `data/extraction/pilot_results.parquet`, `data/extraction/batch_log.parquet`, `data/extraction/llm_features.parquet`, `src/extract/`.

### Phase 3 — Cross-sectional signal

| Step | Mức | Notes |
|------|-----|-------|
| 3.1 Per-(stock, day) raw signal `mean(polarity·magnitude·decay)` over `[t−L+1, t]`, shift +1 trading day before windowing | 🟡 | Magnitude map `0.33 / 0.67 / 1.0`; mean (not sum) |
| 3.2 Cross-sectional z-score per day | 🟢 | Drop firms below min-news before computing moments |
| 3.3 Three portfolio variants (continuous + 2 decile) | 🟡 | Dollar-neutral, gross = 1 |
| 3.4 GICS sector neutralization | 🟢 | Subtract sector mean, re-normalize gross |
| 3.5 VADER + momentum (12-1) + random baselines through same pipeline | 🟢 | Reuse code path |
| 3.6 Per-day weight sanity (`Σw≈0`, `Σ|w|≈1`) | 🟢 | Assert |

**VADER fair-comparison rule (added 2026-05-07)**: VADER baseline MUST process the **same article corpus** as the LLM-extracted features — i.e. the same 11,367 (article, ticker) pairs that survived the Haiku 4.5 batch (`data/extraction/llm_features.parquet` where `valid=True`). Do not let VADER use the full 11.5M GDELT corpus + 8,459 EDGAR while LLM uses only 11,367; that confounds "LLM vs rule-based" with "more data vs less data". Both signals are computed on the identical input set so the comparison isolates extraction quality only.

**Outputs:** 12 files `data/signals/{source}_{variant}.parquet`, `src/signal/`, `src/baselines/`.

### Phase 4 — Walk-forward backtest

**[v2 amendment 2026-05-07, Khai authorized — Option B2]**: Phase 4 was first executed under v1 spec (5-day JT-overlapping holding scheme). v1 produced structurally high turnover (1100–8300% annual two-way) outside the 100–800% sanity range, with no audit-trigger upper-bound breaches at the pooled level. After diagnostics, the spec was amended to v2 — **30-day MA on sector-neutral weights + weekly Monday-block rebalance** (see `.claude/rules/locked-config.md` Holding period + Signal smoothing rows). v1 results retained in git history for ablation comparison.

**[v3 amendment 2026-05-08, Khai authorized]**: After v2 results showed the LLM signal exhibits a contrarian pattern (continuous pooled Sharpe `−0.66`, FF5 α t-stat `−1.40`), the **signal direction was flipped** to test the mean-reversion hypothesis (Engelberg-McLean-Pontiff 2018). News-based signals (LLM, VADER) now use `SIGNAL_DIRECTION = -1`; price-based signals (12-1 momentum, random) remain at `+1`. The flip is implemented at the article-score level (`src/signal/score_articles.py` and `src/baselines/vader.py`) so all downstream artifacts (raw_signal, z-score, weights, weight_sn) propagate consistently. Decision chain documented in `config/hyperparameters.json` override metadata and `results/flip_comparison.csv`.

**[v4 amendment 2026-05-08, Khai authorized — Change A only]**: After v3 still under-performed the cap-weighted buy-and-hold benchmark (LLM continuous Sharpe `+0.40` vs `bh_capwt` Sharpe `+0.74`), Phase 4 was extended to use **multi-field LLM scoring**. The article score formula gains four new multipliers from previously-unused locked-schema fields: `specificity` (native [0,1]), `industry_relevance` (company_specific=1.0, industry_wide=0.5, macro=0.0 → effectively drops macro), `tense` (past=0.5, present=1.0, forward=1.5, future=1.5), and `event_type` (high-info events like earnings/guidance/M&A=1.5, exec_change=0.7, partnership=0.5, other=0.3). Multipliers are **frozen literature priors** — NOT tuned on dev/OOS — citing Tetlock 2007 (event-type), Engelberg 2018 (specificity), Fang-Peress 2009 (forward-looking news). VADER also gets the same multipliers (joined with LLM-extracted metadata for the same article-set) so the LLM-vs-VADER comparison isolates polarity-extraction quality alone. v3 daily PnL series and per-quarter metrics retained as `*_v3` snapshots in `data/results/` and `results/summary_v3.parquet` for direct ablation comparison. Phase 4 executes on **v2 engine + v3 mean-reversion direction + v4 multi-field scoring**. **Change B (long-only LLM-tilt benchmark) deferred — not implemented in this round.**

**[OOP refactor 2026-05-08, Khai authorized]**: After v4 produced underwhelming OOS results (auto-validated config L=3/0.5/1 underperformed v3 by Sharpe ~−0.6), the iteration friction of editing 4–5 functional scripts per new idea became the bottleneck. The strategy layer was refactored to an **Alpha-Nest-style OOP design**: one `AlphaStrategy` base class with operator helpers (`ts_mean`, `ts_std`, `ts_zscore`, `cs_zscore`, `cs_rank`, `cs_demean_sector`, `winsorize`, `signed_power`, etc.), and one concrete subclass per alpha that overrides `compute_unique_feature()` (one method = one alpha idea). The legacy procedural pipeline (`src/signal/aggregate.py`, `zscore.py`, `portfolios.py`, `sector_neutral.py`) is wrapped by the base class to guarantee bit-for-bit regression match against the v4 + v3-snapshot summary. New code lives in `src/alpha/{base,strategies}.py` and `src/backtest/runner.py`; entry-point is `scripts/run_alpha_sweep.py`. To add a new alpha: subclass `AlphaStrategy`, set `name`/`direction`/`params`/`portfolio`, override `compute_unique_feature()`. See `MomentumAlpha` (~10 LOC) for the simplest example. Engine (`backtest_panel`), metrics (`quarter_metrics`, `ff5_alpha_newey_west`), and folds are unchanged — strategies plug into the existing v2_block30 / bh_block schemes.

**[v5 amendment 2026-05-08, Khai authorized — signal-level smoothing]**: A miscommunication during the v2 amendment was discovered: Khai's original intent for "smooth the signal more, 5d → 30d" was for **MA-30 on the raw_signal panel** (per-permno, BEFORE z-score / portfolio / sector demean), which is the standard quant-finance convention (Alpha101 / Kakushadze 2016 — `decay_linear(signal, 30)`). The v2 implementation instead placed MA-30 on the **post-construction sector-neutral weight panel** (extending v1's JT-5 weight smoothing). v5 corrects this: a new `smooth_signal()` helper is added in `src/signal/aggregate.py` and applied inside `_NewsArticleAlpha.compute_unique_feature()` between `aggregate()` and the cross-sectional z-score. Engine smoothing is removed from the news-based strategies — they now use `bh_block` (Monday-block, no weight MA). The `v2_block30` engine scheme is retained in code for v4 ablation reproducibility but no active strategy uses it. Hyperparameters were RE-TUNED on the v5 pipeline (search space unchanged, 2021 H1 → freeze, validate H2 IR ≥ 0) since the structural change invalidates the v4 (L=3/λ=0.5/min=1) optimum. v4 daily PnL series and per-quarter metrics retained as `*_v4` snapshots in `data/results/` and `results/summary_v4.parquet` for direct ablation comparison. Phase 4 outputs replaced; v3 and v4 snapshots both preserved.

| Step | Mức | Notes |
|------|-----|-------|
| 4.0 Lock amendment + engine v2 | 🟢 | `locked-config.md` updated; add `scheme="v2_block30"` path in `src/backtest/engine.py` (keep `v1_jt5` for reference) |
| 4.1 Hyperparameter tune (48 configs) under v2 engine; validate IR ≥ 0 on 2021 H2; freeze | 🟡 | Stop-and-ask if no config validates. Override allowed with documented reason |
| 4.2 Define 12 OOS folds (Q1 2022 → Q4 2024); assert ≥ 10-day clean gap | 🟢 | Unchanged from v1 (gap is independent of holding period); skip re-run |
| 4.3 Per-quarter execution (12 × 3 × 4 = 144 runs) under v2 | 🔴 | Re-run sweep with v2 engine; FF5 + Newey-West (5 lags) |
| 4.4 Per-quarter metrics (Sharpe √252, MDD, turnover, hit, FF5 α + t-stat) | 🟡 | Re-derive from v2 summary |
| 4.5 Aggregate pooled metrics + per-quarter table | 🟢 | Re-derive |
| 4.6 Sanity check vs ranges; breach → trigger Phase 5 | 🟢 | Expect turnover now in spec range; verify |

**Outputs:** `config/hyperparameters.json` (frozen with v2 metadata), `data/results/daily_*.parquet` × 12, `results/summary.parquet`, `results/per_quarter_full.csv`, `results/per_quarter_table.csv`, `results/pooled_summary.csv`, `results/sanity_check.md`, `results/tuning_grid.csv`, `results/plots/`, `src/backtest/`.

### Phase 5 — Audit

| Step | Mức | Notes |
|------|-----|-------|
| 5.1 Test 1 — No look-ahead (100 sample rows) | 🟡 | Resolve every input timestamp |
| 5.2 Test 2 — Purge/embargo gap ≥ 10d (12 folds) | 🟢 | Assert |
| 5.3 Test 3 — PIT universe (12 dates, 5 known delistings) | 🟡 | Survivorship = hard fail |
| 5.4 Test 4 — Hyperparameter lock (single value per param) | 🟢 | Grep retuning logic |
| 5.5 Test 5 — Cost realism (5 bps round-trip applied) | 🟢 | Recompute one quarter `net = gross − cost·turnover` |
| 5.6 Test 6 — Sanity ranges per (variant × baseline × quarter) | 🟢 | Print every violation |
| 5.7 Verdict PASS / PASS WITH FLAGS / FAIL → `audit_report.md` | 🟢 | Audit never auto-fixes |

**Outputs:** `results/audit_report.md`, `tests/test_*.py` (6 files).

### Phase 6 — Deliverables

| Step | Mức | Notes |
|------|-----|-------|
| 6.1 README (6 sections, per-quarter table, citations, WRDS attribution) | 🟡 | `reviewer_agent` over methodology |
| 6.2 Streamlit single-file dashboard + deploy Community Cloud | 🔴 | Split: (a) layout + load `summary.parquet`; (b) plotly tabs; (c) deploy + secrets |
| 6.3 Medium post ~1,500 words (English) | 🟡 | Hook → method → results → caveats |
| 6.4 CV LaTeX bullet — audited numbers or `X.X` placeholders | 🟢 | File in `Job_Hunter/CVs/` |
| 6.5 LinkedIn post linking 4 artifacts | 🟢 | Headline metric only if audit PASS |

**Outputs:** `README.md`, `streamlit_app.py`, `deliverables/medium_post.md`, `deliverables/cv_bullet.tex`, `deliverables/linkedin_post.md`.

### Hard gates (stop and ask)

| # | Gate | Trigger |
|---|------|---------|
| 1 | Data presence | `data/wrds_cache/` missing a table |
| 2 | Pilot validity | < 95% JSON validity |
| 3 | Budget | Cost extrapolation > $20 |
| 4 | Hyperparam validation | IR < 0 on 2022 H2 |
| 5 | CV gap | Any fold gap < 10 trading days |
| 6 | Audit | FAIL on test 1, 2, or 3 |

### Background-able tasks

| Task | Slot | Wall time |
|------|------|-----------|
| EDGAR pull | D1 morning | 30–60 min |
| GDELT pulls | D1 morning | 10–30 min |
| Batch API run | D1 evening → D2 morning | 1–8h (SLA 24h) |
| Full backtest sweep | D2 afternoon | 10–30 min |

### Suggested 2-day order

**Day 1** — Verify cache → PIT universe + FF5 (sequential). Kick off EDGAR + GDELT in background. In parallel: `prompt_engineer` drafts pilot prompt. Afternoon: `data_validator` on every artifact; run pilot, iterate to ≥ 95%. Late afternoon: cost extrapolate, submit Batch API. Evening: build VADER + momentum + random baseline signals.

**Day 2** — Poll + merge Batch results. Build LLM signals, sector-neutralize, sanity. Hyperparameter tune on 2021 H1, validate H2, freeze. Define 12 folds (Q1 2022 → Q4 2024), assert gap, run primary × LLM single-fold reference. Full 144-run sweep + FF5 + Newey-West. `audit-correctness` (all 6 tests, `pytest tests/`). README + per-quarter table + plots, CV bullet. Streamlit deploy, Medium draft, LinkedIn.
