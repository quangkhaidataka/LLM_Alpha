"""Step 4.1 — tune (L, lambda, min_news_count) on 2021 H1, validate on 2021 H2.

Search space (from .claude/rules/locked-config.md, FROZEN):
    L              in {1, 3, 5, 10}
    lambda         in {0.5, 0.8, 0.95, 1.0}
    min_news_count in {1, 3, 5}
                                                    -> 4 * 4 * 3 = 48 configs

Procedure (from .claude/rules/hyperparameter-lock.md):
    1. Tune ONCE on 2021 H1 — pick config maximizing IR.
    2. Validate IR >= 0 on 2021 H2.
    3. Freeze single (L, lam, min) -> config/hyperparameters.json.
    4. That same config feeds all 12 OOS quarters in Phase 4.3.

Tuning is performed on the LLM **primary** variant = continuous, sector-
neutralized, run through the **v2 engine** (30-day MA on sector-neutral
weights + weekly Monday-block rebalance + 5 bps round-trip cost). IR is
evaluated on NET returns so the tuning criterion matches the way OOS will
be scored.

Output:
    config/hyperparameters.json   — frozen single triple
    results/tuning_grid.csv       — full 48-row grid (audit trail)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pandas_market_calendars as mcal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.signal.aggregate import aggregate, smooth_signal, trading_calendar_xnys
from src.signal.zscore import add_zscore
from src.signal.portfolios import continuous_weights
from src.signal.sector_neutral import load_sector_panel, sector_neutralize
from src.backtest.engine import backtest_panel, load_returns

# v5: news-based strategies use bh_block (Monday-block, no weight MA)
TUNE_SCHEME = "bh_block"
SMOOTH_WINDOW = 30   # locked v5 amendment


# ---------------------------------------------------------------------------
# Locked search space
# ---------------------------------------------------------------------------
GRID_L = [1, 3, 5, 10]
GRID_LAM = [0.5, 0.8, 0.95, 1.0]
GRID_MIN = [1, 3, 5]

# 2021 dev set, split into H1 (tune) and H2 (validate).
DEV_H1 = ("2021-01-01", "2021-06-30")
DEV_H2 = ("2021-07-01", "2021-12-31")

ANNUALIZATION = np.sqrt(252.0)
MIN_FIRMS_PER_DAY = 5  # matches src/signal/zscore.py default


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def info_ratio_from_daily(daily: pd.DataFrame, start: str, end: str,
                          col: str = "net_ret") -> dict:
    """IR (annualized) on a date-indexed daily-pnl frame within [start, end]."""
    s = daily[(daily.date >= pd.Timestamp(start)) &
              (daily.date <= pd.Timestamp(end))][col]
    s = s[s != 0.0]  # exclude inactive days
    if len(s) < 5 or s.std(ddof=1) < 1e-12:
        return {"n_days": int(len(s)), "mean": float("nan"),
                "std": float("nan"), "ir": float("nan")}
    mean = float(s.mean())
    std = float(s.std(ddof=1))
    ir = (mean / std) * ANNUALIZATION
    return {"n_days": int(len(s)), "mean": mean, "std": std, "ir": ir}


# ---------------------------------------------------------------------------
# Single-config evaluation
# ---------------------------------------------------------------------------
def evaluate_config(L: int, lam: float, min_news: int,
                    articles: pd.DataFrame,
                    universe: pd.DataFrame,
                    sector_panel: pd.DataFrame,
                    returns: pd.DataFrame,
                    trading_days: pd.DatetimeIndex,
                    scheme: str = TUNE_SCHEME) -> dict:
    raw = aggregate(articles, universe, L, lam, min_news, trading_days)
    raw = smooth_signal(raw, window=SMOOTH_WINDOW)   # v5 amendment
    z = add_zscore(raw, min_firms_per_day=MIN_FIRMS_PER_DAY)
    cont = continuous_weights(z)  # 'weight' column added
    sn = sector_neutralize(cont, sector_panel)  # 'weight_sn' column added
    daily = backtest_panel(sn[["date", "permno", "weight_sn"]], returns,
                           scheme=scheme)

    h1 = info_ratio_from_daily(daily, *DEV_H1, col="net_ret")
    h2 = info_ratio_from_daily(daily, *DEV_H2, col="net_ret")

    return {
        "L": L, "lam": lam, "min_news": min_news,
        "h1_ir": h1["ir"], "h1_mean": h1["mean"], "h1_std": h1["std"], "h1_days": h1["n_days"],
        "h2_ir": h2["ir"], "h2_mean": h2["mean"], "h2_std": h2["std"], "h2_days": h2["n_days"],
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("=" * 72)
    print("Step 4.1 — hyperparameter tuning on 2021 dev set (LLM continuous)")
    print("=" * 72)

    print(f"Engine scheme: {TUNE_SCHEME}  (v5 amendment: signal-level MA-{SMOOTH_WINDOW})")
    print("Loading inputs ...", flush=True)
    articles = pd.read_parquet(ROOT / "data" / "signals" / "article_scored.parquet")
    universe = pd.read_parquet(ROOT / "data" / "universe" / "sp100_pit.parquet")
    sector_panel = load_sector_panel()
    returns = load_returns()
    trading_days = trading_calendar_xnys()
    print(f"  articles : {len(articles):,}")
    print(f"  universe : {len(universe):,}")
    print(f"  returns  : {len(returns):,}")

    rows = []
    n_total = len(GRID_L) * len(GRID_LAM) * len(GRID_MIN)
    i = 0
    for L in GRID_L:
        for lam in GRID_LAM:
            for mn in GRID_MIN:
                i += 1
                row = evaluate_config(L, lam, mn,
                                      articles, universe, sector_panel,
                                      returns, trading_days)
                rows.append(row)
                print(f"[{i:>2d}/{n_total}] L={L:>2d} lam={lam:.2f} min={mn}  "
                      f"H1 IR={row['h1_ir']:+.3f}  H2 IR={row['h2_ir']:+.3f}  "
                      f"(H1 days={row['h1_days']}, H2 days={row['h2_days']})")

    grid = pd.DataFrame(rows).sort_values("h1_ir", ascending=False).reset_index(drop=True)
    out_grid = ROOT / "results" / "tuning_grid.csv"
    grid.to_csv(out_grid, index=False)
    print(f"\nFull grid -> {out_grid}")
    print("\nTop 5 by H1 IR:")
    print(grid.head(5).to_string(index=False))
    print("\nBottom 5 by H1 IR:")
    print(grid.tail(5).to_string(index=False))

    # Selection
    best = grid.iloc[0].to_dict()
    print("\n" + "-" * 72)
    print(f"Best (H1): L={int(best['L'])}, lam={best['lam']:.2f}, min={int(best['min_news'])}")
    print(f"  H1 IR = {best['h1_ir']:+.4f}    H2 IR = {best['h2_ir']:+.4f}")
    print("-" * 72)

    # Validation gate (hyperparameter-lock.md / locked-config.md)
    if not np.isfinite(best["h2_ir"]) or best["h2_ir"] < 0:
        print("\nGATE FAILED: best H1 config does NOT validate on H2 (IR < 0).")
        print("Per stop-and-ask.md, this is a hard gate. Inspect grid before retuning.")
        # Per `hyperparameter-lock.md`, must NOT cherry-pick OOS-positive configs.
        # Stop here without freezing.
        return 1

    # Freeze
    frozen = {
        "L": int(best["L"]),
        "lam": float(best["lam"]),
        "min_news_count": int(best["min_news"]),
        "tuned_on": "2021-H1",
        "validated_on": "2021-H2",
        "selection_metric": "Information Ratio (annualized, gross of cost)",
        "h1_ir": float(best["h1_ir"]),
        "h2_ir": float(best["h2_ir"]),
        "h1_days": int(best["h1_days"]),
        "h2_days": int(best["h2_days"]),
        "frozen_at": pd.Timestamp.utcnow().isoformat(),
        "search_space": {"L": GRID_L, "lam": GRID_LAM, "min_news_count": GRID_MIN},
        "note": (
            "Tuned ONCE on 2021 H1 LLM continuous variant (sector-neutralized). "
            "Per .claude/rules/hyperparameter-lock.md this triple is FROZEN for "
            "all 12 OOS quarters Q1 2022 -> Q4 2024. Do not retune."
        ),
    }
    out_cfg = ROOT / "config" / "hyperparameters.json"
    out_cfg.write_text(json.dumps(frozen, indent=2) + "\n")
    print(f"\nFrozen config -> {out_cfg}")
    print(json.dumps(frozen, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
