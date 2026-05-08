"""Pull 8-K filings (2020-07 -> 2024-12) for resolved S&P 100 issuers via edgartools.

Output: data/edgar/{cik}/{accession}.json  -- one JSON file per filing
        {cik, ticker, accession, accepted_datetime, filed_date, report_date,
         items, primary_doc_url, body}

Idempotent: existing files are skipped. Re-run on failure resumes from where
it left off. SEC rate limit: <= 10 req/s (edgartools enforces internally; we
add sleep(0.11) belt-and-braces).

Wall time: ~35-50 min for ~19k filings on a fresh run; near-instant on a
re-run if the cache is already populated.
"""

import json
import time
from pathlib import Path

import edgar
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
META = ROOT / "data" / "edgar_meta" / "issuers.parquet"
OUT = ROOT / "data" / "edgar"

START = "2020-07-01"
END = "2024-12-31"
SLEEP = 0.11

edgar.set_identity("Khai Nguyen liangnguyen612@gmail.com")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    issuers = pd.read_parquet(META)
    by_cik = (issuers.sort_values("n_days_in_universe", ascending=False)
              .drop_duplicates("cik")
              .reset_index(drop=True))
    print(f"{len(by_cik)} unique CIKs, window {START} -> {END}\n", flush=True)

    n_pulled = n_skipped = n_errors = 0
    t0 = time.time()

    for i, row in by_cik.iterrows():
        cik, ticker = row.cik, row.ticker
        cik_dir = OUT / cik
        cik_dir.mkdir(exist_ok=True)

        try:
            company = edgar.Company(cik)
            filings = company.get_filings(form="8-K", filing_date=(START, END))
        except Exception as e:
            print(f"[{i+1}/{len(by_cik)}] {ticker} ({cik}): LIST FAILED "
                  f"{type(e).__name__}: {e}", flush=True)
            n_errors += 1
            continue

        n_filings = len(filings) if filings is not None else 0
        already = sum(1 for f in filings
                      if (cik_dir / f"{f.accession_no}.json").exists())
        to_pull = n_filings - already
        elapsed = (time.time() - t0) / 60
        print(f"[{i+1}/{len(by_cik)}] {ticker:6s} ({cik}): "
              f"{n_filings:>3} 8-Ks, {already:>3} cached, {to_pull:>3} to pull "
              f"| {elapsed:5.1f} min elapsed | "
              f"pulled={n_pulled} errors={n_errors}", flush=True)

        for f in filings:
            acc = f.accession_no
            out_path = cik_dir / f"{acc}.json"
            if out_path.exists():
                n_skipped += 1
                continue
            try:
                payload = {
                    "cik": cik,
                    "ticker": ticker,
                    "accession": acc,
                    "accepted_datetime": str(f.acceptance_datetime),
                    "filed_date": str(f.filing_date),
                    "report_date": str(getattr(f, "report_date", "") or ""),
                    "items": getattr(f, "items", "") or "",
                    "primary_doc_url": getattr(f, "filing_url", "") or "",
                    "body": f.text(),
                }
                out_path.write_text(json.dumps(payload, ensure_ascii=False))
                n_pulled += 1
                time.sleep(SLEEP)
            except Exception as e:
                print(f"  [err] {acc}: {type(e).__name__}: {e}", flush=True)
                n_errors += 1

    print(f"\nDONE. pulled={n_pulled} skipped={n_skipped} errors={n_errors} "
          f"wall={(time.time()-t0)/60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
