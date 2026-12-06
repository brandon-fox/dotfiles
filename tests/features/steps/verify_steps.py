"""Behave step definitions for local setup confirmation scenarios."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys

from behave import then, when

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "tests"))

from conftest import find_bash, isolated_bash_env  # noqa: E402


@when('I run local verification via "{cmd}"')
def step_run_local_verify(context, cmd: str) -> None:
    bash_exe = find_bash()
    assert bash_exe is not None
    env = isolated_bash_env(context.home_dir, bash_exe)
    res = subprocess.run(
        [bash_exe, "-c", f'source "$HOME/.bashrc" && {cmd}'],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    context.verify_res = res
    context.verify_data = json.loads(res.stdout)


@when("the managed mise config is removed")
def step_remove_mise_config(context) -> None:
    (context.home_dir / ".config" / "mise" / "config.toml").unlink()


@then("local verification reports ok true with 0 failures")
def step_verify_ok(context) -> None:
    assert context.verify_res.returncode == 0, context.verify_res.stderr
    assert context.verify_data["ok"] is True
    assert context.verify_data["failed"] == 0


@then("local verification reports ok false")
def step_verify_failed(context) -> None:
    assert context.verify_res.returncode != 0
    assert context.verify_data["ok"] is False
