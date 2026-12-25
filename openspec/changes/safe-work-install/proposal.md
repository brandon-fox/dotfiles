# Proposal

## Why

The work machine is a Mac that can never contribute back, so an install there must be safe the first time. Tested over a made-up company home, `install.sh --profile work` overrode existing git settings, replaced a linked `~/.zshrc` with a plain file, deleted a same-named skill folder with no copy, and crashed on the Python 3.9 that Apple ships. See [ADR 0002](../../../docs/adr/0002-zero-dependency-bootstrap-and-overlays.md) and [ADR 0004](../../../docs/adr/0004-global-agent-context-and-portable-skills.md).

## What Changes

- Values in `~/.gitconfig` win. On the work profile, existing mise, starship and git ignore files are kept too.
- Files are edited in place, so links and file modes survive. The installer stops before its first change when a file is not safe to edit.
- Skill folders and JSON files the installer did not write are kept.
- The installer runs on Python 3.9.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `install-and-update`: adds safe installs on a company-managed machine.

## Impact

- An existing git include stays where it is on a personal machine, so nothing changes at home until the machine is reinstalled from scratch.
- Uninstall, refusing pushes from a work machine, keeping system-wide git values, and the same fixes for Windows follow in a second change, because one PR may not exceed 1,000 lines. Do not install on a work machine before both merge.
- Kill criteria (Brandon judges): stop if the employer does not allow the install, or if it is not in use at work a month after installing.
