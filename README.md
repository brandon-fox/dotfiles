# dotfiles

Personal mise tasks that run the same pre-push gate on every repo, plus a
`help` task that lists tasks and documented aliases. The checks themselves
live in [repo-template](https://github.com/brandon-fox/repo-template) and are
pinned by commit, so nothing is defined twice. See
[ADR 0001](docs/adr/0001-layout-and-delegation.md).

## Tasks

| Task | What it does |
|---|---|
| `mise run setup` | Installs the pre-commit and pre-push hooks in the current repo. |
| `mise run pre-push` | Runs the leak scan and noreply check, then ruff, mypy, pytest and behave when the repo uses them. |
| `mise run help` | Lists mise tasks and the aliases in `shell/` and `powershell/`. |
| `mise run init-agent-rules` | Writes the pinned AGENTS.md template into the current repo. `FORCE=1` overwrites. |

## Install (Windows PowerShell and WSL, once each)

1. Install [mise](https://mise.jdx.dev/getting-started.html).
2. Clone this repo to `~/dotfiles`.
3. Copy `mise/config.toml` to `~/.config/mise/config.toml` (merge if you already have one).
4. Source the aliases: add `. ~/dotfiles/shell/aliases.sh` to `~/.bashrc`, or
   `. ~/dotfiles/powershell/aliases.ps1` to your PowerShell `$PROFILE`.
5. Create `~/.config/leak-scan/terms.txt` with one private term per line
   (your local username, machine names, anything else that must never reach
   public history). Keep it out of every repo. `LEAK_SCAN_TERMS` can point
   somewhere else.
6. In each repo: `mise run setup`.

## Versions

Global tool versions (uv, pre-commit) live only in `mise/config.toml`.
`pre-push` runs ruff, mypy, pytest and behave only when a repo declares them,
so each repo's own pyproject and lockfile pick the version.

## Updating the pin

`REPO_TEMPLATE_REV` in `scripts/_dotfiles.py` is the repo-template commit the
gate and AGENTS.md template come from. Bump it after repo-template changes.
