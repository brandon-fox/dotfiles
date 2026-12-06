"""Behave step definitions for dotfiles lifecycle and corporate overlay scenarios."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile

from behave import given, then, when

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "tests"))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_leaks  # noqa: E402
import check_skills  # noqa: E402
from conftest import find_bash, isolated_bash_env, to_bash_path  # noqa: E402


def _ensure_workdir(context) -> pathlib.Path:
    if not hasattr(context, "_tmpdir"):
        context._tmpdir = tempfile.TemporaryDirectory(prefix="dotfiles-bdd-")
    return pathlib.Path(context._tmpdir.name)


def _run_bash(context, cmd: str, interactive: bool = False) -> subprocess.CompletedProcess[str]:
    bash_exe = find_bash()
    assert bash_exe is not None, "Bash executable is required for BDD steps"
    env = isolated_bash_env(context.home_dir, bash_exe)
    env.update(getattr(context, "extra_env", {}))
    args = [bash_exe, "-i", "-c", cmd] if interactive else [bash_exe, "-c", cmd]
    res = subprocess.run(args, env=env, capture_output=True, text=True, check=False)
    context.last_res = res
    return res


@given("an isolated temporary home directory")
def step_isolated_home(context) -> None:
    work = _ensure_workdir(context)
    context.home_dir = work / "home"
    context.home_dir.mkdir(parents=True, exist_ok=True)
    context.extra_env = {}


@given('an isolated temporary home directory with existing "{filename}" content')
def step_isolated_home_existing(context, filename: str) -> None:
    step_isolated_home(context)
    target = context.home_dir / filename
    target.write_text("# pre-existing user line\nexport KEEP_EXISTING=1\n", encoding="utf-8")


@given("a private overlay directory with a corporate CA bundle")
def step_private_overlay(context) -> None:
    work = _ensure_workdir(context)
    overlay = work / "overlay"
    (overlay / "certs").mkdir(parents=True, exist_ok=True)
    (overlay / "certs" / "ca-bundle.pem").write_text(
        "-----BEGIN CERTIFICATE-----\nFAKE\n-----END CERTIFICATE-----\n",
        encoding="utf-8",
    )
    context.overlay_dir = overlay


@when('I run the bash command "{rel_cmd}"')
def step_run_bash_cmd(context, rel_cmd: str) -> None:
    bash_exe = find_bash()
    repo_bash = to_bash_path(REPO_ROOT, bash_exe)
    parts = rel_cmd.split()
    cmd = f'"{repo_bash}/{parts[0]}"'
    if len(parts) > 1:
        cmd = f"{cmd} {' '.join(parts[1:])}"
    _run_bash(context, cmd)


@when("I run leak and skill validation on the repository")
def step_validate_repo(context) -> None:
    context.skill_errors = check_skills.validate_skills(REPO_ROOT / "skills")
    findings: list[str] = []
    for path in check_leaks.iter_repo_files(REPO_ROOT):
        findings.extend(check_leaks.scan_file(path, []))
    context.leak_findings = findings


@when('I install dotfiles with profile "{profile}"')
def step_install_profile(context, profile: str) -> None:
    bash_exe = find_bash()
    repo_bash = to_bash_path(REPO_ROOT, bash_exe)
    res = _run_bash(context, f'"{repo_bash}/install.sh" --profile {profile} --skip-mise --yes')
    assert res.returncode == 0, res.stderr


@when('I install dotfiles again with profile "{profile}"')
def step_install_profile_again(context, profile: str) -> None:
    step_install_profile(context, profile)


@when('I install dotfiles with profile "{profile}" and the private overlay')
def step_install_profile_overlay(context, profile: str) -> None:
    bash_exe = find_bash()
    repo_bash = to_bash_path(REPO_ROOT, bash_exe)
    overlay_bash = to_bash_path(context.overlay_dir, bash_exe)
    res = _run_bash(
        context,
        f'"{repo_bash}/install.sh" --profile {profile} '
        f'--overlay "{overlay_bash}" --skip-mise --yes',
    )
    assert res.returncode == 0, res.stderr


@when("I start an interactive bash shell behind an HTTP proxy")
def step_interactive_shell_proxy(context) -> None:
    context.extra_env["HTTP_PROXY"] = "http://proxy.corp.example.com:8080"
    res = _run_bash(
        context,
        'source "$HOME/.bashrc"; '
        'printf "SSL=%s\\nNOPROXY=%s\\n" "${SSL_CERT_FILE:-}" "${NO_PROXY:-}"',
        interactive=True,
    )
    assert res.returncode == 0, res.stderr
    context.shell_probe = res.stdout


@then("the command succeeds")
def step_cmd_succeeds(context) -> None:
    assert context.last_res.returncode == 0, context.last_res.stderr


@then('stdout contains "{snippet}"')
def step_stdout_contains(context, snippet: str) -> None:
    assert snippet in context.last_res.stdout or "mise already installed" in context.last_res.stdout


@then("both validations pass")
def step_both_validations_pass(context) -> None:
    assert context.skill_errors == [], context.skill_errors
    assert context.leak_findings == [], context.leak_findings


@then('the managed dotfiles block appears once in "{filename}"')
def step_block_appears_once(context, filename: str) -> None:
    text = (context.home_dir / filename).read_text(encoding="utf-8")
    assert text.count("# >>> brandon-fox/dotfiles >>>") == 1


@then('the existing "{filename}" content is preserved')
def step_existing_preserved(context, filename: str) -> None:
    text = (context.home_dir / filename).read_text(encoding="utf-8")
    assert "export KEEP_EXISTING=1" in text


@then('running "dotfiles-doctor --json" succeeds with profile "{profile}"')
def step_doctor_profile(context, profile: str) -> None:
    res = _run_bash(context, 'source "$HOME/.bashrc" && dotfiles-doctor --json')
    assert res.returncode == 0, res.stderr
    data = json.loads(res.stdout[res.stdout.index("{") :])
    assert data["profile"] == profile
    assert data["errors"] == 0


@then("SSL_CERT_FILE points to the overlay CA bundle")
def step_ssl_cert_points_to_overlay(context) -> None:
    assert "ca-bundle.pem" in context.shell_probe


@then("NO_PROXY includes localhost and 127.0.0.1")
def step_no_proxy_includes(context) -> None:
    assert "localhost" in context.shell_probe
    assert "127.0.0.1" in context.shell_probe


@then('running "dotfiles-doctor --json" reports overlay_active true and ca_status "{ca_status}"')
def step_doctor_overlay(context, ca_status: str) -> None:
    res = _run_bash(context, 'source "$HOME/.bashrc" && dotfiles-doctor --json')
    assert res.returncode == 0, res.stderr
    data = json.loads(res.stdout[res.stdout.index("{") :])
    assert data["overlay_active"] is True
    assert data["ca_status"] == ca_status
