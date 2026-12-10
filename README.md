# dotfiles

> **Status:** Active — cross-platform developer environment, global personal agent context, portable skills, and clean-room verification.

Cross-platform developer environment for **Linux**, **macOS**, **WSL2**, **devcontainers**, **Git Bash**, and **Windows PowerShell** — combining zero-dependency bootstrapping, global `mise` tasks delegated to [repo-template](https://github.com/brandon-fox/repo-template), profile-aware toolchains, global personal agent context (`~/.config/agents/`), portable skills (including `grill-me`), hermetic clean-room testing (`dotfiles-cleanroom`), and strict public/corporate isolation.

## Features

- **Zero-dependency bootstrap**: `install.sh` (POSIX/Bash/Zsh) and `install.ps1` (PowerShell 5.1 / 7+) require no `sudo`, no local admin rights, and no Windows Developer Mode symlinks.
- **Global personal agent context (`context/` -> `~/.config/agents/AGENTS.md`)**: Modular context composed from `context/base.md`, `context/profiles/<profile>.md` (`personal`, `work`, `devcontainer`), optional `${DOTFILES_OVERLAY_DIR}/context.md`, and `${XDG_CONFIG_HOME}/dotfiles/context.local.md`, with opt-in non-destructive harness wiring via `--agents claude,gemini,codex` (`-Agents` in PowerShell).
- **Portable 7-skill suite (`skills/`)**:
  - `grill-me`: codebase-first, one-question-at-a-time dependency-tree design interview with recommended defaults.
  - `spec-first-adr`: Gherkin BDD scenarios and ADRs before code.
  - `mise-cross-platform`: profile-aware `mise` toolchains and PEP 723 `uv run --script` tasks.
  - `clean-room-contribute`: hermetic clean-room verification and confidential patch auditing.
  - `dotfiles-bootstrap`, `corp-tls-proxy-debug`, `public-repo-hygiene`.
  - Synchronized to `~/.config/agents/skills/` (plus opted-in harnesses) alongside optional private skills via `dotfiles-agents` / `dotfiles-skills`, with multi-agent plugin manifests (`.antigravity-plugin/`, `.claude-plugin/`, `gemini-extension.json`).
- **Hermetic clean rooms & corporate push guard (`dotfiles-cleanroom`, `pre-push`)**:
  - `dotfiles-cleanroom test` proves personal, simulated confidential corporate (canary terms, CA PEM, `HTTP_PROXY`, private overlay context & skills, zero repo contamination), and First-ADE hygiene suites in a scrubbed process sandbox (`--mode process`) or `--network=none` container (`--mode container`).
  - `dotfiles-cleanroom audit` / `export-patch` scans diffs for confidential `LEAK_SCAN_TERMS`, internal domains (`.corp`, `.internal`, `.intranet`, `.home.arpa`), local home paths, and non-noreply emails without printing matched secrets.
  - `work` profile push guard blocks direct pushes to personal public GitHub remotes when `DOTFILES_PROFILE=work` or a corporate overlay is active.
- **Global & repo `mise` tasks**:
  - Global (`tasks.toml`): `setup`, `pre-push`, `help`, `init-agent-rules`, `sync-agents`, `cleanroom`.
  - Repo-local (`mise.toml`): `lint`, `test`, `bdd`, `cleanroom-ci`.
- **Corporate lockdown ready**:
  - Strictly user-space installs (`~/.local/bin`, `~/.config/`).
  - Automatic corporate CA certificate bundle wiring (`SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`, `NODE_EXTRA_CA_CERTS`, `GIT_SSL_CAINFO`, `PIP_CERT`, `AWS_CA_BUNDLE`, `UV_NATIVE_TLS`) and `NO_PROXY` localhost hygiene.

## Quickstart

### Linux, macOS, WSL2, or Git Bash
```bash
git clone https://github.com/brandon-fox/dotfiles.git ~/.dotfiles
cd ~/.dotfiles
./install.sh --profile personal
# Optionally wire specific local AI harnesses non-destructively:
./install.sh --profile personal --agents claude,gemini,codex
```

### Windows PowerShell (No Admin / No Symlinks Required)
```powershell
git clone https://github.com/brandon-fox/dotfiles.git "$env:USERPROFILE\.dotfiles"
cd "$env:USERPROFILE\.dotfiles"
.\install.ps1 -ProfileName personal
# Optionally wire specific harnesses:
.\install.ps1 -ProfileName personal -Agents claude,gemini,codex
```

### Devcontainers / Codespaces
Configure VS Code / Dev Containers `dotfiles.repository` to `https://github.com/brandon-fox/dotfiles` and `dotfiles.installCommand` to `./install.sh --yes`. When `DEVCONTAINER`, `REMOTE_CONTAINERS`, `CODESPACES`, or `/.dockerenv` is detected, the `devcontainer` profile is selected automatically.

### Corporate / Locked-Down Workstations
```bash
./install.sh --profile work --skip-mise
dotfiles-overlay init ~/src/dotfiles-private-overlay
# Add your corporate CA bundle to ~/src/dotfiles-private-overlay/certs/ca-bundle.pem
# Add confidential context to ~/src/dotfiles-private-overlay/context.md
# Add private terms to ~/src/dotfiles-private-overlay/leak-scan/terms.txt
dotfiles-overlay attach ~/src/dotfiles-private-overlay
dotfiles-agents sync
dotfiles-doctor
```

## Global `mise` Tasks (`tasks.toml`)

| Task | What it does |
| --- | --- |
| `mise run setup` (`mr setup`) | Installs pre-commit/pre-push hooks or a managed `pre-push` hook in the current repo |
| `mise run pre-push` (`mr pre-push`) | Runs work-profile push guard, `repo-template` `leak-scan` & `noreply-author`, plus Python gates |
| `mise run help` (`mh`) | Lists `mise` tasks and documents/flags aliases in `shell/aliases.sh` and `powershell/aliases.ps1` |
| `mise run init-agent-rules` | Writes the pinned `AGENTS.md` template into the current repo (`FORCE=1` overwrites) |
| `mise run sync-agents` | Re-syncs `~/.config/agents/AGENTS.md` and skills (plus opted-in harnesses) |
| `mise run cleanroom` | Runs hermetic clean-room validation or audits sanitized patches (`test`, `audit`, `export-patch`) |

## Helper Commands (`bin/` & `powershell/`)

| Command | Purpose |
| --- | --- |
| `dotfiles-doctor [--json] [--strict]` | Inspect OS, active profile, overlay, CA bundle, `NO_PROXY`, `mise`, `git`, and agent sync status |
| `dotfiles-verify [--json] [--strict]` | End-to-end local confirmation checklist across hooks, configs, agents context, skills, `mise` tasks, and doctor |
| `dotfiles-agents [sync\|status\|list]` | Manage canonical `~/.config/agents/` and opt-in harness wiring (`dagents`) |
| `dotfiles-cleanroom [test\|audit\|export-patch]` | Execute process/`--network=none` container clean rooms and leak/domain audits (`dclean`) |
| `dotfiles-overlay <status\|init\|attach>` | Scaffold and attach an external private overlay directory |
| `dotfiles-skills <list\|check\|sync>` | Discover, strictly validate, and sync public + private agent skill directories |
| `dotfiles-mise-bootstrap [--dry-run]` | Install `mise` into `~/.local/bin` without `sudo` (proxy/CA aware) |
| `dotfiles-leak-check` | Run the offline public repo leak scanner on tracked/staged files |
| `Get-DotfilesStatus` / `Test-DotfilesSetup` / `Sync-DotfilesAgents` / `Invoke-DotfilesCleanRoom` | Windows PowerShell parity functions (`ddoc`, `dverify`, `dagents`, `dclean`) |

## Contributing Policy

Everything here is MIT-licensed open source; anyone may read, fork, and adapt it under the MIT License. Pull requests and direct commits on this repository are restricted to `brandon-fox` and authorized personal agents, authored as `32090240+brandon-fox@users.noreply.github.com`, signed, DCO-signed-off, and verified in clean rooms (see [CONTRIBUTING.md](CONTRIBUTING.md)).

## Documentation

- [Architecture & Load Order](docs/architecture.md)
- [ADR 0001: dotfiles delegates checks to repo-template](docs/adr/0001-layout-and-delegation.md)
- [ADR 0002: Zero-Dependency Bootstrap and Private Overlays](docs/adr/0002-zero-dependency-bootstrap-and-overlays.md)
- [ADR 0003: Corporate Lockdown and Public Repo Isolation](docs/adr/0003-corporate-lockdown-and-public-repo-isolation.md)
- [ADR 0004: Global Personal Agent Context and Portable Skills](docs/adr/0004-global-agent-context-and-portable-skills.md)
- [ADR 0005: Personal-Agent Governance and Hermetic Clean Rooms](docs/adr/0005-personal-agent-governance-and-clean-rooms.md)

## Independence

This is a personal project by Brandon Fox, built on my own time and equipment. It is not affiliated with, endorsed by, or derived from the work of any employer, current or former, and does not represent their views, products, or practices. Licensed under the MIT License; principles at [First-ADE/PRINCIPLES.md](https://github.com/First-ADE/.github/blob/main/PRINCIPLES.md).
