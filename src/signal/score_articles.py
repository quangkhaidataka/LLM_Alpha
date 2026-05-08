"""Score every valid LLM-extracted article and assign its `available_date`.

Reads
  data/extraction/llm_features.parquet  -- 11,367 valid extractions
  data/extraction/batch_log.parquet     -- custom_id <-> metadata mapping
  data/edgar_meta/issuers.parquet       -- ticker -> permno mapping

Writes
  data/signals/article_scored.parquet
    columns: (article_id, source, ticker, permno, event_date, available_date,
              available_idx, polarity, magnitude_num, score)

Per-source timestamp logic (`.claude/rules/no-look-ahead.md`)
  EDGAR : event_date = accepted_datetime (or filed_date if missing)
  GDELT : event_date = ts_utc

Available date = next XNYS trading day strictly after event_date (calendar-day
shift). This is the day the article first becomes usable for trading; the
+1 trading-day rule guarantees no look-ahead even for late-day filings.

`score` = SIGNAL_DIRECTION * polarity * magnitude_num where magnitude_num =
{minor:0.33, moderate:0.67, major:1.0} per the locked spec.

[v3 amendment 2026-05-08, Khai authorized] -- SIGNAL_DIRECTION = -1, i.e.
mean-reversion hypothesis (long bottom-z, short top-z). The original v1 / v2
spec used SIGNAL_DIRECTION = +1 (Tetlock-style directional). After v2 OOS
results showed contrarian behavior consistent with Engelberg-McLean-Pontiff
2018 mean-reversion findings in liquid mega-caps, Khai authorized switching
to the mean-reversion direction. Portfolio construction is unchanged
(continuous: weight in proportion to z; deciles: long top decile, short
bottom decile of z) -- the sign flip happens at the article-score level so
all downstream artifacts are consistent.
"""

import json
from pathlib import Path

import pandas as pd
import pandas_market_calendars as mcal

ROOT = Path(__file__).resolve().parents[2]
LLM_FEATURES = ROOT / "data" / "extraction" / "llm_features.parquet"
BATCH_LOG = ROOT / "data" / "extraction" / "batch_log.parquet"
ISSUERS = ROOT / "data" / "edgar_meta" / "issuers.parquet"
UNIVERSE = ROOT / "data" / "universe" / "sp100_pit.parquet"
OUT = ROOT / "data" / "signals" / "article_scored.parquet"

MAGNITUDE_MAP = {"minor": 0.33, "moderate": 0.67, "major": 1.0}

# v3 amendment 2026-05-08: -1 = mean-reversion direction (Engelberg et al. 2018);
# +1 = original directional / Tetlock 2007. Khai authorized v3 = -1.
SIGNAL_DIRECTION = -1.0

