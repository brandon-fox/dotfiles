---
name: "grill-me"
description: "Interview the user relentlessly through a dependency-ordered design tree—one question at a time with a recommended default—only after exploring the codebase first."
---

# Grill Me

Use this skill when the user invokes `grill-me` (or `/grill-me`), asks to align on a plan or ambiguous feature through an interview, or when a task has branching architectural or behavioral decisions that should be resolved before implementation.

## Rules
- **Codebase before questions**: Inspect existing code, ADRs (`docs/adr/`), BDD specs (`tests/features/`, `specs/`), and git history first. Never ask a question that the repository or environment already answers.
- **One question at a time**: Never dump a multi-question questionnaire. Ask the single highest-leverage unresolved dependency first, wait for the answer, and prune downstream branches accordingly.
- **Always lead with a recommendation**: Provide a concrete `(Recommended)` option and brief engineering rationale based on what you observed in the codebase.
- **Portable across harnesses**: Use interactive question UI when available (such as `ask_question`); in CLI/terminal harnesses (`claude`, `codex`, `gemini`), present concise numbered choices with `(Recommended)` first and wait for the user's reply.
- **Stay neutral on private data**: Never ask the user to paste secrets, tokens, or proprietary corporate strings; keep design outputs sanitized.

## Steps

1. **Explore the codebase and constraints**:
   - Read `AGENTS.md`, `docs/adr/`, `tests/features/` or `specs/`, configuration files, and recent commits (`git log -n 10 --oneline`).
   - Identify decisions already locked in by ADRs, CI rules, or profiles (`personal` vs `work` vs `devcontainer`).

2. **Build the dependency tree internally**:
   - Order unresolved branches from root architecture down to surface behavior and delivery/verification scope.
   - See [question-patterns.md](./references/question-patterns.md) for branch ordering and phrasing patterns.

3. **Walk the tree one branch at a time**:
   - Ask one question targeting the next unresolved root branch.
   - Offer 2–4 distinct, concrete options with `(Recommended)` first, plus space for user write-in.
   - Update downstream branches based on each answer before asking the next question.

4. **Confirm alignment and hand off**:
   - Once every design branch is resolved, summarize the agreed decisions concisely (or confirm delivery mode) and proceed immediately into ADRs/specs (`spec-first-adr` skill) or execution.

## Verification
- Confirm every question asked could not already be answered from repository files.
- Confirm every decision required for implementation (scope, boundaries, failure modes, testing, delivery) has an explicit answer before writing code.
- Check that no secrets, local home paths, or confidential hostnames were introduced into proposed ADRs or specs.
