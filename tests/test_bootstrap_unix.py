"""Unix / Git Bash bootstrap, overlay, corp-TLS, and helper CLI tests."""

from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT, find_bash, isolated_bash_env, to_bash_path

BASH_EXE = find_bash()
pytestmark = pytest.mark.skipif(BASH_EXE is None, reason="No bash executable available")


def _run_bash(
    script: str,
    home_dir: pathlib.Path,
    extra_env: dict[str, str] | None = None,
    interactive: bool = False,
) -> subprocess.CompletedProcess[str]:
    assert BASH_EXE is not None
    env = isolated_bash_env(home_dir, BASH_EXE)
    if extra_env:
        env.update(extra_env)
    args = [BASH_EXE, "-i", "-c", script] if interactive else [BASH_EXE, "-c", script]
    return subprocess.run(args, env=env, capture_output=True, text=True, check=False)


def test_bash_syntax_valid(tmp_path: pathlib.Path) -> None:
    scripts = [
        REPO_ROOT / "install.sh",
        *(REPO_ROOT / "shell").iterdir(),
        *(REPO_ROOT / "bin").iterdir(),
        REPO_ROOT / "scripts" / "check_authors.sh",
    ]
    for path in scripts:
        if not path.is_file():
            continue
        bash_p = to_bash_path(path, BASH_EXE)
        res = _run_bash(f'bash -n "{bash_p}"', tmp_path)
        assert res.returncode == 0, f"bash -n failed for {path}: {res.stderr}"


def test_install_sh_idempotent_and_preserves_existing_rc(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    existing_bashrc = fake_home / ".bashrc"
    existing_bashrc.write_text(
        "# existing corporate setting\nexport CORP_MARKER=keep_me\n",
        encoding="utf-8",
    )
    existing_gitconfig = fake_home / ".gitconfig"
    existing_gitconfig.write_text("[user]\n\tname = Test User\n", encoding="utf-8")

    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)
    cmd = f'"{repo_bash}/install.sh" --profile work --skip-mise --yes'

    first = _run_bash(cmd, fake_home)
    assert first.returncode == 0, first.stderr
    second = _run_bash(cmd, fake_home)
    assert second.returncode == 0, second.stderr

    bashrc_text = existing_bashrc.read_text(encoding="utf-8")
    assert "export CORP_MARKER=keep_me" in bashrc_text
    assert bashrc_text.count("# >>> brandon-fox/dotfiles >>>") == 1
    assert bashrc_text.count("# <<< brandon-fox/dotfiles <<<") == 1

    gitconfig_text = existing_gitconfig.read_text(encoding="utf-8")
    assert "name = Test User" in gitconfig_text
    assert gitconfig_text.count('/config/git/defaults"') == 1

    profile_val = (fake_home / ".config" / "dotfiles" / "profile").read_text(encoding="utf-8")
    assert profile_val.strip() == "work"
    assert (fake_home / ".config" / "mise" / "config.toml").is_file()
    assert (fake_home / ".config" / "starship.toml").is_file()


