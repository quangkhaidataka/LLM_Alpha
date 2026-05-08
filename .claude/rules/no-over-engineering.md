---
name: no-over-engineering
description: Core engineering principle for this 2-day student project — keep everything minimal. Apply to every design and dependency decision.
---

# No over-engineering

This is a **~2-day student CV portfolio project**, not production software. Build the simplest thing that satisfies the Critical Rules and produces the deliverables. The recruiter will read ~200 lines of clear code and a clean README.

## Avoid

- Microservices, Docker, Kubernetes, MLOps frameworks, feature stores, model registries
- Abstract base classes or design patterns unless they remove concrete duplicated code
- Retry + exponential backoff + circuit breakers — a simple `try/except + sleep` is fine
- Multi-environment configs (dev/staging/prod) — a single `.env` is enough
- CI/CD pipelines, GitHub Actions for tests, pre-commit hooks — manual `pytest` is fine
- Comprehensive logging frameworks — `print()` and `logging.info()` are sufficient
- `mypy --strict` — type hints where natural, not mandated
- 100% test coverage — only test what matters for correctness (the Critical Rules)
- Premature optimization — profile only if something is genuinely too slow
- Fancy `click` / `typer` CLIs unless 3+ scripts genuinely benefit

## Prefer

When in doubt, prefer a single Jupyter notebook or a flat script over a 10-file module hierarchy. Repository structure, dependency list, and code organization are at your own discretion — keep minimal.
