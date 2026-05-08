"""Pull GDELT 2.0 GKG articles mentioning S&P 100 issuers in financial coverage.

Window: 2020-07-01 -> 2024-12-31. Each calendar month is a separate query so
that cost / progress are bounded and resumable. Output:

    data/gdelt/by_month/YYYY-MM.parquet  (raw rows from BigQuery)

Filter:
    V2Themes matches financial coverage (ECON_/BUS_/STOCKMARKET/EARNINGS/INVEST/MARKET/FINANCE)
    AND V2Organizations matches one of the 141 issuer-name patterns

Cost control:
    - Dry-run before each query; aborts if scan > MAX_GB_PER_QUERY
    - Idempotent: skips months whose monthly parquet already exists
    - Total free-tier budget: 1 TB / GCP project / month. Full pull may exceed
      this; user can pause and resume next calendar month.

Pre-requisites:
    pip install -r requirements.txt
    gcloud auth application-default login
    gcloud config set project <YOUR_PROJECT>
"""

import sys
import time
from pathlib import Path

import pandas as pd
from google.cloud import bigquery

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = ROOT / "data" / "gdelt_meta" / "regex.txt"
OUT = ROOT / "data" / "gdelt" / "by_month"

START = "2020-07-01"
END = "2024-12-31"
MAX_GB_PER_QUERY = 150
SOFT_BUDGET_GB = 900  # warn if cumulative scan crosses this

QUERY = """
SELECT
  DATE,
  SourceCommonName AS source,
  DocumentIdentifier AS url,
  V2Themes          AS themes,
  V2Organizations   AS orgs,
  V2Tone            AS tone,
  Extras
FROM `gdelt-bq.gdeltv2.gkg_partitioned`
WHERE _PARTITIONTIME BETWEEN @pstart AND @pend
  AND DATE BETWEEN @dstart AND @dend
  AND REGEXP_CONTAINS(V2Themes,
      r'ECON_|BUS_|STOCKMARKET|EARNINGS|INVEST|MARKET|FINANCE')
  AND REGEXP_CONTAINS(LOWER(V2Organizations), @name_regex)
"""


def month_bounds(year: int, month: int):
    import datetime as dt
    start_int = int(f"{year:04d}{month:02d}01000000")
    if month == 12:
        ny, nm = year + 1, 1
    else:
        ny, nm = year, month + 1
    end_int = int(f"{ny:04d}{nm:02d}01000000") - 1
    pstart = dt.datetime(year, month, 1)
    pend = dt.datetime(ny, nm, 1) - dt.timedelta(days=1)
    return start_int, end_int, pstart, pend


def make_cfg(start_int, end_int, pstart, pend, name_regex, dry=False):
    return bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ScalarQueryParameter("dstart", "INT64", start_int),
            bigquery.ScalarQueryParameter("dend", "INT64", end_int),
            bigquery.ScalarQueryParameter("pstart", "TIMESTAMP", pstart),
            bigquery.ScalarQueryParameter("pend", "TIMESTAMP", pend),
            bigquery.ScalarQueryParameter("name_regex", "STRING", name_regex),
        ],
        dry_run=dry,
        use_query_cache=not dry,
    )


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    name_regex = PATTERNS.read_text().strip()
    if not name_regex:
        sys.exit("ERROR: name regex empty - run src/gdelt/build_patterns.py first")

    client = bigquery.Client()
    print(f"Project       : {client.project}")
    print(f"Pattern length: {len(name_regex):,} chars")
    print(f"Window        : {START} -> {END}")
    print(f"Per-query cap : {MAX_GB_PER_QUERY} GB\n")

    cumulative_gb = 0.0
    months = pd.date_range(START, END, freq="MS").to_period("M")
    for period in months:
        year, month = period.year, period.month
        out_path = OUT / f"{year}-{month:02d}.parquet"
        if out_path.exists():
            print(f"[skip] {period} -> {out_path.name} cached")
            continue

        s, e, ps, pe = month_bounds(year, month)
        try:
            dry = client.query(QUERY, job_config=make_cfg(s, e, ps, pe, name_regex, dry=True))
            gb = dry.total_bytes_processed / 1e9
        except Exception as ex:
            print(f"[{period}] dry-run failed: {type(ex).__name__}: {ex}")
            sys.exit(2)

        cumulative_gb += gb
        flag = ""
        if gb > MAX_GB_PER_QUERY:
            print(f"[{period}] dry-run {gb:.1f} GB > cap {MAX_GB_PER_QUERY} GB - ABORT")
            sys.exit(3)
        if cumulative_gb > SOFT_BUDGET_GB:
            flag = f"  <<< cumulative {cumulative_gb:.0f} GB exceeds soft budget>>>"

        print(f"[{period}] dry-run {gb:6.1f} GB  cum {cumulative_gb:6.1f} GB{flag}",
              end="  ", flush=True)

        t0 = time.time()
        job = client.query(QUERY, job_config=make_cfg(s, e, ps, pe, name_regex, dry=False))
        df = job.to_dataframe(create_bqstorage_client=True)
        print(f"-> {len(df):>7,} rows | {time.time()-t0:5.1f}s")

        df.to_parquet(out_path, index=False)

    print(f"\nDONE. cumulative scan: {cumulative_gb:.1f} GB across "
          f"{sum(1 for _ in OUT.glob('*.parquet'))} cached months")


if __name__ == "__main__":
    main()
