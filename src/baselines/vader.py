"""VADER baseline — same article corpus as LLM extraction (per CLAUDE.md fair-comparison rule).

Reads
  data/extraction/llm_features.parquet -- to get the 11,367 valid custom_ids
  data/extraction/batch_log.parquet    -- custom_id <-> ticker / metadata
  data/extraction/batch_input.jsonl    -- the original article text fed to Haiku
  data/edgar_meta/issuers.parquet      -- ticker -> permno

Writes
  data/signals/article_scored_vader.parquet  -- same schema as article_scored.parquet
                                                 score = vader_compound (no magnitude)

VADER is a rule-based polarity-only model; we set magnitude_num = 1.0 to keep
the schema unified. The raw_signal pipeline (aggregate -> z-score -> portfolios)
is identical to the LLM signal so the comparison isolates extraction quality.

[v3 amendment 2026-05-08, Khai authorized] -- SIGNAL_DIRECTION = -1 to match
the LLM signal (mean-reversion hypothesis). VADER is a rule-based news
baseline FOR the LLM news signal, so it must test the same hypothesis class
for fair comparison. Momentum (price-based) and random remain in standard
direction.
"""

import json
import sys
from pathlib import Path

import pandas as pd
import pandas_market_calendars as mcal
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
LLM_FEATURES = ROOT / "data" / "extraction" / "llm_features.parquet"
BATCH_LOG = ROOT / "data" / "extraction" / "batch_log.parquet"
BATCH_INPUT = ROOT / "data" / "extraction" / "batch_input.jsonl"
ISSUERS = ROOT / "data" / "edgar_meta" / "issuers.parquet"
OUT = ROOT / "data" / "signals" / "article_scored_vader.parquet"

USER_PREFIX_MARKER = "\n\nArticle:\n"

# v3 amendment 2026-05-08: -1 = mean-reversion direction (matches LLM v3).
SIGNAL_DIRECTION = -1.0

