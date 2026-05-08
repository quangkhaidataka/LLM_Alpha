"""Build point-in-time S&P 100 universe.

Source : data/wrds_cache/{dsf, dsp500list, dsenames, ccmxpf_linktable, company}.parquet
Output : data/universe/sp100_pit.parquet  (date, permno, ticker, gvkey, gics_sector)

For each trading day t in [2020-07-01, 2024-12-31], take the 100 PERMNO with
the largest market cap among S&P 500 constituents on that day.

Window (Path D, 2026-05-05 revision — CRSP only available through 2024-12-31):
  feature buffer 2020-07 → 2020-12  (6 months warm-up)
  dev set        2021-01 → 2021-12  (hyperparameter tuning)
  OOS            2022-01 → 2024-12  (12 quarterly windows Q1'22 → Q4'24)

PIT discipline:
  - dsp500list: row valid for permno when start <= t <= ending
  - dsenames  : ticker valid when namedt <= t <= nameendt
  - ccmxpf    : gvkey valid when linkdt <= t <= linkenddt (NaN linkenddt = active)
  - company   : gvkey -> gsector treated as static over the 4-yr window
"""

from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "wrds_cache"
OUT = ROOT / "data" / "universe"

START = "2020-07-01"
END = "2024-12-31"
TOP_N = 100
SENTINEL_END = "9999-12-31"


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    dsf = pd.read_parquet(CACHE / "dsf.parquet")
    sp500 = pd.read_parquet(CACHE / "dsp500list.parquet")
    names = pd.read_parquet(CACHE / "dsenames.parquet")[
        ["permno", "namedt", "nameendt", "ticker"]
    ]
    link = pd.read_parquet(CACHE / "ccmxpf_linktable.parquet")[
        ["lpermno", "gvkey", "linkdt", "linkenddt"]
    ].rename(columns={"lpermno": "permno"})
    company = pd.read_parquet(CACHE / "company.parquet")[["gvkey", "gsector"]]

    dsf = dsf[(dsf.date >= START) & (dsf.date <= END)].copy()
    dsf["mcap"] = dsf.prc.abs() * dsf.shrout * 1000.0
    dsf = dsf.dropna(subset=["mcap", "permno", "date"])
    print(f"dsf in window      : {len(dsf):>10,} rows, "
          f"{dsf.permno.nunique()} permnos, {dsf.date.nunique()} trading days")

    sp500_daily = (
        dsf[["permno", "date", "mcap"]]
        .merge(sp500, on="permno", how="inner")
    )
    sp500_daily = sp500_daily[
        (sp500_daily.date >= sp500_daily.start) & (sp500_daily.date <= sp500_daily.ending)
    ].drop(columns=["start", "ending"])
    print(f"S&P 500 daily      : {len(sp500_daily):>10,} rows")

    sp100 = (
        sp500_daily.sort_values(["date", "mcap"], ascending=[True, False])
        .groupby("date", group_keys=False)
        .head(TOP_N)
        .reset_index(drop=True)
    )
    print(f"S&P 100 daily      : {len(sp100):>10,} rows "
          f"(expected ~{TOP_N * dsf.date.nunique():,})")

    sp100 = pit_join(sp100, names, "namedt", "nameendt", value_col="ticker")
    sp100 = pit_join(sp100, link, "linkdt", "linkenddt", value_col="gvkey")
    sp100 = sp100.merge(
        company.rename(columns={"gsector": "gics_sector"}), on="gvkey", how="left"
    )

    sp100 = sp100[["date", "permno", "ticker", "gvkey", "gics_sector"]].sort_values(
        ["date", "permno"]
    ).reset_index(drop=True)

    counts = sp100.groupby("date").size()
    print(f"\nDaily universe size: min={counts.min()}, "
          f"median={int(counts.median())}, max={counts.max()}, days={len(counts)}")
    print(f"Missing ticker     : {sp100.ticker.isna().sum():>6,}  "
          f"({sp100.ticker.isna().mean() * 100:.2f}%)")
    print(f"Missing gvkey      : {sp100.gvkey.isna().sum():>6,}  "
          f"({sp100.gvkey.isna().mean() * 100:.2f}%)")
    print(f"Missing gics_sector: {sp100.gics_sector.isna().sum():>6,}  "
          f"({sp100.gics_sector.isna().mean() * 100:.2f}%)")
    print(f"Unique permnos     : {sp100.permno.nunique()}")
    print(f"Unique tickers     : {sp100.ticker.nunique()}")

    out_path = OUT / "sp100_pit.parquet"
    sp100.to_parquet(out_path, index=False)
    print(f"\nWrote {out_path} ({out_path.stat().st_size / 1e6:.2f} MB)")


def pit_join(left, right, start_col, end_col, value_col, on="permno", date="date"):
    """Add right[value_col] to left where left[date] falls in [start_col, end_col].

    Right rows with NaN end_col are treated as still active (sentinel 9999-12-31).
    If multiple right rows are valid for one (on, date), keep the one with the
    latest start_col.
    """
    keys = left[[on, date]].drop_duplicates()
    candidates = keys.merge(
        right[[on, start_col, end_col, value_col]], on=on, how="left"
    )
    end_filled = candidates[end_col].fillna(SENTINEL_END)
    valid = (candidates[date] >= candidates[start_col]) & (candidates[date] <= end_filled)
    matched = (
        candidates[valid]
        .sort_values([on, date, start_col])
        .drop_duplicates([on, date], keep="last")[[on, date, value_col]]
    )
    return left.merge(matched, on=[on, date], how="left")


if __name__ == "__main__":
    main()
