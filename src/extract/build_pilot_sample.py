"""Build a stratified pilot sample (~100 articles) for LLM-extraction prompt iteration.

Sources
  - EDGAR 8-K bodies   from data/edgar/{cik}/*.json   -> truncated to ~8 K chars
  - GDELT article titles from data/gdelt/by_date/*.parquet -> title + themes summary

Stratification
  EDGAR : 50 articles, balanced over GICS sectors + body-length quartiles
  GDELT : 50 articles, balanced over quarters of project window + sectors

Output
  data/extraction/pilot_sample.jsonl   one JSON per line
    {"article_id", "source", "ticker", "permno", "sector",
     "timestamp", "text", "raw_meta"}
"""

import json
import random
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
EDGAR_DIR = ROOT / "data" / "edgar"
GDELT_DIR = ROOT / "data" / "gdelt" / "by_date"
ISSUERS = ROOT / "data" / "edgar_meta" / "issuers.parquet"
UNIVERSE = ROOT / "data" / "universe" / "sp100_pit.parquet"
OUT = ROOT / "data" / "extraction" / "pilot_sample.jsonl"

EDGAR_N = 50
GDELT_N = 50
EDGAR_TRUNC = 8000          # ~2 K input tokens
GDELT_TITLE_LIMIT = 800
GDELT_THEMES_LIMIT = 400
SEED = 42


def load_meta():
    """permno -> {ticker, cik, gvkey, conm, sector}."""
    issuers = pd.read_parquet(ISSUERS)[["permno", "ticker", "cik", "gvkey", "conm"]]
    universe = pd.read_parquet(UNIVERSE)
    sectors = (universe.groupby("permno")["gics_sector"]
               .agg(lambda s: s.mode().iat[0] if not s.mode().empty else "00")
               .reset_index())
    return issuers.merge(sectors, on="permno", how="left").rename(columns={"gics_sector": "sector"})