# v4 amendment 2026-05-08: multi-field score multipliers from locked-schema fields.
# Frozen literature priors -- NOT tuned on dev/OOS data.
RELEVANCE_MULT = {
    "company_specific": 1.0,
    "industry_wide":    0.5,
    "macro":            0.0,   # effectively drops macro articles
}
TENSE_MULT = {
    "past":    0.5,
    "present": 1.0,
    "forward": 1.5,
    "future":  1.5,
}
EVENT_MULT = {
    "earnings_beat":   1.5,
    "earnings_miss":   1.5,
    "guidance_raise":  1.5,
    "guidance_cut":    1.5,
    "mna_target":      1.3,
    "mna_acquirer":    1.0,
    "product_launch":  1.2,
    "regulatory":      1.0,
    "litigation":      1.0,
    "restructuring":   1.0,
    "exec_change":     0.7,
    "partnership":     0.5,
    "other":           0.3,
}
DEFAULT_RELEVANCE_MULT = 0.5    # fallback for unknown / NaN
DEFAULT_TENSE_MULT     = 1.0
DEFAULT_EVENT_MULT     = 0.5
DEFAULT_SPECIFICITY    = 0.5


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)

    print("Loading LLM features ...", flush=True)
    feat = pd.read_parquet(LLM_FEATURES)
    print(f"  total rows: {len(feat):,}, valid: {feat.valid.sum():,}")
    feat = feat[feat.valid].copy()

    print("Joining batch_log metadata for timestamps ...", flush=True)
    log = pd.read_parquet(BATCH_LOG)[["custom_id", "metadata_json"]]
    feat = feat.merge(log, on="custom_id", how="left")
    feat["meta"] = feat.metadata_json.apply(json.loads)

    def get_event_ts(row):
        m = row["meta"]
        if row["source"] == "edgar":
            return m.get("accepted_datetime") or m.get("filed_date") or ""
        return m.get("ts_utc") or ""

    feat["event_ts"] = feat.apply(get_event_ts, axis=1)
    # Mixed formats: EDGAR has '+00:00' suffix, GDELT is tz-naive — pandas needs format='mixed'
    feat["event_date"] = pd.to_datetime(
        feat.event_ts, errors="coerce", utc=True, format="mixed"
    ).dt.tz_convert(None).dt.normalize()
    n_bad = feat.event_date.isna().sum()
    if n_bad:
        print(f"  WARN: {n_bad:,} rows with unparseable event_date — dropped")
        feat = feat.dropna(subset=["event_date"])

    print("Mapping ticker -> permno ...", flush=True)
    issuers = pd.read_parquet(ISSUERS)[["ticker", "permno"]].drop_duplicates("ticker")
    feat = feat.merge(issuers, on="ticker", how="left")
    n_no_permno = feat.permno.isna().sum()
    if n_no_permno:
        print(f"  WARN: {n_no_permno:,} rows have ticker not in issuers map — dropped")
        feat = feat.dropna(subset=["permno"])
    feat["permno"] = feat.permno.astype(int)

    print("Computing available_date (next XNYS trading day strictly after event) ...", flush=True)
    xnys = mcal.get_calendar("XNYS")
    # Cover full project window with buffer for any late events
    trading_days = pd.DatetimeIndex(
        xnys.valid_days(start_date="2019-01-01", end_date="2025-06-30")
    ).tz_localize(None)
    trading_days = trading_days.normalize().sort_values()

    def next_trading_day_strict(d):
        idx = trading_days.searchsorted(d, side="right")  # strict > d
        if idx >= len(trading_days):
            return pd.NaT
        return trading_days[idx]

    feat["available_date"] = feat.event_date.map(next_trading_day_strict)
    feat = feat.dropna(subset=["available_date"])
    day_to_idx = pd.Series(range(len(trading_days)), index=trading_days)
    feat["available_idx"] = feat.available_date.map(day_to_idx).astype("Int64")

    print("Computing per-article score ...", flush=True)
    feat["magnitude_num"] = feat.magnitude.map(MAGNITUDE_MAP)
    n_unknown_mag = feat.magnitude_num.isna().sum()
    if n_unknown_mag:
        print(f"  WARN: {n_unknown_mag:,} rows with unknown magnitude — dropped")
        feat = feat.dropna(subset=["magnitude_num"])

    feat["polarity"] = pd.to_numeric(feat.polarity, errors="coerce")
    feat = feat.dropna(subset=["polarity"])

    # v4 multi-field multipliers
    feat["specificity_num"] = (
        pd.to_numeric(feat.specificity, errors="coerce").fillna(DEFAULT_SPECIFICITY)
    )
    feat["relevance_mult"] = (
        feat.industry_relevance.map(RELEVANCE_MULT).fillna(DEFAULT_RELEVANCE_MULT)
    )
    feat["tense_mult"] = feat.tense.map(TENSE_MULT).fillna(DEFAULT_TENSE_MULT)
    feat["event_mult"] = feat.event_type.map(EVENT_MULT).fillna(DEFAULT_EVENT_MULT)

    feat["score"] = (
        SIGNAL_DIRECTION
        * feat.polarity * feat.magnitude_num
        * feat.specificity_num
        * feat.relevance_mult
        * feat.tense_mult
        * feat.event_mult
    )

    # Diagnostic: how many articles were zeroed out by macro relevance?
    n_macro = int((feat.relevance_mult == 0.0).sum())
    print(f"  v4 multi-field score: {n_macro:,} articles zeroed by industry_relevance=macro "
          f"({n_macro / len(feat) * 100:.1f}%)")
    print(f"  score: |non-zero| count = {int((feat.score != 0).sum()):,}")

    out = feat[[
        "article_id", "source", "ticker", "permno",
        "event_date", "available_date", "available_idx",
        "polarity", "magnitude_num", "score",
    ]].sort_values(["available_date", "permno", "article_id"]).reset_index(drop=True)

    out.to_parquet(OUT, index=False)
    print(f"\nWrote {OUT} ({out.memory_usage(deep=True).sum() / 1e6:.1f} MB in mem, "
          f"{OUT.stat().st_size / 1e6:.2f} MB on disk)")
    print(f"Final article count: {len(out):,}")
    print(f"  by source: {out.source.value_counts().to_dict()}")
    print(f"  unique permnos: {out.permno.nunique()}")
    print(f"  date range: {out.available_date.min().date()} -> {out.available_date.max().date()}")
    print(f"  score: mean={out.score.mean():.4f} std={out.score.std():.4f} "
          f"min={out.score.min():.3f} max={out.score.max():.3f}")
    print(f"  available_idx: min={out.available_idx.min()} max={out.available_idx.max()}")


if __name__ == "__main__":
    main()
