"""EDGAR 8-K coverage report.

Scans data/edgar/{cik}/*.json -> aggregates filings per CIK, per year,
per Item code. Flags issuers with suspiciously low filing counts.

Run after scripts/pull_edgar.py finishes:
    python -m src.edgar.coverage
"""

import json
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
EDGAR = ROOT / "data" / "edgar"
META = ROOT / "data" / "edgar_meta" / "issuers.parquet"

LOW_COVERAGE_THRESHOLD = 10  # < this many filings over 4.5 years = suspicious


def main():
    issuers = pd.read_parquet(META)
    cik_to_ticker = dict(zip(issuers.cik, issuers.ticker))

    rows = []
    bad = 0
    for cik_dir in sorted(p for p in EDGAR.iterdir() if p.is_dir()):
        cik = cik_dir.name
        for f in cik_dir.glob("*.json"):
            try:
                p = json.loads(f.read_text())
                rows.append({
                    "cik": cik,
                    "ticker": p.get("ticker") or cik_to_ticker.get(cik, "?"),
                    "accepted_datetime": p.get("accepted_datetime", ""),
                    "filed_date": p.get("filed_date", ""),
                    "items": p.get("items", "") or "",
                    "body_len": len(p.get("body", "") or ""),
                })
            except Exception as e:
                print(f"[err] {f}: {e}")
                bad += 1

    df = pd.DataFrame(rows)
    df["filed_year"] = pd.to_datetime(df.filed_date, errors="coerce").dt.year

    print(f"Total filings on disk : {len(df):>7,}")
    print(f"Unique CIKs with file : {df.cik.nunique():>7}")
    print(f"Bad/unreadable JSON   : {bad:>7}")
    print(f"Mean body length      : {df.body_len.mean():>7,.0f} chars")
    print()

    print("--- Filings per year ---")
    print(df.groupby("filed_year").size().to_string())
    print()

    print("--- Filings per issuer (describe) ---")
    print(df.groupby("cik").size().describe().round(1).to_string())
    print()

    items = Counter()
    for it_str in df["items"]:
        for it in [x.strip() for x in str(it_str).split(",") if x.strip()]:
            items[it] += 1
    print("--- Top 15 8-K Item codes ---")
    for item, n in items.most_common(15):
        print(f"  {item:10s} {n:>6,}")
    print()

    counts = df.groupby("cik").size()
    expected = set(issuers.cik.unique())
    missing = expected - set(counts.index)
    low = counts[counts < LOW_COVERAGE_THRESHOLD]

    print(f"--- Coverage flags ---")
    print(f"Issuers expected      : {len(expected):>7}")
    print(f"Issuers with 0 files  : {len(missing):>7}")
    print(f"Issuers with <{LOW_COVERAGE_THRESHOLD} files : {len(low):>7}")
    if missing:
        print("\n  No filings:")
        for cik in sorted(missing):
            print(f"    {cik} ({cik_to_ticker.get(cik, '?')})")
    if len(low):
        print(f"\n  <{LOW_COVERAGE_THRESHOLD} filings:")
        for cik, n in low.sort_values().items():
            print(f"    {cik} ({cik_to_ticker.get(cik, '?')}): {n}")


if __name__ == "__main__":
    main()
