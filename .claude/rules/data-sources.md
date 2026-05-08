---
name: data-sources
description: News and factor data sources Claude Code is allowed to pull. Apply when wiring ingestion code or deciding rate-limit / cost behavior.
---

# Data sources Claude Code may pull

WRDS is **not** in this list — it is pulled locally by Khai (see `wrds-license.md`).

## EDGAR 8-K (~25K filings)

- All Items, 2022–2025, S&P 100 issuers.
- Use the SEC official API or the `edgartools` library.
- **Rate limit: max 10 requests/second.** Respect it; the SEC will block over-limit traffic.
- Identify by CIK ↔ GVKEY via `wrdsapps.wrds_gvkey`, then GVKEY ↔ PERMNO via `crsp.ccmxpf_linktable`.
- Use `accepted_date` for timestamps (see `no-look-ahead.md`).

## GDELT 2.0

- BigQuery free tier: **1 TB/month** quota — do not blow it on a single query.
- Filter for S&P 100 ticker mentions in financial coverage.
- Supplements 8-K with narrative news.

## Fama-French 5 + Momentum

- Source: Kenneth French Data Library — daily CSVs.
- URL: https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html
- Use for the FF5 alpha regression in evaluation.

## Cache locally

Cache pulled data under `data/` (gitignored). Re-running a script should not re-hit the SEC, BigQuery, or French Library on every invocation.
