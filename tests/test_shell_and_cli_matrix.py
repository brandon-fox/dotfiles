"""Deep cross-platform shell, CLI error-mode, TLS, and helper function tests."""

from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import tomllib

import pytest

from tests.conftest import REPO_ROOT, find_bash, isolated_bash_env, to_bash_path

BASH_EXE = find_bash()
pytestmark = pytest.mark.skipif(BASH_EXE is None, reason="No bash executable available")


def _run_bash(
    script: str,
    home_dir: pathlib.Path,
    extra_env: dict[str, str] | None = None,
    *,
    interactive: bool = False,
) -> subprocess.CompletedProcess[str]:
    assert BASH_EXE is not None
    env = isolated_bash_env(home_dir, BASH_EXE)
    if extra_env:
        env.update(extra_env)
    args = [BASH_EXE, "-i", "-c", script] if interactive else [BASH_EXE, "-c", script]
    return subprocess.run(args, env=env, capture_output=True, text=True, check=False)


def test_install_sh_dry_run_leaves_home_untouched(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)
    res = _run_bash(
        f'"{repo_bash}/install.sh" --profile work --agents claude --dry-run --yes',
        fake_home,
    )
    assert res.returncode == 0, res.stderr
    assert "[dry-run]" in res.stdout
    assert list(fake_home.rglob("*")) == []


def test_install_sh_invalid_flags_and_backup_once_semantics(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    starship_cfg = fake_home / ".config" / "starship.toml"
    starship_cfg.parent.mkdir(parents=True)
    starship_cfg.write_text("# user original prompt\n", encoding="utf-8")
    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)

    for bad_args in (
        "--profile invalid --yes",
        "--profile",
        "--overlay",
        "--agents",
        "--not-a-flag",
    ):
        bad = _run_bash(f'"{repo_bash}/install.sh" {bad_args}', fake_home)
        assert bad.returncode == 2, f"Expected exit 2 for {bad_args}, got {bad.returncode}"

    first = _run_bash(f'"{repo_bash}/install.sh" --profile personal --skip-mise --yes', fake_home)
    assert first.returncode == 0, first.stderr
    bak = fake_home / ".config" / "starship.toml.bak"
    assert bak.is_file()
    assert bak.read_text(encoding="utf-8") == "# user original prompt\n"

    # Mutating target directly should not overwrite the single preserved .bak on second install
    if starship_cfg.is_symlink():
        starship_cfg.unlink()
    starship_cfg.write_text("# modified before reinstall\n", encoding="utf-8")
    second = _run_bash(f'"{repo_bash}/install.sh" --profile personal --skip-mise --yes', fake_home)
    assert second.returncode == 0, second.stderr
    assert bak.read_text(encoding="utf-8") == "# user original prompt\n"


def test_env_sh_os_detection_profile_override_and_path_idempotency(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    cfg_dir = fake_home / ".config" / "dotfiles"
    cfg_dir.mkdir(parents=True)
    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)

    # local.env switches profile to work while overriding UV_SYSTEM_CERTS back to false
    (cfg_dir / "local.env").write_text(
        'export DOTFILES_PROFILE="work"\nexport UV_SYSTEM_CERTS="false"\n',
        encoding="utf-8",
    )
    # LEAK_SCAN_TERMS prefers overlay over user-level leak-scan/terms.txt
    user_terms = fake_home / ".config" / "leak-scan" / "terms.txt"
    user_terms.parent.mkdir(parents=True)
    user_terms.write_text("USER_TERM\n", encoding="utf-8")
    overlay_terms = cfg_dir / "overlay" / "leak-scan" / "terms.txt"
    overlay_terms.parent.mkdir(parents=True)
    overlay_terms.write_text("OVERLAY_TERM\n", encoding="utf-8")

    probe = (
        f'source "{repo_bash}/shell/env.sh"; '
        f'source "{repo_bash}/shell/env.sh"; '
        f'source "{repo_bash}/shell/env.sh"; '
        'printf "OS=%s\\nPROF=%s\\nNOSUDO=%s\\nUV=%s\\nTERMS=%s\\nPATH=%s\\n" '
        '"$DOTFILES_OS" "$DOTFILES_PROFILE" "${DOTFILES_NO_SUDO:-}" '
        '"${UV_SYSTEM_CERTS:-}" "${LEAK_SCAN_TERMS:-}" "$PATH"'
    )
    res = _run_bash(probe, fake_home, extra_env={"CODESPACES": "true"})
    assert res.returncode == 0, res.stderr
    assert "OS=devcontainer" in res.stdout
    assert "PROF=work" in res.stdout
    assert "NOSUDO=1" in res.stdout
    assert "UV=false" in res.stdout
    assert "overlay/leak-scan/terms.txt" in res.stdout

    path_line = next(
        line.split("=", 1)[1] for line in res.stdout.splitlines() if line.startswith("PATH=")
    )
    assert path_line.split(":").count(f"{repo_bash}/bin") == 1

    # When not running inside a Docker container, also exercise WSL and Git Bash auto-detection
    if not pathlib.Path("/.dockerenv").exists():
        wsl = _run_bash(
            f'unset MSYSTEM CODESPACES; source "{repo_bash}/shell/env.sh"; echo "$DOTFILES_OS"',
            fake_home,
            extra_env={"WSL_DISTRO_NAME": "Ubuntu"},
        )
        assert wsl.returncode == 0
        assert wsl.stdout.strip().splitlines()[-1] == "wsl"

        gbash = _run_bash(
            f'unset WSL_DISTRO_NAME CODESPACES; '
            f'source "{repo_bash}/shell/env.sh"; echo "$DOTFILES_OS"',
            fake_home,
            extra_env={"MSYSTEM": "MINGW64"},
        )
        assert gbash.returncode == 0
        assert gbash.stdout.strip().splitlines()[-1] == "gitbash"


