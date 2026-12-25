# ADR 0009: OpenSpec Change Workflow over Executable Behave Specs

- **Status**: Accepted
- **Date**: 2026-12-25
- **Specs**: [tests/features/spec_workflow.feature](../../tests/features/spec_workflow.feature)

## Context

Behaviour is already specified as runnable Gherkin in `tests/features/*.feature` (behave), catalogued as F1 to F8 in [docs/features.md](../features.md), and driven by the `spec-first-adr` skill. What is missing is a written change flow: proposals, task lists and spec deltas live only in PR bodies, so agents and the maintainer have no shared, validated place to agree on a change before code.

[OpenSpec](https://github.com/Fission-AI/OpenSpec) (MIT) provides that flow: `openspec/changes/<id>/` holds `proposal.md`, `tasks.md` and spec deltas; `openspec validate --strict` checks structure; `openspec archive` folds deltas into `openspec/specs/`. Its scenarios are prose (`WHEN` / `THEN` bullets) and never execute, so mirroring every behave scenario into it would create a second source of truth that drifts silently.

Alternatives considered:

| Option | Why not |
| --- | --- |
| Back-fill F1 to F8 into `openspec/specs/` now | Roughly 40 scenarios duplicated by hand with no runtime check. |
| Keep `spec-first-adr` and `.feature` only | No validated proposal or task artifact for agents to work from. |

## Decision

1. **OpenSpec owns the change flow; behave owns behaviour.** Every non-trivial change starts as `openspec/changes/<id>/`. `.feature` files remain the executable source of truth.
2. **Specs grow per change.** `openspec/specs/` starts empty and fills only as changes are archived after merge. Existing features are not back-filled.
3. **Drift is a test failure.** [scripts/check_openspec.py](../../scripts/check_openspec.py) fails when a scenario in `openspec/specs/` or an active change has no behave scenario of the same name, unless it ends with `(manual)`.
4. **Pinned, repo-local, quiet.** `node` and `npm:@fission-ai/openspec` are pinned to exact versions in the repo-local [mise.toml](../../mise.toml), never in the global base config ([ADR 0007](0007-minimalism-and-yagni-boundaries.md)). `OPENSPEC_TELEMETRY=0` is set there.
5. **Generated agent skills are not committed.** `mise run openspec-init` writes them to `.agents/skills/` and `.claude/skills/` (the latter as symlinks, which break Windows checkouts); both paths are gitignored.
6. **Enforced in lint and CI.** `mise run lint` and the CI lint job run the drift check and `openspec validate --all --strict`.

## Consequences

- Node.js becomes a dev-only dependency of this repo. Installs of the dotfiles themselves are unaffected.
- `npm` resolves OpenSpec's transitive dependencies at install time; only the top-level package version is pinned.
- Each new scenario is written twice (OpenSpec prose and behave), but the drift check keeps names in step.
- Fresh clones need `mise run openspec-init` before agents see the `/openspec-*` skills.
- **Kill criterion**: after three real changes, remove OpenSpec and return to `spec-first-adr` alone if proposals add more than about 30 minutes of overhead per change, or the drift check fails on more than one change.
