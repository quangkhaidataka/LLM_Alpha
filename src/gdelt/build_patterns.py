"""Build company-name match patterns for GDELT GKG queries.

Reads data/edgar_meta/issuers.parquet -> emits two artifacts:
  - data/gdelt_meta/name_patterns.parquet  : (ticker, permno, name_pattern)
  - data/gdelt_meta/regex.txt              : single concatenated regex alternation

Pattern construction strips trailing "INC|CORP|CO|LTD|PLC|HOLDINGS|GROUP" suffix
so e.g. "APPLE INC" -> "apple". For ambiguous short names (BERKSHIRE = Berkshire
Hathaway, ALPHABET = Alphabet Inc), the unsuffixed core is still distinctive.
"""

from pathlib import Path
import re

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
META_IN = ROOT / "data" / "edgar_meta" / "issuers.parquet"
META_OUT = ROOT / "data" / "gdelt_meta"

# Override patterns where the auto-strip produces ambiguous or wrong matches
NAME_OVERRIDES = {
    "GOOGL": "alphabet",
    "GOOG": "alphabet",
    "META": "meta platforms",       # "meta" alone is too noisy
    "BRK": "berkshire hathaway",
    "BAC": "bank of america",
    "JPM": "jpmorgan chase",
    "C": "citigroup",               # ticker "C" is ambiguous; org-name match only
    "T": "at&t",
    "F": "ford motor",
    "D": "dominion energy",
    "GE": "general electric",
    "GM": "general motors",
    "ETN": "eaton",
    "X": "us steel",
    "V": "visa",
    "MA": "mastercard",
    "ORCL": "oracle",
    "INTC": "intel",
    "TSLA": "tesla",
    "AMZN": "amazon",
    "GS": "goldman sachs",
    "MS": "morgan stanley",
    "WFC": "wells fargo",
    "BX": "blackstone",
    "BLK": "blackrock",
    "AXP": "american express",
    "AAPL": "apple",
    "MSFT": "microsoft",
    "NVDA": "nvidia",
    "MCD": "mcdonald",
    "KO": "coca-cola",
    "PEP": "pepsico",
    "TMUS": "t-mobile",
    "VZ": "verizon",
    "CMCSA": "comcast",
    "DIS": "disney",
    "NFLX": "netflix",
    "CSCO": "cisco",
    "IBM": "international business machines",
    "ABBV": "abbvie",
    "PFE": "pfizer",
    "MRK": "merck",
    "JNJ": "johnson & johnson",
    "LLY": "eli lilly",
    "UNH": "unitedhealth",
    "CVS": "cvs health",
    "HD": "home depot",
    "LOW": "lowe",
    "WMT": "walmart",
    "TGT": "target",
    "COST": "costco",
    "SBUX": "starbucks",
    "CMG": "chipotle",
    "NKE": "nike",
    "BA": "boeing",
    "CAT": "caterpillar",
    "DE": "deere",
    "GE_VRT": "ge vernova",
    "GEV": "ge vernova",
    "RTX": "raytheon",
    "LMT": "lockheed martin",
    "NOC": "northrop grumman",
    "MMM": "3m",
    "HON": "honeywell",
    "ITW": "illinois tool works",
    "UPS": "united parcel",
    "FDX": "fedex",
    "UNP": "union pacific",
    "CSX": "csx",
    "DAL": "delta air",
    "UAL": "united airlines",
    "BKNG": "booking",
    "ABNB": "airbnb",
    "UBER": "uber",
    "PYPL": "paypal",
    "SQ": "block inc",
    "SCHW": "charles schwab",
    "BX_2": "blackstone",
    "KKR": "kkr",
    "APO": "apollo global",
    "MET": "metlife",
    "PRU": "prudential",
    "AIG": "american international group",
    "TRV": "travelers",
    "PGR": "progressive",
    "ALL": "allstate",
    "USB": "u.s. bancorp",
    "PNC": "pnc financial",
    "TFC": "truist",
    "CB": "chubb",
    "MMC": "marsh & mclennan",
    "CME": "cme group",
    "ICE": "intercontinental exchange",
    "SPGI": "s&p global",
    "MCO": "moody",
    "AMT": "american tower",
    "PLD": "prologis",
    "EQIX": "equinix",
    "CCI": "crown castle",
    "PSA": "public storage",
    "NEE": "nextera",
    "DUK": "duke energy",
    "SO": "southern company",
    "AEP": "american electric power",
    "EXC": "exelon",
    "XEL": "xcel energy",
    "ED": "consolidated edison",
    "PEG": "public service enterprise",
    "XOM": "exxon mobil",
    "CVX": "chevron",
    "COP": "conocophillips",
    "EOG": "eog resources",
    "SLB": "schlumberger",
    "OXY": "occidental petroleum",
    "VLO": "valero",
    "PSX": "phillips 66",
    "MPC": "marathon petroleum",
    "PXD": "pioneer natural",
    "MO": "altria",
    "PM": "philip morris",
    "CL": "colgate-palmolive",
    "PG": "procter & gamble",
    "MDLZ": "mondelez",
    "GIS": "general mills",
    "K": "kellogg",
    "KHC": "kraft heinz",
    "TJX": "tjx",
    "MAR": "marriott",
    "HLT": "hilton",
    "MGM": "mgm resorts",
    "WYNN": "wynn resorts",
    "LVS": "las vegas sands",
    "DG": "dollar general",
    "DLTR": "dollar tree",
    "ROST": "ross stores",
    "BBY": "best buy",
    "DASH": "doordash",
    "ABT": "abbott laboratories",
    "MDT": "medtronic",
    "ISRG": "intuitive surgical",
    "DHR": "danaher",
    "TMO": "thermo fisher",
    "BSX": "boston scientific",
    "SYK": "stryker",
    "BDX": "becton dickinson",
    "ZTS": "zoetis",
    "GILD": "gilead",
    "AMGN": "amgen",
    "REGN": "regeneron",
    "VRTX": "vertex pharmaceuticals",
    "MRNA": "moderna",
    "BMY": "bristol-myers",
    "ELV": "elevance health",
    "HUM": "humana",
    "CI": "cigna",
    "HCA": "hca healthcare",
    "ADBE": "adobe",
    "CRM": "salesforce",
    "ORCL_2": "oracle",
    "AVGO": "broadcom",
    "QCOM": "qualcomm",
    "TXN": "texas instruments",
    "AMD": "advanced micro devices",
    "INTU": "intuit",
    "ADP": "automatic data processing",
    "ADI": "analog devices",
    "AMAT": "applied materials",
    "LRCX": "lam research",
    "MU": "micron technology",
    "KLAC": "kla corp",
    "PANW": "palo alto networks",
    "ANET": "arista networks",
    "NOW": "servicenow",
    "SNPS": "synopsys",
    "CDNS": "cadence design",
    "FI": "fiserv",
    "FIS": "fidelity national information",
    "ACN": "accenture",
    "PLTR": "palantir",
    "TSM": "taiwan semiconductor",
    "ASML": "asml",
    "SHW": "sherwin-williams",
    "APD": "air products",
    "LIN": "linde",
    "ECL": "ecolab",
    "FCX": "freeport-mcmoran",
    "NEM": "newmont",
    "ATVI": "activision blizzard",
    "MMM": "3m company",
}

