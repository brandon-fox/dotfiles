# dotfiles

> **Status:** Active. Used on Windows at home, and tested on Windows, macOS and Linux in CI.

[![ci](https://github.com/brandon-fox/dotfiles/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/brandon-fox/dotfiles/actions/workflows/ci.yml)
[![security](https://github.com/brandon-fox/dotfiles/actions/workflows/security.yml/badge.svg?branch=main)](https://github.com/brandon-fox/dotfiles/actions/workflows/security.yml)

One command sets up the same shell, git settings, pinned tools and AI-agent rules on Windows, macOS and Linux. It needs no admin rights, and it backs up any edited config it replaces.

Most dotfiles repos are a folder of settings. This one is run like a small production system: decisions are written down, behavior is specified before it is built, and every change is tested on three operating systems.

## Try it

Preview first. A dry run changes nothing.

**Windows PowerShell**

```powershell
git clone https://github.com/brandon-fox/dotfiles.git "$env:USERPROFILE\.dotfiles"
cd "$env:USERPROFILE\.dotfiles"
.\install.ps1 -ProfileName personal -DryRun
.\install.ps1 -ProfileName personal -InstallMise
```

**macOS, Linux or WSL2**

```bash
git clone https://github.com/brandon-fox/dotfiles.git ~/.dotfiles
cd ~/.dotfiles
./install.sh --profile personal --dry-run
./install.sh --profile personal --install-mise
```

Open a new terminal and run `ddoc` (PowerShell) or `dotfiles-doctor` to check the result. Run `dupdate` to update later; a work machine then takes published releases only. [Getting Started](docs/guides/getting-started.md) covers Git Bash, devcontainers, local overrides and removal.

## What you get

| | Feature | What it does |
| --- | --- | --- |
| F1 | Install and update | Re-runnable installers that edit only a marked block in your shell files and back up the configs they replace. On macOS and Linux, `--uninstall` puts them back |
| F2 | Profiles | `personal`, `work` and `devcontainer` each load their own settings and pinned tools |
| F3 | Tasks for any repo | `mise run setup` adds a pre-push check for leaks, author email, lint and tests |
| F4 | Private overlay | Company certificates, proxies and settings live in a folder outside this repo |
| F5 | Agent rules | One `AGENTS.md`, shared with Claude, Gemini and Codex if you opt in |
| F6 | Agent skills | Six reusable skills, checked in CI |
| F7 | Leak and push guards | Scans for secrets, local paths and private terms without printing them, and stops accidental pushes from a work machine |
| F8 | Self-checks | `dotfiles-doctor` and `dotfiles-verify` report what is wrong with an install |

[docs/features.md](docs/features.md) has the guarantees, limits and specs for each one.

## Decisions worth reading

Each record says what was chosen, what was rejected and why. Several name the condition that would reverse them.

| Decision | In short |
| --- | --- |
| [No bootstrap tool](docs/adr/0002-zero-dependency-bootstrap-and-overlays.md) | Plain scripts instead of chezmoi, stow or Nix, because a locked-down machine may not allow them |
| [Public repo, private settings](docs/adr/0003-corporate-lockdown-and-public-repo-isolation.md) | TLS checks are never turned off, and private values never enter git |
| [What stays out](docs/adr/0007-minimalism-and-yagni-boundaries.md) | No editor configs, no shell frameworks, and a tested cap of three base tools |
| [Specs that run](docs/adr/0009-openspec-change-workflow.md) | OpenSpec holds proposals, behave runs the scenarios, and CI fails when their names drift apart |
| [Work follows releases](docs/adr/0011-work-updates-from-releases.md) | A work machine cannot send a fix back, so it only gets versions that passed every test |
| [Which scanners earn a place](docs/adr/0008-oss-scanners-and-ci-automations.md) | Free tools with a direct signal, and a list of the ones turned down |
| [Tools and alternatives](docs/adr/0006-tool-selections-and-alternatives.md) | Why mise, uv and starship over the usual options |

Also recorded: [shared checks live in one repo](docs/adr/0001-layout-and-delegation.md), [one agent folder](docs/adr/0004-global-agent-context-and-portable-skills.md), and [a simulated work machine](docs/adr/0005-personal-agent-governance-and-clean-rooms.md) that was built, then [removed](docs/adr/0010-governance-without-clean-rooms.md) because the workflow it served does not exist.

## How a change ships

1. A proposal with Given/When/Then scenarios goes in [openspec/changes/](openspec/changes/), and I approve it before any code.
2. AI agents do much of the building, tests first. I make the decisions and own the result.
3. CI runs the [scenarios](tests/features) and unit tests on Ubuntu, macOS and Windows, including Windows PowerShell 5.1.
4. CodeQL, Gitleaks, zizmor and dependency review run on the pull request. Every GitHub Action is pinned to a commit, and the mise download is checked against a pinned hash.

## Documentation

- [Feature catalog and platform support](docs/features.md)
- [Architecture and load order](docs/architecture.md)
- [Getting started and daily use](docs/guides/getting-started.md)
- [Work machines and private overlays](docs/guides/corporate-and-cleanroom.md)
- [Agent rules and skills](docs/guides/agents-and-skills.md)

You are welcome to fork this under the [MIT License](LICENSE). Pull requests here are limited to me and my agents; see [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## Independence

This is a personal project by Brandon Fox, built on my own time and equipment. It is not affiliated with, endorsed by, or derived from the work of any employer, current or former, and does not represent their views, products, or practices. Licensed under the MIT License.
