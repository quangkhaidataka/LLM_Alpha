"""
Pilot runner: synchronous extraction on pilot_sample.jsonl.
Usage:
    python src/extract/run_pilot.py [--iteration N]

Outputs:
    data/extraction/pilot_results.parquet
    data/extraction/pilot_report.md
"""

import json
import sys
import time
from pathlib import Path

import anthropic
import pandas as pd
from dotenv import load_dotenv

# ── paths ────────────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[2]
PILOT_JSONL = ROOT / "data" / "extraction" / "pilot_sample.jsonl"
OUT_PARQUET = ROOT / "data" / "extraction" / "pilot_results.parquet"
OUT_REPORT  = ROOT / "data" / "extraction" / "pilot_report.md"

load_dotenv(ROOT / ".env")

# ── import prompt artefacts (always fresh import) ────────────────────────────
sys.path.insert(0, str(ROOT / "src"))
from extract.prompt import MODEL, SYSTEM_PROMPT, USER_TEMPLATE, TOOL_SPEC

# ── schema validation helpers ─────────────────────────────────────────────────
VALID_EVENT_TYPES = {
    "earnings_beat", "earnings_miss", "guidance_raise", "guidance_cut",
    "mna_target", "mna_acquirer", "exec_change", "product_launch",
    "regulatory", "litigation", "restructuring", "partnership", "other",
}
VALID_MAGNITUDE     = {"minor", "moderate", "major"}
VALID_TENSE         = {"past", "present", "forward"}
VALID_IND_REL       = {"company_specific", "industry_wide", "macro"}
REQUIRED_FIELDS     = [
    "primary_ticker", "co_mentioned_tickers", "event_type", "polarity",
    "magnitude", "tense", "novelty", "specificity", "industry_relevance",
    "summary",
]

PRICING_INPUT  = 1.0 / 1_000_000   # $ per input token
PRICING_OUTPUT = 5.0 / 1_000_000   # $ per output token


def validate(extracted: dict) -> list[str]:
    """Return list of validation-error strings (empty = valid)."""
    errors = []

    # 1. All fields present
    for f in REQUIRED_FIELDS:
        if f not in extracted:
            errors.append(f"missing_field:{f}")

    if errors:           # can't check types if fields missing
        return errors

    # 2. primary_ticker: string or null
    pt = extracted["primary_ticker"]
    if pt is not None and not isinstance(pt, str):
        errors.append("primary_ticker:not_string_or_null")

    # 3. co_mentioned_tickers: array of strings, max 10
    cmt = extracted["co_mentioned_tickers"]
    if not isinstance(cmt, list):
        errors.append("co_mentioned_tickers:not_array")
    elif len(cmt) > 10:
        errors.append("co_mentioned_tickers:exceeds_max_10")
    elif not all(isinstance(t, str) for t in cmt):
        errors.append("co_mentioned_tickers:non_string_element")

    # 4. event_type enum
    if extracted["event_type"] not in VALID_EVENT_TYPES:
        errors.append(f"event_type:invalid_value:{extracted['event_type']}")

    # 5. polarity float in [-1, 1]
    pol = extracted["polarity"]
    if not isinstance(pol, (int, float)):
        errors.append("polarity:not_numeric")
    elif not (-1.0 <= pol <= 1.0):
        errors.append(f"polarity:out_of_range:{pol}")

    # 6. magnitude enum
    if extracted["magnitude"] not in VALID_MAGNITUDE:
        errors.append(f"magnitude:invalid_value:{extracted['magnitude']}")

    # 7. tense enum
    if extracted["tense"] not in VALID_TENSE:
        errors.append(f"tense:invalid_value:{extracted['tense']}")

    # 8. novelty float in [0, 1]
    nov = extracted["novelty"]
    if not isinstance(nov, (int, float)):
        errors.append("novelty:not_numeric")
    elif not (0.0 <= nov <= 1.0):
        errors.append(f"novelty:out_of_range:{nov}")

    # 9. specificity float in [0, 1]
    spec = extracted["specificity"]
    if not isinstance(spec, (int, float)):
        errors.append("specificity:not_numeric")
    elif not (0.0 <= spec <= 1.0):
        errors.append(f"specificity:out_of_range:{spec}")

    # 10. industry_relevance enum
    if extracted["industry_relevance"] not in VALID_IND_REL:
        errors.append(f"industry_relevance:invalid_value:{extracted['industry_relevance']}")

    # 11. summary ≤ 30 words
    summary = extracted["summary"]
    if not isinstance(summary, str):
        errors.append("summary:not_string")
    elif len(summary.split()) > 30:
        errors.append(f"summary:too_long:{len(summary.split())}_words")

    return errors