GENERIC_SUFFIX = re.compile(
    r"\s*[,.]?\s*\b("
    r"inc|corp|corporation|co|company|companies|ltd|limited|"
    r"plc|holdings?|group|grp|the|enterprises?|industries|"
    r"international|intl"
    r")\b\.?",
    flags=re.IGNORECASE,
)


def auto_pattern(conm: str) -> str:
    s = conm.lower().strip()
    # Strip suffixes repeatedly (e.g. "X HOLDINGS INC")
    prev = None
    while prev != s:
        prev = s
        s = GENERIC_SUFFIX.sub("", s).strip(" ,.")
    return s


def main():
    META_OUT.mkdir(parents=True, exist_ok=True)
    issuers = pd.read_parquet(META_IN)

    rows = []
    for _, r in issuers.iterrows():
        ticker = r.ticker
        if ticker in NAME_OVERRIDES:
            pat = NAME_OVERRIDES[ticker]
        else:
            pat = auto_pattern(r.conm)
        if not pat or len(pat) < 3:
            print(f"[warn] {ticker} ({r.conm}): pattern too short -> {pat!r}, skipping")
            continue
        rows.append({"ticker": ticker, "permno": int(r.permno),
                     "conm": r.conm, "pattern": pat})

    df = pd.DataFrame(rows).sort_values("ticker").reset_index(drop=True)
    out = META_OUT / "name_patterns.parquet"
    df.to_parquet(out, index=False)
    print(f"\nWrote {len(df)} patterns -> {out}")

    # Dedupe by pattern (e.g. GOOG/GOOGL share alphabet)
    unique_pats = sorted(set(df.pattern.tolist()))
    print(f"Unique patterns: {len(unique_pats)}")
    # Build alternation regex (POSIX EREs in BigQuery)
    alt = "|".join(re.escape(p) for p in unique_pats)
    regex_path = META_OUT / "regex.txt"
    regex_path.write_text(alt)
    print(f"Wrote regex ({len(alt):,} chars) -> {regex_path}")
    print(f"Sample first 5: {unique_pats[:5]}")
    print(f"Sample last  5: {unique_pats[-5:]}")


if __name__ == "__main__":
    main()
