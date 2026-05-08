"""Freeze hyperparameters with explicit override of the H2 IR>=0 gate.

Per stop-and-ask escalation 2026-05-07: full 48-config grid on 2021 dev failed
the validation gate (no config has both H1 IR > 0 AND H2 IR >= 0). The
diagnostic run (`scripts/diagnose_signal.py`) confirmed:

    1. No sign bug — formula matches locked spec.
    2. LLM news features show contrarian / 'priced-in' relationship to fwd
       5d returns through 2021-2023; weakly reverts to mildly positive in
       2024. This is a published 'good news already priced in' / PEAD
       reversal pattern for liquid large-caps.
    3. Path B sample density is ~2x lower in 2021 vs 2022-2024 (newer-CIK
       skew of the truncated batch), making the dev-set IR noisier than
       OOS will be.

Decision (Khai approved 2026-05-07): pick the defensible full-panel config
L=10, lam=0.95, min=1. This:
    - matches the Phase 3 baseline already exercised through the 12 sector-
      neutral weight files,
    - covers ALL trading days (124 H1 / 128 H2) -- no thin-sample noise,
    - is the locked-config midpoint of the search space.

[v2 amendment 2026-05-07, Khai authorized -- Option B2]: Phase 4 was re-run
with the v2 engine (30-day MA on sector-neutral weights + weekly Monday-block
rebalance), which lowers turnover into the [100%, 800%] sanity range. The
re-run grid shows the same qualitative pattern: max H1 IR config (L=5,
lam=1.0, min=3) fails H2 (thin-sample contrarian flip on 15 days). The
defensible full-panel config L=10, lam=0.95, min=1 yields H1=-2.19, H2=+0.22
under v2 -- H2 marginally positive (an improvement over v1's H2=-1.10),
though the hyperparameter-lock validation gate is still considered overridden
under the same Option A reasoning.

[v3 amendment 2026-05-08, Khai authorized]: SIGNAL_DIRECTION flipped from +1
(directional / Tetlock 2007) to -1 (mean-reversion / Engelberg-McLean-Pontiff
2018) for news-based signals (LLM + VADER). With v3 the same defensible
config L=10, lam=0.95, min=1 yields H1=+1.96 (now positive!) and H2=-0.56.
H1 finally crosses zero -- but H2 still fails the IR>=0 gate, indicating the
2021 dev set's contrarian/reversal regime is concentrated in H1 and weakens
into H2. Per stop-and-ask discipline this is the same OVERRIDDEN status as
v1/v2 -- pick defensible full-panel config and report all 144 cells
honestly.

The strategy will be reported as an honest ablation finding per
`.claude/rules/truthfulness-and-sanity-ranges.md`. Sharpe / FF5 alpha may
print near zero or negative; results table will note 'failed validation,
reported as ablation' in the README Caveats section.
"""

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main():
    grid = pd.read_csv(ROOT / "results" / "tuning_grid.csv")
    chosen = grid[(grid.L == 10) & (grid.lam == 0.95) & (grid.min_news == 1)].iloc[0]

    frozen = {
        "L": int(chosen.L),
        "lam": float(chosen.lam),
        "min_news_count": int(chosen.min_news),
        "tuned_on": "2021-H1",
        "validated_on": "2021-H2",
        "selection_metric": "Information Ratio (annualized, NET of 5 bps round-trip cost, v2 engine + v3 signal)",
        "engine_scheme": "v2_block30",
        "engine_description": (
            "30-day MA on sector-neutral weights + weekly Monday-block rebalance "
            "(first XNYS day of each ISO week, held flat through the week). "
            "Per-position holding period preserved at 5 trading days (Mon-Fri). "
            "v2 amendment of locked-config.md, 2026-05-07."
        ),
        "signal_direction": -1.0,
        "signal_direction_note": (
            "v3 amendment 2026-05-08 (Khai authorized): SIGNAL_DIRECTION = -1 "
            "for news-based signals (LLM, VADER) -- mean-reversion hypothesis "
            "(Engelberg-McLean-Pontiff 2018). Price-based baselines (12-1 "
            "momentum, random) keep SIGNAL_DIRECTION = +1."
        ),
        "h1_ir": float(chosen.h1_ir),
        "h2_ir": float(chosen.h2_ir),
        "h1_days": int(chosen.h1_days),
        "h2_days": int(chosen.h2_days),
        "frozen_at": pd.Timestamp.utcnow().isoformat(),
        "search_space": {
            "L": [1, 3, 5, 10],
            "lam": [0.5, 0.8, 0.95, 1.0],
            "min_news_count": [1, 3, 5],
        },
        "validation_gate_status": "OVERRIDDEN",
        "override_authorization": "Khai 2026-05-07 (stop-and-ask Option A); re-confirmed under v2 (Option B2) and v3 (mean-reversion direction) 2026-05-08",
        "override_reason": (
            "Full 48-config grid failed H2 IR>=0 gate under all three "
            "(v1, v2, v3) engine/direction settings. Diagnostic confirms no "
            "sign bug, formula matches locked spec. Across versions the "
            "defensible full-panel config L=10, lam=0.95, min=1 yields:"
            "  v1 (directional, JT-5): H1=-2.22, H2=-1.10;"
            "  v2 (directional, MA-30 + Mon block): H1=-2.19, H2=+0.22;"
            "  v3 (mean-reversion, MA-30 + Mon block): H1=+1.96, H2=-0.56."
            "v3 finally has H1>0 but H2 still negative -- 2021 dev set's "
            "contrarian regime concentrates in H1 and weakens into H2. "
            "Strategy reported as honest ablation per "
            "truthfulness-and-sanity-ranges.md."
        ),
        "note": (
            "Per .claude/rules/hyperparameter-lock.md this triple is FROZEN "
            "for all 12 OOS quarters Q1 2022 -> Q4 2024. Do not retune."
        ),
    }
    out = ROOT / "config" / "hyperparameters.json"
    out.write_text(json.dumps(frozen, indent=2) + "\n")
    print(f"Wrote {out}")
    print(json.dumps(frozen, indent=2))


if __name__ == "__main__":
    main()
