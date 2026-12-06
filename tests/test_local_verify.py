"""Tests for local confirmation commands (dotfiles-verify & Test-DotfilesSetup) and polish fixes."""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT, find_bash, find_powershell, isolated_bash_env, to_bash_path

BASH_EXE = find_bash()
PWSH = find_powershell()


def _run_bash(
    script: str,
    home_dir: pathlib.Path,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    assert BASH_EXE is not None
    env = isolated_bash_env(home_dir, BASH_EXE)
    if extra_env:
        env.update(extra_env)
    return subprocess.run([BASH_EXE, "-c", script], env=env, capture_output=True, text=True)


@pytest.mark.skipif(BASH_EXE is None, reason="No bash executable available")
def test_dotfiles_verify_passes_after_install_and_fails_when_broken(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)

    # Before install, dotfiles-verify must fail
    before = _run_bash(f'"{repo_bash}/bin/dotfiles-verify" --json', fake_home)
    assert before.returncode != 0
    before_data = json.loads(before.stdout)
    assert before_data["ok"] is False
    assert before_data["failed"] >= 1

    # After install, dotfiles-verify must pass
    inst = _run_bash(f'"{repo_bash}/install.sh" --profile personal --skip-mise --yes', fake_home)
    assert inst.returncode == 0, inst.stderr

    after = _run_bash(
        'source "$HOME/.bashrc" && dotfiles-verify --json',
        fake_home,
    )
    assert after.returncode == 0, after.stderr
    after_data = json.loads(after.stdout)
    assert after_data["ok"] is True
    assert after_data["failed"] == 0

    # Removing managed mise config causes dotfiles-verify to fail
    (fake_home / ".config" / "mise" / "config.toml").unlink()
    broken = _run_bash('source "$HOME/.bashrc" && dotfiles-verify --json', fake_home)
    assert broken.returncode != 0
    broken_data = json.loads(broken.stdout)
    assert broken_data["ok"] is False


@pytest.mark.skipif(BASH_EXE is None, reason="No bash executable available")
def test_prompt_skips_starship_under_dumb_terminal(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)
    inst = _run_bash(f'"{repo_bash}/install.sh" --profile personal --skip-mise --yes', fake_home)
    assert inst.returncode == 0, inst.stderr

    res = _run_bash(
        'source "$HOME/.bashrc" && printf "OK\\n"',
        fake_home,
        extra_env={"TERM": "dumb"},
    )
    assert res.returncode == 0, res.stderr
    assert "starship::print" not in (res.stdout + res.stderr)


@pytest.mark.skipif(
    sys.platform != "win32" or PWSH is None,
    reason="Windows PowerShell tests run on Windows only",
)
def test_powershell_verify_and_mise_function_shadowing(tmp_path: pathlib.Path) -> None:
    assert PWSH is not None
    fake_home = tmp_path / "win_home"
    fake_home.mkdir()
    fake_profile = fake_home / "Documents" / "PowerShell" / "profile.ps1"
    fake_profile.parent.mkdir(parents=True)

    install_script = REPO_ROOT / "install.ps1"
    inst = subprocess.run(
        [
            PWSH,
            "-NoLogo",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            f"& '{install_script}' -ProfileName personal "
            f"-HomeDir '{fake_home}' -ProfilePath '{fake_profile}'",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert inst.returncode == 0, inst.stderr

    env = os.environ.copy()
    env["USERPROFILE"] = str(fake_home)
    env["TERM"] = "dumb"
    for k in (
        "XDG_CONFIG_HOME",
        "XDG_DATA_HOME",
        "DOTFILES_DIR",
        "DOTFILES_PROFILE",
        "DOTFILES_CA_BUNDLE",
        "HTTP_PROXY",
    ):
        env.pop(k, None)

    probe_cmd = (
        f". '{fake_profile}'; "
        "function mise { 'shadowed' }; "
        "$xdgWasSet = [bool]$env:XDG_CONFIG_HOME; "
        "$verify = Test-DotfilesSetup -AsJson -HomeDir $env:USERPROFILE; "
        "Write-Output ('XDG_SET=' + $xdgWasSet); "
        "Write-Output '---VERIFY---'; "
        "Write-Output $verify"
    )
    probe = subprocess.run(
        [PWSH, "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", probe_cmd],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert probe.returncode == 0, probe.stderr
    assert "starship::print" not in (probe.stdout + probe.stderr)
    assert "XDG_SET=False" in probe.stdout

    verify_json = probe.stdout.split("---VERIFY---", 1)[1].strip()
    verify = json.loads(verify_json)
    assert verify["ok"] is True
    assert verify["failed"] == 0
