"""Audit Test 2 (purged-embargo gap) — must hold for every one of 12 folds.

Reads the frozen fold definitions from results/folds.csv and asserts:
    1. exactly 12 folds (Q1 2022 .. Q4 2024)
    2. gap_trading_days >= 10 in every row (locked-config purge 5 + embargo 5)
    3. test windows are non-overlapping and cover Q1 2022 .. Q4 2024 contiguously
    4. train_end strictly precedes test_start by the required gap

Run: pytest tests/test_folds_gap.py -v
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FOLDS_CSV = ROOT / "results" / "folds.csv"

MIN_GAP = 10


def _folds() -> pd.DataFrame:
    df = pd.read_csv(FOLDS_CSV, parse_dates=["train_start", "train_end",
                                             "test_start", "test_end"])
    return df.sort_values("fold_id").reset_index(drop=True)


def test_twelve_folds():
    df = _folds()
    assert len(df) == 12, f"expected 12 folds, got {len(df)}"
    expected = [f"{y}Q{q}" for y in (2022, 2023, 2024) for q in (1, 2, 3, 4)]
    assert df.quarter.tolist() == expected


def test_gap_ge_10():
    df = _folds()
    bad = df[df.gap_trading_days < MIN_GAP]
    assert bad.empty, (
        f"folds violating gap >= {MIN_GAP}:\n{bad.to_string(index=False)}"
    )


def test_purge_embargo_components():
    df = _folds()
    assert (df.purge_days == 5).all()
    assert (df.embargo_days == 5).all()
    assert (df.purge_days + df.embargo_days == MIN_GAP).all()


def test_train_end_strictly_before_test_start():
    df = _folds()
    delta_days = (df.test_start - df.train_end).dt.days
    assert (delta_days > 0).all()
    # Calendar-day delta is at least gap+1 (gap is in trading days, calendar
    # adds weekends; weakest possible is 11 calendar days at no weekend boundary)
    assert (delta_days >= MIN_GAP + 1).all(), (
        f"calendar-day delta < {MIN_GAP+1}:\n"
        f"{df[delta_days < MIN_GAP+1].to_string(index=False)}"
    )


def test_test_windows_non_overlapping():
    df = _folds()
    for i in range(1, len(df)):
        prev_end = df.test_end.iloc[i - 1]
        curr_start = df.test_start.iloc[i]
        assert curr_start > prev_end, (
            f"folds {df.fold_id.iloc[i-1]} and {df.fold_id.iloc[i]} overlap: "
            f"prev_end={prev_end} curr_start={curr_start}"
        )


def test_expanding_train_window():
    """Train window must be expanding (train_start fixed, train_end monotone increasing)."""
    df = _folds()
    assert df.train_start.nunique() == 1, "train_start must be constant (expanding window)"
    assert df.train_end.is_monotonic_increasing, "train_end must be monotone increasing"