def test_interactive_shell_overlay_corp_tls_and_doctor(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    overlay_dir = tmp_path / "private_overlay"
    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)
    overlay_bash = to_bash_path(overlay_dir, BASH_EXE)

    # Initialize private overlay and add custom CA cert + env + alias
    init_res = _run_bash(
        f'"{repo_bash}/bin/dotfiles-overlay" init "{overlay_bash}"',
        fake_home,
    )
    assert init_res.returncode == 0, init_res.stderr

    ca_file = overlay_dir / "certs" / "ca-bundle.pem"
    ca_file.write_text(
        "-----BEGIN CERTIFICATE-----\nFAKE\n-----END CERTIFICATE-----\n",
        encoding="utf-8",
    )
    (overlay_dir / "env.sh").write_text('export CORP_OVERLAY_LOADED="yes"\n', encoding="utf-8")
    (overlay_dir / "aliases.sh").write_text("alias corp_ping='echo pong'\n", encoding="utf-8")

    # Install dotfiles with work profile and attach overlay
    install_res = _run_bash(
        f'"{repo_bash}/install.sh" --profile work --overlay "{overlay_bash}" --skip-mise --yes',
        fake_home,
    )
    assert install_res.returncode == 0, install_res.stderr

    # Source ~/.bashrc in interactive shell with HTTP_PROXY set
    probe = (
        'source "$HOME/.bashrc"; '
        'printf "PROFILE=%s\\n" "$DOTFILES_PROFILE"; '
        'printf "MISE_ENV=%s\\n" "$MISE_ENV"; '
        'printf "OVERLAY=%s\\n" "${CORP_OVERLAY_LOADED:-no}"; '
        'printf "SSL=%s\\n" "${SSL_CERT_FILE:-}"; '
        'printf "NODE=%s\\n" "${NODE_EXTRA_CA_CERTS:-}"; '
        'printf "UV=%s\\n" "${UV_SYSTEM_CERTS:-}"; '
        'printf "NOPROXY=%s\\n" "${NO_PROXY:-}"; '
        'corp_ping; '
        'dotfiles-doctor --json'
    )
    res = _run_bash(
        probe,
        fake_home,
        extra_env={"HTTP_PROXY": "http://proxy.corp.example.com:8080"},
        interactive=True,
    )
    assert res.returncode == 0, res.stderr

    out = res.stdout
    assert "PROFILE=work" in out
    assert "MISE_ENV=work" in out
    assert "OVERLAY=yes" in out
    assert "ca-bundle.pem" in out
    assert "UV=true" in out
    assert "localhost" in out and "127.0.0.1" in out and "::1" in out
    assert "pong" in out

    # Parse trailing JSON from dotfiles-doctor --json
    json_start = out.index("{")
    doctor = json.loads(out[json_start:])
    assert doctor["profile"] == "work"
    assert doctor["overlay_active"] is True
    assert doctor["ca_status"] == "ok"
    assert doctor["no_proxy_ok"] is True
    assert doctor["agents_context_ok"] is True
    assert doctor["skills_count"] >= 6
    assert doctor["errors"] == 0


