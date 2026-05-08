"""Build the three locked portfolio variants from a daily z-score panel.

Variants (locked-config.md, frozen)
  1. Continuous          : weight_i,t proportional to z_i,t,
                           dollar-neutral (sum w = 0), gross = 1 (sum |w| = 1)
  2. Decile cap-weighted : long top 10% by z, short bottom 10%; within
                           each decile weight is proportional to market cap.
  3. Decile equal-weighted: long top 10%, short bottom 10%; equal weights
                            within decile.

All variants are dollar-neutral (long sum = +0.5, short sum = -0.5), so the
total gross exposure is exactly 1 each day where the portfolio exists.

Step 3.3 only — no sector neutralization yet (that is step 3.4).
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DSF = ROOT / "data" / "wrds_cache" / "dsf.parquet"
OUT_DIR = ROOT / "data" / "signals"

MIN_FIRMS_FOR_DECILE = 20  # need enough names to form ~2-3 long + 2-3 short reasonably


def load_mcap_panel() -> pd.DataFrame:
    """Build (date, permno, mcap) from CRSP daily file. mcap = |prc| * shrout * 1000."""
    dsf = pd.read_parquet(DSF, columns=["permno", "date", "prc", "shrout"])
    dsf["date"] = pd.to_datetime(dsf.date).dt.normalize()
    dsf["mcap"] = dsf.prc.abs() * dsf.shrout * 1000.0
    dsf = dsf.dropna(subset=["mcap"])
    return dsf[["date", "permno", "mcap"]]


def continuous_weights(panel: pd.DataFrame) -> pd.DataFrame:
    """Returns panel + 'weight' column. NaN z -> weight 0."""
    df = panel.copy()
    df["weight"] = 0.0
    valid = df.z_score.notna()
    sub = df.loc[valid, ["date", "z_score"]].copy()
    sub["centered"] = sub.z_score - sub.groupby("date").z_score.transform("mean")
    sub["abs_sum"] = sub.centered.abs().groupby(sub.date).transform("sum")
    sub.loc[sub.abs_sum < 1e-12, "abs_sum"] = np.nan
    sub["w"] = sub.centered / sub.abs_sum
    df.loc[valid, "weight"] = sub.w.values
    df["weight"] = df.weight.fillna(0.0)
    return df


def _add_mcap(panel: pd.DataFrame, mcap_panel: pd.DataFrame) -> pd.DataFrame:
    panel = panel.copy()
    panel["date"] = pd.to_datetime(panel.date).dt.normalize()
    return panel.merge(mcap_panel, on=["date", "permno"], how="left")


def decile_weights(panel: pd.DataFrame, mcap_panel: pd.DataFrame,
                   weighting: str = "cap") -> pd.DataFrame:
    """Long top 10% (rank > 0.9), short bottom 10% (rank <= 0.1).

    weighting: 'cap'   -> w_i in long  proportional to mcap_i,    sum = +0.5
                          w_i in short proportional to -mcap_i,   sum = -0.5
               'equal' -> w_i = +0.5 / N_long  in long
                          w_i = -0.5 / N_short in short
    """
    df = _add_mcap(panel, mcap_panel)
    df["weight"] = 0.0
    valid = df.z_score.notna()
    if weighting == "cap":
        valid = valid & df.mcap.notna()

    # Drop days with too few firms for a sensible decile cut
    day_counts = df[valid].groupby("date").size().rename("_day_n")
    df = df.merge(day_counts, left_on="date", right_index=True, how="left")
    valid = valid & (df._day_n >= MIN_FIRMS_FOR_DECILE)

    sub = df.loc[valid, ["date", "permno", "z_score", "mcap"]].copy()
    sub["pct"] = sub.groupby("date").z_score.rank(pct=True, method="average")
    long_mask = sub.pct > 0.9
    short_mask = sub.pct <= 0.1

    if weighting == "cap":
        long_sum = sub[long_mask].groupby("date").mcap.transform("sum")
        long_w = 0.5 * sub.loc[long_mask, "mcap"] / long_sum
        short_sum = sub[short_mask].groupby("date").mcap.transform("sum")
        short_w = -0.5 * sub.loc[short_mask, "mcap"] / short_sum
    elif weighting == "equal":
        long_n = sub[long_mask].groupby("date")["permno"].transform("count")
        long_w = 0.5 / long_n
        short_n = sub[short_mask].groupby("date")["permno"].transform("count")
        short_w = -0.5 / short_n
    else:
        raise ValueError(f"unknown weighting={weighting!r}")

    sub.loc[long_mask, "w"] = long_w.values
    sub.loc[short_mask, "w"] = short_w.values
    sub["w"] = sub.w.fillna(0.0)

    df = df.merge(sub[["date", "permno", "w"]], on=["date", "permno"], how="left")
    df["weight"] = df.w.fillna(0.0)
    return df.drop(columns=["_day_n", "w"])


def build_all_variants(panel: pd.DataFrame, mcap_panel: pd.DataFrame):
    return {
        "continuous": continuous_weights(panel),
        "decile_cap": decile_weights(panel, mcap_panel, "cap"),
        "decile_equal": decile_weights(panel, mcap_panel, "equal"),
    }


def sanity_report(name: str, df: pd.DataFrame):
    """Print per-day Σw, Σ|w|, n_long, n_short stats."""
    daily = df.groupby("date").weight.agg(
        sum_w="sum", gross=lambda x: x.abs().sum(),
        n_long=lambda x: (x > 0).sum(),
        n_short=lambda x: (x < 0).sum(),
    )
    valid_days = daily[daily.gross > 1e-9]
    print(f"\n[{name}]")
    print(f"  active days        : {len(valid_days):,} / {len(daily):,}")
    print(f"  sum w   (target 0) : mean={valid_days.sum_w.mean():+.2e} "
          f"max|.|={valid_days.sum_w.abs().max():.2e}")
    print(f"  gross   (target 1) : mean={valid_days.gross.mean():.4f} "
          f"min={valid_days.gross.min():.4f} max={valid_days.gross.max():.4f}")
    print(f"  n_long  / n_short  : "
          f"long  median={int(valid_days.n_long.median())} max={valid_days.n_long.max()} | "
          f"short median={int(valid_days.n_short.median())} max={valid_days.n_short.max()}")


def run_one(z_panel_path: Path, out_prefix: str = None):
    panel = pd.read_parquet(z_panel_path)
    mcap_panel = load_mcap_panel()
    print(f"z-panel: {len(panel):,} cells, mcap panel: {len(mcap_panel):,} rows")
    variants = build_all_variants(panel, mcap_panel)

    if out_prefix is None:
        out_prefix = z_panel_path.stem.replace("z_", "")  # e.g. L10_lam0.95_min1
    for name, vdf in variants.items():
        path = OUT_DIR / f"weights_{name}_{out_prefix}.parquet"
        keep = ["date", "permno", "z_score", "weight"]
        vdf[keep].to_parquet(path, index=False)
        print(f"  -> {path.name} ({path.stat().st_size / 1e3:.1f} KB)")
        sanity_report(name, vdf)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="input", required=True, help="z-score panel parquet")
    args = ap.parse_args()
    run_one(Path(args.input))
