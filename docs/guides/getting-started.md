# Guide: Getting Started & Daily Workflows

Follow this guide to preview, install, verify, and customize `brandon-fox/dotfiles` across Linux, macOS, WSL2, devcontainers, Git Bash, and Windows PowerShell.

## 1. Preview Safely Before Touching `$HOME`

Both installers support a zero-mutation dry run:

```bash
git clone https://github.com/brandon-fox/dotfiles.git ~/.dotfiles
cd ~/.dotfiles
./install.sh --profile personal --dry-run
```

```powershell
git clone https://github.com/brandon-fox/dotfiles.git "$env:USERPROFILE\.dotfiles"
cd "$env:USERPROFILE\.dotfiles"
.\install.ps1 -ProfileName personal -DryRun
```

## 2. Install for Your Platform

| Platform | Command | Notes |
| --- | --- | --- |
| **Linux / macOS / WSL2 / Git Bash** | `./install.sh --profile personal` | Injects `# >>> brandon-fox/dotfiles >>>` into `~/.bashrc`, `~/.bash_profile`, `~/.zshrc`; links or copies XDG configs and `${XDG_CONFIG_HOME}/agents/`. |
| **Windows PowerShell 5.1 / 7+** | `.\install.ps1 -ProfileName personal` | Injects managed block into PowerShell `$PROFILE`; copies configs symlink-free with UTF-8 no-BOM encoding. |
| **Devcontainers / Codespaces** | `./install.sh --yes` | Auto-detects `DEVCONTAINER`, `REMOTE_CONTAINERS`, `CODESPACES`, or `/.dockerenv` and selects the lightweight `devcontainer` profile. |
| **Install user-space `mise` too** | `./install.sh --profile personal --install-mise` | Downloads `mise` into `~/.local/bin/mise` without `sudo` (`dotfiles-mise-bootstrap --dry-run` previews first), then installs the profile's pinned tools. On Windows: `.\install.ps1 -ProfileName personal -InstallMise`. |

The installer stops before its first change if a file it must edit is read-only, is a broken link, or holds a damaged dotfiles block. Values already in `~/.gitconfig` win over the ones here, and an existing skill folder with the same name is kept. A personal machine with an older install keeps its old order until you delete the dotfiles `[include]` from `~/.gitconfig` and run the installer again.

Pre-existing unmanaged files at target paths (`~/.config/starship.toml`, `~/.config/mise/config.toml`) are backed up to `<file>.bak`, or `<file>.bak.<timestamp>` when that exists, before replacement. Unedited older versions are not backed up because git already has them. The `work` profile keeps the existing files instead.

## 3. Confirm Your Installation

Open a new shell (or source your profile) and run the bundled checks:

```bash
# Detailed summary (machine-readable with --json, fail on warnings with --strict)
dotfiles-doctor
dotfiles-verify --json
```

```powershell
# PowerShell parity commands (aliases: ddoc, dverify)
Get-DotfilesStatus
Test-DotfilesSetup -Strict
```

## 4. Python Tooling Setups (`uv` and `pip`)

| Setup | Install Tool | Project Manifest | Run Commands | Corporate TLS Wiring |
| --- | --- | --- | --- | --- |
| **`uv`** (default for new repos) | Bundled in base [config/mise/config.toml](../../config/mise/config.toml) | `pyproject.toml` + `uv.lock` | `uv sync && uv run pytest` | `UV_SYSTEM_CERTS=true` + `SSL_CERT_FILE` |
| **`pip` + `venv`** | Built into Python 3 (`python -m venv`) | `requirements*.txt` / `pyproject.toml` | `pip install -e ".[dev]"` inside active `.venv` | `PIP_CERT` + `SSL_CERT_FILE` |

For repos with a `pyproject.toml`, `mise run pre-push` ([scripts/pre_push.py](../../scripts/pre_push.py)) uses `uv run` when the repo uses `uv` (`uv.lock` / `[tool.uv]` / `[dependency-groups]`), otherwise the `ruff`, `mypy`, `pytest`, and `behave` found on `PATH` (for example, inside an activated `.venv`).

### `uv` Setup
```bash
# Unix / macOS / WSL2 / Git Bash
uv sync --dev
uv run pytest -v
```

```powershell
# Windows PowerShell (temp-isolated pytest)
uv sync --dev
$bt = Join-Path ([System.IO.Path]::GetTempPath()) ("pytest-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
uv run pytest -v --basetemp="$bt"
```

