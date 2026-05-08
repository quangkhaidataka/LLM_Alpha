"""Build and submit Batch API job for full LLM extraction (Path A).

Articles
  EDGAR : all 8,459 8-K bodies (truncated to ~8 K chars)
  GDELT : 5,000 articles, capped at 50 / ticker, low-quality aggregator sources
          dropped, sampled by abs(polarity) within each ticker

Caching
  System prompt + tool spec are wrapped with `cache_control: ephemeral` so the
  ~1.6 K cacheable prefix is paid once and read at 10x discount on every
  subsequent request.

Outputs
  data/extraction/batch_input.jsonl   - request payloads (audit trail)
  data/extraction/batch_log.parquet   - custom_id <-> article_id mapping
  data/extraction/batch_id.txt        - submitted batch ID

Run separately to poll + parse:  scripts/poll_batch.py
"""

import json
import os
import sys
from pathlib import Path

import pandas as pd
from anthropic import Anthropic
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.extract.prompt import MODEL, SYSTEM_PROMPT, TOOL_SPEC, USER_TEMPLATE  # noqa: E402

EDGAR_DIR = ROOT / "data" / "edgar"
ISSUERS = ROOT / "data" / "edgar_meta" / "issuers.parquet"
GDELT_DIR = ROOT / "data" / "gdelt" / "by_date"
OUT_DIR = ROOT / "data" / "extraction"

EDGAR_TRUNC = 8000
GDELT_N = 5000
GDELT_CAP_PER_TICKER = 50
LOW_QUALITY_SOURCES = {
    "wkrb13.com", "dailypolitical.com", "modernreaders.com",
    "theenterpriseleader.com", "themarketsdaily.com", "tickerreport.com",
    "etfdailynews.com",
}
SEED = 42

load_dotenv(ROOT / ".env")


def build_edgar_requests():
    issuers = pd.read_parquet(ISSUERS)
    cik_to_info = (issuers.dropna(subset=["cik"])
                   .drop_duplicates("cik", keep="first")
                   .set_index("cik")
                   .to_dict(orient="index"))
    requests = []
    skipped = 0
    for cik_dir in sorted(EDGAR_DIR.iterdir()):
        if not cik_dir.is_dir():
            continue
        info = cik_to_info.get(cik_dir.name)
        if info is None:
            continue
        for f in cik_dir.glob("*.json"):
            try:
                p = json.loads(f.read_text())
            except Exception:
                skipped += 1
                continue
            body = (p.get("body") or "").strip()
            if len(body) < 300:
                skipped += 1
                continue
            requests.append({
                "article_id": f"edgar_{p.get('accession', f.stem)}",
                "source": "edgar",
                "ticker": info["ticker"],
                "text": body[:EDGAR_TRUNC],
                "metadata": {
                    "accession": p.get("accession", ""),
                    "items": p.get("items", ""),
                    "filed_date": p.get("filed_date", ""),
                    "accepted_datetime": p.get("accepted_datetime", ""),
                },
            })
    print(f"EDGAR: {len(requests):,} articles ({skipped} skipped)", flush=True)
    return requests


