"""Windows PowerShell bootstrap and corp-TLS parity tests."""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT, find_powershell

PWSH = find_powershell()
pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or PWSH is None,
    reason="Windows PowerShell tests run on Windows only",
)


def _run_ps(
    command: str,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    assert PWSH is not None
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [PWSH, "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_powershell_syntax_valid() -> None:
    ps_files = [
        REPO_ROOT / "install.ps1",
        *(REPO_ROOT / "powershell").glob("*.ps1"),
    ]
    for path in ps_files:
        cmd = (
            "$errs = $null; "
            "$parser = [System.Management.Automation.Language.Parser]; "
            f"[void]$parser::ParseFile('{path}', [ref]$null, [ref]$errs); "
            "if ($errs.Count -gt 0) { $errs | ForEach-Object { Write-Error $_.Message }; exit 1 }"
        )
        res = _run_ps(cmd)
        assert res.returncode == 0, f"Parse error in {path}: {res.stderr}"


def test_install_ps1_idempotent_and_profile_loads(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "win_home"
    fake_home.mkdir()
    fake_profile = fake_home / "Documents" / "WindowsPowerShell" / "profile.ps1"
    fake_profile.parent.mkdir(parents=True)
    fake_profile.write_text("# existing user ps line\n$Global:KeepMe = 'ok'\n", encoding="utf-8")

    overlay_dir = tmp_path / "win_overlay"
    (overlay_dir / "certs").mkdir(parents=True)
    ca_file = overlay_dir / "certs" / "ca-bundle.pem"
    ca_file.write_text(
        "-----BEGIN CERTIFICATE-----\nFAKE\n-----END CERTIFICATE-----\n",
        encoding="utf-8",
    )
    (overlay_dir / "profile.ps1").write_text("$env:WIN_OVERLAY_OK = 'yes'\n", encoding="utf-8")

    install_script = REPO_ROOT / "install.ps1"
    install_cmd = (
        f"& '{install_script}' -ProfileName work -Overlay '{overlay_dir}' "
        f"-Agents claude,gemini,codex -HomeDir '{fake_home}' -ProfilePath '{fake_profile}'"
    )
    first = _run_ps(install_cmd)
    assert first.returncode == 0, first.stderr
    second = _run_ps(install_cmd)
    assert second.returncode == 0, second.stderr

    profile_text = fake_profile.read_text(encoding="utf-8")
    assert "$Global:KeepMe = 'ok'" in profile_text
    assert profile_text.count("# >>> brandon-fox/dotfiles >>>") == 1
    assert (fake_home / ".config" / "mise" / "config.toml").is_file()
    assert (fake_home / ".config" / "starship.toml").is_file()
    assert (fake_home / ".config" / "agents" / "AGENTS.md").is_file()
    assert (fake_home / ".config" / "agents" / "skills" / "grill-me" / "SKILL.md").is_file()
    assert (fake_home / ".claude" / "CLAUDE.md").is_file()
    assert (fake_home / ".gemini" / "GEMINI.md").is_file()
    assert (fake_home / ".gemini" / "config" / "skills.json").is_file()
    assert (fake_home / ".codex" / "AGENTS.md").is_file()

    for md_path in (
        fake_home / ".config" / "agents" / "AGENTS.md",
        fake_home / ".claude" / "CLAUDE.md",
        fake_home / ".gemini" / "GEMINI.md",
        fake_home / ".gemini" / "config" / "skills.json",
        fake_home / ".codex" / "AGENTS.md",
    ):
        assert not md_path.read_bytes().startswith(b"\xef\xbb\xbf"), f"Unexpected BOM in {md_path}"

    # Verify generated .gitconfig has no BOM and is readable by git
    git_probe = subprocess.run(
        ["git", "config", "--file", str(fake_home / ".gitconfig"), "--get", "include.path"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert git_probe.returncode == 0, git_probe.stderr
    assert "config/git/config" in git_probe.stdout

    # Load generated profile in isolated child PowerShell session
    clean_env = {"USERPROFILE": str(fake_home), "HTTP_PROXY": "http://proxy.corp.example.com:8080"}
    clear_vars = (
        "XDG_CONFIG_HOME",
        "XDG_DATA_HOME",
        "DOTFILES_DIR",
        "DOTFILES_PROFILE",
        "DOTFILES_OVERLAY_DIR",
        "DOTFILES_CA_BUNDLE",
        "SSL_CERT_FILE",
        "NODE_EXTRA_CA_CERTS",
        "UV_NATIVE_TLS",
        "NO_PROXY",
    )
    for clear_key in clear_vars:
        clean_env[clear_key] = ""

    probe_cmd = (
        f". '{fake_profile}'; "
        "Write-Output ('KEEP=' + $Global:KeepMe); "
        "Write-Output ('OVERLAY=' + $env:WIN_OVERLAY_OK); "
        "Write-Output '---JSON---'; "
        "Get-DotfilesStatus -AsJson"
    )
    probe = _run_ps(probe_cmd, extra_env=clean_env)
    assert probe.returncode == 0, probe.stderr
    assert "KEEP=ok" in probe.stdout
    assert "OVERLAY=yes" in probe.stdout

    json_part = probe.stdout.split("---JSON---", 1)[1].strip()
    status = json.loads(json_part)
    assert status["profile"] == "work"
    assert status["overlayActive"] is True
    assert status["caBundleOk"] is True
    assert status["agentsContextOk"] is True
    assert status["skillsCount"] >= 7
    assert "pipenvPath" in status
    assert "localhost" in status["noProxy"]


def test_install_ps1_dry_run_and_pythonless_agent_sync_fallback(tmp_path: pathlib.Path) -> None:
    dry_home = tmp_path / "dry_home"
    dry_home.mkdir()
    dry_profile = dry_home / "Documents" / "PowerShell" / "profile.ps1"
    install_script = REPO_ROOT / "install.ps1"
    dry = _run_ps(
        f"& '{install_script}' -ProfileName personal -Agents claude "
        f"-DryRun -HomeDir '{dry_home}' -ProfilePath '{dry_profile}'"
    )
    assert dry.returncode == 0, dry.stderr
    assert "[dry-run]" in dry.stdout
    assert list(dry_home.rglob("*")) == []

    # Test native PowerShell fallback when Resolve-DotfilesPython finds no interpreter
    pyless_home = tmp_path / "pyless_home"
    pyless_home.mkdir()
    helpers_ps1 = REPO_ROOT / "powershell" / "helpers.ps1"
    cmd = (
        f". '{helpers_ps1}'; "
        "function Resolve-DotfilesPython { return $null }; "
        "$res = Sync-DotfilesAgents "
        f"-DotfilesDir '{REPO_ROOT}' -HomeDir '{pyless_home}' "
        "-ProfileName work -Agents 'claude,gemini' -AgentsSpecified; "
        "$res | ConvertTo-Json -Depth 4"
    )
    res = _run_ps(cmd, extra_env={"USERPROFILE": str(pyless_home)})
    assert res.returncode == 0, res.stderr
    assert (pyless_home / ".config" / "agents" / "AGENTS.md").is_file()
    assert (pyless_home / ".claude" / "CLAUDE.md").is_file()
    assert (pyless_home / ".gemini" / "config" / "skills.json").is_file()
