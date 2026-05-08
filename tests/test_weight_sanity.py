"""Per-day weight sanity: every weights_*_sn_*.parquet must satisfy
   sum(w)  ~ 0   and   sum(|w|) ~ 1   on every active day.

Run: pytest tests/test_weight_sanity.py
"""

from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SIG_DIR = ROOT / "data" / "signals"

ATOL_SUM = 1e-12
ATOL_GROSS = 1e-9


@pytest.mark.parametrize("path", sorted(SIG_DIR.glob("weights_*_sn_*.parquet")),
                         ids=lambda p: p.name)
def test_weight_sanity(path):
    df = pd.read_parquet(path)
    assert "weight_sn" in df.columns
    daily = df.groupby("date").weight_sn.agg(
        sum_w="sum",
        gross=lambda x: x.abs().sum(),
    )
    active = daily[daily.gross > ATOL_GROSS]
    assert len(active) > 0, f"no active days in {path.name}"
    # Dollar-neutral
    max_abs_sum = active.sum_w.abs().max()
    assert max_abs_sum < ATOL_SUM, (
        f"{path.name}: max|sum w| = {max_abs_sum:.2e} exceeds {ATOL_SUM}"
    )
    # Gross == 1
    gross_dev = (active.gross - 1.0).abs().max()
    assert gross_dev < ATOL_GROSS, (
        f"{path.name}: max|gross-1| = {gross_dev:.2e} exceeds {ATOL_GROSS}"
    )
