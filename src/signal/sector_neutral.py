"""GICS sector neutralization for portfolio weights.

For each day:
  weight_sn_{i} = (weight_{i} - sector_mean_{s(i)})  then renormalize so
                  sum |weight_sn| = 1.

Subtracting the sector mean drives each sector's net exposure to 0 (sector
neutral); the overall portfolio remains dollar-neutral. Re-normalizing
restores gross = 1.

Sector source: data/universe/sp100_pit.parquet (gics_sector column from
comp.company). Two known holes:
  - GOOG (permno 14542) — Alphabet Class C, no gvkey link, sector = 50 (Communication Services)
  - ETN  (permno 11762) — Eaton PLC, no gvkey link, sector = 20 (Industrials)
These are patched explicitly below.
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
UNIVERSE = ROOT / "data" / "universe" / "sp100_pit.parquet"
OUT_DIR = ROOT / "data" / "signals"

# permno -> GICS sector code (string, matching company.parquet format)
SECTOR_PATCHES = {
    14542: "50",   # GOOG  -> Communication Services
    11762: "20",   # ETN   -> Industrials
}


def load_sector_panel() -> pd.DataFrame:
    df = pd.read_parquet(UNIVERSE)[["date", "permno", "gics_sector"]].copy()
    df["date"] = pd.to_datetime(df.date).dt.normalize()
    n_missing_before = df.gics_sector.isna().sum()
    for permno, sector in SECTOR_PATCHES.items():
        mask = (df.permno == permno) & df.gics_sector.isna()
        df.loc[mask, "gics_sector"] = sector
    n_missing_after = df.gics_sector.isna().sum()
    print(f"  sector panel: {len(df):,} rows, "
          f"missing before patch={n_missing_before:,}, after={n_missing_after:,}")
    return df


def sector_neutralize(weights: pd.DataFrame, sector_panel: pd.DataFrame) -> pd.DataFrame:
    df = weights.copy()
    df["date"] = pd.to_datetime(df.date).dt.normalize()
    df = df.merge(sector_panel, on=["date", "permno"], how="left")

    # Drop rows where weight is exactly 0 from the sector-mean computation? No —
    # the spec is "subtract sector mean of weights" which includes 0-weight names.
    # Cap-weighted/equal-weighted variants have many 0s; they should still count
    # as zero-contribution to sector mean (they ARE the universe).
    sector_mean = df.groupby(["date", "gics_sector"]).weight.transform("mean")
    df["weight_sn"] = df.weight - sector_mean

    # Re-normalize per day so sum |weight_sn| = 1
    abs_sum = df.groupby("date").weight_sn.transform(lambda x: x.abs().sum())
    abs_sum = abs_sum.where(abs_sum > 1e-12, np.nan)
    df["weight_sn"] = df.weight_sn / abs_sum
    df["weight_sn"] = df.weight_sn.fillna(0.0)
    return df


def sanity_report(name: str, df: pd.DataFrame) -> None:
    daily = df.groupby("date").weight_sn.agg(
        sum_w="sum",
        gross=lambda x: x.abs().sum(),
        n_long=lambda x: (x > 0).sum(),
        n_short=lambda x: (x < 0).sum(),
    )
    active = daily[daily.gross > 1e-9]
    sector_check = (
        df.groupby(["date", "gics_sector"]).weight_sn.sum()
          .reset_index().rename(columns={"weight_sn": "sector_sum"})
    )
    sector_active = sector_check[sector_check.sector_sum.abs() > 1e-9]

    print(f"\n[{name} sector-neutral]")
    print(f"  active days        : {len(active):,} / {len(daily):,}")
    print(f"  sum w   (target 0) : mean={active.sum_w.mean():+.2e} "
          f"max|.|={active.sum_w.abs().max():.2e}")
    print(f"  gross   (target 1) : mean={active.gross.mean():.4f} "
          f"min={active.gross.min():.4f} max={active.gross.max():.4f}")
    print(f"  per-sector sum (target 0) : "
          f"max|.|={sector_check.sector_sum.abs().max():.2e}, "
          f"#cells exceeding 1e-9: {len(sector_active):,}")
    print(f"  n_long / n_short median: "
          f"{int(active.n_long.median())} / {int(active.n_short.median())}")


def run_all_variants(z_panel_stem: str = "L10_lam0.95_min1"):
    sector_panel = load_sector_panel()
    for variant in ("continuous", "decile_cap", "decile_equal"):
        in_path = OUT_DIR / f"weights_{variant}_{z_panel_stem}.parquet"
        if not in_path.exists():
            print(f"[skip] missing {in_path.name}")
            continue
        print(f"\nProcessing {in_path.name}")
        weights = pd.read_parquet(in_path)
        out = sector_neutralize(weights, sector_panel)
        out_path = OUT_DIR / f"weights_{variant}_sn_{z_panel_stem}.parquet"
        out[["date", "permno", "z_score", "weight", "gics_sector", "weight_sn"]].to_parquet(
            out_path, index=False
        )
        print(f"  -> {out_path.name} ({out_path.stat().st_size / 1e3:.1f} KB)")
        sanity_report(variant, out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stem", default="L10_lam0.95_min1",
                    help="z-panel stem (without weights_VARIANT_ prefix)")
    args = ap.parse_args()
    run_all_variants(args.stem)
