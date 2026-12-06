# ADR 0002: Zero-Dependency Bootstrap and Private Overlays

- **Status**: Accepted
- **Date**: 2026-12-06

## Context
The dotfiles setup must run reliably on personal macOS/Windows/WSL machines, ephemeral devcontainers, and locked-down corporate hosts where package managers (`brew`, `chezmoi`, `stow`), local admin privileges, or outbound binary downloads may be restricted.

## Decision
Use self-contained, idempotent scripts (`install.sh` and `install.ps1`) with zero third-party bootstrap dependencies. Support machine-local overrides (`~/.config/dotfiles/local.*`) and an external private overlay (`DOTFILES_OVERLAY_DIR`) that attaches via `dotfiles-overlay`.

## Consequences
- Fresh devcontainers and locked-down hosts bootstrap in sub-second time without requiring `chezmoi` or `stow`.
- Private work settings, internal registries, and private skills live in a separate private repository/directory and stay completely decoupled from the public repo.