def test_corp_tls_preserves_custom_overrides_and_deduplicates_no_proxy(
    tmp_path: pathlib.Path,
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    ca = tmp_path / "corp-ca.pem"
    ca.write_text(
        "-----BEGIN CERTIFICATE-----\nTEST\n-----END CERTIFICATE-----\n", encoding="utf-8"
    )
    custom_ssl = tmp_path / "custom-ssl.pem"
    custom_ssl.write_text("CUSTOM", encoding="utf-8")
    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)

    probe = (
        f'source "{repo_bash}/shell/corp-tls.sh"; '
        f'source "{repo_bash}/shell/corp-tls.sh"; '
        'printf "SSL=%s\\nCURL=%s\\nGIT=%s\\nNO_PROXY=%s\\n" '
        '"$SSL_CERT_FILE" "$CURL_CA_BUNDLE" "$GIT_SSL_CAINFO" "$NO_PROXY"'
    )
    res = _run_bash(
        probe,
        fake_home,
        extra_env={
            "DOTFILES_CA_BUNDLE": to_bash_path(ca, BASH_EXE),
            "SSL_CERT_FILE": to_bash_path(custom_ssl, BASH_EXE),
            "HTTPS_PROXY": "http://proxy.corp.example.com:8443",
            "NO_PROXY": "corp.example.com,localhost",
        },
    )
    assert res.returncode == 0, res.stderr
    assert "custom-ssl.pem" in res.stdout
    assert "corp-ca.pem" in res.stdout
    np_line = next(
        line.split("=", 1)[1] for line in res.stdout.splitlines() if line.startswith("NO_PROXY=")
    )
    parts = [p for p in np_line.split(",") if p]
    assert parts.count("localhost") == 1
    assert parts.count("127.0.0.1") == 1
    assert parts.count("::1") == 1


