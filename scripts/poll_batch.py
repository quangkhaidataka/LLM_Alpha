"""Poll Anthropic Batch API for completion, then download + validate results.

Reads:
  data/extraction/batch_id.txt   - submitted batch ID
  data/extraction/batch_log.parquet - custom_id <-> article_id mapping

Writes:
  data/extraction/batch_raw_results.jsonl - one JSON per result row
  data/extraction/llm_features.parquet    - parsed structured output
                                            joined with batch_log metadata
  data/extraction/batch_summary.md        - cost + validity report

Polls every 60 s until status is 'ended' (succeeded/canceled/expired).
"""

import json
import os
import sys
import time
from pathlib import Path

import pandas as pd
from anthropic import Anthropic
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "extraction"
load_dotenv(ROOT / ".env")

POLL_INTERVAL_S = 60


def main():
    raw_path = OUT_DIR / "batch_raw_results.jsonl"

    # If raw results already downloaded (e.g. parser failed previously), skip polling.
    if raw_path.exists() and raw_path.stat().st_size > 0:
        print(f"Reusing existing {raw_path} ({raw_path.stat().st_size / 1e6:.1f} MB)")
        parse_results(raw_path)
        return

    batch_id = (OUT_DIR / "batch_id.txt").read_text().strip()
    print(f"Polling batch: {batch_id}")
    client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    t0 = time.time()
    while True:
        b = client.messages.batches.retrieve(batch_id)
        rc = b.request_counts
        elapsed = (time.time() - t0) / 60
        print(f"  [{elapsed:6.1f} min] status={b.processing_status:14s} "
              f"processing={rc.processing:>6,} succeeded={rc.succeeded:>6,} "
              f"errored={rc.errored} canceled={rc.canceled} expired={rc.expired}",
              flush=True)
        if b.processing_status == "ended":
            break
        time.sleep(POLL_INTERVAL_S)

    print(f"\nBatch ended after {elapsed:.1f} min.")
    if b.results_url is None:
        sys.exit("ERROR: results_url is None — batch may have failed entirely")

    print(f"Downloading results -> {raw_path}", flush=True)
    n = 0
    with open(raw_path, "w") as fp:
        for line in client.messages.batches.results(batch_id):
            fp.write(line.model_dump_json() + "\n")
            n += 1
    print(f"Saved {n:,} result rows ({raw_path.stat().st_size / 1e6:.1f} MB)")

    parse_results(raw_path)


