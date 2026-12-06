# dotfiles

Cross-platform developer environment for **Linux**, **macOS**, **WSL2**, **devcontainers**, **Git Bash**, and **Windows PowerShell** — combining zero-dependency bootstrapping, global `mise` tasks delegated to [repo-template](https://github.com/brandon-fox/repo-template), profile-aware toolchains, portable helper CLIs, agent skills, and strict public/corporate isolation.

## Features

- **Zero-dependency bootstrap**: `install.sh` (POSIX/Bash) and `install.ps1` (PowerShell 5.1 / 7+) require no `sudo`, no local admin rights, and no Windows Developer Mode symlinks.
- **Global `mise` tasks**: `setup`, `pre-push`, `help`, and `init-agent-rules` run across repos via `tasks.toml`, delegating `leak-scan`, `noreply-author`, and `AGENTS.md` to pinned commits in [repo-template](https://github.com/brandon-fox/repo-template).
- **Profiles for every context**: `personal`, `work`, and `devcontainer` (`MISE_ENV` + shell behavior).
- **Corporate lockdown ready**:
  - Strictly user-space installs (`~/.local/bin`, `~/.config/`).
  - Automatic corporate CA certificate bundle wiring (`SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`, `NODE_EXTRA_CA_CERTS`, `GIT_SSL_CAINFO`, `PIP_CERT`, `AWS_CA_BUNDLE`, `UV_NATIVE_TLS`) and `NO_PROXY` localhost hygiene.
  - Private overlay & local override architecture (`DOTFILES_OVERLAY_DIR`, `~/.config/dotfiles/local.*`, `LEAK_SCAN_TERMS`) so work identities, internal registries, private terms, and private skills never touch this public repo.
- **Agent skills**: Sanitized public skills under `skills/` with multi-agent manifests (`.antigravity-plugin/`, `.claude-plugin/`, `gemini-extension.json`), plus `dotfiles-skills` to aggregate and sync optional private skill repositories.

## Quickstart

### Linux, macOS, WSL2, or Git Bash
```bash
git clone https://github.com/brandon-fox/dotfiles.git ~/.dotfiles
cd ~/.dotfiles
./install.sh --profile personal
```

### Windows PowerShell (No Admin / No Symlinks Required)
```powershell
git clone https://github.com/brandon-fox/dotfiles.git "$env:USERPROFILE\.dotfiles"
cd "$env:USERPROFILE\.dotfiles"
.\install.ps1 -ProfileName personal
```

### Devcontainers / Codespaces
Configure VS Code / Dev Containers `dotfiles.repository` to `https://github.com/brandon-fox/dotfiles` and `dotfiles.installCommand` to `./install.sh --yes`. When `DEVCONTAINER`, `REMOTE_CONTAINERS`, `CODESPACES`, or `/.dockerenv` is detected, the `devcontainer` profile is selected automatically.

### Corporate / Locked-Down Workstations
```bash
./install.sh --profile work --skip-mise
dotfiles-overlay init ~/src/dotfiles-private-overlay
# Add your corporate CA bundle to ~/src/dotfiles-private-overlay/certs/ca-bundle.pem
# Optionally add private leak-scan terms to ~/src/dotfiles-private-overlay/leak-scan/terms.txt (or ~/.config/leak-scan/terms.txt)
dotfiles-overlay attach ~/src/dotfiles-private-overlay
dotfiles-doctor
```

## Global `mise` Tasks (`tasks.toml`)

| Task | What it does |
| --- | --- |
| `mise run setup` (`mr setup`) | Installs pre-commit/pre-push hooks or a managed `pre-push` hook in the current repo |
| `mise run pre-push` (`mr pre-push`) | Runs `repo-template` `leak-scan` & `noreply-author`, plus `ruff`, `mypy`, `pytest`, and `behave` when configured |
| `mise run help` (`mh`) | Lists `mise` tasks and documents/flags aliases in `shell/aliases.sh` and `powershell/aliases.ps1` |
| `mise run init-agent-rules` | Writes the pinned `AGENTS.md` template into the current repo (`FORCE=1` overwrites) |

## Helper Commands (`bin/` & `powershell/`)

| Command | Purpose |
| --- | --- |
| `dotfiles-doctor [--json] [--strict]` | Inspect OS, active profile, overlay, CA bundle, proxy `NO_PROXY`, `mise`, `git`, and skills |
| `dotfiles-verify [--json] [--strict]` | End-to-end local confirmation checklist across hooks, configs, `mise` tasks, skills, and doctor |
| `dotfiles-overlay <status\|init\|attach>` | Scaffold and attach an external private overlay directory |
| `dotfiles-skills <list\|check\|sync>` | Discover and sync public + configured extra agent skill directories |
| `dotfiles-mise-bootstrap [--dry-run]` | Install `mise` into `~/.local/bin` without `sudo` (proxy/CA aware) |
| `dotfiles-leak-check` | Run the offline public repo leak scanner on tracked/staged files |
| `Get-DotfilesStatus` / `Test-DotfilesSetup` (`dverify`) / `Invoke-PytestIsolated` | PowerShell status, local confirmation checklist, and temp-isolated pytest helpers |

## Repository Layout

```text
.
├── install.sh / install.ps1   # Idempotent zero-dependency bootstrappers
├── tasks.toml                 # Global mise tasks (setup, pre-push, help, init-agent-rules)
├── profiles/                  # personal.env, work.env, devcontainer.env
├── shell/                     # Modular bash & zsh startup (env, corp-tls, mise, aliases, functions, prompt)
├── powershell/                # PowerShell 5.1 & 7+ parity scripts & aliases
├── config/                    # Managed mise, git, and starship configs
├── bin/                       # Portable helper CLIs
├── templates/                 # Private overlay & local override skeletons
├── skills/                    # Public agent skills (SKILL.md)
├── scripts/                   # Mise task runners & CI/pre-commit quality/leak-guard scripts
├── docs/                      # Architecture notes and ADRs
└── tests/                     # pytest + behave BDD test suites
```

## Documentation

- [Architecture & Load Order](docs/architecture.md)
- [ADR 0001: dotfiles delegates checks to repo-template](docs/adr/0001-layout-and-delegation.md)
- [ADR 0002: Zero-Dependency Bootstrap and Private Overlays](docs/adr/0002-zero-dependency-bootstrap-and-overlays.md)
- [ADR 0003: Corporate Lockdown and Public Repo Isolation](docs/adr/0003-corporate-lockdown-and-public-repo-isolation.md)
