---
name: "spec-first-adr"
description: "Author or update Architecture Decision Records (docs/adr/) and Gherkin BDD specs (tests/features/ or specs/) before writing implementation code."
---

# Spec-First ADR & BDD Workflow

Use this skill before implementing any new capability, changing a contract, or altering an architectural decision in repositories that track ADRs and Gherkin feature specifications.

## Rules
- **Specs and ADRs precede code**: Write or update the ADR and `.feature` scenarios before editing implementation modules.
- **Respect accepted ADRs**: Read `docs/adr/` before proposing changes; never contradict an accepted ADR silently—either follow it or add a new ADR that explicitly supersedes it.
- **No speculative features**: Every scenario must express observable behavior (`Given` / `When` / `Then`) verified by automated tests (`behave` / `pytest`).

## Steps

1. **Review existing decisions and specs**:
   - Inspect `AGENTS.md`, `docs/adr/`, and `tests/features/` (or `specs/`).
   - Determine whether the change introduces a new architectural boundary (requires an ADR) and/or new observable behavior (requires a `.feature` update).
   - If the repository has an `openspec/` directory, open the change there first (`openspec new change <id>`: `proposal.md`, `tasks.md`, spec deltas) and keep each OpenSpec scenario name identical to its `.feature` scenario. Run `openspec validate --all --strict` before opening the PR.

2. **Draft the ADR (`docs/adr/NNNN-slug.md`)**:
   - Follow the repository's ADR conventions: Title, Status (`Accepted` / `Proposed`), Date, linked specs, Context, Decision, Consequences, and optional Kill criterion.
   - Reference [templates.md](./references/templates.md) for ready-to-use ADR and Gherkin templates.

3. **Write Gherkin behavior scenarios (`.feature`)**:
   - Tag scenarios appropriately (e.g., `@mocked` for unit/sandboxed scenarios vs `@live` for integration tests).
   - Keep fixture strings sanitized (no personal emails, real usernames, or corporate hostnames).

4. **Implement and wire step definitions**:
   - Write step definitions in `tests/features/steps/` (or `features/steps/`) and matching unit tests in `tests/`.

## Verification
- Run `uv run behave tests/features` (or `behave`) and confirm every new and existing scenario passes.
- Run `uv run pytest -v` and `dotfiles-leak-check` to ensure specs and ADRs contain zero leaked paths or secrets.
