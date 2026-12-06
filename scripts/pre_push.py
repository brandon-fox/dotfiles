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
import shutil
import sys
import tempfile
import uuid
from pathlib import Path

from _dotfiles import (
    GATE_HOOKS,
    REPO_TEMPLATE,
    REPO_TEMPLATE_REV,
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


def _pytest_args(platform: str | None = None) -> tuple[str, ...]:
    plat = platform or sys.platform
    if plat == "win32":
        basetemp = Path(tempfile.gettempdir()) / f"pytest-{uuid.uuid4().hex[:8]}"
        return ("pytest", "-q", f"--basetemp={basetemp}")
    return ("pytest", "-q")


def _behave_spec(root: Path) -> tuple[bool, tuple[str, ...]]:
    if (root / "features" / "steps").is_dir():
        return (True, ("behave",))
    if (root / "tests" / "features" / "steps").is_dir():
        return (True, ("behave", "tests/features"))
    return (False, ("behave",))


def _uses_uv(root: Path, pyproject_text: str) -> bool:
    return (
        (root / "uv.lock").is_file()
        or "[tool.uv" in pyproject_text
        or "[dependency-groups]" in pyproject_text
    )


def _run_python_tool(uses_uv: bool, args: tuple[str, ...]) -> int:
    if uses_uv and shutil.which("uv"):
        return run("uv", "run", *args)
    tool = args[0]
    if shutil.which(tool):
        return run(*args)
    return 0


def python_checks(root: Path) -> list[str]:
    pyproject = root / "pyproject.toml"
    if not pyproject.is_file():
        return []
    text = pyproject.read_text(encoding="utf-8")
    uses_uv = _uses_uv(root, text)
    behave_used, behave_args = _behave_spec(root)
    failed = []
    optional = (
        ("ruff", "ruff" in text, ("ruff", "check", ".")),
        ("mypy", "[tool.mypy]" in text or (root / "mypy.ini").is_file(), ("mypy", ".")),
        (
            "pytest",
            (root / "tests").is_dir() or "[tool.pytest" in text,
            _pytest_args(),
        ),
        ("behave", behave_used, behave_args),
    )
    for name, used, args in optional:
        if used and _run_python_tool(uses_uv, args):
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
