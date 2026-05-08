"""Explode monthly GDELT pulls into per-(date, ticker) rows.

Reads  : data/gdelt/by_month/YYYY-MM.parquet
Writes : data/gdelt/by_date/YYYY-MM-DD.parquet
         columns: (date, ticker, permno, ts_utc, source, url, title, themes,
                   tone, positive_score, negative_score, polarity)

For each raw row:
  - DATE (YYYYMMDDHHMMSS) -> date + ts_utc
  - For every issuer name pattern that occurs in `orgs`, emit a (article, ticker)
    row. Articles mentioning K issuers produce K rows.
  - Parse V2Tone "tone,pos,neg,pol,act_dens,self_dens,word_count" -> floats
  - Extract <PAGE_TITLE> from Extras XML if present
"""

import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
IN_DIR = ROOT / "data" / "gdelt" / "by_month"
OUT_DIR = ROOT / "data" / "gdelt" / "by_date"
PATTERNS_PARQUET = ROOT / "data" / "gdelt_meta" / "name_patterns.parquet"

TITLE_RE = re.compile(r"<PAGE_TITLE>([^<]+)</PAGE_TITLE>", re.IGNORECASE)
PUNCT_RE = re.compile(r"[^\w ]+")


def normalize(s: str) -> str:
    """Lowercase, strip non-alphanumeric (keep word chars + spaces), collapse spaces."""
    return " ".join(PUNCT_RE.sub(" ", s.lower()).split())


def parse_tone(tone_str):
    if not isinstance(tone_str, str) or not tone_str:
        return [None] * 4
    parts = tone_str.split(",")
    try:
        return [float(parts[0]), float(parts[1]), float(parts[2]), float(parts[3])]
    except (IndexError, ValueError):
        return [None] * 4


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pats = pd.read_parquet(PATTERNS_PARQUET).copy()
    pats["pattern"] = pats["pattern"].map(normalize)
    pats = pats[pats["pattern"].str.len() >= 3].reset_index(drop=True)
    pat_to_keys = pats.groupby("pattern").agg(
        tickers=("ticker", list), permnos=("permno", list)
    ).reset_index()
    print(f"Loaded {len(pat_to_keys)} unique patterns "
          f"covering {pats.ticker.nunique()} tickers")

    monthly_files = sorted(IN_DIR.glob("*.parquet"))
    print(f"Monthly files to explode: {len(monthly_files)}")

    for mf in monthly_files:
        df = pd.read_parquet(mf)
        if len(df) == 0:
            print(f"[empty] {mf.name}")
            continue
        out_rows = explode(df, pat_to_keys)
        if not out_rows:
            print(f"[no-match] {mf.name}: {len(df):,} input rows -> 0 mentions")
            continue
        result = pd.DataFrame(out_rows)
        days_written = 0
        for date, grp in result.groupby("date"):
            out_path = OUT_DIR / f"{date}.parquet"
            if out_path.exists():
                prior = pd.read_parquet(out_path)
                grp = pd.concat([prior, grp], ignore_index=True)
                grp = grp.drop_duplicates(["url", "ticker"], keep="first")
            grp.to_parquet(out_path, index=False)
            days_written += 1
        print(f"[done] {mf.name}: {len(df):,} input -> {len(result):,} ticker-rows "
              f"in {days_written} days")


def explode(df, pat_to_keys):
    rows = []
    for _, r in df.iterrows():
        raw_orgs = r["orgs"] or ""
        if not raw_orgs:
            continue
        orgs = normalize(raw_orgs)
        if not orgs:
            continue
        date_int = r["DATE"]
        ts = pd.to_datetime(str(date_int), format="%Y%m%d%H%M%S")
        date_str = ts.strftime("%Y-%m-%d")
        title = ""
        if isinstance(r["Extras"], str):
            m = TITLE_RE.search(r["Extras"])
            if m:
                title = m.group(1).strip()
        tone, pos, neg, pol = parse_tone(r["tone"])
        for _, p in pat_to_keys.iterrows():
            if p["pattern"] in orgs:
                for tk, pn in zip(p["tickers"], p["permnos"]):
                    rows.append({
                        "date": date_str,
                        "ticker": tk,
                        "permno": int(pn),
                        "ts_utc": ts,
                        "source": r["source"],
                        "url": r["url"],
                        "title": title,
                        "themes": r["themes"],
                        "tone": tone,
                        "positive_score": pos,
                        "negative_score": neg,
                        "polarity": pol,
                    })
    return rows


if __name__ == "__main__":
    main()
