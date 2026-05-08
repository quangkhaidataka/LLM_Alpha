"""Audit Test 5 — Transaction-cost realism.

Per locked-config.md: cost_t = 0.00025 * sum_i |delta actual_w_{i,t}|
(5 bps round-trip charged on one-way turnover).

Verify net_ret = gross_ret - cost on every daily PnL file.

Run: pytest tests/test_cost_realism.py -v
"""

from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
DAILY_DIR = ROOT / "data" / "results"

COST_PER_UNIT_DELTA_W = 0.00025      # 5 bps round-trip
TOL = 1e-12

# Daily PnL files for the 4 strategies anh care: sent_accel + bh_capwt +
# vader + momentum. Exclude *_v3, *_v4, *_v5single snapshot ablation files
# from this check (they were generated under previous engine versions).
ACTIVE_FILES = sorted(
    p for p in DAILY_DIR.glob("daily_*.parquet")
    if not any(s in p.stem for s in ("_v3", "_v4", "_v5single"))
)


@pytest.mark.parametrize("path", ACTIVE_FILES, ids=lambda p: p.name)
def test_cost_recovery(path):
    """net_ret should be exactly gross_ret minus 0.00025 * turnover."""
    d = pd.read_parquet(path)
    required = {"date", "gross_ret", "net_ret", "turnover"}
    missing = required - set(d.columns)
    assert not missing, f"{path.name} missing cols: {missing}"

    recomputed_net = d.gross_ret - COST_PER_UNIT_DELTA_W * d.turnover
    diff = (d.net_ret - recomputed_net).abs().max()
    assert diff < TOL, (
        f"{path.name}: max|net - (gross - cost*turnover)| = {diff:.2e} "
        f"exceeds {TOL}. Cost not applied or wrong rate."
    )


@pytest.mark.parametrize("path", ACTIVE_FILES, ids=lambda p: p.name)
def test_cost_nonzero_on_active_days(path):
    """On days with non-zero turnover, cost must be non-zero (positive)."""
    d = pd.read_parquet(path)
    active = d[d.turnover > 1e-9]
    if len(active) == 0:
        pytest.skip(f"{path.name}: no active turnover days")
    # cost = gross_ret - net_ret
    cost = active.gross_ret - active.net_ret
    assert (cost >= 0).all(), (
        f"{path.name}: {(cost < 0).sum()} active days with negative cost"
    )
    # Median cost / turnover should equal the cost rate
    median_rate = (cost / active.turnover).median()
    assert abs(median_rate - COST_PER_UNIT_DELTA_W) < 1e-10, (
        f"{path.name}: median cost rate = {median_rate:.6e}, "
        f"expected {COST_PER_UNIT_DELTA_W}"
    )