def build_gdelt_requests():
    """Stream per-day parquets and keep only top-K by abs(polarity) per ticker.

    Avoids concatenating 11.5 M rows into memory. Two passes:
      pass 1 -- per file, filter aggregator sources + short titles, retain
                rolling top-K (by abs polarity) per ticker via a heap-like cap
      pass 2 -- random down-sample to GDELT_N
    """
    import heapq
    files = sorted(GDELT_DIR.glob("*.parquet"))
    print(f"Streaming {len(files):,} GDELT day files ...", flush=True)

    per_ticker_heap = {}  # ticker -> min-heap of size <= GDELT_CAP_PER_TICKER
    total_in = 0
    counter = 0
    for i, f in enumerate(files):
        if i % 200 == 0:
            n_so_far = sum(len(v) for v in per_ticker_heap.values())
            print(f"  [{i:>4}/{len(files)}] tickers={len(per_ticker_heap)} kept={n_so_far:,}", flush=True)
        df = pd.read_parquet(f, columns=["ticker", "permno", "ts_utc", "source",
                                         "url", "title", "themes", "polarity"])
        total_in += len(df)
        df = df[~df.source.isin(LOW_QUALITY_SOURCES)]
        df = df[df.title.notna() & (df.title.str.len() > 20)]
        if len(df) == 0:
            continue
        df = df.assign(abs_pol=df.polarity.abs().fillna(0.0))
        for r in df.itertuples(index=False):
            payload = {
                "ticker": r.ticker, "permno": int(r.permno), "ts_utc": r.ts_utc,
                "source": r.source, "url": r.url, "title": r.title,
                "themes": r.themes, "polarity": r.polarity,
            }
            heap = per_ticker_heap.setdefault(r.ticker, [])
            counter += 1
            if len(heap) < GDELT_CAP_PER_TICKER:
                heapq.heappush(heap, (r.abs_pol, counter, payload))
            elif r.abs_pol > heap[0][0]:
                heapq.heapreplace(heap, (r.abs_pol, counter, payload))

    print(f"Stream done. seen={total_in:,}, kept-after-cap={sum(len(v) for v in per_ticker_heap.values()):,}", flush=True)

    rows = [p for heap in per_ticker_heap.values() for (_, _, p) in heap]
    sampled = pd.DataFrame(rows)
    print(f"After cap @{GDELT_CAP_PER_TICKER}/ticker across {len(per_ticker_heap)} tickers: {len(sampled):,}")
    if len(sampled) > GDELT_N:
        sampled = sampled.sample(n=GDELT_N, random_state=SEED)
    print(f"GDELT final: {len(sampled):,} articles")

    requests = []
    for _, r in sampled.iterrows():
        title = (r.title or "").strip()
        themes = (r.themes or "")[:300]
        text = title + (f"\n[Themes: {themes}]" if themes else "")
        requests.append({
            "article_id": f"gdelt_{abs(hash((r.url, r.ticker))) % 10**12}",
            "source": "gdelt",
            "ticker": r.ticker,
            "text": text,
            "metadata": {
                "url": r.url,
                "ts_utc": str(r.ts_utc),
                "source_name": r.source,
                "polarity_gdelt": float(r.polarity) if pd.notna(r.polarity) else None,
            },
        })
    return requests


def make_request(idx, item):
    user_text = USER_TEMPLATE.format(article_text=item["text"])
    return {
        "custom_id": f"req-{idx:06d}",
        "params": {
            "model": MODEL,
            "max_tokens": 512,
            "temperature": 0.1,
            "system": [
                {
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            "tools": [
                {**TOOL_SPEC, "cache_control": {"type": "ephemeral"}},
            ],
            "tool_choice": {"type": "tool", "name": TOOL_SPEC["name"]},
            "messages": [{"role": "user", "content": user_text}],
        },
    }


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    edgar = build_edgar_requests()
    gdelt = build_gdelt_requests()
    items = edgar + gdelt
    print(f"\nTotal articles: {len(items):,} ({len(edgar):,} EDGAR + {len(gdelt):,} GDELT)")

    log_rows, batch_input = [], []
    for idx, item in enumerate(items):
        req = make_request(idx, item)
        batch_input.append(req)
        log_rows.append({
            "custom_id": req["custom_id"],
            "article_id": item["article_id"],
            "source": item["source"],
            "ticker": item["ticker"],
            "text_len": len(item["text"]),
            "metadata_json": json.dumps(item["metadata"]),
        })

    pd.DataFrame(log_rows).to_parquet(OUT_DIR / "batch_log.parquet", index=False)
    print(f"Wrote batch_log.parquet ({len(log_rows):,} rows)")

    with open(OUT_DIR / "batch_input.jsonl", "w") as fp:
        for r in batch_input:
            fp.write(json.dumps(r) + "\n")
    size_mb = (OUT_DIR / "batch_input.jsonl").stat().st_size / 1e6
    print(f"Wrote batch_input.jsonl ({size_mb:.1f} MB)")

    print("\nSubmitting Batch API job ...", flush=True)
    client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    batch = client.messages.batches.create(requests=[
        {"custom_id": r["custom_id"], "params": r["params"]} for r in batch_input
    ])
    print(f"  Batch ID    : {batch.id}")
    print(f"  Status      : {batch.processing_status}")
    print(f"  Created at  : {batch.created_at}")
    print(f"  Total reqs  : {batch.request_counts.processing + batch.request_counts.succeeded + batch.request_counts.errored}")

    (OUT_DIR / "batch_id.txt").write_text(batch.id)
    print(f"\nBatch ID saved -> {OUT_DIR / 'batch_id.txt'}")
    print("Next step: scripts/poll_batch.py (wait for completion + download results)")


if __name__ == "__main__":
    main()
