"""OOP-driven backtest sweep -- replaces scripts/run_backtest_sweep.py.

Declarative: instantiate the strategies, pass them to the runner, save the
summary. To add a new alpha, just add a new subclass in
src/alpha/strategies.py and add an instance below.
"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.alpha.strategies import (
    LLMSentimentAlpha, VaderAlpha, MomentumAlpha, RandomAlpha,
    BuyHoldCapWtBenchmark, SentimentAcceleration,
)
from src.backtest.runner import BacktestRunner

OUT_SUMMARY = ROOT / "results" / "summary.parquet"


def main():
    runner = BacktestRunner.from_paths()

    strategies = [
        LLMSentimentAlpha(),         # v5b frozen config L=1, lam=0.5, min=1
        VaderAlpha(),
        MomentumAlpha(),
        RandomAlpha(),
        BuyHoldCapWtBenchmark(),
    ]

    summary = runner.sweep(strategies)

    # Primary alpha (post-v5b ideation, Khai authorized 2026-05-08):
    # SentimentAcceleration with rank_weighted portfolio variant.
    # Run as a single (variant=rank_weighted) row, not the standard 3-variant
    # sweep, since it's defined to use rank_weighted by construction.
    sa = SentimentAcceleration()         # rank_weighted, v2_block30
    print(f"\n[{sa.name} / {sa.portfolio} / scheme={sa.engine_scheme}]")
    _, sa_metrics = runner.run(sa)
    summary = pd.concat([summary, sa_metrics], ignore_index=True)

    # v3 snapshot rows -- loaded directly from preserved daily parquets so
    # the OOP summary mirrors the legacy 247-row layout.
    folds = runner.folds
    ff5 = runner.ff5
    from src.backtest.engine import slice_fold
    from src.backtest.metrics import quarter_metrics, ff5_alpha_newey_west

    PRECOMPUTED_SNAPSHOTS = [
        (f"{sig}_{snap}", var,
         runner.daily_dir / f"daily_{var}_{sig}_{snap}.parquet")
        for snap in ("v3", "v4")
        for sig in ("llm", "vader")
        for var in ("continuous", "decile_cap", "decile_equal")
    ]
    extra = []
    for sig, var, dpath in PRECOMPUTED_SNAPSHOTS:
        if not dpath.exists():
            print(f"[skip v3 snapshot] missing {dpath.name}")
            continue
        d = pd.read_parquet(dpath)
        d["date"] = pd.to_datetime(d.date).dt.normalize()
        for fd in folds:
            fdd = slice_fold(d, fd)
            qm = quarter_metrics(fdd); fa = ff5_alpha_newey_west(fdd, ff5, lags=5)
            extra.append({"fold_id": fd.fold_id, "quarter": fd.quarter,
                          "signal": sig, "variant": var, **qm, **fa})
        pooled = d[(d.date >= folds[0].test_start) & (d.date <= folds[-1].test_end)]
        qm_p = quarter_metrics(pooled); fa_p = ff5_alpha_newey_west(pooled, ff5, lags=5)
        extra.append({"fold_id": 0, "quarter": "POOLED",
                      "signal": sig, "variant": var, **qm_p, **fa_p})

    if extra:
        summary = pd.concat([summary, pd.DataFrame(extra)], ignore_index=True)

    summary.to_parquet(OUT_SUMMARY, index=False)
    print(f"\nWrote {OUT_SUMMARY}: {len(summary):,} rows")
    print("\nPooled rows:")
    pooled = summary[summary.quarter == "POOLED"].sort_values(["signal", "variant"])
    cols = ["signal", "variant", "n_days", "sharpe", "mdd",
            "ann_turnover", "hit_rate", "alpha_bps", "alpha_t"]
    print(pooled[cols].to_string(index=False))


if __name__ == "__main__":
    main()
