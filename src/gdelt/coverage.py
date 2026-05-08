"""GDELT per-day coverage report.

Aggregates data/gdelt/by_date/*.parquet -> per-ticker / per-year / per-day
counts. Flags tickers with anomalously low coverage (likely pattern-match issue).
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
IN_DIR = ROOT / "data" / "gdelt" / "by_date"
META = ROOT / "data" / "edgar_meta" / "issuers.parquet"

LOW_COVERAGE_DAYS = 50


def main():
    files = sorted(IN_DIR.glob("*.parquet"))
    print(f"Per-day parquet files: {len(files)}")

    parts = []
    for f in files:
        df = pd.read_parquet(f, columns=["date", "ticker", "permno", "source"])
        parts.append(df)
    big = pd.concat(parts, ignore_index=True)
    print(f"Total ticker-rows  : {len(big):,}")
    print(f"Unique articles    : {big.groupby(['date', 'source']).ngroups:,}")
    print(f"Unique tickers     : {big.ticker.nunique()}")
    print(f"Unique permnos     : {big.permno.nunique()}")
    print(f"Date range         : {big.date.min()} -> {big.date.max()}")
    print()

    print("--- Rows per year ---")
    big["year"] = big.date.str.slice(0, 4)
    print(big.groupby("year").size().to_string())
    print()

    print("--- Rows per day (describe) ---")
    by_day = big.groupby("date").size()
    print(by_day.describe().round(0).to_string())
    print()

    print("--- Top 10 tickers by mention count ---")
    by_ticker = big.groupby("ticker").size().sort_values(ascending=False)
    print(by_ticker.head(10).to_string())
    print()

    print("--- Bottom 15 tickers ---")
    print(by_ticker.tail(15).to_string())
    print()

    print("--- Top 10 sources ---")
    by_source = big.groupby("source").size().sort_values(ascending=False)
    print(by_source.head(10).to_string())
    print()

    issuers = pd.read_parquet(META)
    expected = set(issuers.ticker.unique())
    seen = set(big.ticker.unique())
    missing = expected - seen
    days_per = big.groupby("ticker").date.nunique()
    low = days_per[days_per < LOW_COVERAGE_DAYS]

    print("--- Coverage flags ---")
    print(f"Issuers expected           : {len(expected)}")
    print(f"Issuers with 0 mentions    : {len(missing)}")
    print(f"Issuers with <{LOW_COVERAGE_DAYS} active days : {len(low)}")
    if missing:
        for t in sorted(missing):
            print(f"  {t}: 0 days")
    if len(low):
        for t, n in low.sort_values().items():
            print(f"  {t}: {n} days")


if __name__ == "__main__":
    main()