def test_shell_functions_and_fallback_prompt_behavior(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)

    fn_probe = (
        f'source "{repo_bash}/shell/functions.sh"; '
        'if mkcd 2>/dev/null; then exit 1; fi; '
        'if type up >/dev/null 2>&1 || type dotenv_load >/dev/null 2>&1; then exit 1; fi; '
        'mkcd "$HOME/sub/work"; '
        'printf "PWD=%s\\n" "$PWD"; '
        'proxy_status; '
        'proxy_off; '
        'proxy_status; '
        'pathlist | head -n 1'
    )
    res = _run_bash(
        fn_probe,
        fake_home,
        extra_env={
            "HTTP_PROXY": "http://proxy.corp.example.com:8080",
            "https_proxy": "http://proxy.corp.example.com:8080",
        },
    )
    assert res.returncode == 0, res.stderr
    assert "HTTP_PROXY=http://proxy.corp.example.com:8080" in res.stdout
    assert "Cleared proxy environment variables" in res.stdout
    assert "HTTP_PROXY=<unset>" in res.stdout

    # Fallback prompt works cleanly when starship is absent (test under temporary git repo)
    work_repo = tmp_path / "gitrepo"
    work_repo.mkdir()
    subprocess.run(["git", "init", "-b", "main"], cwd=work_repo, check=True, capture_output=True)
    extra_env = {"DOTFILES_PROFILE": "work", "TERM": "xterm-256color"}
    strip_starship = (
        '_clean_path=""; IFS=:; '
        'for _p in $PATH; do '
        '[ -x "$_p/starship" ] || [ -x "$_p/starship.exe" ] || '
        '_clean_path="${_clean_path:+${_clean_path}:}$_p"; '
        'done; unset IFS; export PATH="$_clean_path"; '
    )

    prompt_res = _run_bash(
        strip_starship
        + f'cd "{to_bash_path(work_repo, BASH_EXE)}" && '
        + 'unset DOTFILES_PROMPT_PROFILE DOTFILES_PROMPT_TAG && '
        + f'source "{repo_bash}/shell/prompt.sh" && '
        + 'printf "%s|%s\\n" "$(_dotfiles_prompt_tag)" "$(_dotfiles_git_branch)"',
        fake_home,
        extra_env=extra_env,
        interactive=True,
    )
    assert prompt_res.returncode == 0, prompt_res.stderr
    assert "| (main)" in prompt_res.stdout
    assert "[work]" not in prompt_res.stdout

    prompt_optin_res = _run_bash(
        strip_starship
        + f'cd "{to_bash_path(work_repo, BASH_EXE)}" && '
        + 'export DOTFILES_PROMPT_PROFILE=1 && '
        + f'source "{repo_bash}/shell/prompt.sh" && '
        + 'printf "%s|%s\\n" "$(_dotfiles_prompt_tag)" "$(_dotfiles_git_branch)"',
        fake_home,
        extra_env=extra_env,
        interactive=True,
    )
    assert prompt_optin_res.returncode == 0, prompt_optin_res.stderr
    assert "[work] | (main)" in prompt_optin_res.stdout


def test_starship_and_mise_defaults_avoid_prompt_and_hook_noise(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)

    starship_cfg_path = REPO_ROOT / "config" / "starship" / "starship.toml"
    starship_cfg = tomllib.loads(starship_cfg_path.read_text(encoding="utf-8"))
    env_var_cfg = starship_cfg.get("env_var", {})
    assert "DOTFILES_PROFILE" not in env_var_cfg
    assert env_var_cfg.get("DOTFILES_PROMPT_TAG", {}).get("variable") == "DOTFILES_PROMPT_TAG"

    starship_bin = shutil.which("starship")
    if starship_bin:
        starship_env = {
            "TERM": "xterm-256color",
            "STARSHIP_CONFIG": starship_cfg_path.as_posix(),
            "DOTFILES_PROFILE": "work",
        }
        default_prompt = subprocess.run(
            [starship_bin, "prompt", "--path", str(tmp_path)],
            env={**isolated_bash_env(fake_home, BASH_EXE), **starship_env},
            capture_output=True,
            text=True,
            check=False,
        )
        assert default_prompt.returncode == 0, default_prompt.stderr
        assert "work" not in default_prompt.stdout

        optin_prompt = subprocess.run(
            [starship_bin, "prompt", "--path", str(tmp_path)],
            env={
                **isolated_bash_env(fake_home, BASH_EXE),
                **starship_env,
                "DOTFILES_PROMPT_TAG": "work",
            },
            capture_output=True,
            text=True,
            check=False,
        )
        assert optin_prompt.returncode == 0, optin_prompt.stderr
        assert "work" in optin_prompt.stdout

    mise_cfg_path = REPO_ROOT / "config" / "mise" / "config.toml"
    mise_cfg = tomllib.loads(mise_cfg_path.read_text(encoding="utf-8"))
    status_cfg = mise_cfg.get("settings", {}).get("status", {})
    assert status_cfg.get("show_env") is False
    assert status_cfg.get("show_tools") is False

    assert 'activate "${_dotfiles_shell}" --quiet' in (
        REPO_ROOT / "shell" / "mise.sh"
    ).read_text(encoding="utf-8")
    assert "activate pwsh --quiet" in (
        REPO_ROOT / "powershell" / "profile.ps1"
    ).read_text(encoding="utf-8")

    mise_bin = shutil.which("mise")
    if mise_bin:
        mise_probe = _run_bash(
            f'export DOTFILES_DIR="{repo_bash}" DOTFILES_PROFILE="work" MISE_ENV="work"; '
            f'export MISE_GLOBAL_CONFIG_FILE="{mise_cfg_path.as_posix()}"; '
            f'export MISE_CONFIG_DIR="{mise_cfg_path.parent.as_posix()}"; '
            f'mise trust "{mise_cfg_path.as_posix()}" >/dev/null 2>&1 || true; '
            f'source "{repo_bash}/shell/env.sh"; '
            f'source "{repo_bash}/shell/mise.sh"; '
            '_mise_hook; _mise_hook',
            fake_home,
            extra_env={"MISE_TRUSTED_CONFIG_PATHS": str(mise_cfg_path.parent)},
            interactive=True,
        )
        assert mise_probe.returncode == 0, mise_probe.stderr
        assert "mise +" not in mise_probe.stderr
        assert "mise -" not in mise_probe.stderr


