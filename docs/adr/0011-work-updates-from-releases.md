# ADR 0011: Work Machines Update Only from Releases

- **Status**: Accepted
- **Date**: 2026-12-25
- **Specs**: [tests/features/dotfiles_lifecycle.feature](../../tests/features/dotfiles_lifecycle.feature)

## Context

`dotfiles-update` fast-forwards to `main`. That suits home machines, where a bad change is fixed on the spot. The work machine can never send a fix back, so it should only get versions that already ran at home.

| Option | Why not |
| --- | --- |
| Keep following `main` everywhere | An untested merge reaches work the same day. |
| A `stable` branch | It can move to any commit without a trace, and needs its own protection rules. |
| Release on every merge | Same exposure as `main`, with more steps. |

## Decision

1. **The work profile follows releases.** `dotfiles-update` checks out the newest `vX.Y.Z` tag. Every other profile follows `main`.
2. **A person publishes.** The [release workflow](../../.github/workflows/release.yml) only runs by hand. [check_release.py](../../scripts/check_release.py) stops it unless the commit's tests passed and all version numbers match.
3. **A published version never changes.** Immutable releases are on in the repository settings. As a second guard, the update stops when a tag differs from the copy already on the machine.
4. **PowerShell refuses on the work profile** and points to `dotfiles-update`, so it cannot follow `main` by accident.

## Consequences

- Urgent fixes also need a release.
- The update trusts version tags, not GitHub's release list, so it needs no GitHub API access. Anyone who can push a `v` tag can publish.
- There is no rollback command. If a release and its tag are deleted, the next update returns to the newest one left.
- **Kill criterion**: follow `main` again if the workflow ran only once after three months.
