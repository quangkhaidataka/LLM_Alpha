"""Pull the 8 WRDS tables required by the project to data/wrds_cache/.

Run locally on a machine with WRDS access (Claude Code cannot run this — it
has no WRDS network path or credentials):

    pip install -r requirements.txt
    python scripts/pull_wrds.py

Reads WRDS_USERNAME and WRDS_PASSWORD from .env. Idempotent: re-running skips
tables already on disk. Delete a parquet to force a re-pull.

Expected wall time: ~3-10 minutes depending on WRDS load. The dsf pull
dominates (~750k rows).
"""

import os
import time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "wrds_cache"

START_DATE = "2020-01-01"  # 2y buffer for momentum 12-1 baseline
END_DATE = "2025-12-31"


def main():
    load_dotenv(ROOT / ".env")
    user = os.environ["WRDS_USERNAME"]
    os.environ["PGPASSWORD"] = os.environ["WRDS_PASSWORD"]
    OUT.mkdir(parents=True, exist_ok=True)

    import wrds
    db = wrds.Connection(wrds_username=user)
    try:
        pull_reference_tables(db)
        permnos = pull_sp500_membership(db)
        pull_dsf(db, permnos)
        pull_fundq(db, permnos)
        pull_ibes(db, permnos)
    finally:
        db.close()

    print(f"\nDone. Cache: {OUT}")
    for f in sorted(OUT.glob("*.parquet")):
        print(f"  {f.name:25s} {f.stat().st_size / 1e6:>8.1f} MB")


def fetch(db, name, sql):
    path = OUT / f"{name}.parquet"
    if path.exists():
        print(f"[skip] {name}.parquet exists")
        return pd.read_parquet(path)
    t0 = time.time()
    print(f"[pull] {name} ...", flush=True)
    df = db.raw_sql(sql)
    df.to_parquet(path, index=False)
    print(f"       {len(df):>10,} rows | {time.time() - t0:5.1f}s | {path.stat().st_size / 1e6:.1f} MB")
    return df


def in_clause_int(values):
    return "(" + ", ".join(str(int(v)) for v in values) + ")"


def in_clause_str(values):
    return "(" + ", ".join("'" + str(v).replace("'", "''") + "'" for v in values) + ")"


def pull_reference_tables(db):
    fetch(db, "dsenames", "SELECT * FROM crsp.dsenames")
    fetch(db, "ibcrsphist", "SELECT * FROM wrdsapps.ibcrsphist")
    fetch(db, "company", """
        SELECT gvkey, cik, conm, gsector, ggroup, gind, gsubind,
               sic, naics, ipodate, dldte, costat
        FROM comp.company
    """)
    fetch(db, "ccmxpf_linktable", """
        SELECT * FROM crsp.ccmxpf_linktable
        WHERE linktype IN ('LU', 'LC') AND linkprim IN ('P', 'C')
    """)


def pull_sp500_membership(db):
    df = fetch(db, "dsp500list", f"""
        SELECT permno, start, ending FROM crsp.dsp500list
        WHERE start <= '{END_DATE}' AND ending >= '{START_DATE}'
    """)
    permnos = sorted({int(p) for p in df.permno.unique()})
    print(f"       S&P 500 permnos in window: {len(permnos)}")
    return permnos


def pull_dsf(db, permnos):
    fetch(db, "dsf", f"""
        SELECT permno, date, prc, ret, vol, shrout, cfacpr, cfacshr
        FROM crsp.dsf
        WHERE permno IN {in_clause_int(permnos)}
          AND date >= '{START_DATE}' AND date <= '{END_DATE}'
    """)


def pull_fundq(db, permnos):
    if (OUT / "fundq.parquet").exists():
        print("[skip] fundq.parquet exists")
        return
    link = db.raw_sql(f"""
        SELECT DISTINCT gvkey FROM crsp.ccmxpf_linktable
        WHERE lpermno IN {in_clause_int(permnos)} AND linktype IN ('LU', 'LC')
    """)
    gvkeys = [g for g in link.gvkey.dropna().unique()]
    fetch(db, "fundq", f"""
        SELECT gvkey, datadate, rdq, fyearq, fqtr,
               atq, ltq, niq, saleq, oibdpq, oancfy
        FROM comp.fundq
        WHERE gvkey IN {in_clause_str(gvkeys)} AND datadate >= '{START_DATE}'
    """)


def pull_ibes(db, permnos):
    if (OUT / "statsum_epsus.parquet").exists():
        print("[skip] statsum_epsus.parquet exists")
        return
    link = db.raw_sql(f"""
        SELECT DISTINCT ticker FROM wrdsapps.ibcrsphist
        WHERE permno IN {in_clause_int(permnos)}
    """)
    tickers = [t for t in link.ticker.dropna().unique()]
    fetch(db, "statsum_epsus", f"""
        SELECT ticker, statpers, fpedats, meanest, medest, stdev, numest, actual
        FROM ibes.statsum_epsus
        WHERE ticker IN {in_clause_str(tickers)} AND statpers >= '{START_DATE}'
    """)


if __name__ == "__main__":
    main()
