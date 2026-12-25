# Proposal

## Why

The work machine can never contribute back, so an install there must be reversible and must not be able to push. The first change, [safe-work-install](../archive/2026-12-25-safe-work-install/proposal.md), stopped the installer from overriding `~/.gitconfig`, but system-wide git values still lost, there was no way back, and a clone could push to the public accounts. See [ADR 0002](../../../docs/adr/0002-zero-dependency-bootstrap-and-overlays.md) and [ADR 0003](../../../docs/adr/0003-corporate-lockdown-and-public-repo-isolation.md).

## What Changes

- Add `install.sh --uninstall`, which returns each file to its original bytes and keeps later additions.
- The work profile makes git refuse pushes to the personal public accounts.
- The work profile keeps system-wide git values and an existing GPG key.
- Git loads the overlay and `config.local` once. The shipped defaults move to `config/git/defaults`, and `config/git/config` stays as the entry point for older installs.
- PowerShell keeps existing git values, skills and broken JSON files too, and the hook scripts run on Python 3.9.

## Impact

- `install.ps1` has no uninstall. The guide lists the steps by hand.
- The push refusal covers the standard HTTPS and SSH addresses. Someone who adds another address on purpose can still push.
- Kill criteria (Brandon judges): stop if the employer does not allow the install, or if it is not in use at work a month after installing.