def run_pilot(records: list[dict], iteration: int = 1) -> list[dict]:
    client = anthropic.Anthropic()
    results = []
    total_input_tokens  = 0
    total_output_tokens = 0
    wall_start = time.time()

    for i, rec in enumerate(records):
        article_id = rec["article_id"]
        text       = rec["text"]
        user_msg   = USER_TEMPLATE.format(article_text=text)

        try:
            response = client.messages.create(
                model=MODEL,
                max_tokens=512,
                temperature=0.1,
                system=SYSTEM_PROMPT,
                tools=[TOOL_SPEC],
                tool_choice={"type": "tool", "name": "record_extraction"},
                messages=[{"role": "user", "content": user_msg}],
            )

            in_tok  = response.usage.input_tokens
            out_tok = response.usage.output_tokens
            total_input_tokens  += in_tok
            total_output_tokens += out_tok

            # Extract tool call
            tool_call = None
            for block in response.content:
                if block.type == "tool_use" and block.name == "record_extraction":
                    tool_call = block.input
                    break

            if tool_call is None:
                errors = ["no_tool_call"]
                result_row = {
                    "article_id": article_id,
                    "source": rec["source"],
                    "ticker": rec["ticker"],
                    "valid": False,
                    "error_reason": "; ".join(errors),
                    "primary_ticker": None,
                    "co_mentioned_tickers": None,
                    "event_type": None,
                    "polarity": None,
                    "magnitude": None,
                    "tense": None,
                    "novelty": None,
                    "specificity": None,
                    "industry_relevance": None,
                    "summary": None,
                    "input_tokens": in_tok,
                    "output_tokens": out_tok,
                }
            else:
                errors = validate(tool_call)
                result_row = {
                    "article_id": article_id,
                    "source": rec["source"],
                    "ticker": rec["ticker"],
                    "valid": len(errors) == 0,
                    "error_reason": "; ".join(errors) if errors else "",
                    "primary_ticker": tool_call.get("primary_ticker"),
                    "co_mentioned_tickers": json.dumps(tool_call.get("co_mentioned_tickers", [])),
                    "event_type": tool_call.get("event_type"),
                    "polarity": tool_call.get("polarity"),
                    "magnitude": tool_call.get("magnitude"),
                    "tense": tool_call.get("tense"),
                    "novelty": tool_call.get("novelty"),
                    "specificity": tool_call.get("specificity"),
                    "industry_relevance": tool_call.get("industry_relevance"),
                    "summary": tool_call.get("summary"),
                    "input_tokens": in_tok,
                    "output_tokens": out_tok,
                }

        except Exception as e:
            result_row = {
                "article_id": article_id,
                "source": rec["source"],
                "ticker": rec["ticker"],
                "valid": False,
                "error_reason": f"exception:{type(e).__name__}:{e}",
                "primary_ticker": None,
                "co_mentioned_tickers": None,
                "event_type": None,
                "polarity": None,
                "magnitude": None,
                "tense": None,
                "novelty": None,
                "specificity": None,
                "industry_relevance": None,
                "summary": None,
                "input_tokens": 0,
                "output_tokens": 0,
            }

        results.append(result_row)

        # Progress + cost checkpoint
        running_cost = (total_input_tokens * PRICING_INPUT +
                        total_output_tokens * PRICING_OUTPUT)
        if (i + 1) % 10 == 0:
            elapsed = time.time() - wall_start
            print(f"  [{i+1:3d}/100] cost so far: ${running_cost:.4f}  "
                  f"elapsed: {elapsed:.0f}s")

        # Budget guardrail
        if running_cost > 5.0:
            print(f"STOP: cumulative pilot cost ${running_cost:.2f} > $5.00 ceiling")
            break

        time.sleep(0.3)   # gentle rate-limiting

    wall_time = time.time() - wall_start
    total_cost = (total_input_tokens * PRICING_INPUT +
                  total_output_tokens * PRICING_OUTPUT)

    df = pd.DataFrame(results)
    n_valid = df["valid"].sum()
    n_total = len(df)
    validity_rate = n_valid / n_total if n_total > 0 else 0.0

    print(f"\n=== Iteration {iteration} results ===")
    print(f"  Articles processed : {n_total}")
    print(f"  Valid              : {n_valid} ({validity_rate:.1%})")
    print(f"  Total cost         : ${total_cost:.4f}")
    print(f"  Extrapolated (6500): ${total_cost / n_total * 6500:.2f}  "
          f"(Batch 50% off: ${total_cost / n_total * 6500 * 0.5:.2f})")
    print(f"  Wall time          : {wall_time:.0f}s")
    print(f"  Input tokens       : {total_input_tokens:,}")
    print(f"  Output tokens      : {total_output_tokens:,}")

    # Per-field error rates
    all_errors = []
    for row in results:
        if row["error_reason"]:
            all_errors.extend(row["error_reason"].split("; "))
    from collections import Counter
    error_counts = Counter(
        e.split(":")[0] for e in all_errors if e
    )
    if error_counts:
        print("\n  Per-field error counts:")
        for field, cnt in error_counts.most_common():
            print(f"    {field}: {cnt}")

    return results, total_cost, wall_time, total_input_tokens, total_output_tokens


