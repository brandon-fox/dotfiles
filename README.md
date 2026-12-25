# dotfiles

> **Status:** Active — minimal, cross-platform developer environment, global personal agent context, portable skills, and clean-room verification.

Minimal developer setup for **Linux**, **macOS**, **WSL2**, **devcontainers**, **Git Bash**, and **Windows PowerShell**—built without bootstrap dependencies, admin privileges, or Windows symlinks. See the full [Feature Catalog](docs/features.md) (`F1`–`F8`) and [Architecture](docs/architecture.md).

## Features (`F1`–`F8`)

| Feature | Capability | Details |
| --- | --- | --- |
| **F1 Bootstrap** | Sub-second idempotent `install.sh` / `install.ps1` with delimited managed blocks, a backup of every edited config, one-command updates, and `install.sh --uninstall` | [Getting Started](docs/guides/getting-started.md) |
| **F2 Profiles & Shells** | Auto-detected OS/profile (`personal`, `work`, `devcontainer`) and minimal base `config/mise/config.toml` (`uv`, `pipx:pre-commit`) | [ADR 0007](docs/adr/0007-minimalism-and-yagni-boundaries.md) |
| **F3 Global `mise` Tasks** | 6 PEP 723 `uv run --script` tasks (`setup`, `pre-push`, `help`, `init-agent-rules`, `sync-agents`, `cleanroom`) delegating hooks to `repo-template` | [ADR 0001](docs/adr/0001-layout-and-delegation.md) |
| **F4 Private Overlays & TLS** | External `DOTFILES_OVERLAY_DIR`, automatic 8-var corporate CA wiring, and `NO_PROXY` localhost protection | [Corporate Guide](docs/guides/corporate-and-cleanroom.md) |
| **F5 Agent Context Sync** | Layered `AGENTS.md` in `~/.config/agents/` plus opt-in non-destructive wiring (`--agents claude,gemini,codex`) | [Agents & Skills](docs/guides/agents-and-skills.md) |
| **F6 Portable 7-Skill Suite** | `grill-me`, `spec-first-adr`, `mise-cross-platform`, `clean-room-contribute`, `dotfiles-bootstrap`, `corp-tls-proxy-debug`, `public-repo-hygiene` | [skills/](skills) |
| **F7 Clean Rooms & Push Guard** | Scrubbed process & `--network=none` container sandboxes, `audit` / `export-patch`, and `work` remote push blocks | [ADR 0005](docs/adr/0005-personal-agent-governance-and-clean-rooms.md) |
| **F8 Verify & Governance** | `dotfiles-doctor`, `dotfiles-verify`, `Test-DotfilesSetup`, CodeQL, Gitleaks, `zizmor`, `actionlint`, Scorecard, `mypy`, `PSScriptAnalyzer`, Dependabot, and PR gates | [CONTRIBUTING.md](CONTRIBUTING.md) |

**Minimal by Design (YAGNI)**: No bundled editors/IDEs, no window-manager or OS Registry tweaks, no shell plugin frameworks, and no in-repo secret blobs ([ADR 0007](docs/adr/0007-minimalism-and-yagni-boundaries.md)).

## Quickstart

### Linux, macOS, WSL2, or Git Bash
```bash
git clone https://github.com/brandon-fox/dotfiles.git ~/.dotfiles
cd ~/.dotfiles
./install.sh --profile personal --dry-run   # preview without modifying $HOME
./install.sh --profile personal             # populates ~/.config/agents/ and shells
./install.sh --profile personal --agents claude,gemini,codex  # optional harnesses
```

### Windows PowerShell (No Admin / No Symlinks Required)
```powershell
git clone https://github.com/brandon-fox/dotfiles.git "$env:USERPROFILE\.dotfiles"
cd "$env:USERPROFILE\.dotfiles"
.\install.ps1 -ProfileName personal -InstallMise   # configs, mise, and pinned tools
.\install.ps1 -ProfileName personal -Agents claude,gemini,codex
```

### Stay up to date
Run `dupdate` in any shell (`dotfiles-update` or `Update-Dotfiles`). It fast-forwards `main`, reinstalls, and never discards a config you edited: Windows keeps a backup, and elsewhere, where configs are links into the clone, it stops and tells you if your edit conflicts.

### Devcontainers & Corporate Workstations
- **Devcontainers / Codespaces**: Run `./install.sh --yes`; `DEVCONTAINER`, `REMOTE_CONTAINERS`, `CODESPACES`, or `/.dockerenv` selects the lightweight `devcontainer` profile automatically.
- **Corporate Workstations**: Existing settings win, and `./install.sh --uninstall` puts your files back and names anything left for you to clean up. Preview with `--dry-run`, run `./install.sh --profile work --skip-mise`, scaffold an external overlay (`dotfiles-overlay init <dir>`), add your `certs/ca-bundle.pem`, `context.md`, and `leak-scan/terms.txt`, then run `dotfiles-overlay attach <dir> && dotfiles-agents sync && dotfiles-doctor`. See the [Corporate & Clean-Room Guide](docs/guides/corporate-and-cleanroom.md).
- **Python Setups**: See [Getting Started](docs/guides/getting-started.md) for `uv` and `pip` + `venv` workflows.

## Global `mise` Tasks (`tasks.toml` & `mise.toml`)

