# ADR 0007: Minimalism and YAGNI Boundaries

- **Status**: Accepted
- **Date**: 2026-12-10
- **Specs**: [tests/features/shell_and_profiles.feature](../../tests/features/shell_and_profiles.feature)

## Context

As `brandon-fox/dotfiles` grew to support global agent context, 7 portable skills, hermetic clean rooms, and Windows PowerShell parity alongside Unix shells, duplication and speculative helpers started accumulating:
- Identical OS/path/profile/overlay resolution appeared across `scripts/sync_agents.py`, `scripts/pre_push.py`, `scripts/cleanroom.py`, `bin/dotfiles-skills`, and `powershell/helpers.ps1`.
- Optional interactive CLI tools (`ripgrep`, `fd`, `jq`, `bat`, `fzf`, `starship`, `ruff`) lived inside the global base `config/mise/config.toml`, forcing unnecessary installs into locked-down `work` hosts and duplicating entries from `config.<profile>.toml`.
- Convenience helpers (`dotenv_load`, `up`, `Invoke-PytestIsolated`) duplicated built-in shell aliases or `mise` features without callers or specs.

Applying YAGNI ("You Aren't Gonna Need It") keeps the public repo small, auditable, fast to bootstrap, and easy to verify in clean rooms.

## Decision

1. **Single stdlib Python core (`scripts/_dotfiles.py`)**:
   - Shared path normalization, MSYS drive mapping, OS/shell tool discovery, profile resolution, and private overlay discovery (`local.env` and `local.ps1`) live once in [scripts/_dotfiles.py](../../scripts/_dotfiles.py).
   - `scripts/sync_agents.py`, `scripts/pre_push.py`, `scripts/cleanroom.py`, and `tests/conftest.py` import those helpers directly.
   - `bin/dotfiles-skills` and `Sync-DotfilesAgents` in `powershell/helpers.ps1` delegate to `scripts/sync_agents.py` when Python is available, keeping only compact zero-dependency fallbacks for bare hosts before `mise`/Python are installed.
2. **Minimal base `mise` `[tools]`**:
   - [config/mise/config.toml](../../config/mise/config.toml) pins **only** the universal task and hook backbone (`uv` and `pipx:pre-commit`).
   - Profile-specific runtimes and interactive CLI tools belong solely in `config/mise/config.personal.toml`, `config/mise/config.work.toml`, `config/mise/config.devcontainer.toml`, or untracked `~/.config/mise/mise.local.toml`.
3. **Strict shell function & helper minimalism**:
   - Shell and PowerShell helpers expose only actively used, cross-platform commands (`mkcd`, `pathlist`, `proxy_status`, `proxy_off`, `Get-DotfilesStatus`, `Test-DotfilesSetup`, `Sync-DotfilesAgents`, `Invoke-DotfilesCleanRoom`).
   - Speculative reimplementations (`up`, custom `dotenv_load`, unused ad-hoc wrappers) are removed cleanly in favor of `..`/`...`/`....` aliases and `mise` `[env]`.
4. **Explicit YAGNI Exclusions (Out of Scope)**:
   - No full IDE/editor distributions (Neovim/LazyVim, Doom Emacs, VS Code extension bundles).
   - No GUI/window-manager configs, macOS `defaults write` scripts, or Windows Registry hacks.
   - No Zsh/PowerShell plugin frameworks (`oh-my-zsh`, `zinit`, `oh-my-posh`).
   - No in-repo encrypted secret vaults (`sops`, `git-crypt`, `age`)—confidential data belongs strictly outside the public repo in `DOTFILES_OVERLAY_DIR` or `~/.config/dotfiles/local.*`.
5. **Automated Guardrails**:
   - [tests/test_docs_and_minimalism.py](../../tests/test_docs_and_minimalism.py) asserts the base `config/mise/config.toml` tool count stays `<= 3`, prevents tool duplication between base and `work`/`devcontainer` configs, verifies single-source imports from `_dotfiles`, and validates all relative Markdown links.

## Consequences

- Locked-down `work` and ephemeral `devcontainer` installs pull only the small tool set needed for their role.
- Future platform fixes (such as Windows MSYS path mapping or `local.ps1` overlay lookup) happen in one module instead of four scripts.
- Adding a new dependency, profile tool, or convenience helper requires an active BDD/pytest contract or explicit ADR justification.
