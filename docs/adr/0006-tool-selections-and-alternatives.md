# ADR 0006: Tool Selections and Evaluated Alternatives

- **Status**: Accepted
- **Date**: 2026-12-10
- **Specs**: [tests/features/shell_and_profiles.feature](../../tests/features/shell_and_profiles.feature), [tests/features/tasks.feature](../../tests/features/tasks.feature)

## Context

`brandon-fox/dotfiles` targets six runtime environments—Linux, macOS, WSL2, devcontainers/Codespaces, Git Bash, and Windows PowerShell (5.1 and 7+)—across personal machines and locked-down corporate workstations. Every tool in the core stack must work without local administrator privileges, without Developer Mode symlinks on Windows, and behind TLS-inspecting corporate proxies, while avoiding bloat.

## Decision

We standardize on a minimal, replaceable tool stack across six layers:

| Layer | Chosen Tooling | Why Selected |
| --- | --- | --- |
| Bootstrap & sync | Idempotent `install.sh` + `install.ps1` with delimited managed blocks (`# >>> brandon-fox/dotfiles >>>`, `<!-- >>> brandon-fox/dotfiles >>> -->`) | Zero third-party dependencies, sub-second install, symlink-free Windows fallback, and preserves pre-existing corporate shell/agent configuration outside managed blocks. |
| Runtime & task runner | `mise` (`config/mise/config*.toml`, `tasks.toml`) | Combines profile-aware toolchain pinning (`MISE_ENV`) and task orchestration (`dir = "{{cwd}}"`) in one static binary across Bash, Zsh, Fish, and PowerShell without shell shims. |
| Script runtime & Python linter | `uv` (PEP 723 `uv run --script`, `--frozen --no-build`) + `ruff` | Single static binary executes stdlib Python tasks identically on Unix and Windows; `--no-build` enforces pre-built wheel supply-chain safety; `ruff` replaces `flake8`, `black`, and `isort` in one tool. |
| Git hygiene & hook delegation | `pre-commit` + SHA-pinned `brandon-fox/repo-template` (`try-repo`) + offline `scripts/check_leaks.py` | Single source of truth for `leak-scan` and `noreply-author` across all repos (see [ADR 0001](0001-layout-and-delegation.md)), with an offline zero-dep guard when `pre-commit` cannot reach GitHub. |
| Prompt & optional enhancers | `starship` (plus pure-shell fallback) and optional `eza`, `bat`, `ripgrep`, `fd`, `jq` | One fast Rust prompt across Bash, Zsh, and PowerShell with `TERM=dumb` agent bypass; interactive enhancers degrade silently when absent. |
| Verification & clean rooms | `pytest` + `behave` (Gherkin BDD) + `shellcheck` + `--network=none` Docker | Single orchestrator tests Python, Bash, Zsh, PowerShell, mise tasks, and network-isolated container clean rooms against executable `.feature` specs. |

## Alternatives Considered and Rejected

1. **Bootstrap & Config Managers (`chezmoi`, GNU `stow`, `yadm`, Nix `home-manager`, Ansible)**
   - **`chezmoi`**: Requires installing `chezmoi` before bootstrapping and introduces Go templates for simple pointer files; rejected under [ADR 0002](0002-zero-dependency-bootstrap-and-overlays.md).
   - **GNU `stow`**: Relies on symlinks (blocked on Windows without admin/Developer Mode) and cannot merge managed sections into corporate-owned `~/.bashrc` or `~/.claude/CLAUDE.md` files.
   - **`yadm`**: Treats `$HOME` as a bare git worktree, risking accidental status noise or secret checkout across unrelated subdirectories.
   - **Nix / `home-manager`**: Requires `/nix` daemon setup (unavailable in locked-down corporate laptops and minimal devcontainers) and does not provide native Windows PowerShell parity.
   - **Ansible**: High Python + Galaxy dependency footprint and slow startup compared with zero-dependency POSIX/PowerShell installers.

2. **Runtime & Task Runners (`asdf`, `just` / `make` / `go-task`, `direnv`)**
   - **`asdf`**: Relies on wrapper shims, omits native Windows PowerShell parity, and does not provide a cross-platform task runner.
   - **`just` / `make` / `go-task`**: Splits task running into a second tool alongside version management; GNU `make` is rarely preinstalled on native Windows.
   - **`direnv`**: Excels on Unix shells but does not integrate natively across Windows PowerShell 5.1/7+.

3. **Python Packaging & Linting (`pipx` + `poetry`/`pdm` + `flake8` + `black` + `isort`)**
   - Replacing four legacy tools with `uv` + `ruff` reduces tool proliferation, speeds up CI checks, and executes `tasks.toml` PEP 723 scripts without pre-creating virtual environments.

4. **Git Hooks (`husky` / `lint-staged`, copied shell hooks)**
   - `husky` requires Node.js in every non-JS repository; copy-pasting bash hook files reintroduces drift and breaks native Windows cmd/PowerShell commits.

5. **Shell Frameworks (`Oh My Zsh`, `Prezto`, `zinit`, `Powerlevel10k`, `Oh My Posh`)**
   - Heavy zsh plugin managers add measurable shell startup latency, fracture Bash/Zsh/PowerShell parity, and frequently corrupt non-interactive or `TERM=dumb` coding-agent sessions.

6. **Separate Test Harnesses Only (`bats-core` + `Pester` without `pytest`/`behave`)**
   - Keeping platform-specific assertions driven by one `pytest` + `behave` suite ensures shared BDD specs ([tests/features/](../../tests/features)) govern Unix and Windows identically in CI.

## Consequences

- Every chosen tool operates in user space (`~/.local/bin`, `~/.config/`), degrades gracefully if absent at shell startup, and can be swapped behind stable `dotfiles-*` wrappers and `tasks.toml` interfaces.
- Windows, macOS, and Linux share one Python stdlib runner contract (`scripts/_dotfiles.py` + `uv run --script`) rather than diverging into duplicated shell logic.

## Kill Criterion

If any selected backbone tool (`mise`, `uv`, `pre-commit`, or `starship`) repeatedly fails to bootstrap or run cleanly under corporate TLS interception on Windows or Unix after pinned updates, swap its wrapper behind `bin/dotfiles-mise-bootstrap`, `tasks.toml`, or `shell/prompt.sh` via a follow-up ADR without changing the user-facing `DOTFILES_PROFILE` or overlay contract.
