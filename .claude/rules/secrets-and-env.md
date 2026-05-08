---
name: secrets-and-env
description: How to handle credentials and API keys. Apply whenever code reads, references, or stores any secret.
---

# Secrets and `.env`

All credentials and API keys live in `.env` (gitignored) at the repo root.

## Variables present

- `ANTHROPIC_API_KEY` — Claude Haiku 4.5 access for LLM extraction
- `WRDS_USERNAME` — WRDS login (used by Khai locally; Claude Code does NOT call WRDS)
- `WRDS_PASSWORD` — WRDS password (same scope as above)

## Rules

- Read from `.env` (e.g. via `python-dotenv`); never hardcode any value into source.
- Never commit `.env`, `.env.save`, or any file containing real keys. `.gitignore` already excludes `.env`.
- Never echo secret values into logs, notebook outputs, or error messages.
- Do not invent additional environment variables; if you need one, add it to `.env` and document it here.
