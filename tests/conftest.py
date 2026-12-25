"""Shared helpers for isolated dotfiles tests."""

from __future__ import annotations

import os
import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from _dotfiles import find_bash, find_powershell, to_bash_path  # noqa: E402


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
        "MISE_EXTRA_CA_CERTS",
        "REQUESTS_CA_BUNDLE",
        "CURL_CA_BUNDLE",
        "NODE_EXTRA_CA_CERTS",
        "GIT_SSL_CAINFO",
        "PIP_CERT",
        "AWS_CA_BUNDLE",
        "UV_SYSTEM_CERTS",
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


__all__ = ["REPO_ROOT", "find_bash", "find_powershell", "isolated_bash_env", "to_bash_path"]
