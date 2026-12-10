"""Shared settings and cross-platform helpers for dotfiles scripts and tests."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

DOTFILES = Path(__file__).resolve().parent.parent
VALID_PROFILES = ("personal", "work", "devcontainer")

# The pre-push hooks live in repo-template, published through its
# .pre-commit-hooks.yaml. One definition; this file only pins which commit.
REPO_TEMPLATE = "https://github.com/brandon-fox/repo-template"
REPO_TEMPLATE_REV = "dcf0656620b19e1997b6fb906075cdc1aea02256"
GATE_HOOKS = ("leak-scan", "noreply-author")


def run(*cmd: str, check: bool = False) -> int:
    print("+ " + " ".join(cmd), flush=True)
    code = subprocess.run(list(cmd), check=False).returncode
    if check and code:
        sys.exit(code)
    return code


def output(*cmd: str) -> str:
    return subprocess.run(
        list(cmd), capture_output=True, text=True, encoding="utf-8", check=False
    ).stdout.strip()


def repo_root() -> Path:
    top = output("git", "rev-parse", "--show-toplevel")
    if not top:
        sys.exit("Not inside a git repository. cd into one first.")
    return Path(top)


def pre_commit(*args: str, check: bool = False) -> int:
    """Run pre-commit. Its version is pinned in config/mise/config.toml."""
    if shutil.which("pre-commit"):
        return run("pre-commit", *args, check=check)
    return run("uvx", "pre-commit", *args, check=check)


def find_bash() -> str | None:
    """Return a POSIX/Git Bash executable suitable for Unix dotfiles scripts."""
    if sys.platform == "win32":
        for candidate in (
            r"C:\Program Files\Git\bin\bash.exe",
            r"C:\Program Files\Git\usr\bin\bash.exe",
        ):
            if Path(candidate).is_file():
                return candidate
        git_exe = shutil.which("git")
        if git_exe:
            git_bash = Path(git_exe).resolve().parent.parent / "bin" / "bash.exe"
            if git_bash.is_file():
                return str(git_bash)
        return None
    return shutil.which("bash")


def find_powershell() -> str | None:
    """Return pwsh or Windows PowerShell executable."""
    return shutil.which("pwsh") or shutil.which("powershell")


def win_path_to_msys(raw: str) -> str:
    s = raw.replace("\\", "/")
    if len(s) >= 2 and s[0].isalpha() and s[1] == ":":
        rest = s[2:]
        if not rest.startswith("/"):
            rest = f"/{rest}"
        return f"/{s[0].lower()}{rest}"
    return s


def to_bash_path(path: Path, bash_exe: str | None = None) -> str:
    """Convert a host path into a deterministic MSYS-safe bash path."""
    del bash_exe
    if sys.platform != "win32":
        return str(path)
    return win_path_to_msys(os.path.abspath(os.path.realpath(str(path))))


def resolve_host_path(raw: str) -> Path:
    if sys.platform == "win32" and raw.startswith("/"):
        if len(raw) >= 2 and raw[1].isalpha() and (len(raw) == 2 or raw[2] == "/"):
            drive = raw[1].upper()
            rest = raw[3:] if len(raw) > 2 else ""
            return Path(f"{drive}:/{rest}")
    return Path(raw)


def resolve_home() -> Path:
    if sys.platform == "win32":
        userprofile = os.environ.get("USERPROFILE")
        if userprofile:
            return Path(userprofile)
    home = os.environ.get("HOME")
    if home:
        return resolve_host_path(home)
    userprofile = os.environ.get("USERPROFILE")
    if userprofile:
        return Path(userprofile)
    return Path.home()


def resolve_xdg_config(home_dir: Path | None = None) -> Path:
    raw = os.environ.get("XDG_CONFIG_HOME")
    if raw:
        return resolve_host_path(raw)
    base = home_dir if home_dir is not None else resolve_home()
    return base / ".config"


def resolve_dotfiles_dir(explicit: str | None = None) -> Path:
    if explicit:
        return resolve_host_path(explicit).resolve()
    env_dir = os.environ.get("DOTFILES_DIR")
    if env_dir:
        cand = resolve_host_path(env_dir)
        if cand.is_dir():
            return cand.resolve()
    return DOTFILES.resolve()


def resolve_profile(
    xdg_config: Path,
    explicit: str | None = None,
    *,
    strict: bool = True,
) -> str:
    candidate = (explicit or os.environ.get("DOTFILES_PROFILE") or "").strip()
    if not candidate:
        profile_file = xdg_config / "dotfiles" / "profile"
        if profile_file.is_file():
            candidate = profile_file.read_text(encoding="utf-8", errors="replace").strip()
    if not candidate:
        if any(
            os.environ.get(v) for v in ("REMOTE_CONTAINERS", "CODESPACES", "DEVCONTAINER")
        ) or Path("/.dockerenv").exists():
            candidate = "devcontainer"
        else:
            candidate = "personal"
    if not strict:
        return candidate.lower()
    if candidate not in VALID_PROFILES:
        raise ValueError(f"Invalid profile {candidate!r}; expected one of {VALID_PROFILES}")
    return candidate


def _parse_overlay_assignment(line: str, prefix: str) -> str | None:
    stripped = line.strip()
    if not stripped.startswith(prefix) or "=" not in stripped:
        return None
    lhs, rhs = stripped.split("=", 1)
    if lhs.strip() != prefix:
        return None
    val = rhs.strip().strip("\"'")
    return val or None


def resolve_overlay_dir(xdg_config: Path, explicit: str | None = None) -> Path | None:
    if explicit:
        p = resolve_host_path(explicit)
        return p if p.is_dir() else None
    env_overlay = os.environ.get("DOTFILES_OVERLAY_DIR", "").strip()
    if env_overlay:
        p = resolve_host_path(env_overlay)
        if p.is_dir():
            return p

    local_env = xdg_config / "dotfiles" / "local.env"
    if local_env.is_file():
        for line in local_env.read_text(encoding="utf-8", errors="replace").splitlines():
            stripped = line.strip()
            if stripped.startswith("export "):
                val = _parse_overlay_assignment(stripped[7:], "DOTFILES_OVERLAY_DIR")
                if val:
                    p = resolve_host_path(val)
                    if p.is_dir():
                        return p

    local_ps1 = xdg_config / "dotfiles" / "local.ps1"
    if local_ps1.is_file():
        for line in local_ps1.read_text(encoding="utf-8", errors="replace").splitlines():
            val = _parse_overlay_assignment(line, "$env:DOTFILES_OVERLAY_DIR")
            if val:
                p = resolve_host_path(val)
                if p.is_dir():
                    return p

    default_link = xdg_config / "dotfiles" / "overlay"
    return default_link if default_link.is_dir() else None