| Task | What it does |
| --- | --- |
| `mise run setup` (`mr setup`) | Installs pre-commit/pre-push hooks or a managed `pre-push` hook in the current repo |
| `mise run pre-push` (`mr pre-push`) | Runs work-profile push guard, `repo-template` `leak-scan` & `noreply-author`, plus Python gates |
| `mise run help` (`mh`) | Lists `mise` tasks and documents/flags aliases in [shell/aliases.sh](shell/aliases.sh) and [powershell/aliases.ps1](powershell/aliases.ps1) |
| `mise run init-agent-rules` | Writes the pinned `AGENTS.md` template into the current repo (`FORCE=1` overwrites) |
| `mise run sync-agents` | Re-syncs `~/.config/agents/AGENTS.md` and skills (plus opted-in harnesses) |
| `mise run cleanroom` | Runs hermetic clean-room validation or audits sanitized patches (`test`, `audit`, `export-patch`) |
| `mise run lint` / `test` / `bdd` / `cleanroom-ci` | Repo-local tasks in [mise.toml](mise.toml) for linting, `pytest`, `behave`, and process clean rooms |

## Helper Commands (`bin/` & `powershell/`)

| Command | Purpose |
| --- | --- |
| `dotfiles-doctor [--json] [--strict]` | Inspect OS, active profile, overlay, CA bundle, `NO_PROXY`, `mise`, `git`, and agent sync status |
| `dotfiles-update` | Fast-forward to `main` and reinstall configs, agent context, and pinned tools (`dupdate`) |
| `dotfiles-verify [--json] [--strict]` | End-to-end local confirmation checklist across hooks, configs, agents context, skills, `mise` tasks, and doctor |
| `dotfiles-agents [sync\|status\|list]` | Manage canonical `~/.config/agents/` and opt-in harness wiring (`dagents`) |
| `dotfiles-cleanroom [test\|audit\|export-patch]` | Execute process/`--network=none` container clean rooms and leak/domain audits (`dclean`) |
| `dotfiles-overlay <status\|init\|attach>` | Scaffold and attach an external private overlay directory |
| `dotfiles-skills <list\|check\|sync>` | Discover, strictly validate, and sync public + private agent skill directories |
| `dotfiles-mise-bootstrap [--dry-run]` | Install `mise` into `~/.local/bin` without `sudo` (proxy/CA aware) |
| `dotfiles-leak-check` | Run the offline public repo leak scanner on tracked/staged files |
| `Update-Dotfiles` / `Get-DotfilesStatus` / `Test-DotfilesSetup` / `Sync-DotfilesAgents` / `Invoke-DotfilesCleanRoom` | Windows PowerShell parity functions (`dupdate`, `ddoc`, `dverify`, `dagents`, `dclean`) |

## Guides & Documentation

### Guides & How-Tos
- [Feature Catalog & Support Matrix (`F1`–`F8`)](docs/features.md)
- [Architecture & Load Order](docs/architecture.md)
- [Guide: Getting Started & Daily Workflows](docs/guides/getting-started.md)
- [Guide: Corporate Lockdowns, Overlays & Clean Rooms](docs/guides/corporate-and-cleanroom.md)
- [Guide: Global Agent Context & Portable Skills](docs/guides/agents-and-skills.md)

### Architecture Decision Records (ADRs)
- [ADR 0001: dotfiles delegates checks to repo-template](docs/adr/0001-layout-and-delegation.md)
- [ADR 0002: Zero-Dependency Bootstrap and Private Overlays](docs/adr/0002-zero-dependency-bootstrap-and-overlays.md)
- [ADR 0003: Corporate Lockdown and Public Repo Isolation](docs/adr/0003-corporate-lockdown-and-public-repo-isolation.md)
- [ADR 0004: Global Personal Agent Context and Portable Skills](docs/adr/0004-global-agent-context-and-portable-skills.md)
- [ADR 0005: Personal-Agent Governance and Hermetic Clean Rooms](docs/adr/0005-personal-agent-governance-and-clean-rooms.md)
- [ADR 0006: Tool Selections and Evaluated Alternatives](docs/adr/0006-tool-selections-and-alternatives.md)
- [ADR 0007: Minimalism and YAGNI Boundaries](docs/adr/0007-minimalism-and-yagni-boundaries.md)
- [ADR 0008: Free OSS Scanners and Value-Driven CI Automations](docs/adr/0008-oss-scanners-and-ci-automations.md)
- [ADR 0009: OpenSpec Change Workflow over Executable Behave Specs](docs/adr/0009-openspec-change-workflow.md)

## Contributing Policy

Everything here is MIT-licensed open source; anyone may read, fork, and adapt it under the [MIT License](LICENSE). Pull requests and direct commits on this repository are restricted to `brandon-fox` and authorized personal agents, authored as `32090240+brandon-fox@users.noreply.github.com`, signed, DCO-signed-off, and verified in clean rooms (see [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md)).

## Independence

This is a personal project by Brandon Fox, built on my own time and equipment. It is not affiliated with, endorsed by, or derived from the work of any employer, current or former, and does not represent their views, products, or practices. Licensed under the MIT License; principles at [First-ADE/PRINCIPLES.md](https://github.com/First-ADE/.github/blob/main/PRINCIPLES.md).