def sample_edgar(meta, n):
    cik_to_info = (meta.dropna(subset=["cik"])
                   .drop_duplicates("cik", keep="first")
                   .set_index("cik")
                   .to_dict(orient="index"))
    rows = []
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
                continue
            body = (p.get("body") or "").strip()
            if len(body) < 300:
                continue
            rows.append({
                "article_id": f"edgar_{p.get('accession', f.stem)}",
                "source": "edgar",
                "ticker": info["ticker"],
                "permno": int(info["permno"]) if "permno" in info else None,
                "sector": info["sector"] or "00",
                "timestamp": p.get("accepted_datetime") or p.get("filed_date", ""),
                "text": body[:EDGAR_TRUNC],
                "raw_meta": {"items": p.get("items", ""), "accession": p.get("accession", "")},
                "_body_len": len(body),
            })
    df = pd.DataFrame(rows)
    print(f"  EDGAR pool: {len(df):,} filings across {df.sector.nunique()} sectors")
    df["len_q"] = pd.qcut(df["_body_len"], q=4, labels=["Q1", "Q2", "Q3", "Q4"], duplicates="drop")

    sectors = sorted(df.sector.dropna().unique())
    per_sector = max(1, n // len(sectors))
    selected = []
    for s in sectors:
        sub = df[df.sector == s]
        per_q = max(1, per_sector // 4)
        for q in ["Q1", "Q2", "Q3", "Q4"]:
            qs = sub[sub.len_q == q]
            if len(qs) > 0:
                selected.append(qs.sample(n=min(per_q, len(qs)), random_state=SEED))
    pool = pd.concat(selected).drop(columns=["_body_len", "len_q"])
    if len(pool) < n:
        # fill remainder from the full pool
        remainder = df.drop(pool.index, errors="ignore").drop(columns=["_body_len", "len_q"])
        if len(remainder):
            extra = remainder.sample(n=min(n - len(pool), len(remainder)), random_state=SEED)
            pool = pd.concat([pool, extra])
    return pool.head(n).to_dict(orient="records")


def sample_gdelt(meta, n):
    perm_to_sector = meta.set_index("permno").sector.to_dict()
    files = sorted(GDELT_DIR.glob("*.parquet"))
    by_quarter = {}
    for f in files:
        d = f.stem
        q = f"{d[:4]}Q{((int(d[5:7]) - 1) // 3) + 1}"
        by_quarter.setdefault(q, []).append(f)
    quarters = sorted(by_quarter.keys())
    per_quarter = max(1, n // len(quarters))

    rng = random.Random(SEED)
    rows = []
    for q in quarters:
        qfiles = by_quarter[q]
        sample_files = rng.sample(qfiles, k=min(3, len(qfiles)))
        for f in sample_files:
            df = pd.read_parquet(f)
            df = df[df.title.notna() & (df.title.str.len() > 15)]
            if len(df) == 0:
                continue
            k = min(per_quarter * 3, len(df))
            sub = df.sample(n=k, random_state=rng.randint(0, 10**6))
            for _, r in sub.iterrows():
                rows.append({
                    "article_id": f"gdelt_{abs(hash((r.url, r.ticker))) % 10**12}",
                    "source": "gdelt",
                    "ticker": r.ticker,
                    "permno": int(r.permno),
                    "sector": perm_to_sector.get(int(r.permno), "00"),
                    "timestamp": str(r.ts_utc),
                    "text": (r.title or "")[:GDELT_TITLE_LIMIT] + (
                        f"\n[Themes: {(r.themes or '')[:GDELT_THEMES_LIMIT]}]"
                        if r.themes else ""),
                    "raw_meta": {"url": r.url, "tone": float(r.tone) if pd.notna(r.tone) else None,
                                 "polarity": float(r.polarity) if pd.notna(r.polarity) else None},
                    "_quarter": q,
                })

    big = pd.DataFrame(rows).drop_duplicates("article_id")
    print(f"  GDELT pool: {len(big):,} candidates across {big._quarter.nunique()} quarters")

    selected = []
    for q in big["_quarter"].unique():
        sub = big[big["_quarter"] == q]
        if len(sub) > 0:
            selected.append(sub.sample(n=min(per_quarter, len(sub)), random_state=SEED))
    pool = pd.concat(selected).drop(columns=["_quarter"])
    if len(pool) < n:
        remainder = big.drop(pool.index, errors="ignore").drop(columns=["_quarter"])
        if len(remainder):
            pool = pd.concat([pool, remainder.sample(n=min(n - len(pool), len(remainder)),
                                                     random_state=SEED)])
    return pool.head(n).to_dict(orient="records")


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    meta = load_meta()
    print(f"Loaded {len(meta)} issuer-permnos with sector info")

    print(f"\nSampling {EDGAR_N} EDGAR ...")
    edgar = sample_edgar(meta, EDGAR_N)
    print(f"\nSampling {GDELT_N} GDELT ...")
    gdelt = sample_gdelt(meta, GDELT_N)

    rows = edgar + gdelt
    df = pd.DataFrame(rows)
    print(f"\n=== Sample composition: {len(rows)} total ===")
    print(f"By source : {df.source.value_counts().to_dict()}")
    print(f"By sector : {df.sector.value_counts(dropna=False).to_dict()}")
    print(f"Top tickers: {df.ticker.value_counts().head(8).to_dict()}")
    print(f"Year       : {df.timestamp.astype(str).str[:4].value_counts().to_dict()}")
    print(f"Mean text  : {df.text.str.len().mean():.0f} chars (median {df.text.str.len().median():.0f})")

    with open(OUT, "w") as fout:
        for r in rows:
            fout.write(json.dumps(r, default=str, ensure_ascii=False) + "\n")
    print(f"\nWrote {OUT} ({OUT.stat().st_size / 1e3:.1f} KB)")


if __name__ == "__main__":
    main()
