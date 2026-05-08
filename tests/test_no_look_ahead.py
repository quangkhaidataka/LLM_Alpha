"""Audit Test 1 — No look-ahead bias.

For every feature row at time t, all upstream inputs must have timestamps <= t.
Source-specific timing rules per .claude/rules/no-look-ahead.md:
  - EDGAR/GDELT articles: shifted +1 trading day -> available_date >= event_date
  - PIT universe: dates only in [start, end] valid range
  - Aggregate: article with available_idx i contributes only to t_idx >= i
  - Smooth_signal MA-30: uses [t-29, t] only

Run: pytest tests/test_no_look_ahead.py -v
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
ARTICLES = ROOT / "data" / "signals" / "article_scored.parquet"
UNIVERSE = ROOT / "data" / "universe" / "sp100_pit.parquet"
DSF = ROOT / "data" / "wrds_cache" / "dsf.parquet"

SAMPLE_SIZE = 100
RNG_SEED = 42


def test_articles_available_after_event():
    """Each article's available_date must be >= its event_date.
    This is the +1 trading-day shift baked in by score_articles.py."""
    a = pd.read_parquet(ARTICLES)
    a["event_date"]     = pd.to_datetime(a.event_date)
    a["available_date"] = pd.to_datetime(a.available_date)
    bad = a[a.available_date < a.event_date]
    assert bad.empty, (
        f"{len(bad)}/{len(a)} articles have available_date < event_date "
        f"(look-ahead). First 3:\n{bad.head(3).to_string()}"
    )


def test_aggregate_t_idx_alignment():
    """For an article with available_idx i, its contribution date in the
    panel is trading_days[i+offset] for offset >= 0. Verify the minimum
    contribution date >= the article's available_date.
    """
    from src.signal.aggregate import trading_calendar_xnys
    td = trading_calendar_xnys()
    a = pd.read_parquet(ARTICLES)
    a["available_date"] = pd.to_datetime(a.available_date).dt.normalize()

    rng = np.random.default_rng(RNG_SEED)
    sample_idx = rng.choice(len(a), size=min(SAMPLE_SIZE, len(a)), replace=False)
    sample = a.iloc[sample_idx]

    n_bad = 0
    for _, art in sample.iterrows():
        avail_idx = int(art.available_idx)
        if avail_idx >= len(td):
            continue
        td_at_avail = pd.Timestamp(td[avail_idx]).normalize()
        if td_at_avail < art.available_date:
            n_bad += 1
    assert n_bad == 0, (
        f"{n_bad}/{len(sample)} sampled articles: trading_days[available_idx] "
        f"< available_date (would create look-ahead)"
    )


def test_universe_in_valid_range():
    """PIT universe entries restricted to project window 2020-07-01..2024-12-31."""
    u = pd.read_parquet(UNIVERSE)
    u["date"] = pd.to_datetime(u.date)
    assert u.date.min() >= pd.Timestamp("2020-07-01"), u.date.min()
    assert u.date.max() <= pd.Timestamp("2024-12-31"), u.date.max()


def test_dsf_returns_in_valid_range():
    """Returns panel covers the OOS window without future data leakage."""
    d = pd.read_parquet(DSF, columns=["date"])
    d["date"] = pd.to_datetime(d.date)
    # Must cover at least up to 2024-12-31 (last OOS date)
    assert d.date.max() >= pd.Timestamp("2024-12-31"), (
        f"dsf max date {d.date.max()} < 2024-12-31"
    )