def write_report(results, iteration, total_cost, wall_time,
                 total_input_tokens, total_output_tokens):
    df = pd.DataFrame(results)
    n_total = len(df)
    n_valid = df["valid"].sum()
    validity_rate = n_valid / n_total if n_total > 0 else 0

    # Per-field error rates
    from collections import Counter
    all_errors = []
    for _, row in df.iterrows():
        if row["error_reason"]:
            all_errors.extend(str(row["error_reason"]).split("; "))
    field_errors = Counter(e.split(":")[0] for e in all_errors if e)
    field_total  = n_total - n_valid

    # Distributions
    valid_df = df[df["valid"]].copy()
    pol = valid_df["polarity"].dropna().astype(float)
    nov = valid_df["novelty"].dropna().astype(float)
    spec = valid_df["specificity"].dropna().astype(float)
    et_dist = valid_df["event_type"].value_counts(dropna=False)
    ir_dist = valid_df["industry_relevance"].value_counts(dropna=False)

    # Good extractions sample
    good_sample = valid_df.head(3)

    lines = [
        f"# Pilot Report — Iteration {iteration}",
        "",
        "## Summary",
        f"- **Articles**: {n_total}",
        f"- **JSON validity**: {n_valid}/{n_total} = **{validity_rate:.1%}**  "
        f"({'PASS' if validity_rate >= 0.95 else 'FAIL — below 95% gate'})",
        f"- **Total cost**: ${total_cost:.4f}",
        f"- **Extrapolated to 6,500 articles**: ${total_cost / n_total * 6500:.2f}  "
        f"(Batch 50% discount: ${total_cost / n_total * 6500 * 0.5:.2f})",
        f"- **Wall time**: {wall_time:.0f}s",
        f"- **Input tokens**: {total_input_tokens:,} | **Output tokens**: {total_output_tokens:,}",
        "",
        "## Per-field error rate",
        "",
        "| Field / Error type | Count | % of invalid rows |",
        "|---|---|---|",
    ]
    for field, cnt in field_errors.most_common():
        pct = cnt / max(field_total, 1) * 100
        lines.append(f"| {field} | {cnt} | {pct:.0f}% |")
    if not field_errors:
        lines.append("| — | 0 | 0% |")

    lines += [
        "",
        "## event_type distribution",
        "",
        "| event_type | count | % |",
        "|---|---|---|",
    ]
    for ev, cnt in et_dist.items():
        pct = cnt / len(valid_df) * 100 if len(valid_df) else 0
        flag = " **FLAG > 60%**" if pct > 60 else ""
        lines.append(f"| {ev} | {cnt} | {pct:.0f}%{flag} |")

    lines += [
        "",
        "## industry_relevance distribution",
        "",
        "| industry_relevance | count | % |",
        "|---|---|---|",
    ]
    for ir, cnt in ir_dist.items():
        pct = cnt / len(valid_df) * 100 if len(valid_df) else 0
        lines.append(f"| {ir} | {cnt} | {pct:.0f}% |")

    lines += [
        "",
        "## Polarity / novelty / specificity distribution",
        "",
        f"| metric | mean | std | min | max | fraction > 0 |",
        f"|---|---|---|---|---|---|",
    ]
    for name, series in [("polarity", pol), ("novelty", nov), ("specificity", spec)]:
        if len(series) > 0:
            m, s = series.mean(), series.std()
            mn, mx = series.min(), series.max()
            frac_pos = (series > 0).mean()
            lines.append(f"| {name} | {m:.3f} | {s:.3f} | {mn:.3f} | {mx:.3f} | {frac_pos:.2f} |")
        else:
            lines.append(f"| {name} | — | — | — | — | — |")

    # Flag pathological collapses
    if len(pol) > 0 and pol.std() < 0.1:
        lines.append("\n**FLAG: polarity std < 0.1 — collapsed distribution**")
    if len(nov) > 0 and nov.std() < 0.05:
        lines.append("\n**FLAG: novelty std < 0.05 — collapsed distribution**")
    if len(spec) > 0 and spec.std() < 0.05:
        lines.append("\n**FLAG: specificity std < 0.05 — collapsed distribution**")

    lines += [
        "",
        "## Sample good extractions",
        "",
    ]
    for _, row in good_sample.iterrows():
        lines.append(f"**{row['article_id']}** (source={row['source']}, ticker={row['ticker']})")
        lines.append(f"- primary_ticker: {row['primary_ticker']}")
        lines.append(f"- event_type: {row['event_type']} | polarity: {row['polarity']} | magnitude: {row['magnitude']}")
        lines.append(f"- novelty: {row['novelty']} | specificity: {row['specificity']} | tense: {row['tense']}")
        lines.append(f"- industry_relevance: {row['industry_relevance']}")
        lines.append(f"- summary: {row['summary']}")
        lines.append("")

    # Failures
    fail_df = df[~df["valid"]]
    if len(fail_df) > 0:
        lines += [
            "## Failure cases",
            "",
        ]
        for _, row in fail_df.head(5).iterrows():
            lines.append(f"**{row['article_id']}** error: `{row['error_reason']}`")
            lines.append("")

    lines += [
        "## Iteration history",
        "",
        f"- **Iteration {iteration}**: validity = {validity_rate:.1%}",
        "",
    ]

    report_text = "\n".join(lines)
    OUT_REPORT.write_text(report_text)
    print(f"\nWrote report to {OUT_REPORT}")
    return report_text


