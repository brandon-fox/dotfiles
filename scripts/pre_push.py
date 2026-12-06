# /// script
# requires-python = ">=3.9"
# ///
"""mise run pre-push: the checks a push must pass, runnable by hand or from the git hook.

1. The gate from repo-template (leak-scan, noreply-author). A repo whose
   pre-commit config already uses them runs its own config; any other repo
   runs them with `pre-commit try-repo` at the pinned commit.
2. When pyproject.toml exists: ruff, then mypy, pytest and behave where the
   repo is set up for them.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from _dotfiles import (
    GATE_HOOKS,
    REPO_TEMPLATE,
    REPO_TEMPLATE_REV,
    RUFF,
    ensure_pre_commit,
    output,
    pre_commit,
    repo_root,
    run,
)


def push_range() -> list[str]:
    if output("git", "rev-parse", "--verify", "-q", "@{upstream}"):
        return ["--from-ref", "@{upstream}", "--to-ref", "HEAD"]
    return ["--all-files"]


def gate(root: Path) -> list[str]:
    ensure_pre_commit()
    rng = push_range()
    failed = []
    config = root / ".pre-commit-config.yaml"
    uses_gate = config.is_file() and "brandon-fox/repo-template" in config.read_text(
        encoding="utf-8"
    )
    if uses_gate:
        if pre_commit("run", "--hook-stage", "pre-push", *rng):
            failed.append("pre-commit (pre-push stage)")
        return failed
    for hook in GATE_HOOKS:
        if pre_commit(
            "try-repo",
            REPO_TEMPLATE,
            hook,
            "--ref",
            REPO_TEMPLATE_REV,
            "--hook-stage",
            "pre-push",
            *rng,
        ):
            failed.append(hook)
    return failed


def python_checks(root: Path) -> list[str]:
    pyproject = root / "pyproject.toml"
    if not pyproject.is_file():
        return []
    text = pyproject.read_text(encoding="utf-8")
    failed = []
    if run("uvx", RUFF, "check", "."):
        failed.append("ruff")
    optional = (
        ("mypy", "[tool.mypy]" in text or (root / "mypy.ini").is_file(), ("mypy", ".")),
        (
            "pytest",
            (root / "tests").is_dir() or "[tool.pytest" in text,
            ("pytest", "-q"),
        ),
        ("behave", (root / "features" / "steps").is_dir(), ("behave",)),
    )
    for name, used, args in optional:
        if used and run("uv", "run", *args):
            failed.append(name)
    return failed


def main() -> int:
    root = repo_root()
    os.chdir(root)
    failed = gate(root) + python_checks(root)
    if failed:
        print("\npre-push: blocked by " + ", ".join(failed))
        return 1
    print("\npre-push: all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
