# Proposal

## Why

`dotfiles-update` follows `main`, so a change merged a minute ago can reach the work Mac before anyone has used it. Nothing can be fixed from there. See [ADR 0011](../../../docs/adr/0011-work-updates-from-releases.md).

## What Changes

- On the work profile, `dotfiles-update` moves to the newest release instead of `main`. At home it still follows `main`.
- `dotfiles-doctor` on the work profile counts commits behind the newest release.
- A manual `release` workflow publishes a version, only when every test passed on that commit and the four version numbers match.
- `Update-Dotfiles` in PowerShell refuses on the work profile, because the work machine is a Mac.
- The version moves to 0.3.0, ready to be the first release.

## Impact

- Urgent fixes also need a release, and forgotten releases leave work behind home.
- Brandon turns on immutable releases once in the repository settings.
- Kill criteria (Brandon judges): go back to `main` if Release was pressed only once after three months.
