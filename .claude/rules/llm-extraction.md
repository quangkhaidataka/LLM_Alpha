---
name: llm-extraction
description: Claude Haiku 4.5 extraction config — model ID, Batch API requirement, JSON schema, cost ceiling. Apply when designing prompts, parsing outputs, or estimating cost.
---

# LLM extraction

## Model and API

- **Model**: `claude-haiku-4-5-20251001` with **native function calling** for structured output.
- **Pricing**: $1.00 / MTok input, $5.00 / MTok output (standard).
- **MUST use the Batch API** (50% discount). Synchronous calls for the full extraction run are not allowed — they double the cost.
- **Estimated total cost**: $10–15 for ~6,500 articles via Batch API.
- **Budget ceiling**: stop and ask if running cost threatens to exceed **$20** mid-extraction.
- **Pilot validity gate**: if the pilot run shows JSON validity rate < **95%**, stop and revise the schema/prompt before scaling up.

## Required output schema

| Field                | Type                          | Notes                                                                                                  |
|----------------------|-------------------------------|--------------------------------------------------------------------------------------------------------|
| `primary_ticker`     | `string \| null`              | Most central ticker; `null` if no specific company.                                                    |
| `co_mentioned_tickers` | `array<string>` (max 10)    | Other tickers in the article.                                                                          |
| `event_type`         | enum                          | `earnings_beat`, `earnings_miss`, `guidance_raise`, `guidance_cut`, `mna_target`, `mna_acquirer`, `exec_change`, `product_launch`, `regulatory`, `litigation`, `restructuring`, `partnership`, `other` |
| `polarity`           | float in `[-1, 1]`            | -1 = very negative, +1 = very positive, 0 = neutral.                                                   |
| `magnitude`          | enum                          | `minor`, `moderate`, `major`.                                                                          |
| `tense`              | enum                          | `past`, `present`, `forward`.                                                                          |
| `novelty`            | float in `[0, 1]`             | 0 = routine recurring, 1 = first-time / surprise.                                                      |
| `specificity`        | float in `[0, 1]`             | 0 = vague macro, 1 = concrete numbers.                                                                 |
| `industry_relevance` | enum                          | `company_specific`, `industry_wide`, `macro`.                                                          |
| `summary`            | string                        | ≤ 30 words.                                                                                            |

These fields feed the signal formula in `locked-config.md` (`polarity * magnitude * decay`, then cross-sectional z-score).