def parse_results(raw_path):
    log = pd.read_parquet(OUT_DIR / "batch_log.parquet")
    log_by_id = log.set_index("custom_id").to_dict("index")

    EMPTY_FIELDS = {
        "primary_ticker": None, "co_mentioned_tickers": [],
        "event_type": None, "polarity": None, "magnitude": None,
        "tense": None, "novelty": None, "specificity": None,
        "industry_relevance": None, "summary": None,
    }

    def base_row(cid, meta, valid, reason):
        return {
            "custom_id": cid,
            "article_id": meta.get("article_id"),
            "source": meta.get("source"),
            "ticker": meta.get("ticker"),
            "valid": valid,
            "error_reason": reason,
            **EMPTY_FIELDS,
            "input_tokens": 0, "output_tokens": 0,
            "cache_creation_tokens": 0, "cache_read_tokens": 0,
        }

    rows = []
    n_ok = n_err = 0
    in_tok = out_tok = cache_in = cache_read = 0
    error_reasons = []
    for line in open(raw_path):
        rec = json.loads(line)
        cid = rec["custom_id"]
        meta = log_by_id.get(cid, {})
        result = rec.get("result", {})
        rtype = result.get("type")
        if rtype != "succeeded":
            # Anthropic nests error: result.error.error.{type, message}
            outer = result.get("error") or {}
            inner = outer.get("error") if isinstance(outer.get("error"), dict) else outer
            err_type = inner.get("type", "") if isinstance(inner, dict) else ""
            err_msg = inner.get("message", "")[:200] if isinstance(inner, dict) else ""
            err = f"{rtype}/{err_type}: {err_msg}"
            rows.append(base_row(cid, meta, False, err))
            error_reasons.append(err)
            n_err += 1
            continue

        msg = result["message"]
        usage = msg.get("usage", {})
        in_tok += usage.get("input_tokens", 0)
        out_tok += usage.get("output_tokens", 0)
        cache_in += usage.get("cache_creation_input_tokens", 0)
        cache_read += usage.get("cache_read_input_tokens", 0)

        tool_input = None
        for block in msg.get("content", []):
            if block.get("type") == "tool_use" and block.get("name") == "record_extraction":
                tool_input = block.get("input")
                break
        if tool_input is None:
            rows.append(base_row(cid, meta, False, "no record_extraction tool call"))
            error_reasons.append("no record_extraction tool call")
            n_err += 1
            continue

        row = base_row(cid, meta, True, "")
        for k in EMPTY_FIELDS:
            if k in tool_input:
                row[k] = tool_input[k]
        # Coerce numeric fields (Haiku occasionally returns "+0.3" as string)
        for k in ("polarity", "novelty", "specificity"):
            try:
                row[k] = float(row[k]) if row[k] is not None else None
            except (TypeError, ValueError):
                row[k] = None
        if not isinstance(row["co_mentioned_tickers"], list):
            row["co_mentioned_tickers"] = []
        # All list elements must be strings
        row["co_mentioned_tickers"] = [str(x) for x in row["co_mentioned_tickers"]]
        row["input_tokens"] = usage.get("input_tokens", 0)
        row["output_tokens"] = usage.get("output_tokens", 0)
        row["cache_creation_tokens"] = usage.get("cache_creation_input_tokens", 0)
        row["cache_read_tokens"] = usage.get("cache_read_input_tokens", 0)
        rows.append(row)
        n_ok += 1

    df = pd.DataFrame(rows)
    if error_reasons:
        from collections import Counter
        top_errors = Counter(error_reasons).most_common(10)
        print("\nTop error reasons:")
        for reason, cnt in top_errors:
            print(f"  {cnt:>5,}  {reason[:120]}")

    # Carry over the article timestamp / metadata from log
    log_meta = log[["custom_id", "metadata_json", "text_len"]].copy()
    log_meta["meta"] = log_meta["metadata_json"].apply(json.loads)
    df = df.merge(log_meta[["custom_id", "meta", "text_len"]], on="custom_id", how="left")

    out_path = OUT_DIR / "llm_features.parquet"
    df.to_parquet(out_path, index=False)
    print(f"\nWrote {out_path} ({out_path.stat().st_size / 1e6:.2f} MB)")

    # Cost calc (Batch API pricing for Haiku 4.5: $0.50/MTok input, $2.50/MTok output, $0.05 cache read, $0.625 cache write)
    cost = (in_tok * 0.50 + out_tok * 2.50 + cache_in * 0.625 + cache_read * 0.05) / 1e6
    write_summary(df, n_ok, n_err, in_tok, out_tok, cache_in, cache_read, cost)
    print(f"Validity: {n_ok:,}/{n_ok+n_err:,} = {n_ok/(n_ok+n_err)*100:.2f}%")
    print(f"Cost (Batch): ${cost:.2f}")


def write_summary(df, n_ok, n_err, in_tok, out_tok, cache_in, cache_read, cost):
    total = n_ok + n_err
    valid = df[df.valid]
    md = ["# LLM Extraction — Batch Summary", ""]
    md.append(f"- Total requests: {total:,}")
    md.append(f"- Succeeded: {n_ok:,} ({n_ok/total*100:.2f}%)")
    md.append(f"- Errored: {n_err:,}")
    md.append(f"- Input tokens: {in_tok:,}")
    md.append(f"- Output tokens: {out_tok:,}")
    md.append(f"- Cache creation tokens: {cache_in:,}")
    md.append(f"- Cache read tokens: {cache_read:,}")
    md.append(f"- **Total cost (Batch): ${cost:.2f}**")
    if len(valid):
        md.append("")
        md.append("## Field distributions")
        md.append(f"- polarity mean / std: {valid.polarity.mean():.3f} / {valid.polarity.std():.3f}")
        md.append(f"- novelty mean / std: {valid.novelty.mean():.3f} / {valid.novelty.std():.3f}")
        md.append(f"- specificity mean / std: {valid.specificity.mean():.3f} / {valid.specificity.std():.3f}")
        md.append("")
        md.append("### event_type")
        for k, v in valid.event_type.value_counts().head(15).items():
            md.append(f"- {k}: {v:,}")
        md.append("")
        md.append("### magnitude")
        for k, v in valid.magnitude.value_counts().items():
            md.append(f"- {k}: {v:,}")

    (OUT_DIR / "batch_summary.md").write_text("\n".join(md))
    print(f"Wrote batch_summary.md")


if __name__ == "__main__":
    main()
