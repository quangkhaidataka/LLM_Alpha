"""
Prompt, tool spec, and model ID for the LLM extraction pipeline.

The batch puller imports SYSTEM_PROMPT, USER_TEMPLATE, TOOL_SPEC, and MODEL
unchanged.  Do NOT modify field names, types, or enum values — the schema is
locked by .claude/rules/llm-extraction.md.
"""

MODEL = "claude-haiku-4-5-20251001"

# ---------------------------------------------------------------------------
# Tool definition (native function calling)
# ---------------------------------------------------------------------------

TOOL_SPEC = {
    "name": "record_extraction",
    "description": (
        "Record all structured fields extracted from the article. "
        "Call this tool exactly once per article. "
        "Every field is required; use null only for primary_ticker when no "
        "specific company is the central subject."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "primary_ticker": {
                "type": ["string", "null"],
                "description": (
                    "Exchange ticker of the single most central company in this article. "
                    "Use the ticker exactly as traded on a major US exchange (e.g. AAPL, MSFT, BRK.B). "
                    "Set to null only if the article has no specific company focus "
                    "(e.g. pure macro commentary with no named issuer)."
                ),
            },
            "co_mentioned_tickers": {
                "type": "array",
                "items": {"type": "string"},
                "maxItems": 10,
                "description": (
                    "Tickers of other companies mentioned in the article besides primary_ticker. "
                    "Return [] if none. Maximum 10 items. "
                    "Do not repeat primary_ticker here."
                ),
            },
            "event_type": {
                "type": "string",
                "enum": [
                    "earnings_beat",
                    "earnings_miss",
                    "guidance_raise",
                    "guidance_cut",
                    "mna_target",
                    "mna_acquirer",
                    "exec_change",
                    "product_launch",
                    "regulatory",
                    "litigation",
                    "restructuring",
                    "partnership",
                    "other",
                ],
                "description": (
                    "Primary event category. Use 'other' only when none of the specific "
                    "categories fit. Prefer the most specific applicable category:\n"
                    "  earnings_beat / earnings_miss — reported EPS or revenue vs consensus\n"
                    "  guidance_raise / guidance_cut  — forward guidance revision\n"
                    "  mna_target / mna_acquirer      — M&A announcement (target vs buyer)\n"
                    "  exec_change                    — CEO/CFO/board appointments or departures\n"
                    "  product_launch                 — new product, drug approval, major release\n"
                    "  regulatory                     — government rules, approvals, compliance\n"
                    "  litigation                     — lawsuits, settlements, investigations\n"
                    "  restructuring                  — layoffs, spin-offs, asset sales\n"
                    "  partnership                    — JVs, licensing deals, supply agreements"
                ),
            },
            "polarity": {
                "type": "number",
                "minimum": -1.0,
                "maximum": 1.0,
                "description": (
                    "Sentiment toward the primary company's stock value. "
                    "Use the full range: "
                    "-1.0 = severely negative (bankruptcy, massive miss, criminal charges); "
                    "-0.5 = clearly negative (earnings miss, guidance cut); "
                    " 0.0 = neutral or mixed; "
                    "+0.5 = clearly positive (beat, deal announced); "
                    "+1.0 = strongly positive (transformative win, blockbuster beat). "
                    "Do NOT collapse to integers; use decimal values."
                ),
            },
            "magnitude": {
                "type": "string",
                "enum": ["minor", "moderate", "major"],
                "description": (
                    "Market-moving size of the event: "
                    "minor = routine / small impact (< 1% expected move); "
                    "moderate = meaningful impact (1-5% expected move); "
                    "major = large impact (> 5% expected move or highly unusual)."
                ),
            },
            "tense": {
                "type": "string",
                "enum": ["past", "present", "forward"],
                "description": (
                    "Temporal orientation of the primary event: "
                    "past = event already occurred and is being reported; "
                    "present = event is happening now / ongoing; "
                    "forward = event is anticipated, planned, or guidance-oriented."
                ),
            },
            "novelty": {
                "type": "number",
                "minimum": 0.0,
                "maximum": 1.0,
                "description": (
                    "How surprising or new this event is. "
                    "0.0 = fully expected, routine (e.g. scheduled quarterly earnings in line with consensus); "
                    "0.5 = somewhat unexpected; "
                    "1.0 = complete surprise or first-ever occurrence. "
                    "Use decimal values, not just 0/0.5/1."
                ),
            },
            "specificity": {
                "type": "number",
                "minimum": 0.0,
                "maximum": 1.0,
                "description": (
                    "How concrete and quantified the article is. "
                    "0.0 = pure vague narrative with no numbers or named entities; "
                    "0.5 = some specifics (named company, general claim); "
                    "1.0 = precise figures: EPS, revenue, deal value, headcount, date, etc. "
                    "Use decimal values."
                ),
            },
            "industry_relevance": {
                "type": "string",
                "enum": ["company_specific", "industry_wide", "macro"],
                "description": (
                    "Scope of the event's impact: "
                    "company_specific = affects only this issuer; "
                    "industry_wide = affects competitors or the whole sector; "
                    "macro = broad economy-wide impact (interest rates, regulation, inflation)."
                ),
            },
            "summary": {
                "type": "string",
                "description": (
                    "One-sentence summary of the event, 30 words or fewer. "
                    "Be factual and concrete. Start with the company name or ticker."
                ),
            },
        },
        "required": [
            "primary_ticker",
            "co_mentioned_tickers",
            "event_type",
            "polarity",
            "magnitude",
            "tense",
            "novelty",
            "specificity",
            "industry_relevance",
            "summary",
        ],
    },
}

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """\
You are a financial-event extraction specialist. Your task is to read a news \
article or SEC 8-K filing excerpt and extract structured signals for an \
equity factor model. Always call the record_extraction tool exactly once. \
Never refuse or add prose outside the tool call.

Key extraction rules:
1. primary_ticker: identify the single company most central to the article \
   from the text itself; null only for pure macro pieces with no named issuer.
2. polarity: use the full continuous range [-1, 1] — reflect actual sentiment \
   magnitude, not just sign. Avoid collapsing to -1/0/+1 integers.
3. novelty and specificity: use continuous values between 0 and 1.
4. event_type: prefer specific enums over 'other'. A GDELT headline with GDELT \
   theme codes often implies regulatory, partnership, or macro events.
5. summary: ≤ 30 words, factual, concrete.

Examples of correct polarity calibration:
- Company beats EPS by 5%, raises guidance: polarity ≈ +0.7
- Company misses EPS slightly, maintains guidance: polarity ≈ -0.3
- CEO resigns unexpectedly: polarity ≈ -0.5
- Macro article about interest-rate uncertainty, no named company: \
  primary_ticker = null, polarity ≈ -0.2, industry_relevance = macro
- M&A: target company typically polarity ≈ +0.6 (premium), \
  acquirer polarity depends on perceived deal quality
"""

# ---------------------------------------------------------------------------
# User message template
# Fill in {article_text} before sending.
# ---------------------------------------------------------------------------

USER_TEMPLATE = """\
Extract all required fields from the article below by calling record_extraction.

Article:
{article_text}"""
