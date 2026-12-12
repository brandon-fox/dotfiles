# /// script
# requires-python = ">=3.9"
# ///
"""mise run pre-push: the checks a push must pass, runnable by hand or from the git hook.

1. Work profile / corporate overlay push guard blocking direct pushes to personal public remotes.
2. The gate from repo-template (leak-scan, noreply-author). A repo whose
   pre-commit config already uses them runs its own config; any other repo
   runs them with `pre-commit try-repo` at the pinned commit.
3. When pyproject.toml exists: ruff, then mypy, pytest and behave where the
   repo is set up for them.
"""

from __future__ import annotations

import os
import re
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
    resolve_home,
    resolve_overlay_dir,
    resolve_profile,
    resolve_xdg_config,
    run,
)

PERSONAL_PUBLIC_REMOTE_RE = re.compile(
    r"github\.com[:/](?:brandon-fox|First-ADE|vindicta-platform)(?:/|$)",
    re.IGNORECASE,
)


def active_profile() -> str:
    return resolve_profile(resolve_xdg_config(resolve_home()), strict=False)


def has_active_overlay() -> bool:
    return resolve_overlay_dir(resolve_xdg_config(resolve_home())) is not None


def is_personal_public_remote(url: str) -> bool:
    return bool(url and PERSONAL_PUBLIC_REMOTE_RE.search(url.strip()))


def work_push_guard(
    root: Path,
    remote_url: str | None = None,
    *,
    profile: str | None = None,
    overlay_active: bool | None = None,
) -> list[str]:
    url = (
        remote_url
        if remote_url is not None
        else os.environ.get("PRE_COMMIT_REMOTE_URL")
        or output("git", "-C", str(root), "remote", "get-url", "origin")
    )
    if not is_personal_public_remote(url):
        return []

    prof = profile if profile is not None else active_profile()
    ov = overlay_active if overlay_active is not None else has_active_overlay()
    work_flagged = os.environ.get("DOTFILES_WORK_OVERLAY_ACTIVE", "").strip() == "1"

    if prof == "work" or work_flagged or (ov and prof != "personal"):
        print(
            "pre-push: blocked push to personal public remote while DOTFILES_PROFILE=work "
            "or a corporate overlay is active.\n"
            "Sanitize and re-verify changes in a personal clean room via "
            "`dotfiles-cleanroom audit` and `dotfiles-cleanroom test`.",
            file=sys.stderr,
        )
        return ["work-profile-public-push-guard"]
    return []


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


def _uses_pipenv(root: Path) -> bool:
    return (root / "Pipfile").is_file() or (root / "Pipfile.lock").is_file()


def _run_python_tool(
    uses_uv: bool,
    args: tuple[str, ...],
    *,
    uses_pipenv: bool = False,
) -> int:
    if uses_uv and shutil.which("uv"):
        return run("uv", "run", *args)
    if uses_pipenv and shutil.which("pipenv"):
        return run("pipenv", "run", *args)
    tool = args[0]
    if shutil.which(tool):
        return run(*args)
    return 0


def python_checks(root: Path) -> list[str]:
    pyproject = root / "pyproject.toml"
    pipfile = root / "Pipfile"
    pipfile_lock = root / "Pipfile.lock"
    if not pyproject.is_file() and not pipfile.is_file() and not pipfile_lock.is_file():
        return []
    text = pyproject.read_text(encoding="utf-8") if pyproject.is_file() else ""
    pipfile_text = pipfile.read_text(encoding="utf-8") if pipfile.is_file() else ""
    uses_uv = _uses_uv(root, text)
    uses_pipenv = not uses_uv and _uses_pipenv(root)
    behave_used, behave_args = _behave_spec(root)
    failed = []
    optional = (
        ("ruff", "ruff" in text or "ruff" in pipfile_text, ("ruff", "check", ".")),
        (
            "mypy",
            "[tool.mypy]" in text or (root / "mypy.ini").is_file() or "mypy" in pipfile_text,
            ("mypy", "."),
        ),
        (
            "pytest",
            (root / "tests").is_dir() or "[tool.pytest" in text or "pytest" in pipfile_text,
            _pytest_args(),
        ),
        ("behave", behave_used, behave_args),
    )
    for name, used, args in optional:
        if used and _run_python_tool(uses_uv, args, uses_pipenv=uses_pipenv):
            failed.append(name)
    return failed


def main() -> int:
    root = repo_root()
    os.chdir(root)
    failed = work_push_guard(root) + gate(root) + python_checks(root)
    if failed:
        print("\npre-push: blocked by " + ", ".join(failed))
        return 1
    print("\npre-push: all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
