---
name: "dotfiles-bootstrap"
description: "Bootstrap and verify the cross-platform dotfiles setup across Linux, macOS, WSL2, devcontainers, Git Bash, and Windows PowerShell."
---

# Dotfiles Bootstrap

Use this skill when setting up a new machine, devcontainer, or locked-down corporate workstation with this repository.

## Steps

1. **Inspect the target environment**:
   - Check OS/shell (`uname -s`, `$MSYSTEM`, `$DEVCONTAINER`, or PowerShell `$PSVersionTable`).
   - Confirm whether `sudo` is unavailable or outbound TLS is intercepted by a corporate proxy.

2. **Run the zero-dependency installer**:
   - Linux / macOS / WSL2 / Git Bash / Devcontainer:
     ```bash
     ./install.sh --profile <personal|work|devcontainer>
     ```
   - Windows PowerShell (no admin or symlinks required):
     ```powershell
     .\install.ps1 -ProfileName <personal|work|devcontainer>
     ```
   - Preview without modifying files first using `--dry-run` / `-DryRun`.

3. **Attach a private overlay (optional, for corporate or private configs)**:
   ```bash
   dotfiles-overlay init ~/src/dotfiles-overlay
   dotfiles-overlay attach ~/src/dotfiles-overlay
   ```

4. **Install `mise` in user-space (optional)**:
   ```bash
   dotfiles-mise-bootstrap --dry-run
   dotfiles-mise-bootstrap
   ```

5. **Verify health**:
   ```bash
   dotfiles-doctor
   dotfiles-doctor --json
   ```
   On Windows PowerShell, also verify `Get-DotfilesStatus`.
