---
name: setup-data-pipeline
description: Use when the user wants to set up, refresh, or verify the project's data ingestion — building the point-in-time S&P 100 universe from CRSP, pulling EDGAR 8-K filings, querying GDELT 2.0 for ticker mentions, and downloading the Fama-French 5 + Momentum series. Trigger phrases include "pull data", "set up data", "ingest news", "build universe", "refresh EDGAR / GDELT / Fama-French". Single-shot: should be run once at project start, then again only when extending the date window.
---

# setup-data-pipeline

Orchestrates all data ingestion that Claude Code is *allowed* to do. (WRDS data is read from `data/wrds_cache/` — never pulled here. See `.claude/rules/wrds-license.md`.)

## Pre-flight

1. Read `.claude/rules/data-sources.md`, `.claude/rules/wrds-license.md`, and `.claude/rules/no-look-ahead.md`.
2. Verify `data/wrds_cache/` exists and contains the 8 expected parquet tables (see `.claude/rules/wrds-license.md`). If missing, **stop and ask Khai** before continuing.
3. Verify `.env` is present with `ANTHROPIC_API_KEY`. (No credentials needed for EDGAR/GDELT/FF5 themselves; `WRDS_*` is unused here.)

## Step 1 — Build PIT S&P 100 universe

- Source: `crsp.dsp500list` joined with `crsp.dsf` for market cap at each rebalance.
- Filter: top 100 by mcap as of each rebalance date.
- Output: `data/universe/sp100_pit.parquet` with columns `(date, permno, ticker, gvkey, gics_sector)`.
- Respect `crsp.dsenames` `namedt` / `nameendt` windows for the ticker column.
- Spawn `data_validator` agent on the output before continuing.

## Step 2 — EDGAR 8-K pulls

- Resolve CIKs for the universe via `wrdsapps.wrds_gvkey` (GVKEY → CIK).
- Use `edgartools` or the SEC official API.
- Pull all Items, 2022-01-01 → 2025-12-31, for ~100 issuers. Expected ~25K filings.
- **Rate limit: ≤ 10 req/s.** A `time.sleep(0.1)` between requests is sufficient — no exponential backoff.
- Store: `data/edgar/{cik}/{accession}.json` with body text + `accepted_date`.
- Cache aggressively — re-running this skill must not re-download existing filings.

## Step 3 — GDELT 2.0 pulls

- Source: BigQuery free tier (1 TB/month).
- Filter: financial-coverage articles mentioning S&P 100 tickers in the date window.
- **Budget watch**: estimate scanned bytes before running; if a single query > 100 GB, narrow the filter and ask before proceeding.
- Store: `data/gdelt/by_date/YYYY-MM-DD.parquet`.

## Step 4 — Fama-French 5 + Momentum

- Source: Kenneth French Data Library daily CSVs.
- Download once, parse, store as `data/factors/ff5_mom_daily.parquet`.

## Post-flight

1. Run `data_validator` agent over every artifact created.
2. Print a summary table: source | rows | date range | size on disk.
3. **Never commit `data/`** — confirm `.gitignore` still excludes it.
4. Stop and ask if any source comes back with < 80% of expected coverage.
