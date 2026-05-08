"""Phase 1 coverage summary -- emits a single one-page table across all 4 data sources.

Run after pull_wrds, build_sp100_pit, pull_edgar, pull_gdelt, explode_daily, pull_ff5.
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def fmt(v, w=12):
    if isinstance(v, int):
        return f"{v:>{w},}"
    if isinstance(v, float):
        return f"{v:>{w},.2f}"
    return f"{v:>{w}}"


def main():
    print("=" * 80)
    print("PHASE 1 — DATA COVERAGE SUMMARY")
    print("=" * 80)

    # 1. WRDS cache
    cache = ROOT / "data" / "wrds_cache"
    print(f"\n[1] WRDS CACHE  ({cache})")
    print(f"  {'table':22s}  {'rows':>12s}  date range")
    for f in sorted(cache.glob("*.parquet")):
        df = pd.read_parquet(f)
        date_col = next(
            (c for c in ("date", "datadate", "statpers", "ending", "linkdt", "namedt", "ipodate") if c in df.columns),
            None,
        )
        rng = f"{df[date_col].min()} -> {df[date_col].max()}" if date_col else "(no date col)"
        print(f"  {f.stem:22s}  {len(df):>12,}  {rng}")

    # 2. Universe
    uni = pd.read_parquet(ROOT / "data" / "universe" / "sp100_pit.parquet")
    print("\n[2] PIT S&P 100 UNIVERSE")
    print(f"  rows                {fmt(len(uni))}")
    print(f"  date range          {uni.date.min()} -> {uni.date.max()}")
    print(f"  trading days        {fmt(uni.date.nunique())}")
    print(f"  unique permnos      {fmt(uni.permno.nunique())}")
    print(f"  unique tickers      {fmt(uni.ticker.nunique())}")
    print(f"  daily count min/max {uni.groupby('date').size().agg(['min', 'max']).to_dict()}")

    # 3. EDGAR
    edgar = ROOT / "data" / "edgar"
    issuers = pd.read_parquet(ROOT / "data" / "edgar_meta" / "issuers.parquet")
    n_files = sum(1 for _ in edgar.rglob("*.json"))
    n_dirs = sum(1 for p in edgar.iterdir() if p.is_dir())
    print("\n[3] EDGAR 8-K")
    print(f"  total filings       {fmt(n_files)}")
    print(f"  CIK directories     {fmt(n_dirs)}")
    print(f"  issuers expected    {fmt(issuers.cik.nunique())}")

    # 4. GDELT
    gdelt_by_date = ROOT / "data" / "gdelt" / "by_date"
    files = sorted(gdelt_by_date.glob("*.parquet"))
    print("\n[4] GDELT 2.0 NEWS")
    print(f"  per-day parquets    {fmt(len(files))}")
    print(f"  date range          {files[0].stem} -> {files[-1].stem}")
    sample = pd.read_parquet(files[0], columns=["ticker"])
    sample_n = len(sample)
    print(f"  sample (day1) rows  {fmt(sample_n)}")

    # 5. FF5 + Momentum
    ff = pd.read_parquet(ROOT / "data" / "factors" / "ff5_mom_daily.parquet")
    in_window = ff[(ff.date >= "2020-07-01") & (ff.date <= "2024-12-31")]
    print("\n[5] FAMA-FRENCH 5 + MOMENTUM")
    print(f"  rows total          {fmt(len(ff))}")
    print(f"  rows in window      {fmt(len(in_window))}")
    print(f"  date range (window) {in_window.date.min()} -> {in_window.date.max()}")
    print(f"  columns             {list(ff.columns)}")
    print(f"  null counts (window){in_window.isna().sum().to_dict()}")

    print("\n" + "=" * 80)
    print("Phase 1 ready for Phase 2 (LLM extraction).")
    print("=" * 80)


if __name__ == "__main__":
    main()
