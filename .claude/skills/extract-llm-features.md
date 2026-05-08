---
name: extract-llm-features
description: Use when the user wants to run the Claude Haiku 4.5 structured extraction over news articles — either a small pilot to validate the prompt or the full Batch API run over ~6,500 articles. Enforces the 95% JSON validity gate, the locked schema, and the $20 budget ceiling. Trigger phrases include "run extraction", "pilot extraction", "submit batch", "extract LLM features", "run Haiku on the news".
---

# extract-llm-features

End-to-end LLM extraction workflow. The LLM features are the entire alpha source — bad extraction silently invalidates every downstream metric.

## Pre-flight

1. Read `.claude/rules/llm-extraction.md` (locked schema is non-negotiable) and `.claude/rules/stop-and-ask.md` (validity gate, budget ceiling).
2. Confirm news data exists from `setup-data-pipeline` (`data/edgar/`, `data/gdelt/`).
3. Confirm `.env` has `ANTHROPIC_API_KEY`.

## Phase 1 — Pilot

1. Sample 50–200 articles, stratified across:
   - Source (EDGAR vs GDELT)
   - Length quartile
   - Sector (≥ 3 sectors)
   - Time period (≥ 3 distinct months)
2. Hand off to the `prompt_engineer` agent. It will:
   - Run the pilot **synchronously** (not Batch) for fast feedback.
   - Measure JSON validity rate, per-field error rate, enum coverage, polarity distribution shape.
   - Iterate the prompt one change at a time.
3. **Validity gate**: do NOT proceed to Phase 2 until the pilot reports JSON validity ≥ **95%**.
4. If 95% is not reachable, **stop and ask Khai** — do not silently relax the schema or the gate.

## Phase 2 — Cost estimate

1. From pilot, compute average input tokens / article and output tokens / article.
2. Multiply by full-corpus article count.
3. Apply Haiku 4.5 pricing ($1.00 / MTok in, $5.00 / MTok out) and the **Batch API 50% discount**.
4. Print: estimated cost, expected runtime.
5. **Stop and ask** if estimate > **$20** (per `.claude/rules/stop-and-ask.md`).

## Phase 3 — Batch submission

1. Build the JSONL batch file with one request per article. Use:
   - Model: `claude-haiku-4-5-20251001`
   - Function-calling tool with the locked schema from `.claude/rules/llm-extraction.md`
   - Low temperature (0–0.2) for schema stability
2. Submit via the Anthropic Batch API.
3. Record the batch ID, submission timestamp, and article-id mapping in `data/extraction/batch_log.parquet`.
4. Hand off batch ID to the user with a one-paragraph go/no-go note.

## Phase 4 — Result merge

1. Poll batch status (the user can do this; the skill prints the polling command).
2. Once complete, parse results and validate every record against the schema.
3. **Re-measure** validity on the full run; if it dropped below 90%, stop and audit.
4. Output: `data/extraction/llm_features.parquet` with columns matching the schema plus `(article_id, timestamp, source)`.

## Post-flight

- Print: total cost actual vs estimated, total articles processed, final validity rate.
- Spawn `data_validator` agent on `llm_features.parquet`.
- Never commit `data/extraction/` — already covered by `data/` in `.gitignore`.
