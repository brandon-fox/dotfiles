# Proposal

## Why

Installed clones go stale: there is no update command and nothing reports being behind, so merged fixes never reach the machines they were written for. Reinstalling is also unsafe. Both installers back up a changed config once, and the next reinstall overwrites later edits with no copy. On Windows, `install.ps1` installs neither mise nor any tools, so setup is not one command. See [ADR 0002](../../../../docs/adr/0002-zero-dependency-bootstrap-and-overlays.md).

## What Changes

- Add `dotfiles-update` (Bash) and `Update-Dotfiles` (PowerShell), both aliased `dupdate`: fast-forward `main`, reinstall, and install pinned tools when mise is present.
- `dotfiles-doctor` and `Get-DotfilesStatus` report how many commits the clone is behind `main`.
- Installers keep every edited config. A file identical to a committed version of that config is replaced without a backup.
- **BREAKING**: remove the undocumented `install.ps1 -Force`, whose only effect was to overwrite the existing backup.
- Add `install.ps1 -InstallMise`: a pinned, sha256-verified Windows mise. `-InstallMise` and `--install-mise` now also install the profile's pinned tools.

## Capabilities

### New Capabilities

- `install-and-update`: how configs are installed without losing edits, how a clone is updated, and how pinned tools arrive.

### Modified Capabilities

None.

## Impact

- `dotfiles-doctor` now runs `git fetch`, limited to ten seconds, when the clone is on `main`.
- The mise version and hashes live in two files; a test fails if the versions differ.
- Kill criteria (Brandon judges): remove the update command if it has not been run twice in a month.
