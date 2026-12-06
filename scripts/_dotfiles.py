"""Shared settings and helpers for the dotfiles mise tasks."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

DOTFILES = Path(__file__).resolve().parent.parent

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
