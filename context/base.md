# Global Engineering Context

This file defines default engineering practices loaded into `${XDG_CONFIG_HOME}/agents/AGENTS.md` (and any explicitly opted-in harness via `--agents`). Repository-local rules (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `CONTRIBUTING.md`, `docs/adr/`) always take precedence when working inside a project.

## Spec-First & Architecture (First-ADE Mindset)

- **Behavior & decisions before implementation**: Check existing ADRs (`docs/adr/`) and BDD behavior specs (`tests/features/*.feature` or `specs/*.feature`) first. Never contradict an accepted ADR without adding or superseding an ADR.
- **Resolve ambiguity early**: When requirements branch or scope is underspecified, run a dependency-ordered design interview (`grill-me` skill: explore codebase first, ask one question at a time with a recommended default) before writing code.
- **Honest status and proof**: Prefer executable specs, deterministic tests, and reproducible verification over prose claims. Never claim a check passed without running it.

## Verification & Security Invariants

- **Never bypass hooks**: Never pass `--no-verify` to `git commit` or `git push`.
- **Never disable TLS verification**: Never set `GIT_SSL_NO_VERIFY=1`, `NODE_TLS_REJECT_UNAUTHORIZED=0`, `PYTHONHTTPSVERIFY=0`, `curl -k`, or `--insecure`. Diagnose corporate proxy/CA issues via `DOTFILES_CA_BUNDLE` (`corp-tls-proxy-debug` skill) and keep `localhost,127.0.0.1,::1` in `NO_PROXY`.
- **Fix root causes**: Never silence linters, relax assertions, or skip failing tests just to make CI green.
- **Pin external automation**: Third-party GitHub Actions (`uses:`) must be pinned to full 40-character commit SHAs.

## Language & Platform Conventions

### Python
- Prefer `uv` (`uv run`, `uv sync`) for new projects; respect `pipenv` (`Pipfile` / `pipenv run`) or `pip` (`requirements*.txt` / `venv`) in existing repositories, as well as repository `mise` tasks or `Makefile` targets.
- Write cross-platform helper runners as single-file PEP 723 scripts (`# /// script` with `requires-python = ">=3.9"` and Python stdlib only) invoked via `uv run --script`.
- Enforce `ruff` formatting/linting, `mypy` when configured in the project, `pytest` (pass `--basetemp` inside `%TEMP%` on Windows), and `behave` for Gherkin `.feature` suites.

### POSIX Shell (Linux, macOS, WSL2, Git Bash, Devcontainers)
- Use `set -euo pipefail` in Bash scripts, maintain LF line endings, and verify with `shellcheck` (plus `zsh -n` for zsh entrypoints).
- Target user-space directories (`~/.local/bin`, `${XDG_CONFIG_HOME:-$HOME/.config}`) without assuming `sudo` or root access.
- Degrade gracefully when optional CLI tools (`mise`, `starship`, `eza`, `bat`) are absent.

### Windows PowerShell
- Support both Windows PowerShell 5.1 and PowerShell 7+ (`pwsh`).
- Never require administrator privileges, Windows Developer Mode, or filesystem symlinks; copy managed configs and write shared dotfiles configs (such as `.gitconfig` and JSON/Markdown manifests) as UTF-8 without BOM.

## Git & Communication

- Use **Conventional Commits** (`feat(scope): ...`, `fix(scope): ...`, `docs: ...`, `test: ...`); keep commit bodies focused on *why*, not *what*.
- Prefer rebase over merge to maintain clean history; keep pull requests focused on a single concern.
- Keep responses concise and direct, citing verified file paths and command results.
