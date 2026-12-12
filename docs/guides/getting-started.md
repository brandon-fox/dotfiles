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
| **Install user-space `mise` too** | `./install.sh --profile personal --install-mise` | Downloads `mise` into `~/.local/bin/mise` without `sudo` (`dotfiles-mise-bootstrap --dry-run` previews first). |

Pre-existing unmanaged files at target paths (`~/.config/starship.toml`, `~/.config/mise/config.toml`) are backed up once to `<file>.bak` before first replacement.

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

## 4. Python Tooling Setups (`uv`, `pipenv`, and `pip`)

`brandon-fox/dotfiles` supports all three standard Python workflows cleanly across personal and corporate machines:

| Setup | Install Tool | Project Manifest | Run Commands | Corporate TLS Wiring |
| --- | --- | --- | --- | --- |
| **`uv`** (default for new repos) | Bundled in base [config/mise/config.toml](../../config/mise/config.toml) | `pyproject.toml` + `uv.lock` | `uv sync && uv run pytest` | `UV_NATIVE_TLS=true` + `SSL_CERT_FILE` |
| **`pipenv`** | `pipx:pipenv` in `personal` & `work` `mise` profiles (or `pip install --user pipenv`) | `Pipfile` + `Pipfile.lock` | `pipenv install --dev && pipenv run pytest` | `PIP_CERT` + `REQUESTS_CA_BUNDLE` + `SSL_CERT_FILE` |
| **`pip` + `venv`** | Built into Python 3 (`python -m venv`) | `requirements*.txt` / `pyproject.toml` | `pip install -e ".[dev]"` inside active `.venv` | `PIP_CERT` + `SSL_CERT_FILE` |

`mise run pre-push` ([scripts/pre_push.py](../../scripts/pre_push.py)) auto-detects `uv` (`uv.lock` / `[tool.uv]` / `[dependency-groups]`), `pipenv` (`Pipfile` / `Pipfile.lock`), or plain `pip`/`venv` tools on `PATH` and runs `ruff`, `mypy`, `pytest` (with isolated `--basetemp` on Windows), and `behave`.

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

### `pipenv` Setup
```bash
# Optional: keep .venv inside the project root
export PIPENV_VENV_IN_PROJECT=1
pipenv install --dev
pipenv run pytest -v
```

```powershell
# Windows PowerShell
$env:PIPENV_VENV_IN_PROJECT = "1"
pipenv install --dev
$bt = Join-Path ([System.IO.Path]::GetTempPath()) ("pytest-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
pipenv run pytest -v --basetemp="$bt"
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

## 5. Task Runner Setups (`mise` and `make`)

### `mise` Setup (Recommended Cross-Platform Runner)

Install `mise` in user space during bootstrap (`./install.sh --profile personal --install-mise`, or `dotfiles-mise-bootstrap`), then install your profile toolchain (`uv`, `pipx:pre-commit`, `pipx:pipenv`, `python`, `ruff`, etc.):

```bash
mise install
```

Once `mise` is on `PATH`, global tasks from [tasks.toml](../../tasks.toml) work inside **any** git repository:

- **`mr setup` (`mise run setup`)**: Installs pre-commit/pre-push hooks when `.pre-commit-config.yaml` exists, or writes a managed `.git/hooks/pre-push` delegating to `mise run pre-push` without disturbing foreign hooks.
- **`mr init-agent-rules` (`mise run init-agent-rules`)**: Fetches the canonical `AGENTS.md` template from `brandon-fox/repo-template` into the current repo (leaves custom `AGENTS.md` files untouched unless `FORCE=1`).
- **`mr pre-push` (`mise run pre-push`)**: Runs `work_push_guard`, pinned `repo-template` `leak-scan` & `noreply-author`, and repo-local `ruff` / `mypy` / `pytest` / `behave` checks (using `uv`, `pipenv`, or `pip` venv).
- **`mh` (`mise run help`)**: Lists every global/repo `mise` task and every documented alias in [shell/aliases.sh](../../shell/aliases.sh) and [powershell/aliases.ps1](../../powershell/aliases.ps1).

For contributors working directly on `brandon-fox/dotfiles`, repo-local [mise.toml](../../mise.toml) exposes:

```bash
mise run lint          # ruff, check_skills --strict, check_leaks, check_lf, check_axioms
mise run test          # uv run pytest -v
mise run bdd           # uv run behave tests/features
mise run cleanroom-ci  # process clean room verification
```

### `make` Setup (Companion `Makefile`)

If your team or host standardizes on GNU `make`, install it in user/dev tooling:
- **macOS**: `xcode-select --install` (provides `make` + `git`)
- **Ubuntu / Debian / WSL2**: `sudo apt-get install -y make`
- **Windows**: `winget install GnuWin32.Make` (or use `make` via MSYS2 / Git Bash)

The repository [Makefile](../../Makefile) mirrors bootstrap, verification, and test targets, auto-selecting `uv run`, `pipenv run`, or direct `PATH` commands (pass `RUNNER=""` inside an activated `pip` `.venv`):

```bash
make help
make dry-run PROFILE=personal
make install PROFILE=personal
make doctor
make verify
make lint
make test              # or: make test RUNNER="" inside a plain pip venv
make bdd
make cleanroom
```

## 6. Customize Without Polluting the Public Repo

Keep machine-local overrides strictly outside the cloned repository:
- **Shell environment (Unix/Git Bash)**: `~/.config/dotfiles/local.env` (sourced early) and `~/.config/dotfiles/local.sh` (interactive).
- **PowerShell overrides**: `~/.config/dotfiles/local.ps1` (early) and `~/.config/dotfiles/local.post.ps1` (post-init).
- **Local `mise` tools**: `~/.config/mise/mise.local.toml`.
- **Local git identity & signing key**: `~/.config/git/config.local` (included by [config/git/config](../../config/git/config)).
- **Local agent notes**: `~/.config/dotfiles/context.local.md` (see [context.local.md.example](../../templates/context.local.md.example)).
- **Optional prompt badge & verbose `mise` status**: Set `export DOTFILES_PROMPT_PROFILE=1` in `local.env` (or `$env:DOTFILES_PROMPT_PROFILE = "1"` in `local.ps1`) to show the active profile in your prompt on multi-profile hosts; set `status.show_tools = true` in `~/.config/mise/mise.local.toml` if you want verbose `mise` hook-env output.

## 7. Switching Profiles or Uninstalling Cleanly

- Change profile persistently with `printf 'work\n' > ~/.config/dotfiles/profile` (or unset `DOTFILES_PROFILE` and re-run `install.sh --profile <name>`), then run `dotfiles-agents sync`.
- To remove cleanly: delete the `# >>> brandon-fox/dotfiles >>>` block from your shell RC / `$PROFILE`, remove the `[include]` line from `~/.gitconfig`, remove `~/.config/{dotfiles,mise,git/ignore,starship.toml,agents}` as desired, and restore any `.bak` files.
