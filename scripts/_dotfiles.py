"""Shared settings and helpers for the dotfiles mise tasks."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

DOTFILES = Path(__file__).resolve().parent.parent

# The pre-push hooks live in repo-template, published through its
# .pre-commit-hooks.yaml. One definition; this file only pins which commit.
REPO_TEMPLATE = "https://github.com/brandon-fox/repo-template"
REPO_TEMPLATE_REV = "28943f1582da92779a9adae844f4678be89bb55b"
GATE_HOOKS = ("leak-scan", "noreply-author")

PRE_COMMIT = "pre-commit==4.7.0"
RUFF = "ruff@0.17.6"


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


def ensure_pre_commit() -> None:
    """Install pre-commit as a uv tool, so installed git hooks keep a stable interpreter."""
    run("uv", "tool", "install", "--quiet", PRE_COMMIT, check=True)


def pre_commit(*args: str, check: bool = False) -> int:
    """Run the pinned pre-commit without relying on the uv tool directory being on PATH."""
    return run("uvx", "--from", PRE_COMMIT, "pre-commit", *args, check=check)
