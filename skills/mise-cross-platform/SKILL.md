---
name: "mise-cross-platform"
description: "Configure profile-aware mise toolchains (personal, work, devcontainer) and author portable uv-script tasks across Linux, macOS, WSL2, Git Bash, and Windows PowerShell."
---

# Cross-Platform Mise & Portable Tasks

Use this skill when adding or debugging `mise` configs (`config/mise/config*.toml`), global tasks (`tasks.toml`), repo-local `mise.toml` tasks, or shell activation across Unix and Windows.

## Rules
- **Single cross-platform implementation**: Author global tasks in `scripts/*.py` using PEP 723 metadata (`# /// script`, `requires-python = ">=3.9"`, stdlib only) invoked via `uv run --script`, so one file runs identically in PowerShell, Git Bash, Bash, Zsh, and macOS.
- **No admin or symlinks required**: Keep `mise` binary installs in `~/.local/bin` (`dotfiles-mise-bootstrap`) and config copies symlink-free on Windows.
- **Profile separation**: Use `MISE_ENV` (`personal`, `work`, `devcontainer`) via `config/mise/config.<profile>.toml` and leave machine-specific/internal tools in `~/.config/mise/mise.local.toml`.
- **Windows `pytest` temp isolation**: Always pass `--basetemp` inside `%TEMP%` on `win32` to avoid locked workspace `.pytest_cache` or permission issues.

## Steps

1. **Inspect active `mise` configuration and trust state**:
   ```bash
   mise --version
   mise env
   mise tasks ls
   ```
   If `DOTFILES_DIR` is not yet trusted in a fresh sandbox, run `mise trust "${DOTFILES_DIR}"` or pass `MISE_TRUSTED_CONFIG_PATHS`.

2. **Configure profile-aware tools cleanly**:
   - Shared tools (`uv`, `pre-commit`, `ruff`, `ripgrep`, `fd`, `jq`, `bat`, `fzf`, `starship`) belong in `config/mise/config.toml`.
   - Heavy workstation runtimes go in `config/mise/config.personal.toml`; corporate minimal tools in `config.work.toml`; lightweight container UX tools in `config.devcontainer.toml`.

3. **Author portable tasks**:
   - Global tasks in `tasks.toml` should set `dir = "{{cwd}}"` and resolve scripts via `{{vars.dotfiles}}/scripts/<name>.py`.
   - Document any matching shell aliases (`shell/aliases.sh`, `powershell/aliases.ps1`) with trailing `# description` comments so `mise run help` (`mh`) remains complete.

4. **Test activation order**:
   - Ensure `~/.local/bin` and `${DOTFILES_DIR}/bin` remain prepended to `PATH` after `mise activate` so `mise hook-env` cannot shadow dotfiles helper CLIs.

## Verification
- Run `mise tasks ls` and `mise run help`.
- Run `uv run pytest -v tests/test_mise_tasks.py` to verify cross-platform `setup`, `pre-push`, `help`, `init-agent-rules`, `sync-agents`, and `cleanroom` task definitions and alias documentation.
