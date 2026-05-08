"""Resolve SEC CIK for every PERMNO that ever entered the PIT S&P 100.

Output: data/edgar_meta/issuers.parquet
        (permno, ticker, conm, gvkey, cik, n_days_in_universe)

Joins:
  universe.permno -> ccmxpf_linktable.lpermno -> ccmxpf_linktable.gvkey
  gvkey           -> company.gvkey            -> company.cik

Manual patches handle PERMNOs whose Compustat link is missing (Alphabet
Class C, Eaton PLC, ...) — see PATCHES below. CIK is zero-padded to 10
digits to match SEC convention.
"""

from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "wrds_cache"
UNIV = ROOT / "data" / "universe" / "sp100_pit.parquet"
OUT = ROOT / "data" / "edgar_meta"

# permno -> (cik, conm, gvkey).
# - First two: ccmxpf_linktable has no entry, must inject manually.
# - BLK: company.parquet currently maps gvkey -> a recent BlackRock subsidiary
#   CIK (0002012383, 4 8-Ks); override to BlackRock Inc. main CIK 0001364742.
PATCHES = {
    14542: {"cik": "0001652044", "conm": "ALPHABET INC",
            "gvkey": "160329"},                                # GOOG Class C
    11762: {"cik": "0001551182", "conm": "EATON CORP PLC",
            "gvkey": None},                                    # ETN PLC
    87267: {"cik": "0001364742", "conm": "BLACKROCK INC",
            "gvkey": None},                                    # BLK CIK fix
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    universe = pd.read_parquet(UNIV)
    issuers = (universe.sort_values("date")
               .groupby("permno", as_index=False)
               .agg(ticker=("ticker", "last"),
                    gvkey=("gvkey", "last"),
                    n_days_in_universe=("date", "size")))

    company = pd.read_parquet(CACHE / "company.parquet")[["gvkey", "cik", "conm"]]
    issuers = issuers.merge(company, on="gvkey", how="left")

    for permno, patch in PATCHES.items():
        m = issuers.permno == permno
        if not m.any():
            continue
        for col, val in patch.items():
            if val is not None:
                issuers.loc[m, col] = val

    no_cik = issuers[issuers.cik.isna()]
    if len(no_cik):
        print(f"[warn] {len(no_cik)} permno(s) still missing CIK — will be skipped:")
        print(no_cik[["permno", "ticker", "gvkey", "n_days_in_universe"]].to_string(index=False))

    issuers = issuers.dropna(subset=["cik"]).copy()
    issuers["cik"] = issuers["cik"].astype(str).str.zfill(10)
    issuers = issuers[["permno", "ticker", "conm", "gvkey", "cik", "n_days_in_universe"]]
    issuers = issuers.sort_values("ticker").reset_index(drop=True)

    out_path = OUT / "issuers.parquet"
    issuers.to_parquet(out_path, index=False)

    print(f"\nResolved {len(issuers)} permnos -> {out_path}")
    print(f"Unique CIKs: {issuers.cik.nunique()}")
    dup_cik = issuers.cik.value_counts()
    if (dup_cik > 1).any():
        shared = dup_cik[dup_cik > 1]
        print(f"Shared CIKs (multi-class shares): {len(shared)}")
        for cik, n in shared.items():
            tks = issuers[issuers.cik == cik].ticker.tolist()
            print(f"  {cik}: {tks}")


if __name__ == "__main__":
    main()
