---
name: prepare-deliverables
description: Use when the user wants to draft, update, or finalize the public artifacts — README.md, Streamlit dashboard scaffold, Medium post outline, CV LaTeX bullet, LinkedIn post. Pulls real metrics from results/ (never invents numbers), enforces honest reporting, and includes the WRDS attribution. Trigger phrases include "write README", "draft Medium post", "update CV bullet", "Streamlit dashboard", "ship deliverables", "prepare LinkedIn post".
---

# prepare-deliverables

Generates the public-facing artifacts listed in `.claude/rules/deliverables.md`. This is the only skill that produces content for human consumption — its honesty bar is absolute.

## Pre-flight

1. Read `.claude/rules/deliverables.md`, `.claude/rules/truthfulness-and-sanity-ranges.md`, `.claude/rules/wrds-license.md`, `.claude/rules/author-context.md`.
2. Verify `results/summary.parquet` exists and has been audited (`audit-correctness` PASS or PASS WITH FLAGS — flags must be disclosed in caveats).
3. Confirm output language is **English** (per `.claude/rules/author-context.md` — Vietnamese is for chat only).

## Hard rules

- **Never invent metrics.** If a number isn't in `results/`, either compute it or leave a `X.XX` placeholder.
- **Always include the WRDS attribution line**: *"Raw data sourced from WRDS (subscription required); cached files not redistributed."*
- **Always include a caveats section** disclosing: PIT universe limitations, cost-model simplifications (5 bps flat), short OOS window (3 years), any audit flags.
- **Cite** Tetlock 2007, Da-Engelberg-Gao 2011, López de Prado 2018 where relevant.
- **Per-window numbers**, not just an aggregate Sharpe.

## Artifact 1 — README.md

Sections (in order):

1. **Problem** — 3 sentences. Research question from `project_description.docx`.
2. **Data** — table of sources (EDGAR, GDELT, FF5, WRDS) with date range and row counts. Include WRDS attribution.
3. **Method** — Path A factor portfolio, signal formula, 3 portfolio variants, purged-embargo CV (cite López de Prado 2018), 12 quarterly OOS windows.
4. **Results** — small table: variant × baseline → pooled Sharpe, FF5 α (bps/day), t-stat. Plus the per-quarter table for primary × LLM. Include 1–2 plots (cumulative return, rolling Sharpe).
5. **Caveats** — limitations + audit flags + cost-model assumptions.
6. **Reproducibility** — `.env` setup, WRDS data flow, skill invocation order: `setup-data-pipeline` → `extract-llm-features` → `build-cross-sectional-signal` → `run-walk-forward-backtest` → `audit-correctness` → `prepare-deliverables`.

Target: readable in 5 minutes. Tables and small plots over walls of text.

## Artifact 2 — Streamlit dashboard scaffold

- Single `streamlit_app.py` (no multi-page over-engineering).
- Tabs: Overview / Per-quarter results / Strategy comparison / Methodology.
- Reads from `results/summary.parquet` — does NOT touch `data/`.
- Deploy target: Streamlit Community Cloud (free tier).
- Include the WRDS attribution in the footer.

## Artifact 3 — Medium post outline

~1,500 words. Structure:

1. Hook (1 paragraph) — why LLM-extracted features could add alpha over VADER.
2. Setup (2 paragraphs) — point-in-time S&P 100, the 6 LLM-extracted fields, the locked signal formula.
3. Method (3 paragraphs) — walk-forward, purged-embargo, the 3 variants, the baseline ladder.
4. Results (3 paragraphs + 1 table + 1 plot) — pooled metrics, per-quarter behavior, FF5 alpha, comparison vs VADER.
5. Honest limitations (1–2 paragraphs) — what could break the result, what an auditor should challenge.
6. Closing (1 paragraph) — what would change the conclusion.

Posting URL: `medium.com/@liangnguyen612`.

## Artifact 4 — CV LaTeX bullet

Drop into Khai's `Job_Hunter/CVs/` LaTeX. Template (replace `X.X` with measured values):

> Engineered an LLM-augmented cross-sectional factor portfolio on a point-in-time S&P 100 universe (2022–2025), decomposing news into sentiment-quality with cross-sectional z-score normalization for stationarity; walk-forward out-of-sample evaluation across 12 quarterly windows from Q1 2023 to Q4 2025 with purged-embargo splits; industry-neutral 5-day-holding long-short portfolio achieved Sharpe X.X and FF5 alpha of X bps/day (t-stat X.X), outperforming VADER baseline by Y bps with rigorous ablation across weighting schemes.

If audit flags are unresolved, **leave placeholders** rather than inserting unaudited numbers.

## Artifact 5 — LinkedIn post

Short (~150 words) summary linking:

- GitHub repo (`github.com/quangkhaidataka`)
- Streamlit dashboard URL
- Medium post URL
- One headline metric (only if audit PASS)

## Post-flight

- Run `reviewer_agent` over the README and Medium draft for methodology consistency.
- Print a checklist: every artifact built / pending / blocked-on-audit.
- Confirm no `data/` artifact was committed alongside the deliverables.
