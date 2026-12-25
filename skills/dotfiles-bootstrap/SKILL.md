---
name: "dotfiles-bootstrap"
description: "Bootstrap and verify cross-platform dotfiles, canonical agent context, opt-in agent harnesses, and user-space mise across Unix and Windows."
---

# Dotfiles Bootstrap

Use this skill when setting up a new machine, devcontainer, or locked-down corporate workstation with this repository, or updating canonical agent context (`~/.config/agents/`) and opt-in harness wiring.

## Rules
- **User-space only**: Never require `sudo`, local Windows administrator privileges, or Windows Developer Mode symlinks.
- **Non-destructive wiring**: Existing shell rc files, PowerShell `$PROFILE`, and opt-in agent instruction files (`~/.claude/CLAUDE.md`, `~/.gemini/GEMINI.md`, `~/.codex/AGENTS.md`) are updated solely inside managed delimiter blocks.
- **Zero-dependency fallback**: `install.sh` and `install.ps1` must succeed cleanly even before `mise`, `uv`, or Python are installed.

## Steps

1. **Inspect the target environment**:
   - Check OS/shell (`uname -s`, `$MSYSTEM`, `$DEVCONTAINER`, or PowerShell `$PSVersionTable`).
   - Confirm whether `sudo` is unavailable or outbound TLS is intercepted by a corporate proxy.

2. **Preview and run the zero-dependency installer**:
   - Linux / macOS / WSL2 / Git Bash / Devcontainer:
     ```bash
     ./install.sh --profile <personal|work|devcontainer> [--agents claude,gemini,codex] --dry-run
     ./install.sh --profile <personal|work|devcontainer> [--agents claude,gemini,codex]
     ```
   - Windows PowerShell (no admin or symlinks required):
     ```powershell
     .\install.ps1 -ProfileName <personal|work|devcontainer> [-Agents claude,gemini,codex] -DryRun
     .\install.ps1 -ProfileName <personal|work|devcontainer> [-Agents claude,gemini,codex]
     ```

   - To remove it on Linux or macOS: `./install.sh --uninstall` (preview with `--dry-run`).

3. **Attach a private overlay (optional, for corporate or private configs)**:
   ```bash
   dotfiles-overlay init ~/src/dotfiles-overlay
   dotfiles-overlay attach ~/src/dotfiles-overlay
   dotfiles-agents sync
   ```

4. **Install `mise` in user-space (optional)**:
   ```bash
   dotfiles-mise-bootstrap --dry-run
   dotfiles-mise-bootstrap
   ```
   On Windows, `.\install.ps1 -InstallMise` installs a pinned mise and the profile's tools.

5. **Update an existing machine**: run `dotfiles-update` or `Update-Dotfiles` (`dupdate`).

## Verification
- Run `dotfiles-doctor --json` and `dotfiles-verify --json` (confirm `ok: true`, `errors: 0`, `agents_context_ok: true`, and `skills_count >= 6`).
- Run `dotfiles-agents status --json` to confirm canonical `~/.config/agents/AGENTS.md` and opted-in harness targets.
- On Windows PowerShell, also run `Get-DotfilesStatus -AsJson` and `Test-DotfilesSetup -AsJson`.
