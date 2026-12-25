# Proposal

## Why

`scripts/cleanroom.py` simulates a corporate machine and exports audited patches from one. Nothing made at work can be contributed back, so the export has no user, and most of what the simulator installs is already tested elsewhere. See [ADR 0010](../../../../docs/adr/0010-governance-without-clean-rooms.md), which replaces ADR 0005.

## What Changes

- Remove `dotfiles-cleanroom`, `dclean`, `Invoke-DotfilesCleanRoom`, the `cleanroom` and `cleanroom-ci` tasks, the container CI job, and the `clean-room-contribute` skill.
- Keep the four checks only the simulator made, as ordinary tests: private rules and skills arrive, private content stays out of the clone, internal hosts are caught without being printed, and the work install needs no network or admin rights.
- `dotfiles-leak-check` gains the internal-host rule, stops printing email addresses, and no longer lets `# leak-guard: allow` skip the private term lists.
- `install.sh` without Python removes a skill the repo no longer ships, as the Python sync already does.
- The push guard, PR gates, and axioms stay as they are.

## Impact

- The portable skill suite goes from 7 to 6.
- The size guard allows 1,000 lines per PR, so this lands as two: first the replacement tests and the unwiring, then the deletion of the script.
- Starts only after `uninstall-and-push-block` merges.
- Kill criteria (Brandon judges): restore a dedicated runner if a work install breaks twice in a way these scenarios could not have caught.
