"""Audit Test 4 — Hyperparameter lock.

Per .claude/rules/hyperparameter-lock.md: a single (L, lambda, min_news_count)
config is frozen and used unchanged for all 12 OOS quarters. The 2022-2024
OOS execution path must NOT contain a hyperparameter sweep loop.

Run: pytest tests/test_hyperparameter_lock.py -v
"""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "hyperparameters.json"

# OOS execution path scripts -- must NOT contain retuning loops
OOS_PATH_FILES = [
    ROOT / "scripts" / "run_alpha_sweep.py",
    ROOT / "scripts" / "finalize_results.py",
    ROOT / "src" / "backtest" / "runner.py",
    ROOT / "src" / "backtest" / "engine.py",
]


def test_hyperparameters_json_exists_and_frozen():
    cfg = json.loads(CONFIG.read_text())
    assert isinstance(cfg["L"], int), f"L must be int, got {type(cfg['L'])}"
    assert isinstance(cfg["lam"], float)
    assert isinstance(cfg["min_news_count"], int)
    assert "frozen_at" in cfg, "config missing frozen_at timestamp"
    assert "tuned_on" in cfg
    assert cfg["tuned_on"] == "2021-H1", (
        f"tuned_on must be 2021-H1 per locked-config.md, got {cfg['tuned_on']}"
    )


def test_hyperparameters_single_value_per_param():
    """The frozen config must have a single value (not a list) for each
    of L, lam, min_news_count. A list would indicate retuning."""
    cfg = json.loads(CONFIG.read_text())
    for key in ("L", "lam", "min_news_count"):
        v = cfg[key]
        assert not isinstance(v, list), (
            f"{key} is a list ({v}); locked config must be a scalar."
        )


def test_no_retuning_loops_in_oos_path():
    """No `for L in [...]` / `for lam in [...]` / `for min_news in [...]`
    loops in the OOS execution path scripts.

    Allowed in: tune_hyperparameters.py (Phase 4.1), diagnostic scripts.
    """
    forbidden = [
        re.compile(r"for\s+L\s+in\s*\["),
        re.compile(r"for\s+lam\s+in\s*\["),
        re.compile(r"for\s+min_news\s+in\s*\["),
        re.compile(r"GRID_L\s*=\s*\["),     # search-space declaration
        re.compile(r"GRID_LAM\s*=\s*\["),
        re.compile(r"GRID_MIN\s*=\s*\["),
    ]
    bad = []
    for p in OOS_PATH_FILES:
        if not p.exists():
            continue
        text = p.read_text()
        for pat in forbidden:
            if pat.search(text):
                bad.append((p.name, pat.pattern))
    assert not bad, (
        f"retuning patterns found in OOS path:\n{bad}"
    )


def test_v5_pipeline_uses_frozen_config():
    """src/alpha/strategies.py LLMSentimentAlpha default params must match
    the frozen hyperparameters.json values."""
    cfg = json.loads(CONFIG.read_text())
    text = (ROOT / "src" / "alpha" / "strategies.py").read_text()
    # Look for the params dict on _NewsArticleAlpha
    # Simple textual check: the default L=, lam=, min_news= values appear in code
    assert f"L={cfg['L']}," in text or f"L={cfg['L']} " in text, (
        f"L={cfg['L']} not found as default in strategies.py"
    )
    # min_news must match
    assert f"min_news={cfg['min_news_count']}" in text, (
        f"min_news={cfg['min_news_count']} not found in strategies.py"
    )
