# ADR 0003: Corporate Lockdown and Public Repo Isolation

- **Status**: Accepted
- **Date**: 2026-12-06

## Context
Publishing dotfiles in a public GitHub repository while also using them on a corporate workstation creates two risks: (1) installers failing due to missing admin/symlink permissions or corporate TLS interception, and (2) accidentally committing internal hostnames, local user paths, or personal/work email addresses.

## Decision
1. Enforce strictly user-space installation (`~/.local`, `~/.config`) and symlink-free fallbacks on Windows.
2. Centralize corporate CA bundle and `NO_PROXY` configuration in `shell/corp-tls.sh` and `powershell/corp-tls.ps1`, reading certificate paths from user-local or overlay locations without disabling TLS verification.
3. Enforce automated pre-commit and CI gates (`repo-template` `leak-scan`/`noreply-author`, `scripts/check_leaks.py`, `scripts/check_authors.sh`, `scripts/check_skills.py`, `scripts/check_lf.py`, and SHA-pinned GitHub Actions) on every commit and push.

## Consequences
- Public git history stays clean and free of local machine paths or organizational metadata.
- Corporate machines can layer CA bundles, proxies, and internal registries locally in seconds.
