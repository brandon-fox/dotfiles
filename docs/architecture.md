# Architecture

## Design Principles

1. **Zero-dependency core**: The shell environment and installers run with standard POSIX/Bash utilities on Unix/Git Bash and built-in PowerShell cmdlets on Windows. Tools like `mise`, `starship`, `eza`, and `bat` enhance the shell when present and degrade silently when absent.
2. **Managed block injection**: Rather than overwriting `~/.bashrc`, `~/.bash_profile`, `~/.zshrc`, PowerShell `$PROFILE`, or opt-in agent markdown files, installers manage delimited blocks (`# >>> brandon-fox/dotfiles >>>` for shells, `<!-- >>> brandon-fox/dotfiles >>> -->` for Markdown) so corporate or host-provided configuration outside the block remains intact.
3. **Symlink-free Windows compatibility**: On Windows (both PowerShell and Git Bash), config files and synced skills are copied on install and helper scripts are exposed via `PATH`, avoiding UAC/Developer Mode symlink restrictions.
4. **Public vs. private isolation**: Anything host-specific, secret, or organization-specific lives outside the repository in `~/.config/dotfiles/local.*`, `~/.config/leak-scan/terms.txt` (`LEAK_SCAN_TERMS`), or an external private overlay directory (`DOTFILES_OVERLAY_DIR`).
5. **Single stdlib Python core & minimal base config**: Shared OS/shell/path/profile/overlay resolution lives once in [scripts/_dotfiles.py](../scripts/_dotfiles.py); CLI wrappers (`bin/dotfiles-skills`, PowerShell `Sync-DotfilesAgents`) delegate to `scripts/sync_agents.py` when Python is present with minimal zero-dependency fallbacks otherwise. Base `config/mise/config.toml` pins only universal task/hook tools (`uv`, `pipx:pre-commit`), while profile toolchains live in `config.<profile>.toml` (see [ADR 0007](adr/0007-minimalism-and-yagni-boundaries.md)).
6. **Single-source check delegation**: Shared repo gates (`leak-scan`, `noreply-author`, and canonical `AGENTS.md`) are pinned to `brandon-fox/repo-template` via `scripts/_dotfiles.py` and `.pre-commit-config.yaml`, while `bin/dotfiles-leak-check` provides an offline fallback.
7. **Canonical agent directory with opt-in harnesses**: `install.sh` and `install.ps1` always populate `${XDG_CONFIG_HOME}/agents/` (`AGENTS.md` + `skills/`). Harness directories (`~/.claude`, `~/.gemini`, `~/.codex`) are touched only when explicitly requested via `--agents` / `-Agents`.
8. **One-way work machines**: `work` profiles block pushes to personal public GitHub remotes, and nothing made there is contributed back. Behave scenarios install the work profile over a company-managed home, with a private overlay, and with no network or admin rights (see [ADR 0010](adr/0010-governance-without-clean-rooms.md)).

## Shell Load Order

### Bash / Zsh (`shell/bashrc` / `shell/zshrc`)
1. `shell/env.sh`
   - Sets `XDG_*` defaults and detects `DOTFILES_OS` (`devcontainer`, `wsl`, `gitbash`, `macos`, `linux`).
   - Resolves `DOTFILES_PROFILE` (`$DOTFILES_PROFILE` -> `~/.config/dotfiles/profile` -> auto) and sources `profiles/${DOTFILES_PROFILE}.env`.
   - Sources `~/.config/dotfiles/local.env` (if present; re-applies profile if `local.env` changed `DOTFILES_PROFILE`).
   - Sources `${DOTFILES_OVERLAY_DIR}/env.sh` and resolves `LEAK_SCAN_TERMS`.
   - Prepends `${HOME}/.local/bin` and `${DOTFILES_DIR}/bin` to `PATH`.