# v4 amendment 2026-05-08: multi-field multipliers, mirrored from
# src/signal/score_articles.py so VADER and LLM share identical metadata
# weighting -- the comparison isolates polarity-extraction quality only
# (per the fair-comparison rule). Magnitude term = 1.0 (VADER doesn't
# extract event magnitude).
from src.signal.score_articles import (
    RELEVANCE_MULT, TENSE_MULT, EVENT_MULT,
    DEFAULT_RELEVANCE_MULT, DEFAULT_TENSE_MULT, DEFAULT_EVENT_MULT,
    DEFAULT_SPECIFICITY,
)


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)

    feat = pd.read_parquet(LLM_FEATURES)
    valid_cids = set(feat[feat.valid].custom_id)
    print(f"Valid LLM custom_ids: {len(valid_cids):,}")

    log = pd.read_parquet(BATCH_LOG)[["custom_id", "metadata_json", "source", "ticker"]]

    print(f"Reading article text from {BATCH_INPUT.name} ...", flush=True)
    cid_to_text = {}
    with open(BATCH_INPUT) as fp:
        for i, line in enumerate(fp):
            if i % 5000 == 0:
                print(f"  {i:>6,} lines  ({len(cid_to_text):>6,} kept)", flush=True)
            r = json.loads(line)
            cid = r["custom_id"]
            if cid not in valid_cids:
                continue
            text = r["params"]["messages"][0]["content"]
            if USER_PREFIX_MARKER in text:
                text = text.split(USER_PREFIX_MARKER, 1)[1]
            cid_to_text[cid] = text
    print(f"Loaded {len(cid_to_text):,} texts")

    print("VADER scoring ...", flush=True)
    analyzer = SentimentIntensityAnalyzer()
    scored_rows = []
    for i, (cid, text) in enumerate(cid_to_text.items()):
        if i % 2000 == 0:
            print(f"  {i:>6,}/{len(cid_to_text):,}", flush=True)
        scored_rows.append({
            "custom_id": cid,
            "vader_compound": analyzer.polarity_scores(text)["compound"],
        })
    scored = pd.DataFrame(scored_rows)
    print(f"  done. compound mean={scored.vader_compound.mean():.4f} "
          f"std={scored.vader_compound.std():.4f}")

    scored = scored.merge(log, on="custom_id")
    scored["meta"] = scored.metadata_json.apply(json.loads)

    def get_ts(row):
        m = row["meta"]
        if row["source"] == "edgar":
            return m.get("accepted_datetime") or m.get("filed_date") or ""
        return m.get("ts_utc") or ""

    scored["event_ts"] = scored.apply(get_ts, axis=1)
    scored["event_date"] = pd.to_datetime(
        scored.event_ts, errors="coerce", utc=True, format="mixed"
    ).dt.tz_convert(None).dt.normalize()
    scored = scored.dropna(subset=["event_date"])

    issuers = pd.read_parquet(ISSUERS)[["ticker", "permno"]].drop_duplicates("ticker")
    scored = scored.merge(issuers, on="ticker", how="left").dropna(subset=["permno"])
    scored["permno"] = scored.permno.astype(int)

    xnys = mcal.get_calendar("XNYS")
    trading_days = pd.DatetimeIndex(
        xnys.valid_days(start_date="2019-01-01", end_date="2025-06-30")
    ).tz_localize(None).normalize().sort_values()

    def next_td(d):
        idx = trading_days.searchsorted(d, side="right")
        if idx >= len(trading_days):
            return pd.NaT
        return trading_days[idx]

    scored["available_date"] = scored.event_date.map(next_td)
    scored = scored.dropna(subset=["available_date"])
    day_to_idx = pd.Series(range(len(trading_days)), index=trading_days)
    scored["available_idx"] = scored.available_date.map(day_to_idx).astype(int)

    scored["polarity"] = scored.vader_compound
    scored["magnitude_num"] = 1.0

    # v4 multi-field: join LLM-extracted metadata for the same articles so
    # VADER receives identical specificity / industry_relevance / tense /
    # event_type weighting as the LLM signal. The polarity term is the only
    # differentiator (VADER rule-based vs LLM extraction).
    llm_meta = feat[feat.valid][[
        "custom_id", "specificity", "industry_relevance", "tense", "event_type",
    ]].copy()
    scored = scored.merge(llm_meta, on="custom_id", how="left")
    scored["specificity_num"] = (
        pd.to_numeric(scored.specificity, errors="coerce").fillna(DEFAULT_SPECIFICITY)
    )
    scored["relevance_mult"] = (
        scored.industry_relevance.map(RELEVANCE_MULT).fillna(DEFAULT_RELEVANCE_MULT)
    )
    scored["tense_mult"] = scored.tense.map(TENSE_MULT).fillna(DEFAULT_TENSE_MULT)
    scored["event_mult"] = scored.event_type.map(EVENT_MULT).fillna(DEFAULT_EVENT_MULT)

    scored["score"] = (
        SIGNAL_DIRECTION
        * scored.polarity * scored.magnitude_num
        * scored.specificity_num
        * scored.relevance_mult
        * scored.tense_mult
        * scored.event_mult
    )
    n_macro = int((scored.relevance_mult == 0.0).sum())
    print(f"  v4 multi-field: {n_macro:,} articles zeroed by industry_relevance=macro "
          f"({n_macro / len(scored) * 100:.1f}%)")
    scored["article_id"] = scored.custom_id

    out = scored[[
        "article_id", "source", "ticker", "permno",
        "event_date", "available_date", "available_idx",
        "polarity", "magnitude_num", "score",
    ]].sort_values(["available_date", "permno", "article_id"]).reset_index(drop=True)

    out.to_parquet(OUT, index=False)
    print(f"\nWrote {OUT}")
    print(f"  rows: {len(out):,}, by source: {out.source.value_counts().to_dict()}")
    print(f"  unique permnos: {out.permno.nunique()}")
    print(f"  date range: {out.available_date.min().date()} -> {out.available_date.max().date()}")
    print(f"  score mean={out.score.mean():.4f} std={out.score.std():.4f}")


if __name__ == "__main__":
    main()
