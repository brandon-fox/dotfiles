# Feature Catalog & Scope Definition

This document defines the canonical feature surface (`F1`–`F8`) of `brandon-fox/dotfiles`, how each capability behaves across supported platforms, its primary implementation and specs, and what is explicitly excluded by [ADR 0007](adr/0007-minimalism-and-yagni-boundaries.md).

## Feature Matrix (`F1`–`F8`)

| ID | Feature | Summary & Guarantees | Primary Entrypoints | BDD Spec & ADR |
| --- | --- | --- | --- | --- |
| **F1** | **Zero-Dependency Cross-Platform Bootstrap** | Idempotent installs without `sudo`, admin rights, or Windows Developer Mode symlinks; keeps a backup of every edited config, updates in one command (`dupdate`), restores the original files with `install.sh --uninstall`, and isolates dotfiles logic inside delimited managed blocks. | [install.sh](../install.sh), [install.ps1](../install.ps1) | [dotfiles_lifecycle.feature](../tests/features/dotfiles_lifecycle.feature), [ADR 0002](adr/0002-zero-dependency-bootstrap-and-overlays.md) |
| **F2** | **Profile-Aware Shells & Minimal `mise` Toolchains** | Auto-detects `DOTFILES_OS` (`linux`, `macos`, `wsl`, `gitbash`, `devcontainer`), resolves `personal` / `work` / `devcontainer` via `DOTFILES_PROFILE` & `MISE_ENV`, skips `starship` under `TERM=dumb`, and keeps base `config/mise/config.toml` limited to core task runners. | [shell/env.sh](../shell/env.sh), [powershell/profile.ps1](../powershell/profile.ps1), [config/mise/config.toml](../config/mise/config.toml) | [shell_and_profiles.feature](../tests/features/shell_and_profiles.feature), [ADR 0006](adr/0006-tool-selections-and-alternatives.md), [ADR 0007](adr/0007-minimalism-and-yagni-boundaries.md) |
| **F3** | **Global `mise` Tasks & `repo-template` Delegation** | Six cross-platform PEP 723 `uv run --script` tasks (`setup`, `pre-push`, `help`, `init-agent-rules`, `sync-agents`, `cleanroom`) delegating `leak-scan`, `noreply-author`, and `AGENTS.md` to SHA-pinned `brandon-fox/repo-template` plus four repo dev tasks (`lint`, `test`, `bdd`, `cleanroom-ci`). | [tasks.toml](../tasks.toml), [mise.toml](../mise.toml), [scripts/_dotfiles.py](../scripts/_dotfiles.py) | [tasks.feature](../tests/features/tasks.feature), [ADR 0001](adr/0001-layout-and-delegation.md) |
| **F4** | **Private Overlays & Corporate TLS / Proxy Isolation** | Attaches external private overlays without repo edits, wires corporate CA bundles across 8 TLS variables without disabling certificate verification, and ensures `NO_PROXY` always protects `localhost`, `127.0.0.1`, and `::1`. | [bin/dotfiles-overlay](../bin/dotfiles-overlay), [shell/corp-tls.sh](../shell/corp-tls.sh), [powershell/corp-tls.ps1](../powershell/corp-tls.ps1) | [corporate_overlay.feature](../tests/features/corporate_overlay.feature), [ADR 0003](adr/0003-corporate-lockdown-and-public-repo-isolation.md) |
| **F5** | **Modular Global Agent Context & Opt-In Harnesses** | Layers `context/base.md`, profile rules, overlay `context.md`, and local `context.local.md` into `${XDG_CONFIG_HOME}/agents/AGENTS.md`; wires `~/.claude`, `~/.gemini`, and `~/.codex` only on opt-in `--agents` / `-Agents` without overwriting host instructions or unmanaged skills. | [context/base.md](../context/base.md), [scripts/sync_agents.py](../scripts/sync_agents.py), [bin/dotfiles-agents](../bin/dotfiles-agents) | [agent_context_and_skills.feature](../tests/features/agent_context_and_skills.feature), [ADR 0004](adr/0004-global-agent-context-and-portable-skills.md) |
| **F6** | **Portable Strictly Validated 7-Skill Suite** | Ships `grill-me`, `spec-first-adr`, `mise-cross-platform`, `clean-room-contribute`, `dotfiles-bootstrap`, `corp-tls-proxy-debug`, and `public-repo-hygiene` with multi-harness manifests (`0.2.0`) and strict frontmatter/relative-link checks. | [skills/](../skills), [scripts/check_skills.py](../scripts/check_skills.py), [bin/dotfiles-skills](../bin/dotfiles-skills) | [agent_context_and_skills.feature](../tests/features/agent_context_and_skills.feature), [ADR 0004](adr/0004-global-agent-context-and-portable-skills.md) |
| **F7** | **Hermetic Clean Rooms & Two-Way Leak Prevention** | Scrubbed process and `--network=none` container sandboxes validate personal, simulated confidential corporate (overlay CA/proxy/canary/zero contamination), and hygiene suites; `audit` / `export-patch` scan diffs without printing secrets; `work_push_guard` blocks pushes from `work` to personal public remotes. | [scripts/cleanroom.py](../scripts/cleanroom.py), [scripts/pre_push.py](../scripts/pre_push.py), [scripts/check_leaks.py](../scripts/check_leaks.py) | [clean_room_and_governance.feature](../tests/features/clean_room_and_governance.feature), [ADR 0005](adr/0005-personal-agent-governance-and-clean-rooms.md) |
| **F8** | **Self-Verification & Personal-Agent Governance** | Diagnostics (`dotfiles-doctor`, `dotfiles-verify`, `Get-DotfilesStatus`, `Test-DotfilesSetup`) plus SHA-pinned CI matrix, CodeQL, Gitleaks, `zizmor`, `actionlint`, Dependency Review, OpenSSF Scorecard, `mypy`, `PSScriptAnalyzer`, Dependabot, SonarCloud, First-ADE axioms (`A1`, `A8`, `A9`), and PR gates. | [bin/dotfiles-doctor](../bin/dotfiles-doctor), [bin/dotfiles-verify](../bin/dotfiles-verify), [scripts/check_axioms.py](../scripts/check_axioms.py), [security.yml](../.github/workflows/security.yml), [pr-gate.yml](../.github/workflows/pr-gate.yml) | [local_verify.feature](../tests/features/local_verify.feature), [clean_room_and_governance.feature](../tests/features/clean_room_and_governance.feature), [ADR 0005](adr/0005-personal-agent-governance-and-clean-rooms.md), [ADR 0008](adr/0008-oss-scanners-and-ci-automations.md) |

