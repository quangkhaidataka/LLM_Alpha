"""Cross-sectional z-score per day across PIT S&P 100 firms.

Reads a (date, permno, raw_signal, n_articles) parquet, adds z_score column.

Spec (locked-config.md, frozen):
    z_{i, t} = (raw_signal_{i, t} - mu_t) / sigma_t
where mu_t and sigma_t are computed over the cross-section of firms at day t
that have a valid raw_signal (i.e. min_news_count already enforced upstream).

Edge cases handled
  - day with fewer than `min_firms_per_day` valid firms          -> z = NaN
  - day where sigma_t is below `sigma_eps` (degenerate spread)   -> z = NaN
  - sample std (ddof=1) so z is dimensionless and unbiased
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]


def add_zscore(df: pd.DataFrame, min_firms_per_day: int = 5,
               sigma_eps: float = 1e-8) -> pd.DataFrame:
    df = df.copy()
    valid = df.raw_signal.notna()

    counts = df[valid].groupby("date").size().rename("_day_n")
    df = df.merge(counts, left_on="date", right_index=True, how="left")

    stats = df[valid].groupby("date").raw_signal.agg(["mean", "std"]).rename(
        columns={"mean": "_day_mean", "std": "_day_std"}
    )
    df = df.merge(stats, left_on="date", right_index=True, how="left")

    can_zscore = (
        valid
        & (df._day_n >= min_firms_per_day)
        & (df._day_std > sigma_eps)
    )
    df["z_score"] = np.where(
        can_zscore,
        (df.raw_signal - df._day_mean) / df._day_std,
        np.nan,
    )
    return df.drop(columns=["_day_n", "_day_mean", "_day_std"])


def run_one(input_path: Path, output_path: Path) -> pd.DataFrame:
    df = pd.read_parquet(input_path)
    out = add_zscore(df)
    out.to_parquet(output_path, index=False)

    n_total = len(out)
    n_raw = out.raw_signal.notna().sum()
    n_z = out.z_score.notna().sum()
    print(f"Wrote {output_path}")
    print(f"  cells total           : {n_total:,}")
    print(f"  cells w/ raw_signal   : {n_raw:,} ({n_raw / n_total * 100:.1f}%)")
    print(f"  cells w/ z_score      : {n_z:,} ({n_z / n_total * 100:.1f}%)")

    if n_z > 0:
        z_valid = out[out.z_score.notna()]
        per_day = z_valid.groupby("date").z_score.agg(
            mean="mean", std=lambda s: s.std(ddof=1), n="size"
        )
        days_with_z = (per_day.n > 0).sum()
        print(f"  days with at least 1 z: {days_with_z:,}")
        print(f"  pooled z mean / std    : {z_valid.z_score.mean():.4f} / "
              f"{z_valid.z_score.std():.4f}")
        print(f"  per-day mean (target 0): mean={per_day['mean'].mean():.6f} "
              f"median={per_day['mean'].median():.6f}")
        print(f"  per-day std  (target 1): mean={per_day['std'].mean():.4f} "
              f"median={per_day['std'].median():.4f}")
        print(f"  firms / day (where z exists): "
              f"min={per_day.n.min()} median={int(per_day.n.median())} max={per_day.n.max()}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="input", required=True)
    ap.add_argument("--out", dest="output")
    args = ap.parse_args()

    in_path = Path(args.input)
    if args.output:
        out_path = Path(args.output)
    else:
        stem = in_path.stem
        if stem.startswith("raw_signal_"):
            stem = "z_" + stem[len("raw_signal_"):]
        else:
            stem = stem + "_z"
        out_path = in_path.with_name(stem + ".parquet")
    run_one(in_path, out_path)