def test_doctor_overlay_and_leak_check_error_modes(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)

    # dotfiles-doctor flags invalid options (exit 2) and unreadable CA bundle (exit 1)
    bad_opt = _run_bash(f'"{repo_bash}/bin/dotfiles-doctor" --bad-flag', fake_home)
    assert bad_opt.returncode == 2

    missing_ca = _run_bash(
        f'DOTFILES_DIR="{repo_bash}" "{repo_bash}/bin/dotfiles-doctor" --json',
        fake_home,
        extra_env={"DOTFILES_CA_BUNDLE": to_bash_path(tmp_path / "missing-ca.pem", BASH_EXE)},
    )
    assert missing_ca.returncode == 1
    doc_json = json.loads(missing_ca.stdout)
    assert doc_json["ca_status"] == "missing"
    assert doc_json["errors"] >= 1

    # dotfiles-overlay attach rejects nonexistent dir and init --force refreshes files
    ov_bad = _run_bash(
        f'"{repo_bash}/bin/dotfiles-overlay" attach "{to_bash_path(tmp_path / "nope", BASH_EXE)}"',
        fake_home,
    )
    assert ov_bad.returncode == 1

    ov_dir = tmp_path / "ov"
    ov_bash = to_bash_path(ov_dir, BASH_EXE)
    init_cmd = f'"{repo_bash}/bin/dotfiles-overlay" init "{ov_bash}"'
    assert _run_bash(init_cmd, fake_home).returncode == 0
    (ov_dir / "context.md").write_text("EDITED", encoding="utf-8")
    assert _run_bash(init_cmd, fake_home).returncode == 0
    assert (ov_dir / "context.md").read_text(encoding="utf-8") == "EDITED"
    assert (
        _run_bash(
            f'"{repo_bash}/bin/dotfiles-overlay" init "{ov_bash}" --force', fake_home
        ).returncode
        == 0
    )
    assert "EDITED" not in (ov_dir / "context.md").read_text(encoding="utf-8")

    # dotfiles-leak-check scans explicit files and exits non-zero on synthetic leak
    clean_file = tmp_path / "clean.txt"
    clean_file.write_text("safe text\n", encoding="utf-8")
    leak_file = tmp_path / "leak.txt"
    leak_file.write_text("home = " + "/home/" + "alice/src\n", encoding="utf-8")
    assert (
        _run_bash(
            f'"{repo_bash}/bin/dotfiles-leak-check" "{to_bash_path(clean_file, BASH_EXE)}"',
            fake_home,
        ).returncode
        == 0
    )
    assert (
        _run_bash(
            f'"{repo_bash}/bin/dotfiles-leak-check" "{to_bash_path(leak_file, BASH_EXE)}"',
            fake_home,
        ).returncode
        == 1
    )


def test_dotfiles_skills_sync_handles_crlf_python_list_output(tmp_path: pathlib.Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    fake_bin = tmp_path / "fake_bin"
    fake_bin.mkdir()
    target = tmp_path / "synced_target"
    repo_bash = to_bash_path(REPO_ROOT, BASH_EXE)

    # Simulate Windows Python emitting CRLF (\r\n) on `sync_agents.py list`
    shim = fake_bin / "python3"
    shim.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "${1:-}" = "-c" ]; then exit 0; fi\n'
        f'printf "grill-me\\t{repo_bash}/skills/grill-me\\r\\n"\n',
        encoding="utf-8",
    )
    shim.chmod(0o755)

    res = _run_bash(
        f'PATH="{to_bash_path(fake_bin, BASH_EXE)}:$PATH" '
        f'"{repo_bash}/bin/dotfiles-skills" sync --target "{to_bash_path(target, BASH_EXE)}"',
        fake_home,
    )
    assert res.returncode == 0, res.stderr
    assert (target / "grill-me" / "SKILL.md").is_file()