2. `shell/corp-tls.sh`
   - Resolves CA bundle (`$DOTFILES_CA_BUNDLE` -> `${DOTFILES_OVERLAY_DIR}/certs/ca-bundle.pem` -> `~/.config/dotfiles/certs/corp-ca-bundle.pem`).
   - Exports standard TLS variables (`SSL_CERT_FILE`, `MISE_EXTRA_CA_CERTS`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`, `NODE_EXTRA_CA_CERTS`, `GIT_SSL_CAINFO`, `PIP_CERT`, `AWS_CA_BUNDLE`, `UV_SYSTEM_CERTS`).
   - Ensures `NO_PROXY` / `no_proxy` include `localhost,127.0.0.1,::1` when proxy variables are active.
3. `shell/mise.sh`
   - Activates `mise` in interactive shells or adds shims to `PATH` in non-interactive shells.
4. Interactive-only layers: `shell/aliases.sh`, `shell/functions.sh`, `shell/prompt.sh`.
5. Private interactive hooks: `${DOTFILES_OVERLAY_DIR}/aliases.sh`, `${DOTFILES_OVERLAY_DIR}/bashrc` (or `zshrc`), and `~/.config/dotfiles/local.sh`.

### Windows PowerShell (`powershell/profile.ps1`)
1. Resolves `DOTFILES_DIR`, `DOTFILES_PROFILE`, and `MISE_ENV`.
2. Loads `~/.config/dotfiles/local.ps1` if present, resolves `DOTFILES_OVERLAY_DIR` and `LEAK_SCAN_TERMS`, and prepends `~/.local/bin` + `$DOTFILES_DIR\bin` to `PATH`.
3. Loads `powershell/corp-tls.ps1`, activates `mise` / `starship` if available (keeping dotfiles bins ahead of `mise` shims), and loads `powershell/helpers.ps1` (`Sync-DotfilesAgents`, `Get-DotfilesStatus`, `Test-DotfilesSetup`) and `powershell/aliases.ps1`.
4. Loads `${DOTFILES_OVERLAY_DIR}\profile.ps1` and `~/.config/dotfiles/local.post.ps1` if present.

## Agent Context & Skills Architecture (`scripts/sync_agents.py`)

1. **Context layers** (composed in order into `${XDG_CONFIG_HOME}/agents/AGENTS.md`):
   - `context/base.md` -> `context/profiles/<profile>.md` (`personal`, `work`, or `devcontainer`) -> `${DOTFILES_OVERLAY_DIR}/context.md` -> `${XDG_CONFIG_HOME}/dotfiles/context.local.md`.
2. **Skill discovery & ownership**:
   - Public `skills/` -> `${DOTFILES_OVERLAY_DIR}/skills/` -> directories listed in `${XDG_CONFIG_HOME}/dotfiles/skills.conf` and `${DOTFILES_OVERLAY_DIR}/skills.conf`.
   - Synced directories track managed entries in `.dotfiles-managed.json` so host-installed or corporate skills remain untouched.
3. **Opt-in harness targets** (`--agents claude,gemini,codex` / `all` / `none`, persisted to `${XDG_CONFIG_HOME}/dotfiles/agents`):
   - `claude`: `~/.claude/CLAUDE.md` + `~/.claude/skills/`
   - `gemini`: `~/.gemini/GEMINI.md` + `~/.gemini/config/skills.json` + `~/.gemini/skills/`
   - `codex`: `~/.codex/AGENTS.md` + `~/.codex/skills/`

## Leak & Push Guards

- **Leak check ([scripts/check_leaks.py](../scripts/check_leaks.py))**: Rejects home paths, secrets, non-noreply emails, internal hosts, and your private terms, from `LEAK_SCAN_TERMS` or else the overlay or user list. An overlay folder set only in `local.env` or `local.ps1` is found only from a shell that loaded the dotfiles. Findings name the rule and the line, never the matched text. A path that does not exist fails the check, and a binary file it cannot read is named.
- **Push guard ([scripts/pre_push.py](../scripts/pre_push.py))**: Blocks pushes to personal public remotes when the profile is `work` or a corporate overlay is active.

## Documentation & Decisions

- [Feature Catalog & Support Matrix](features.md)
- Guides: [Getting Started](guides/getting-started.md), [Corporate Lockdowns & Overlays](guides/corporate-and-cleanroom.md), [Agents & Skills](guides/agents-and-skills.md)
- ADRs: [0001](adr/0001-layout-and-delegation.md), [0002](adr/0002-zero-dependency-bootstrap-and-overlays.md), [0003](adr/0003-corporate-lockdown-and-public-repo-isolation.md), [0004](adr/0004-global-agent-context-and-portable-skills.md), [0005](adr/0005-personal-agent-governance-and-clean-rooms.md), [0006](adr/0006-tool-selections-and-alternatives.md), [0007](adr/0007-minimalism-and-yagni-boundaries.md), [0008](adr/0008-oss-scanners-and-ci-automations.md), [0009](adr/0009-openspec-change-workflow.md), [0010](adr/0010-governance-without-clean-rooms.md), [0011](adr/0011-work-updates-from-releases.md)
