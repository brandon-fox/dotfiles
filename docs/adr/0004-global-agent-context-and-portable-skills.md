# ADR 0004: Global Personal Agent Context and Portable Skills

- **Status**: Accepted
- **Date**: 2026-12-10
- **Specs**: [tests/features/agent_context_and_skills.feature](../../tests/features/agent_context_and_skills.feature)

## Context

Working across Linux, macOS, WSL2, devcontainers, Git Bash, and Windows PowerShell—and across both personal open-source projects and corporate workstations—requires consistent AI coding agent behavior (spec-first BDD/ADR workflow, strict verification, cross-platform tool conventions, and interactive `grill-me` design interviews). At the same time, writing directly to every tool's config directory (`~/.claude`, `~/.gemini`, `~/.codex`) uninvited risks clobbering corporate or host-managed configurations.

## Decision

1. **Single canonical directory**: Both `install.sh` and `install.ps1` (as well as `dotfiles-agents sync` / `mise run sync-agents`) populate `${XDG_CONFIG_HOME}/agents/` (`~/.config/agents/AGENTS.md` and `~/.config/agents/skills/`) by default on every platform.
2. **Modular profile-aware context**: Global `AGENTS.md` is composed deterministically from `context/base.md` (universal engineering standards), `context/profiles/<profile>.md` (`personal`, `work`, or `devcontainer`), optional `${DOTFILES_OVERLAY_DIR}/context.md`, and optional `${XDG_CONFIG_HOME}/dotfiles/context.local.md`. Under `work`, repository-local corporate instructions and git identity take strict precedence over personal defaults.
3. **Opt-in harness wiring**: Harness-specific targets (`claude` -> `~/.claude/CLAUDE.md` & `~/.claude/skills/`, `gemini` -> `~/.gemini/GEMINI.md`, `~/.gemini/config/skills.json`, & `~/.gemini/skills/`, `codex` -> `~/.codex/AGENTS.md` & `~/.codex/skills/`) are wired only when opted in via `--agents claude,gemini,codex` (`-Agents` in PowerShell, or `all` / persisted `${XDG_CONFIG_HOME}/dotfiles/agents`).
4. **Non-destructive ownership**: Harness instruction files are updated solely inside `<!-- >>> brandon-fox/dotfiles >>> -->` ... `<!-- <<< brandon-fox/dotfiles <<< -->` blocks so existing corporate or user prose remains intact. Synced skill directories record ownership in `.dotfiles-managed.json` so unmanaged skills in target directories are never deleted.
5. **Portable 7-skill suite**: Ship and strictly validate `grill-me`, `spec-first-adr`, `mise-cross-platform`, `clean-room-contribute`, `dotfiles-bootstrap`, `corp-tls-proxy-debug`, and `public-repo-hygiene` under `skills/`.

## Consequences

- Fresh workstations and containers receive canonical agent context and skills with zero third-party dependencies (stdlib Python when available, pure POSIX/PowerShell fallback otherwise).
- Opt-in `--agents` keeps host-managed harnesses untouched until explicitly enabled.
- Windows environments remain symlink-free and BOM-free.
