# Tasks

## 1. Toolchain

- [x] 1.1 Pin `node` and `npm:@fission-ai/openspec` exactly in repo-local `mise.toml`, with telemetry off
- [x] 1.2 Run `openspec init`; commit `openspec/` and gitignore generated agent skills
- [x] 1.3 Add `mise run openspec-init`

## 2. Drift check (test first)

- [x] 2.1 Write failing pytest cases for `scripts/check_openspec.py`
- [x] 2.2 Implement `scripts/check_openspec.py`
- [x] 2.3 Add behave scenarios matching this change's spec delta

## 3. Enforcement

- [x] 3.1 Run the drift check and `openspec validate --all --strict` in `mise run lint`
- [x] 3.2 Install pinned tools and run both checks in the CI lint job

## 4. Docs

- [x] 4.1 Add ADR 0009 and list it in the README
- [x] 4.2 Point `AGENTS.md`, `docs/features.md` and the `spec-first-adr` skill at the OpenSpec flow

## Workflow follow-up

- [ ] Archive this change after the PR merges so `openspec/specs/spec-workflow/spec.md` exists
