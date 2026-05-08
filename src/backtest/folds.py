"""Walk-forward fold definitions for the 12 OOS quarters (Q1 2022 -> Q4 2024).

Discipline (locked in `.claude/rules/purged-embargo-cv.md`)
    - 5-day forward-return labels overlap the boundary -> purge last 5 trading
      days of train, then embargo 5 more trading days -> total clean gap
      between last train obs and first test obs MUST be >= 10 trading days.

Schema (expanding train window):
    train_start  =  2021-01-01  (start of dev set)
    train_end    =  test_start - 10 trading days
    test_start   =  first XNYS day in quarter Q
    test_end     =  last  XNYS day in quarter Q
    gap          =  trading days strictly between train_end and test_start

Path A has no ML training, but the same fold definitions are used to:
    (a) bound the training-history window allowed for any rolling stat,
    (b) anchor the audit Test 2 in Phase 5 (gap >= 10 must hold for every fold).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pandas_market_calendars as mcal

ROOT = Path(__file__).resolve().parents[2]
OUT_CSV = ROOT / "results" / "folds.csv"

PURGE_DAYS = 5
EMBARGO_DAYS = 5
MIN_GAP = PURGE_DAYS + EMBARGO_DAYS   # 10

TRAIN_START = pd.Timestamp("2021-01-01")
OOS_QUARTERS = pd.period_range("2022Q1", "2024Q4", freq="Q")  # 12 periods


def trading_days() -> pd.DatetimeIndex:
    xnys = mcal.get_calendar("XNYS")
    return pd.DatetimeIndex(
        xnys.valid_days(start_date="2020-01-01", end_date="2025-06-30")
    ).tz_localize(None).normalize()


def build_folds() -> pd.DataFrame:
    days = trading_days()
    rows = []
    for q in OOS_QUARTERS:
        q_start = q.start_time.normalize()
        q_end = q.end_time.normalize()
        in_q = days[(days >= q_start) & (days <= q_end)]
        test_start = in_q[0]
        test_end = in_q[-1]

        # Clean gap = trading days STRICTLY between train_end and test_start.
        # Want gap >= MIN_GAP (=10), so train_end sits MIN_GAP+1 indices before test_start.
        idx_test_start = days.get_loc(test_start)
        train_end = days[idx_test_start - (MIN_GAP + 1)]

        idx_train_end = days.get_loc(train_end)
        gap = idx_test_start - idx_train_end - 1   # strict count of days between

        n_train_days = int(((days >= TRAIN_START) & (days <= train_end)).sum())
        n_test_days = int(len(in_q))

        rows.append({
            "fold_id": len(rows) + 1,
            "quarter": str(q),
            "train_start": TRAIN_START.strftime("%Y-%m-%d"),
            "train_end":   train_end.strftime("%Y-%m-%d"),
            "test_start":  test_start.strftime("%Y-%m-%d"),
            "test_end":    test_end.strftime("%Y-%m-%d"),
            "n_train_days": n_train_days,
            "n_test_days":  n_test_days,
            "gap_trading_days": int(gap),
            "purge_days":   PURGE_DAYS,
            "embargo_days": EMBARGO_DAYS,
        })

    return pd.DataFrame(rows)


def main():
    folds = build_folds()
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    folds.to_csv(OUT_CSV, index=False)
    print(f"Wrote {OUT_CSV}")
    print(folds.to_string(index=False))

    bad = folds[folds.gap_trading_days < MIN_GAP]
    if len(bad) > 0:
        print(f"\n[FAIL] {len(bad)} fold(s) violate gap >= {MIN_GAP}:")
        print(bad.to_string(index=False))
        raise SystemExit(1)
    print(f"\n[OK] All {len(folds)} folds satisfy gap >= {MIN_GAP} trading days.")


if __name__ == "__main__":
    main()
