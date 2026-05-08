"""Windowed aggregation of per-article scores into a daily (permno, date) signal.

Formula (locked in `.claude/rules/locked-config.md`):

    raw_signal_{i, t} = mean over articles k in window [t-L+1, t] of
                            polarity_k * magnitude_k * decay_k

where decay_k = lambda ** (t_idx - available_idx_k)  — `t_idx` is the
trading-day index of date `t`; the article was first available at trading-day
index `available_idx_k`.

`min_news_count` drops (i, t) cells whose article count in the window is below
the threshold (those rows return NaN signal, NaN article count).

Note the "mean" is over articles in the window — NOT a decay-weighted mean.
The decay only weights each article's contribution to the numerator.
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import pandas_market_calendars as mcal

ROOT = Path(__file__).resolve().parents[2]
ARTICLES = ROOT / "data" / "signals" / "article_scored.parquet"
UNIVERSE = ROOT / "data" / "universe" / "sp100_pit.parquet"
OUT_DIR = ROOT / "data" / "signals"


def aggregate(articles: pd.DataFrame,
              universe: pd.DataFrame,
              L: int,
              lam: float,
              min_news_count: int,
              trading_days: pd.DatetimeIndex) -> pd.DataFrame:
    """Compute raw_signal for every (permno, date) cell in the universe.

    Returns DataFrame with columns:
        date, permno, raw_signal, n_articles
    Only rows where n_articles >= min_news_count are returned (others dropped).
    """
    # Replicate each article L times — one per offset 0..L-1 — so a single
    # article at available_idx contributes to t_idx in {available_idx, ..., available_idx+L-1}
    pieces = []
    for offset in range(L):
        sub = articles[["permno", "available_idx", "score"]].copy()
        sub["t_idx"] = sub.available_idx + offset
        sub["weighted_score"] = sub.score * (lam ** offset)
        pieces.append(sub[["permno", "t_idx", "weighted_score", "score"]])
    expanded = pd.concat(pieces, ignore_index=True)

    agg = (expanded
           .groupby(["permno", "t_idx"], as_index=False)
           .agg(sum_weighted=("weighted_score", "sum"),
                n_articles=("score", "count")))
    agg["raw_signal"] = agg.sum_weighted / agg.n_articles
    agg["date"] = trading_days[agg.t_idx.values]
    agg = agg[["date", "permno", "raw_signal", "n_articles"]]

    # Inner-join to universe so we only keep (date, permno) cells that are in the PIT S&P 100
    universe_d = universe.copy()
    universe_d["date"] = pd.to_datetime(universe_d.date).dt.normalize()
    out = universe_d[["date", "permno"]].merge(agg, on=["date", "permno"], how="left")

    # Apply min_news_count filter — below threshold becomes NaN signal
    mask = out.n_articles.fillna(0) >= min_news_count
    out.loc[~mask, ["raw_signal", "n_articles"]] = [np.nan, 0]
    out["n_articles"] = out.n_articles.fillna(0).astype(int)
    return out


def smooth_signal(raw_long: pd.DataFrame, window: int = 30) -> pd.DataFrame:
    """v5 amendment (locked-config.md): per-permno MA-`window` on raw_signal,
    applied AFTER aggregate() and BEFORE z-score / portfolio / sector demean.

    Inputs/Outputs share schema: long-format with columns
        date, permno, raw_signal, n_articles
    The raw_signal column is replaced by the rolling per-permno mean. NaN
    cells (firm has no news at day t) are skipped via `min_periods=1` so
    the smoothed value uses whatever non-NaN history exists in the window.

    Note: smoothing is applied on the FULL panel (all dates) -- the caller
    is responsible for windowing to the test set afterwards if needed. This
    keeps the smoothing-window boundary clean at test_start (same convention
    as the engine's `backtest_panel` rolling).
    """
    df = raw_long.copy()
    df = df.sort_values(["permno", "date"]).reset_index(drop=True)
    df["raw_signal"] = (
        df.groupby("permno")["raw_signal"]
        .transform(lambda s: s.rolling(window, min_periods=1).mean())
    )
    return df


def trading_calendar_xnys() -> pd.DatetimeIndex:
    xnys = mcal.get_calendar("XNYS")
    days = pd.DatetimeIndex(
        xnys.valid_days(start_date="2019-01-01", end_date="2025-06-30")
    ).tz_localize(None).normalize()
    return days


def run_one(L: int, lam: float, min_news_count: int, out_name: str = None,
            articles_path: Path = None, label: str = ""):
    articles = pd.read_parquet(articles_path or ARTICLES)
    universe = pd.read_parquet(UNIVERSE)
    trading_days = trading_calendar_xnys()

    out = aggregate(articles, universe, L, lam, min_news_count, trading_days)
    if out_name is None:
        prefix = f"{label}_" if label else ""
        out_name = f"raw_signal_{prefix}L{L}_lam{lam:.2f}_min{min_news_count}.parquet"
    out_path = OUT_DIR / out_name
    out.to_parquet(out_path, index=False)

    n_total = len(out)
    n_nonna = out.raw_signal.notna().sum()
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1e3:.1f} KB)")
    print(f"  panel cells: {n_total:,}  with signal: {n_nonna:,} ({n_nonna / n_total * 100:.1f}%)")
    print(f"  raw_signal mean / std (non-NA): "
          f"{out.raw_signal.mean():.4f} / {out.raw_signal.std():.4f}")
    print(f"  n_articles min / median / max (where >= {min_news_count}): "
          f"{out[out.n_articles >= min_news_count].n_articles.agg(['min', 'median', 'max']).to_dict()}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--L", type=int, default=5, help="Lookback window in trading days")
    ap.add_argument("--lam", type=float, default=0.95, help="Decay factor")
    ap.add_argument("--min-news", type=int, default=3, help="Min news count to keep cell")
    args = ap.parse_args()
    run_one(args.L, args.lam, args.min_news)
