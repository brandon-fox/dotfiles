# Grill-Me Question Ordering & Patterns

## Dependency Tree Order

Walk branches in strict dependency order so earlier decisions prune irrelevant later questions:

1. **Scope & Trust Boundaries**: Who/what is allowed, public vs private isolation, local vs remote side effects.
2. **Core Architecture & Data Ownership**: Canonical file locations, state representation, precedence rules, opt-in vs default behavior.
3. **Failure Modes & Guardrails**: What gets blocked, fallback behavior when optional tools (`mise`, `docker`, `python`) are missing, zero-dependency constraints.
4. **Verification & CI Matrix**: Which tests (`pytest`, `behave`, live `mise`, containers, multi-OS) prove the behavior.
5. **Delivery Mode**: Local branch vs PR vs auto-merge vs manual review.

## Option Formatting Pattern

- Keep each option directly actionable from the user's perspective.
- Put `(Recommended)` on the first option when you have a clear best engineering choice.
- Never repeat questions whose answer already exists in `AGENTS.md`, `docs/adr/`, `pyproject.toml`, or `.github/workflows/`.
