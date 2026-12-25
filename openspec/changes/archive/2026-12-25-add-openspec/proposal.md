# Proposal

## Why

Specs already live in `tests/features/*.feature` as runnable behave scenarios, but there is no written change flow: proposals, task lists and spec deltas happen ad hoc in PR bodies. OpenSpec adds that flow (propose, apply, validate, archive). Its specs are prose that never runs, so copying the existing features into it would create a second source of truth that drifts. See [ADR 0009](../../../../docs/adr/0009-openspec-change-workflow.md).

## What Changes

- Pin `node` 26.15.1 and `npm:@fission-ai/openspec` 2.4.2 in the repo-local `mise.toml`, with `OPENSPEC_TELEMETRY=0`. The global base `config/mise/config.toml` is unchanged (ADR 0007).
- Add `openspec/` (config, empty `specs/`, this change). `openspec/specs/` grows only as changes are archived; F1 to F8 are not back-filled.
- Add `scripts/check_openspec.py`: every OpenSpec scenario must name a behave scenario exactly, or end with `(manual)`.
- `mise run lint` and CI run the drift check and `openspec validate --all --strict`.
- Add `mise run openspec-init` to generate the OpenSpec agent skills locally; the generated `.agents/skills/openspec*` and `.claude/skills/openspec*` stay gitignored.
- Add ADR 0009 and point `AGENTS.md`, `docs/features.md` and the `spec-first-adr` skill at the flow.

## Capabilities

### New Capabilities

- `spec-workflow`: how changes are specified, validated and kept in step with the executable behave specs.

### Modified Capabilities

None.

## Impact

- New dev-only toolchain dependency: Node.js and the OpenSpec npm package (MIT), installed by `mise install` in this repo only.
- CI lint job installs the pinned tools with mise and runs strict validation.
- Kill criteria (Brandon judges): after three real changes, drop OpenSpec and return to `spec-first-adr` alone if proposals add more than about 30 minutes of overhead per change, or the drift check fails on more than one change.