## Platform & Profile Support Matrix

| Environment | Bootstrap | Supported Shells | Profile Default | Symlink Mode | CI Coverage |
| --- | --- | --- | --- | --- | --- |
| **Linux / WSL2** | `./install.sh` | Bash, Zsh | `personal` | Native symlinks | `ubuntu-latest` (`lint`, `test`, `cleanroom-container`, `security`) |
| **macOS** | `./install.sh` | Zsh, Bash | `personal` | Native symlinks | `macos-latest` (`test`) |
| **Devcontainers / Codespaces** | `./install.sh --yes` | Bash, Zsh | `devcontainer` (auto) | Native symlinks | `cleanroom-container` + auto-detect tests |
| **Git Bash (Windows)** | `./install.sh` | MSYS2 Bash | `personal` | Symlink-free copies (`MSYSTEM`) | `windows-latest` (`test`, `behave`) |
| **Windows PowerShell 5.1 / 7+** | `.\install.ps1` | PowerShell / `pwsh` | `personal` | Symlink-free copies, UTF-8 no-BOM | `windows-latest` (`PSScriptAnalyzer`, `pwsh`, `powershell.exe` 5.1) |

## Change Workflow

New work starts as an OpenSpec change under [openspec/changes/](../openspec/changes/) and is checked by `openspec validate --all --strict`. The `.feature` files above stay the executable truth; [scripts/check_openspec.py](../scripts/check_openspec.py) fails when an OpenSpec scenario has no behave scenario of the same name. See [ADR 0009](adr/0009-openspec-change-workflow.md).

## Explicit Non-Goals (YAGNI)

To keep startup fast and clean-room verification predictable, this repository intentionally excludes (see [ADR 0007](adr/0007-minimalism-and-yagni-boundaries.md)):
- Full editor/IDE configs (Neovim distributions, VS Code extension packs, Emacs configs).
- Window-manager themes, OS defaults/Registry tweaks, or shell plugin managers (`oh-my-zsh`, `zinit`).
- In-repo encrypted secret stores (`sops`, `git-crypt`, `age`)—confidential material belongs solely in an external overlay or `~/.config/dotfiles/local.*`.

## Related Guides

- [Getting Started & Cross-Platform Usage](guides/getting-started.md)
- [Corporate Lockdowns, Overlays & Clean Rooms](guides/corporate-and-cleanroom.md)
- [Global Agent Context & Portable Skills](guides/agents-and-skills.md)
- [Architecture & Load Order](architecture.md)
