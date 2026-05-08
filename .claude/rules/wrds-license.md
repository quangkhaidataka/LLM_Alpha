---
name: wrds-license
description: WRDS license compliance. Raw WRDS data never leaves Khai's machine. Apply whenever code touches WRDS files, considers committing data, or writes the README.
---

# WRDS license compliance

WRDS data is licensed to Khai under his Manchester credentials. The license forbids redistribution.

## Hard rules

- **Raw WRDS data NEVER pushed to GitHub.** `data/` is in `.gitignore` and must stay there.
- **Claude Code MUST NOT attempt to access WRDS** — it has no network path and no credentials. Read parquet files from `data/wrds_cache/` (Khai pulls them locally beforehand).
- **Allowed to publish**: summary statistics, plots, aggregated features.
- **README requirement**: must include the line:

  > "Raw data sourced from WRDS (subscription required); cached files not redistributed."

## Tables Khai will provide in `data/wrds_cache/`

| Table                      | Purpose                                                  |
|----------------------------|----------------------------------------------------------|
| `crsp.dsf`                 | Daily returns, prices, volume, shares outstanding        |
| `crsp.dsenames`            | Name history (PERMNO ↔ ticker, with as-of windows)       |
| `crsp.dsp500list`          | S&P 500 constituent history (filter top 100 by mcap)     |
| `crsp.ccmxpf_linktable`    | PERMNO ↔ GVKEY mapping with date validity                |
| `comp.fundq`               | Quarterly fundamentals (leverage, margin, growth)        |
| `ibes.statsum_epsus`       | Analyst EPS forecasts and earnings surprise              |
| `wrdsapps.ibcrsphist`      | IBES ticker ↔ PERMNO link                                |
| `comp.company`             | CIK ↔ GVKEY crosswalk + GICS sector (for EDGAR matching) |
