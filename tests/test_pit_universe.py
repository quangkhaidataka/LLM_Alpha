"""Audit Test 3 — Point-in-time S&P 100 universe.

Survivorship bias check. The universe must be PIT correct: ~100 firms on
each rebalance date, no firm outside its dsenames namedt..nameendt window.

Run: pytest tests/test_pit_universe.py -v
"""

from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
UNIVERSE = ROOT / "data" / "universe" / "sp100_pit.parquet"
DSENAMES = ROOT / "data" / "wrds_cache" / "dsenames.parquet"
FOLDS_CSV = ROOT / "results" / "folds.csv"

# S&P 100 should have ~100 constituents at any given time. Allow margin
# for inclusion/exclusion churn and join-date effects.
MIN_FIRMS = 90
MAX_FIRMS = 110


def test_universe_size_per_fold_start():
    """On each fold's test_start date, the universe should hold ~100 firms."""
    u = pd.read_parquet(UNIVERSE)
    u["date"] = pd.to_datetime(u.date).dt.normalize()
    folds = pd.read_csv(FOLDS_CSV, parse_dates=["test_start", "test_end"])
    bad = []
    for _, fd in folds.iterrows():
        n = u[u.date == fd.test_start.normalize()].permno.nunique()
        if not (MIN_FIRMS <= n <= MAX_FIRMS):
            bad.append((fd.fold_id, fd.quarter, fd.test_start, n))
    assert not bad, (
        f"folds with universe size outside [{MIN_FIRMS}, {MAX_FIRMS}]: "
        f"{bad}"
    )


def test_universe_size_per_quarter_avg():
    """Daily universe size averaged per quarter should fall in [80, 110]."""
    u = pd.read_parquet(UNIVERSE)
    u["date"] = pd.to_datetime(u.date).dt.normalize()
    daily = u.groupby("date").permno.nunique()
    # OOS window
    oos = daily[(daily.index >= "2022-01-01") & (daily.index <= "2024-12-31")]
    assert oos.mean() >= 80, f"avg universe size {oos.mean():.1f} < 80"
    assert oos.mean() <= 110, f"avg universe size {oos.mean():.1f} > 110"


def test_universe_within_dsenames_window():
    """Every (date, permno) in the universe must fall within the firm's
    namedt..nameendt window from dsenames (no orphaned PERMNOs)."""
    u = pd.read_parquet(UNIVERSE)
    u["date"] = pd.to_datetime(u.date).dt.normalize()
    dsen = pd.read_parquet(DSENAMES, columns=["permno", "namedt", "nameendt"])
    dsen["namedt"]   = pd.to_datetime(dsen.namedt).dt.normalize()
    dsen["nameendt"] = pd.to_datetime(dsen.nameendt).dt.normalize()
    # Sample 12 dates (one per quarter) for speed
    folds = pd.read_csv(FOLDS_CSV, parse_dates=["test_start"])
    sample_dates = pd.to_datetime(folds.test_start).dt.normalize().tolist()
    bad = []
    for d in sample_dates:
        u_d = u[u.date == d]
        for _, row in u_d.iterrows():
            windows = dsen[dsen.permno == row.permno]
            in_window = ((windows.namedt <= d) & (windows.nameendt >= d)).any()
            if not in_window:
                bad.append((d, row.permno))
    assert not bad, (
        f"{len(bad)} (date, permno) cells outside dsenames windows. "
        f"First 5: {bad[:5]}"
    )
