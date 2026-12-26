# Feature Catalog

What each feature does, what it promises, and where it stops. The linked `.feature` files hold the scenarios that CI runs.

| ID | Feature | Scenarios | Decision |
| --- | --- | --- | --- |
| **F1** | [Install and update](#install-and-update-f1) | [dotfiles_lifecycle](../tests/features/dotfiles_lifecycle.feature), [work_install](../tests/features/work_install.feature) | [ADR 0002](adr/0002-zero-dependency-bootstrap-and-overlays.md), [ADR 0011](adr/0011-work-updates-from-releases.md) |
| **F2** | [Profiles and shells](#profiles-and-shells-f2) | [shell_and_profiles](../tests/features/shell_and_profiles.feature) | [ADR 0006](adr/0006-tool-selections-and-alternatives.md), [ADR 0007](adr/0007-minimalism-and-yagni-boundaries.md) |
| **F3** | [Tasks for any repo](#tasks-for-any-repo-f3) | [tasks](../tests/features/tasks.feature) | [ADR 0001](adr/0001-layout-and-delegation.md) |
| **F4** | [Private overlay and company TLS](#private-overlay-and-company-tls-f4) | [corporate_overlay](../tests/features/corporate_overlay.feature), [work_install](../tests/features/work_install.feature) | [ADR 0003](adr/0003-corporate-lockdown-and-public-repo-isolation.md) |
| **F5** | [Agent rules](#agent-rules-f5) | [agent_context_and_skills](../tests/features/agent_context_and_skills.feature) | [ADR 0004](adr/0004-global-agent-context-and-portable-skills.md) |
| **F6** | [Agent skills](#agent-skills-f6) | [agent_context_and_skills](../tests/features/agent_context_and_skills.feature) | [ADR 0004](adr/0004-global-agent-context-and-portable-skills.md) |
| **F7** | [Leak and push guards](#leak-and-push-guards-f7) | [governance](../tests/features/governance.feature), [work_install](../tests/features/work_install.feature) | [ADR 0010](adr/0010-governance-without-clean-rooms.md) |
| **F8** | [Self-checks and CI](#self-checks-and-ci-f8) | [local_verify](../tests/features/local_verify.feature), [governance](../tests/features/governance.feature) | [ADR 0008](adr/0008-oss-scanners-and-ci-automations.md) |

## Install and update (F1)

[install.sh](../install.sh) and [install.ps1](../install.ps1) set up a machine, and `dupdate` keeps it current.

- **Promises:** needs no admin rights and no package manager. Running it again changes nothing extra. It edits only a marked block in your shell files, and backs up an edited config before replacing it.
- **Work machines:** on the `work` profile, `dupdate` moves only to published releases, and a release needs passing tests.
- **Undo:** `./install.sh --uninstall` puts the original files back, keeps what you added since, and names anything left for you to clean up.
- **Limits:** `--install-mise` does not work in Git Bash, so install mise from PowerShell there. Uninstall is for Linux and macOS; Windows has [manual steps](guides/getting-started.md#8-switching-profiles-or-uninstalling-cleanly). `dupdate` stops without changes if the clone is on another branch or has local commits. Work updates run in Bash or Zsh only, not in PowerShell.

## Profiles and shells (F2)

The `personal`, `work` and `devcontainer` profiles load their own settings and pinned [mise tools](../config/mise). The shell files cover Bash, Zsh, Windows PowerShell 5.1 and PowerShell 7.

- **Promises:** the base config holds only `uv` and `pre-commit`, and a test caps it at three tools. Missing optional tools never break the shell. Containers are detected and get the light profile.
- **Limits:** the `ls` and git shortcuts exist in Bash and Zsh only. In the `personal` and `work` profiles, Python is pinned to a minor version, and `personal` follows the Node LTS line.

## Tasks for any repo (F3)

[tasks.toml](../tasks.toml) adds five `mise run` tasks that work in any git repository: `setup`, `pre-push`, `help`, `init-agent-rules` and `sync-agents`.

- **Promises:** `setup` never overwrites a hook it did not write. The leak and author checks come from one pinned shared repo, so projects do not drift apart.
- **Limits:** a repo is protected only after you run `mise run setup` in it, and the machine needs mise and uv.

## Private overlay and company TLS (F4)

[dotfiles-overlay](../bin/dotfiles-overlay) attaches a private folder that holds company settings, certificates, agent rules and skills.

- **Promises:** overlay content never lands in this clone. One certificate bundle is passed to curl, git, Node, pip, uv and the AWS CLI, and TLS checks are never turned off. Local addresses always bypass the proxy.
- **Limits:** you create and back up the overlay yourself.

## Agent rules (F5)

[sync_agents.py](../scripts/sync_agents.py) builds one `AGENTS.md` from shared rules, the profile, the overlay and local notes.

- **Promises:** Claude, Gemini and Codex folders are touched only when you ask with `--agents`. Your own text in their instruction files is kept.
- **Limits:** the rules guide an agent. They cannot force it to comply.

## Agent skills (F6)

Six skills in [skills/](../skills): `grill-me`, `spec-first-adr`, `mise-cross-platform`, `dotfiles-bootstrap`, `corp-tls-proxy-debug` and `public-repo-hygiene`.

- **Promises:** CI checks every skill's metadata and links. A skill folder of yours with the same name is kept.
- **Limits:** CI checks their format, not how well an agent follows them.

## Leak and push guards (F7)

[check_leaks.py](../scripts/check_leaks.py) looks for home paths, secrets, personal emails, internal hosts and your private terms. A `work` install also refuses pushes to personal public repos.

- **Promises:** a finding names the rule and the line, never the matched text. A path that does not exist fails the check, and a binary file it cannot read is named. On Linux and macOS, git itself refuses the push, with no hook or Python needed.
- **Limits:** the leak check does not read inside binary files such as images and PDFs. The push guard stops accidents, not intent. The [work guide](guides/corporate-and-cleanroom.md) lists what gets past it. On Windows it needs the pre-push hook.

## Self-checks and CI (F8)

`dotfiles-doctor` and `dotfiles-verify` (`ddoc` and `dverify` in PowerShell) report what is wrong with an install.

- **Promises:** every pull request runs the tests on Linux, macOS and Windows, plus CodeQL, Gitleaks, zizmor, actionlint and dependency review. Every GitHub Action is pinned to a commit.
- **Limits:** see the CI column below for what is not tested.

## Platform support

| Environment | Installer | Shells | Config files | Tested in CI |
| --- | --- | --- | --- | --- |
| Windows PowerShell 5.1 and 7 | `install.ps1` | PowerShell | Copied | Yes, including mise and its tools on a clean home |
| Git Bash on Windows | `install.sh` | Bash | Copied | Yes |
| macOS | `install.sh` | Zsh, Bash | Linked | Yes, on Intel. A real work install with its tools also runs on Apple silicon and Intel |
| Linux | `install.sh` | Bash, Zsh | Linked | Yes, on Ubuntu, without installing the tools |
| Devcontainers, Codespaces | `install.sh --yes` | Bash, Zsh | Linked | Profile detection only |
| WSL2 | `install.sh` | Bash, Zsh | Linked | No, only the Ubuntu run |

## Left out on purpose

- Editor and IDE configs.
- Window manager themes, OS settings and registry tweaks.
- Shell plugin managers such as Oh My Zsh.
- Encrypted secrets in the repo. Private values belong in the overlay or `~/.config/dotfiles/local.*`.

[ADR 0007](adr/0007-minimalism-and-yagni-boundaries.md) has the reasons.

## How a feature changes

A change starts as a proposal in [openspec/changes/](../openspec/changes/). The `.feature` files stay the source of truth for behavior, and [check_openspec.py](../scripts/check_openspec.py) fails CI when a proposal's scenario has no match there. [ADR 0009](adr/0009-openspec-change-workflow.md) explains the split.