def main():
    iteration = 1
    if "--iteration" in sys.argv:
        idx = sys.argv.index("--iteration")
        iteration = int(sys.argv[idx + 1])

    print(f"=== LLM Extraction Pilot — Iteration {iteration} ===")
    print(f"  Model : {MODEL}")
    print(f"  Prompt: SYSTEM_PROMPT ({len(SYSTEM_PROMPT)} chars)")

    records = []
    with open(PILOT_JSONL) as f:
        for line in f:
            records.append(json.loads(line))
    print(f"  Loaded {len(records)} articles from pilot_sample.jsonl")

    results, total_cost, wall_time, in_tok, out_tok = run_pilot(
        records, iteration=iteration
    )

    # Save parquet
    df = pd.DataFrame(results)
    df.to_parquet(OUT_PARQUET, index=False)
    print(f"Wrote {OUT_PARQUET}")

    # Write report
    write_report(results, iteration, total_cost, wall_time, in_tok, out_tok)

    # Gate check
    n_total = len(df)
    n_valid = df["valid"].sum()
    validity_rate = n_valid / n_total if n_total > 0 else 0
    if validity_rate < 0.95:
        print(f"\nSTOP-AND-ASK: validity {validity_rate:.1%} < 95% gate. "
              "Revise prompt before scaling.")
        sys.exit(1)
    else:
        print(f"\nPASS: validity {validity_rate:.1%} >= 95%. Ready for Batch API.")


if __name__ == "__main__":
    main()
