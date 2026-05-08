"""Download Fama-French 5 Factors + Momentum daily series from Ken French library.

Output: data/factors/ff5_mom_daily.parquet
        columns: (date, mkt_rf, smb, hml, rmw, cma, rf, mom)  -- decimal returns

Source: https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html
"""

import io
import re
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "factors"

URLS = {
    "ff5": "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
           "F-F_Research_Data_5_Factors_2x3_daily_CSV.zip",
    "mom": "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
           "F-F_Momentum_Factor_daily_CSV.zip",
}


def fetch_zip_csv(url: str) -> str:
    """Download a Ken French ZIP and return the contained CSV as a string."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        zf = zipfile.ZipFile(io.BytesIO(resp.read()))
        return zf.read(zf.namelist()[0]).decode("latin-1")


def parse_daily(csv_text: str, value_cols):
    """Parse a Ken French daily CSV: header lines vary, data rows start with 8-digit date."""
    rows = []
    pat = re.compile(r"^\s*(\d{8})\s*,(.*)$")
    for line in csv_text.splitlines():
        m = pat.match(line)
        if not m:
            continue
        date_int = m.group(1)
        parts = [p.strip() for p in m.group(2).split(",")]
        if len(parts) < len(value_cols):
            continue
        rows.append([date_int] + parts[: len(value_cols)])

    df = pd.DataFrame(rows, columns=["date_int"] + list(value_cols))
    df["date"] = pd.to_datetime(df.date_int, format="%Y%m%d").dt.strftime("%Y-%m-%d")
    for c in value_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce") / 100.0  # Ken French stores percent, convert to decimal
    return df[["date", *value_cols]]


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    print("Downloading FF5 ...", flush=True)
    ff5 = parse_daily(fetch_zip_csv(URLS["ff5"]),
                      ["mkt_rf", "smb", "hml", "rmw", "cma", "rf"])
    print(f"  FF5: {len(ff5):,} rows, {ff5.date.min()} -> {ff5.date.max()}")

    print("Downloading Momentum ...", flush=True)
    mom = parse_daily(fetch_zip_csv(URLS["mom"]), ["mom"])
    print(f"  Mom: {len(mom):,} rows, {mom.date.min()} -> {mom.date.max()}")

    df = ff5.merge(mom, on="date", how="outer").sort_values("date").reset_index(drop=True)
    print(f"\nMerged: {len(df):,} rows, {df.date.min()} -> {df.date.max()}")

    in_window = df[(df.date >= "2020-01-01") & (df.date <= "2024-12-31")]
    print(f"Project window 2020-01..2024-12: {len(in_window):,} rows  "
          f"(missing per col: {df[df.date.between('2020-01-01', '2024-12-31')].isna().sum().to_dict()})")

    out = OUT / "ff5_mom_daily.parquet"
    df.to_parquet(out, index=False)
    print(f"\nWrote {out} ({out.stat().st_size / 1e3:.1f} KB)")

    print("\n--- Sanity (annualized 2020-2024) ---")
    w = in_window.dropna()
    for c in ["mkt_rf", "smb", "hml", "rmw", "cma", "rf", "mom"]:
        ann_mean = w[c].mean() * 252 * 100
        ann_vol = w[c].std() * (252 ** 0.5) * 100
        print(f"  {c:6s}  mean = {ann_mean:6.2f}% / yr   vol = {ann_vol:6.2f}% / yr")


if __name__ == "__main__":
    main()
