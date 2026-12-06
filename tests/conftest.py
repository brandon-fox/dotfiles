"""Shared helpers for isolated dotfiles tests."""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def find_bash() -> str | None:
    """Return a POSIX/Git Bash executable suitable for running Unix dotfiles scripts."""
    if sys.platform == "win32":
        candidates = [
            r"C:\Program Files\Git\bin\bash.exe",
            r"C:\Program Files\Git\usr\bin\bash.exe",
        ]
        for candidate in candidates:
            if pathlib.Path(candidate).is_file():
                return candidate
        git_exe = shutil.which("git")
        if git_exe:
            git_bash = pathlib.Path(git_exe).resolve().parent.parent / "bin" / "bash.exe"
            if git_bash.is_file():
                return str(git_bash)
        return None
    return shutil.which("bash")


def find_powershell() -> str | None:
    """Return pwsh or Windows PowerShell executable."""
    return shutil.which("pwsh") or shutil.which("powershell")


def to_bash_path(path: pathlib.Path, bash_exe: str | None = None) -> str:
    """Convert a host path into a bash-compatible path."""
    if sys.platform != "win32":
        return str(path)
    if bash_exe:
        proc = subprocess.run(
            [bash_exe, "-c", f'cygpath -u "{path}"'],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    s = str(path).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/{s[0].lower()}{s[2:]}"
    return s


def isolated_bash_env(home_dir: pathlib.Path, bash_exe: str | None = None) -> dict[str, str]:
    """Build a clean environment targeting an isolated temporary HOME."""
    env = os.environ.copy()
    bash_home = to_bash_path(home_dir, bash_exe)
    env["HOME"] = bash_home
    env["USERPROFILE"] = str(home_dir)
    env["XDG_CONFIG_HOME"] = f"{bash_home}/.config"
    env["XDG_DATA_HOME"] = f"{bash_home}/.local/share"
    env["XDG_CACHE_HOME"] = f"{bash_home}/.cache"
    env["XDG_STATE_HOME"] = f"{bash_home}/.local/state"
    for var in (
        "DOTFILES_DIR",
        "DOTFILES_OS",
        "DOTFILES_PROFILE",
        "DOTFILES_OVERLAY_DIR",
        "DOTFILES_CA_BUNDLE",
        "MISE_ENV",
        "SSL_CERT_FILE",
        "REQUESTS_CA_BUNDLE",
        "CURL_CA_BUNDLE",
        "NODE_EXTRA_CA_CERTS",
        "GIT_SSL_CAINFO",
        "PIP_CERT",
        "AWS_CA_BUNDLE",
        "UV_NATIVE_TLS",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "http_proxy",
        "https_proxy",
        "NO_PROXY",
        "no_proxy",
        "DEVCONTAINER",
        "REMOTE_CONTAINERS",
        "CODESPACES",
        "LEAK_SCAN_TERMS",
        "__MISE_DIFF",
        "__MISE_ORIG_PATH",
        "__MISE_SESSION",
        "__MISE_WATCH",
        "MISE_SHELL",
    ):
        env.pop(var, None)
    return env
