"""Behave step definitions for the OpenSpec change workflow."""

from __future__ import annotations

import contextlib
import io
import pathlib
import re
import sys
import tomllib

from behave import given, then, when

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_openspec  # noqa: E402

EXACT_VERSION = re.compile(r"^\d+\.\d+\.\d+$")


def _sandbox(context) -> pathlib.Path:
    return pathlib.Path(context._tmpdir.name)


def _write(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@given('a sandbox OpenSpec change with scenario "{name}"')
def step_sandbox_change(context, name: str) -> None:
    spec = _sandbox(context) / "openspec" / "changes" / "demo" / "specs" / "cap" / "spec.md"
    _write(spec, f"#### Scenario: {name}\n- **WHEN** x\n- **THEN** y\n")


@given('a sandbox feature file with scenario "{name}"')
def step_sandbox_feature(context, name: str) -> None:
    feature = _sandbox(context) / "tests" / "features" / "demo.feature"
    _write(feature, f"Feature: demo\n\n  Scenario: {name}\n")


@when("I run the OpenSpec drift check on the sandbox")
def step_run_drift_check(context) -> None:
    err = io.StringIO()
    old_argv = sys.argv
    sys.argv = ["check_openspec.py", str(_sandbox(context))]
    try:
        with contextlib.redirect_stderr(err):
            context.drift_rc = check_openspec.main()
    finally:
        sys.argv = old_argv
    context.drift_err = err.getvalue()


@then('the drift check exits non-zero naming "{name}"')
def step_drift_fails(context, name: str) -> None:
    assert context.drift_rc != 0
    assert name in context.drift_err
    assert "openspec/changes/demo/specs/cap/spec.md" in context.drift_err


@then("the drift check exits zero")
def step_drift_passes(context) -> None:
    assert context.drift_rc == 0, context.drift_err


@when("I read the repo-local mise.toml")
def step_read_mise(context) -> None:
    context.mise = tomllib.loads((REPO_ROOT / "mise.toml").read_text(encoding="utf-8"))


@then("node and the OpenSpec CLI are pinned to exact versions")
def step_exact_pins(context) -> None:
    tools = context.mise["tools"]
    for name in ("node", "npm:@fission-ai/openspec"):
        assert EXACT_VERSION.match(tools[name]), (name, tools[name])


@then("OpenSpec telemetry is disabled")
def step_telemetry_off(context) -> None:
    assert context.mise["env"]["OPENSPEC_TELEMETRY"] == "0"


@then("the lint task runs the drift check and strict OpenSpec validation")
def step_lint_runs_openspec(context) -> None:
    run = context.mise["tasks"]["lint"]["run"]
    assert "uv run python scripts/check_openspec.py" in run
    assert "openspec validate --all --strict" in run
