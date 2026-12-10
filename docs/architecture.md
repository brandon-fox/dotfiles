# Architecture

## Design Principles

1. **Zero-dependency core**: The shell environment and installers run with standard POSIX/Bash utilities on Unix/Git Bash and built-in PowerShell cmdlets on Windows. Tools like `mise`, `starship`, `eza`, and `bat` enhance the shell when present and degrade silently when absent.
2. **Managed block injection**: Rather than overwriting `~/.bashrc`, `~/.bash_profile`, `~/.zshrc`, PowerShell `$PROFILE`, or opt-in agent markdown files, installers manage delimited blocks (`# >>> brandon-fox/dotfiles >>>` for shells, `<!-- >>> brandon-fox/dotfiles >>> -->` for Markdown) so corporate or host-provided configuration outside the block remains intact.
3. **Symlink-free Windows compatibility**: On Windows (both PowerShell and Git Bash), config files and synced skills are copied on install and helper scripts are exposed via `PATH`, avoiding UAC/Developer Mode symlink restrictions.
4. **Public vs. private isolation**: Anything host-specific, secret, or organization-specific lives outside the repository in `~/.config/dotfiles/local.*`, `~/.config/leak-scan/terms.txt` (`LEAK_SCAN_TERMS`), or an external private overlay directory (`DOTFILES_OVERLAY_DIR`).
5. **Single-source check delegation**: Shared repo gates (`leak-scan`, `noreply-author`, and canonical `AGENTS.md`) are pinned to `brandon-fox/repo-template` via `scripts/_dotfiles.py` and `.pre-commit-config.yaml`, while `bin/dotfiles-leak-check` provides an offline fallback.
6. **Canonical agent directory with opt-in harnesses**: `install.sh` and `install.ps1` always populate `${XDG_CONFIG_HOME}/agents/` (`AGENTS.md` + `skills/`). Harness directories (`~/.claude`, `~/.gemini`, `~/.codex`) are touched only when explicitly requested via `--agents` / `-Agents`.
7. **Two-way clean-room isolation**: `work` profiles block direct pushes to personal public GitHub remotes, while `dotfiles-cleanroom` verifies sanitized patches and tests both personal and simulated confidential environments in scrubbed process and `--network=none` container sandboxes.

## Shell Load Order

### Bash / Zsh (`shell/bashrc` / `shell/zshrc`)
1. `shell/env.sh`
   - Sets `XDG_*` defaults.
   - Detects `DOTFILES_OS` (`devcontainer`, `wsl`, `gitbash`, `macos`, `linux`).
   - Resolves `DOTFILES_PROFILE` (`$DOTFILES_PROFILE` -> `~/.config/dotfiles/profile` -> auto).
   - Sources `profiles/${DOTFILES_PROFILE}.env`.
   - Sources `~/.config/dotfiles/local.env` (if present; re-applies profile if `local.env` changed `DOTFILES_PROFILE`).
   - Sources `${DOTFILES_OVERLAY_DIR}/env.sh` (if present).
   - Prepends `${HOME}/.local/bin` and `${DOTFILES_DIR}/bin` to `PATH`.
2. `shell/corp-tls.sh`
   - Resolves CA bundle (`$DOTFILES_CA_BUNDLE` -> `${DOTFILES_OVERLAY_DIR}/certs/ca-bundle.pem` -> `~/.config/dotfiles/certs/corp-ca-bundle.pem`).
   - Exports standard TLS variables (`SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`, `NODE_EXTRA_CA_CERTS`, `GIT_SSL_CAINFO`, `PIP_CERT`, `AWS_CA_BUNDLE`, `UV_NATIVE_TLS`).
   - Ensures `NO_PROXY` / `no_proxy` include `localhost,127.0.0.1,::1` when proxy variables are active.
3. `shell/mise.sh`
   - Activates `mise` in interactive shells or adds shims to `PATH` in non-interactive shells.
4. Interactive-only layers: `shell/aliases.sh`, `shell/functions.sh`, `shell/prompt.sh`.
5. Private interactive hooks: `${DOTFILES_OVERLAY_DIR}/aliases.sh`, `${DOTFILES_OVERLAY_DIR}/bashrc` (or `zshrc`), and `~/.config/dotfiles/local.sh`.

### Windows PowerShell (`powershell/profile.ps1`)
1. Resolves `DOTFILES_DIR`, `DOTFILES_PROFILE`, and `MISE_ENV`.
2. Loads `~/.config/dotfiles/local.ps1` if present.
3. Prepends `~/.local/bin` and `$DOTFILES_DIR\bin` to `PATH`.
4. Loads `powershell/corp-tls.ps1`, activates `mise` / `starship` if available, and loads `powershell/helpers.ps1` (`Sync-DotfilesAgents`, `Invoke-DotfilesCleanRoom`, `Get-DotfilesStatus`, `Test-DotfilesSetup`).
5. Loads `${DOTFILES_OVERLAY_DIR}\profile.ps1` and `~/.config/dotfiles/local.post.ps1` if present.

## Agent Context & Skills Architecture (`scripts/sync_agents.py`)

1. **Context layers** (composed in order into `${XDG_CONFIG_HOME}/agents/AGENTS.md`):
   - `context/base.md` (universal engineering standards)
   - `context/profiles/<profile>.md` (`personal`, `work`, or `devcontainer` precedence & boundary rules)
   - `${DOTFILES_OVERLAY_DIR}/context.md` (optional private overlay rules)
   - `${XDG_CONFIG_HOME}/dotfiles/context.local.md` (optional machine-local notes)
2. **Skill discovery**:
   - Public `skills/` -> `${DOTFILES_OVERLAY_DIR}/skills/` -> directories listed in `${XDG_CONFIG_HOME}/dotfiles/skills.conf` and `${DOTFILES_OVERLAY_DIR}/skills.conf`.
   - Synced directories track managed entries in `.dotfiles-managed.json` so host-installed or corporate skills in the same directory are never deleted.
3. **Opt-in harness targets** (`--agents claude,gemini,codex` / `all` / `none`, persisted to `${XDG_CONFIG_HOME}/dotfiles/agents`):
   - `claude`: `~/.claude/CLAUDE.md` + `~/.claude/skills/`
   - `gemini`: `~/.gemini/GEMINI.md` + `~/.gemini/config/skills.json` + `~/.gemini/skills/`
   - `codex`: `~/.codex/AGENTS.md` + `~/.codex/skills/`

## Clean-Room Verification & Governance (`scripts/cleanroom.py`)

- **Process clean room (`--mode process`)**: Stages git-tracked files only and runs personal, simulated confidential corporate (canary term, CA PEM, `HTTP_PROXY`, private overlay context & skills, zero contamination, `work_push_guard`), and First-ADE hygiene suites inside a scrubbed environment.
- **Container clean room (`--mode container`)**: Executes the process clean room inside an unprivileged, read-only rootfs, `--network=none` Docker container.
- **Patch/file auditor (`audit` / `export-patch`)**: Rejects local home paths, secrets, `LEAK_SCAN_TERMS`, internal domain suffixes, and non-noreply emails without echoing matched confidential tokens.
