"""Audit Test 6 — Sanity ranges per primary + benchmark strategies.

Per .claude/rules/truthfulness-and-sanity-ranges.md, OOS metrics for
the active strategies should fall in:
  Sharpe        in [0.5, 2.0]   (audit trigger > 2.0)
  alpha_bps     in [1, 10]      (audit trigger > 10)
  alpha_t       in [1.5, 4.0]   (audit trigger > 5)
  MDD           in [5%, 25%]
  ann_turnover  in [100%, 800%]
  hit_rate      in [50%, 60%]   (audit trigger > 60%)

Audit triggers (upper bound) are HARD failures. Lower-bound shortfalls are
informational (alpha may simply not work) and printed as flags but not
asserted, per truthfulness rule (we report failures honestly).

Run: pytest tests/test_sanity_ranges.py -v -s
"""

from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = ROOT / "results" / "summary.parquet"

# 4 strategies anh care about (per Khai 2026-05-08).
# bh_capwt has full equity beta -- explicitly excluded from audit-trigger
# logic (its alpha_t naturally exceeds 5 due to market beta, not look-ahead).
PRIMARY = {("sent_accel", "rank_weighted")}
BENCHMARKS_ABS_RANGE = {("vader", "continuous"),
                        ("vader", "decile_cap"),
                        ("vader", "decile_equal"),
                        ("momentum", "continuous"),
                        ("momentum", "decile_cap"),
                        ("momentum", "decile_equal")}
BH_BENCHMARK = {("bh_capwt", "long_only")}    # excluded from audit triggers


# Audit-trigger upper bounds (hard fail if breached on PRIMARY)
AUDIT_HIGH = {
    "sharpe":   2.0,
    "alpha_bps": 10.0,
    "alpha_t":  5.0,
    "hit_rate": 0.60,
}


@pytest.fixture(scope="module")
def pooled():
    s = pd.read_parquet(SUMMARY)
    return s[s.quarter == "POOLED"].copy()


def test_primary_no_audit_trigger(pooled):
    """sent_accel pooled metrics must NOT exceed audit triggers (would
    indicate look-ahead or label leakage)."""
    cells = pooled[pooled.apply(
        lambda r: (r.signal, r.variant) in PRIMARY, axis=1
    )]
    assert not cells.empty, "sent_accel/rank_weighted not found in summary"
    triggered = []
    for _, r in cells.iterrows():
        for col, hi in AUDIT_HIGH.items():
            v = r[col]
            if pd.notna(v) and v > hi:
                triggered.append((r.signal, r.variant, col, float(v), hi))
    assert not triggered, (
        f"PRIMARY audit triggers (look-ahead suspect): {triggered}"
    )


def test_primary_in_sanity_envelope(pooled):
    """Informational: primary metrics should ideally fall in the sanity
    range. Print flags, but don't fail the suite (per truthfulness rule).
    """
    SANITY = {
        "sharpe":       (0.5, 2.0),
        "mdd":          (0.05, 0.25),
        "ann_turnover": (1.0, 8.0),
        "hit_rate":     (0.5, 0.6),
    }
    cells = pooled[pooled.apply(
        lambda r: (r.signal, r.variant) in PRIMARY, axis=1
    )]
    flags = []
    for _, r in cells.iterrows():
        for col, (lo, hi) in SANITY.items():
            v = r[col]
            if pd.notna(v) and not (lo <= v <= hi):
                side = "LOW" if v < lo else "HIGH"
                flags.append((r.signal, r.variant, col, float(v), lo, hi, side))
    if flags:
        print(f"\n[SANITY FLAGS — informational only]")
        for f in flags:
            print(f"  {f[0]}/{f[1]}: {f[2]}={f[3]:.4f} [{f[4]}, {f[5]}] {f[6]}")


def test_summary_has_required_strategies(pooled):
    """summary.parquet must contain all 4 strategies anh care."""
    have = set(zip(pooled.signal, pooled.variant))
    needed = PRIMARY | BENCHMARKS_ABS_RANGE | BH_BENCHMARK
    missing = needed - have
    assert not missing, f"summary missing pooled rows for: {missing}"