def test_install_sh_opt_in_agents_non_destructive(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    (fake_home / ".claude").mkdir(parents=True)
    (fake_home / ".claude" / "CLAUDE.md").write_text("# Corp rule\nKeep me.\n", encoding="utf-8")
    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)

    install_cmd = (
        f'"{repo_bash}/install.sh" --profile personal '
        "--agents claude,gemini,codex --skip-mise --yes"
    )
    first = _run_bash(install_cmd, fake_home)
    assert first.returncode == 0, first.stderr
    second = _run_bash(install_cmd, fake_home)
    assert second.returncode == 0, second.stderr

    claude_text = (fake_home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
    assert "Keep me." in claude_text
    assert claude_text.count("<!-- >>> brandon-fox/dotfiles >>> -->") == 1
    assert (fake_home / ".gemini" / "GEMINI.md").is_file()
    assert (fake_home / ".gemini" / "config" / "skills.json").is_file()
    assert (fake_home / ".codex" / "AGENTS.md").is_file()


def test_devcontainer_auto_detection(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)

    res = _run_bash(
        f'"{repo_bash}/install.sh" --skip-mise --yes && '
        'source "$HOME/.bashrc" && printf "%s\\n" "$DOTFILES_PROFILE"',
        fake_home,
        extra_env={"DEVCONTAINER": "1"},
    )
    assert res.returncode == 0, res.stderr
    assert res.stdout.strip().splitlines()[-1] == "devcontainer"


def test_skills_discovery_and_sync(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    (fake_home / ".config" / "dotfiles").mkdir(parents=True)
    extra_skills = tmp_path / "extra_skills"
    (extra_skills / "custom-skill").mkdir(parents=True)
    (extra_skills / "custom-skill" / "SKILL.md").write_text(
        '---\nname: "custom-skill"\ndescription: "Custom test skill"\n---\n',
        encoding="utf-8",
    )

    extra_bash = to_bash_path(extra_skills, BASH_EXE)
    skills_conf = fake_home / ".config" / "dotfiles" / "skills.conf"
    skills_conf.write_text(f"{extra_bash}\n", encoding="utf-8")

    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)
    sync_target = tmp_path / "synced_skills"
    sync_bash = to_bash_path(sync_target, BASH_EXE)

    list_res = _run_bash(f'"{repo_bash}/bin/dotfiles-skills" list', fake_home)
    assert list_res.returncode == 0, list_res.stderr
    assert "dotfiles-bootstrap" in list_res.stdout
    assert "custom-skill" in list_res.stdout

    sync_res = _run_bash(
        f'"{repo_bash}/bin/dotfiles-skills" sync --target "{sync_bash}"',
        fake_home,
    )
    assert sync_res.returncode == 0, sync_res.stderr
    assert (sync_target / "dotfiles-bootstrap" / "SKILL.md").is_file()
    assert (sync_target / "custom-skill" / "SKILL.md").is_file()


def test_mise_bootstrap_dry_run(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)
    res = _run_bash(f'"{repo_bash}/bin/dotfiles-mise-bootstrap" --dry-run', fake_home)
    assert res.returncode == 0, res.stderr
    assert "[dry-run]" in res.stdout or "mise already installed" in res.stdout


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="pinned mise assets cover Linux and macOS only",
)
def test_mise_bootstrap_rejects_corrupt_archive(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    mirror = tmp_path / "mirror"
    work_tmp = tmp_path / "tmp"
    work_tmp.mkdir()
    script = REPO_ROOT / "bin" / "dotfiles-mise-bootstrap"
    match = re.search(r'^MISE_VERSION="([^"]+)"$', script.read_text(encoding="utf-8"), re.M)
    assert match is not None
    version = match.group(1)
    (mirror / f"v{version}").mkdir(parents=True)
    for target in (
        "linux-x64",
        "linux-arm64",
        "linux-x64-musl",
        "linux-arm64-musl",
        "macos-x64",
        "macos-arm64",
    ):
        (mirror / f"v{version}" / f"mise-v{version}-{target}.tar.gz").write_bytes(b"corrupt")
    # Hide any mise already on PATH so the script reaches the download step.
    path_dirs = [
        d
        for d in os.environ.get("PATH", "").split(os.pathsep)
        if d and not (pathlib.Path(d) / "mise").exists()
    ]
    res = _run_bash(
        f'"{to_bash_path(REPO_ROOT, BASH_EXE)}/bin/dotfiles-mise-bootstrap"',
        fake_home,
        extra_env={
            "PATH": os.pathsep.join(path_dirs),
            "MISE_DOWNLOAD_BASE": mirror.as_uri(),
            "TMPDIR": str(work_tmp),
        },
    )
    assert res.returncode == 1, res.stdout + res.stderr
    assert "sha256 mismatch" in res.stderr
    assert not (fake_home / ".local" / "bin" / "mise").exists()
    assert list(work_tmp.iterdir()) == []


@pytest.mark.skipif(shutil.which("zsh") is None, reason="zsh not installed on host")
def test_zsh_syntax_and_source(tmp_path: pathlib.Path) -> None:
    zsh_exe = shutil.which("zsh")
    assert zsh_exe is not None
    syntax = subprocess.run(
        [zsh_exe, "-n", str(REPO_ROOT / "shell" / "zshrc")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert syntax.returncode == 0, syntax.stderr

    fake_home = tmp_path / "zsh_home"
    fake_home.mkdir()
    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)
    inst = _run_bash(f'"{repo_bash}/install.sh" --profile personal --skip-mise --yes', fake_home)
    assert inst.returncode == 0, inst.stderr

    env = isolated_bash_env(fake_home, BASH_EXE)
    probe = subprocess.run(
        [zsh_exe, "-c", 'source "$HOME/.zshrc" && printf "%s\\n" "$DOTFILES_PROFILE"'],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert probe.returncode == 0, probe.stderr
    assert probe.stdout.strip().splitlines()[-1] == "personal"
