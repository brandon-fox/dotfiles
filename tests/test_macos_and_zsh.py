"""macOS and interactive Zsh syntax, profile, prompt, mise, and helper coverage."""

from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT, find_bash, isolated_bash_env, to_bash_path

ZSH_EXE = shutil.which("zsh")
BASH_EXE = find_bash()
pytestmark = pytest.mark.skipif(ZSH_EXE is None, reason="zsh not installed on host")


def _zsh_env(
    home_dir: pathlib.Path,
    extra_env: dict[str, str] | None = None,
) -> dict[str, str]:
    env = isolated_bash_env(home_dir, ZSH_EXE)
    env.setdefault("TERM", "xterm-256color")
    if extra_env:
        env.update(extra_env)
    return env


def _run_zsh(
    script: str,
    home_dir: pathlib.Path,
    extra_env: dict[str, str] | None = None,
    *,
    interactive: bool = False,
) -> subprocess.CompletedProcess[str]:
    assert ZSH_EXE is not None
    args = [ZSH_EXE, "-i", "-c", script] if interactive else [ZSH_EXE, "-c", script]
    return subprocess.run(
        args,
        env=_zsh_env(home_dir, extra_env),
        capture_output=True,
        text=True,
        check=False,
    )


def _install_dotfiles_for_zsh(
    home_dir: pathlib.Path,
    extra_args: list[str],
) -> None:
    bash_exe = BASH_EXE or "bash"
    repo_bash = to_bash_path(REPO_ROOT, bash_exe)
    joined = " ".join(extra_args)
    res = subprocess.run(
        [bash_exe, "-c", f'"{repo_bash}/install.sh" {joined}'],
        env=isolated_bash_env(home_dir, bash_exe),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr


def test_all_posix_shell_files_pass_zsh_syntax() -> None:
    assert ZSH_EXE is not None
    shell_files = [
        REPO_ROOT / "shell" / "zshrc",
        REPO_ROOT / "shell" / "env.sh",
        REPO_ROOT / "shell" / "corp-tls.sh",
        REPO_ROOT / "shell" / "mise.sh",
        REPO_ROOT / "shell" / "aliases.sh",
        REPO_ROOT / "shell" / "functions.sh",
        REPO_ROOT / "shell" / "prompt.sh",
    ]
    for path in shell_files:
        res = subprocess.run(
            [ZSH_EXE, "-n", str(path)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"zsh -n failed for {path.name}: {res.stderr}"


def test_zsh_interactive_work_profile_overlay_prompt_and_doctor(
    tmp_path: pathlib.Path,
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    overlay_dir = tmp_path / "overlay"
    (overlay_dir / "certs").mkdir(parents=True)
    (overlay_dir / "certs" / "ca-bundle.pem").write_text(
        "-----BEGIN CERTIFICATE-----\nFAKE\n-----END CERTIFICATE-----\n",
        encoding="utf-8",
    )
    (overlay_dir / "env.sh").write_text('export ZSH_OVERLAY_ENV="yes"\n', encoding="utf-8")
    (overlay_dir / "aliases.sh").write_text(
        "alias zsh_ov_ping='echo ov_pong'\n",
        encoding="utf-8",
    )
    (overlay_dir / "zshrc").write_text('export ZSH_OVERLAY_RC="yes"\n', encoding="utf-8")

    overlay_posix = to_bash_path(overlay_dir, ZSH_EXE)
    _install_dotfiles_for_zsh(
        fake_home,
        [
            "--profile",
            "work",
            "--overlay",
            f'"{overlay_posix}"',
            "--agents",
            "claude,gemini",
            "--skip-mise",
            "--yes",
        ],
    )
    (fake_home / ".config" / "dotfiles" / "local.sh").write_text(
        'export ZSH_LOCAL_SH="yes"\n',
        encoding="utf-8",
    )

    strip_starship_zsh = (
        "_clean_path=(); "
        "for _p in $path; do "
        '[[ -x "$_p/starship" || -x "$_p/starship.exe" ]] || _clean_path+=("$_p"); '
        "done; "
        "path=($_clean_path); "
    )
    probe = (
        strip_starship_zsh
        + "unset DOTFILES_PROMPT_PROFILE DOTFILES_PROMPT_TAG; "
        + 'source "$HOME/.zshrc"; '
        + 'printf "OS=%s\\n" "$DOTFILES_OS"; '
        + 'printf "PROFILE=%s\\n" "$DOTFILES_PROFILE"; '
        + 'printf "MISE_ENV=%s\\n" "$MISE_ENV"; '
        + 'printf "NOSUDO=%s\\n" "${DOTFILES_NO_SUDO:-}"; '
        + 'printf "UV_TLS=%s\\n" "${UV_SYSTEM_CERTS:-}"; '
        + 'printf "SSL=%s\\n" "${SSL_CERT_FILE:-}"; '
        + 'printf "NOPROXY=%s\\n" "${NO_PROXY:-}"; '
        + 'printf "OV_ENV=%s\\n" "${ZSH_OVERLAY_ENV:-no}"; '
        + 'printf "OV_RC=%s\\n" "${ZSH_OVERLAY_RC:-no}"; '
        + 'printf "LOCAL_SH=%s\\n" "${ZSH_LOCAL_SH:-no}"; '
        + "zsh_ov_ping; "
        + 'if [[ -o promptsubst ]]; then printf "PROMPTSUBST=on\\n"; fi; '
        + 'printf "TAG=[%s]\\n" "$(_dotfiles_prompt_tag)"; '
        + 'printf "ENV_TAG=[%s]\\n" "${DOTFILES_PROMPT_TAG:-}"; '
        + 'mkcd "$HOME/sub/zsh_dir"; '
        + 'printf "MKCD=%s\\n" "$PWD"; '
        + "pathlist | head -n 1; "
        + "proxy_status; proxy_off; proxy_status; "
        + 'printf "DOCTOR_START\\n"; '
        + "dotfiles-doctor --json; "
        + 'printf "\\nDOCTOR_END\\n"; '
        + 'printf "VERIFY_START\\n"; '
        + "dotfiles-verify --json; "
        + 'printf "\\nVERIFY_END\\n"'
    )
    res = _run_zsh(
        probe,
        fake_home,
        extra_env={
            "TERM": "xterm-256color",
            "HTTP_PROXY": "http://proxy.corp.example.com:8080",
        },
        interactive=True,
    )
    assert res.returncode == 0, res.stderr
    out = res.stdout
    if sys.platform == "darwin":
        assert "OS=macos" in out, out
    else:
        assert any(tok in out for tok in ("OS=linux", "OS=wsl", "OS=devcontainer")), out
    assert "PROFILE=work" in out
    assert "MISE_ENV=work" in out
    assert "NOSUDO=1" in out
    assert "UV_TLS=true" in out
    assert "ca-bundle.pem" in out
    assert "localhost" in out and "127.0.0.1" in out and "::1" in out
    assert "OV_ENV=yes" in out
    assert "OV_RC=yes" in out
    assert "LOCAL_SH=yes" in out
    assert "ov_pong" in out
    assert "PROMPTSUBST=on" in out
    assert "TAG=[]" in out
    assert "ENV_TAG=[]" in out
    assert "sub/zsh_dir" in out
    assert "Cleared proxy environment variables" in out

    doctor_raw = out.split("DOCTOR_START\n", 1)[1].split("\nDOCTOR_END", 1)[0]
    doctor = json.loads(doctor_raw)
    assert doctor["errors"] == 0
    assert doctor["overlay_active"] is True
    assert doctor["ca_status"] == "ok"
    if sys.platform == "darwin":
        assert doctor["os"] == "macos"

    verify_raw = out.split("VERIFY_START\n", 1)[1].split("\nVERIFY_END", 1)[0]
    verify = json.loads(verify_raw)
    assert verify["ok"] is True

    optin_probe = (
        strip_starship_zsh
        + "export DOTFILES_PROMPT_PROFILE=1; "
        + 'source "$HOME/.zshrc"; '
        + 'printf "TAG=[%s]\\nENV_TAG=[%s]\\n" '
        + '"$(_dotfiles_prompt_tag)" "${DOTFILES_PROMPT_TAG:-}"'
    )
    optin_res = _run_zsh(
        optin_probe,
        fake_home,
        extra_env={"TERM": "xterm-256color"},
        interactive=True,
    )
    assert optin_res.returncode == 0, optin_res.stderr
    assert "TAG=[[work] ]" in optin_res.stdout
    assert "ENV_TAG=[work]" in optin_res.stdout


def test_zsh_interactive_mise_hooks_silent_and_path_preserved(
    tmp_path: pathlib.Path,
) -> None:
    mise_bin = shutil.which("mise")
    if mise_bin is None:
        pytest.skip("mise not installed on host")

    fake_home = tmp_path / "home"
    fake_home.mkdir()
    sub_dir = tmp_path / "workdir"
    sub_dir.mkdir()
    _install_dotfiles_for_zsh(fake_home, ["--profile", "work", "--skip-mise", "--yes"])

    mise_cfg_dir = REPO_ROOT / "config" / "mise"
    trusted = os.pathsep.join(
        [
            str(REPO_ROOT),
            str(mise_cfg_dir),
            str(fake_home / ".config" / "mise"),
        ]
    )
    probe = (
        'source "$HOME/.zshrc"; '
        "typeset -f _mise_hook_precmd >/dev/null || exit 11; "
        "_mise_hook_precmd; "
        f'cd "{to_bash_path(sub_dir, ZSH_EXE)}"; '
        "_mise_hook_chpwd; "
        "_mise_hook_precmd; "
        'printf "PATH=%s\\n" "$PATH"'
    )
    res = _run_zsh(
        probe,
        fake_home,
        extra_env={
            "MISE_GLOBAL_CONFIG_FILE": str(mise_cfg_dir / "config.toml"),
            "MISE_CONFIG_DIR": str(mise_cfg_dir),
            "MISE_CEILING_PATHS": str(tmp_path),
            "MISE_TRUSTED_CONFIG_PATHS": trusted,
        },
        interactive=True,
    )
    assert res.returncode == 0, res.stderr
    assert "mise +" not in res.stderr
    assert "mise -" not in res.stderr
    repo_bin = f"{to_bash_path(REPO_ROOT, ZSH_EXE)}/bin"
    assert repo_bin in res.stdout.split("PATH=", 1)[1].split(":")


def test_zsh_interactive_term_dumb_skips_starship(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    starship_stub = fake_bin / "starship"
    starship_stub.write_text(
        "#!/bin/sh\necho STARSHIP_SHOULD_NOT_RUN >&2\nexit 99\n",
        encoding="utf-8",
    )
    starship_stub.chmod(0o755)

    repo_posix = to_bash_path(REPO_ROOT, ZSH_EXE)
    bin_posix = to_bash_path(fake_bin, ZSH_EXE)
    res = _run_zsh(
        f'export PATH="{bin_posix}:$PATH"; source "{repo_posix}/shell/prompt.sh"',
        fake_home,
        extra_env={"TERM": "dumb"},
        interactive=True,
    )
    assert res.returncode == 0, res.stderr
    assert "STARSHIP_SHOULD_NOT_RUN" not in (res.stdout + res.stderr)


def test_zsh_idempotent_double_source_keeps_path_deduplicated(
    tmp_path: pathlib.Path,
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    _install_dotfiles_for_zsh(fake_home, ["--profile", "personal", "--skip-mise", "--yes"])
    res = _run_zsh(
        'source "$HOME/.zshrc"; source "$HOME/.zshrc"; printf "PATH=%s\\n" "$PATH"',
        fake_home,
        interactive=True,
    )
    assert res.returncode == 0, res.stderr
    repo_bin = f"{to_bash_path(REPO_ROOT, ZSH_EXE)}/bin"
    path_line = next(
        line.split("=", 1)[1] for line in res.stdout.splitlines() if line.startswith("PATH=")
    )
    entries = [p for p in path_line.split(":") if p == repo_bin]
    assert len(entries) == 1, path_line