### Standard `pip` + `venv` Setup
```bash
# Unix / macOS / WSL2 / Git Bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt  # or: pip install -e ".[dev]"
pytest -v
```

```powershell
# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt  # or: pip install -e ".[dev]"
$bt = Join-Path ([System.IO.Path]::GetTempPath()) ("pytest-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
pytest -v --basetemp="$bt"
```

## 5. Day-to-Day Workflows (`mise` & Aliases)

Once `mise` is on `PATH`, global tasks from [tasks.toml](../../tasks.toml) work inside **any** git repository:

- **`mr setup` (`mise run setup`)**: Installs pre-commit/pre-push hooks when `.pre-commit-config.yaml` exists, or writes a managed `.git/hooks/pre-push` delegating to `mise run pre-push` without disturbing foreign hooks.
- **`mr init-agent-rules` (`mise run init-agent-rules`)**: Fetches the canonical `AGENTS.md` template from `brandon-fox/repo-template` into the current repo (leaves custom `AGENTS.md` files untouched unless `FORCE=1`).
- **`mr pre-push` (`mise run pre-push`)**: Runs `work_push_guard`, pinned `repo-template` `leak-scan` & `noreply-author`, and repo-local `ruff` / `mypy` / `pytest` / `behave` checks.
- **`mh` (`mise run help`)**: Lists every global/repo `mise` task and every documented alias in [shell/aliases.sh](../../shell/aliases.sh) and [powershell/aliases.ps1](../../powershell/aliases.ps1).

For contributors working directly on `brandon-fox/dotfiles`, repo-local [mise.toml](../../mise.toml) exposes:

```bash
mise run lint          # ruff, check_skills --strict, check_leaks, check_lf, check_axioms
mise run test          # uv run pytest -v
mise run bdd           # uv run behave tests/features
mise run cleanroom-ci  # process clean room verification
```

## 6. Customize Without Polluting the Public Repo

Keep machine-local overrides strictly outside the cloned repository:
- **Shell environment (Unix/Git Bash)**: `~/.config/dotfiles/local.env` (sourced early) and `~/.config/dotfiles/local.sh` (interactive).
- **PowerShell overrides**: `~/.config/dotfiles/local.ps1` (early) and `~/.config/dotfiles/local.post.ps1` (post-init).
- **Local `mise` tools**: `~/.config/mise/mise.local.toml`. `mise use -g` writes to the managed `config.toml` instead, so on Windows an update moves that edit to a backup. On Linux and macOS that file is a link into the clone, so `dupdate` stops if the edit conflicts with an update.
- **Local git identity & signing key**: `~/.config/git/config.local` (loaded last, so it wins).
- **Local agent notes**: `~/.config/dotfiles/context.local.md` (see [context.local.md.example](../../templates/context.local.md.example)).
- **Optional prompt badge & verbose `mise` status**: Set `export DOTFILES_PROMPT_PROFILE=1` in `local.env` (or `$env:DOTFILES_PROMPT_PROFILE = "1"` in `local.ps1`) to show the active profile in your prompt on multi-profile hosts; set `status.show_tools = true` in `~/.config/mise/mise.local.toml` if you want verbose `mise` hook-env output.

## 7. Updating

Run `dupdate`. It stops without changing anything if the clone is not on `main` or has local commits. `dotfiles-doctor` and `ddoc` show how many commits you are behind.

## 8. Switching Profiles or Uninstalling Cleanly

- Change profile with `./install.sh --profile <name>` or `.\install.ps1 -ProfileName <name>`, and unset `DOTFILES_PROFILE` if you set it. Editing the saved profile by hand skips the work profile's git settings and push refusal.
- To remove dotfiles on Linux or macOS: run `./install.sh --uninstall` (add `--dry-run` to preview). It removes only what the installer added, restores replaced files, and keeps anything you added since. mise and its tools stay; `mise implode` removes them.
- Installs made before `--uninstall` existed have no record of the original files. The managed blocks and links are still removed; restore any `.bak` files by hand.
- On Windows, by hand: delete the `# >>> brandon-fox/dotfiles >>>` block from `$PROFILE`, remove each `[include]` in `~/.gitconfig` whose path is in this repo (leave the rest), remove `~/.config/{dotfiles,mise,git/ignore,starship.toml,agents}` as desired, and restore any `.bak` files.
