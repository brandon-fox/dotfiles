"""Behave steps for shell profiles, dry-run, opt-out harnesses, and doc/minimalism specs."""

from __future__ import annotations

import pathlib
import re
import shutil
import subprocess
import sys
import tomllib

from behave import given, then, when

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "tests"))

from conftest import find_bash, isolated_bash_env, to_bash_path  # noqa: E402

LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def _run_bash(context, cmd: str) -> subprocess.CompletedProcess[str]:
    bash_exe = find_bash()
    assert bash_exe is not None, "Bash executable is required for BDD steps"
    env = isolated_bash_env(context.home_dir, bash_exe)
    env.update(getattr(context, "extra_env", {}))
    res = subprocess.run(
        [bash_exe, "-c", cmd], env=env, capture_output=True, text=True, check=False
    )
    context.last_res = res
    return res


@given('a local.env overriding DOTFILES_PROFILE to "{profile}" with custom UV_NATIVE_TLS')
def step_local_env_override(context, profile: str) -> None:
    cfg = context.home_dir / ".config" / "dotfiles"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "local.env").write_text(
        f'export DOTFILES_PROFILE="{profile}"\nexport UV_NATIVE_TLS="false"\n',
        encoding="utf-8",
    )


@when("I load the shell environment twice")
def step_load_env_twice(context) -> None:
    bash_exe = find_bash()
    repo_bash = to_bash_path(REPO_ROOT, bash_exe)
    cmd = (
        f'source "{repo_bash}/shell/env.sh"; '
        f'source "{repo_bash}/shell/env.sh"; '
        'printf "PROFILE=%s\\nNOSUDO=%s\\nUV=%s\\nPATH=%s\\n" '
        '"$DOTFILES_PROFILE" "${DOTFILES_NO_SUDO:-}" "${UV_NATIVE_TLS:-}" "$PATH"'
    )
    res = _run_bash(context, cmd)
    assert res.returncode == 0, res.stderr


@when('I install dotfiles with dry-run for profile "{profile}"')
def step_install_dry_run(context, profile: str) -> None:
    bash_exe = find_bash()
    repo_bash = to_bash_path(REPO_ROOT, bash_exe)
    res = _run_bash(context, f'"{repo_bash}/install.sh" --profile {profile} --dry-run --yes')
    assert res.returncode == 0, res.stderr


@when('I update opt-in agent harnesses to "{agents}"')
def step_update_opt_in_harnesses(context, agents: str) -> None:
    bash_exe = find_bash()
    repo_bash = to_bash_path(REPO_ROOT, bash_exe)
    res = _run_bash(
        context,
        f'DOTFILES_DIR="{repo_bash}" "{repo_bash}/bin/dotfiles-agents" sync --agents {agents}',
    )
    assert res.returncode == 0, res.stderr


@when("I inspect base and profile mise configurations")
def step_inspect_mise_configs(context) -> None:
    mise_dir = REPO_ROOT / "config" / "mise"
    context.mise_tools = {
        p.name: set(tomllib.loads(p.read_text(encoding="utf-8")).get("tools", {}).keys())
        for p in sorted(mise_dir.glob("config*.toml"))
    }


@when("I validate documentation structure and relative links")
def step_validate_docs(context) -> None:
    broken: list[str] = []
    docs = [
        REPO_ROOT / "README.md",
        REPO_ROOT / "docs" / "features.md",
        REPO_ROOT / "docs" / "architecture.md",
        *sorted((REPO_ROOT / "docs" / "guides").glob("*.md")),
        *sorted((REPO_ROOT / "docs" / "adr").glob("*.md")),
    ]
    for doc in docs:
        text = doc.read_text(encoding="utf-8")
        in_fence = False
        for line in text.splitlines():
            if line.strip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for raw_target in LINK_RE.findall(line):
                target = raw_target.split("#", 1)[0].strip()
                if not target or target.startswith(("http://", "https://", "mailto:")):
                    continue
                if not (doc.parent / target).exists():
                    broken.append(f"{doc.relative_to(REPO_ROOT)} -> {raw_target}")
    context.broken_doc_links = broken


@then('DOTFILES_PROFILE is "{profile}" with DOTFILES_NO_SUDO "{no_sudo}" and UV_NATIVE_TLS "{uv}"')
def step_assert_profile_env(context, profile: str, no_sudo: str, uv: str) -> None:
    out = context.last_res.stdout
    assert f"PROFILE={profile}" in out, out
    assert f"NOSUDO={no_sudo}" in out, out
    assert f"UV={uv}" in out, out


@then("DOTFILES_DIR bin appears only once on PATH")
def step_assert_path_dedup(context) -> None:
    bash_exe = find_bash()
    repo_bin = f"{to_bash_path(REPO_ROOT, bash_exe)}/bin"
    path_line = next(
        line.split("=", 1)[1]
        for line in context.last_res.stdout.splitlines()
        if line.startswith("PATH=")
    )
    entries = [p for p in path_line.split(":") if p == repo_bin]
    assert len(entries) == 1, path_line


@then("dry-run output previews actions and home remains empty")
def step_assert_dry_run_clean(context) -> None:
    assert "[dry-run]" in context.last_res.stdout
    assert list(context.home_dir.rglob("*")) == []


@then("the persisted agents selection is empty")
def step_assert_persisted_agents_empty(context) -> None:
    agents_file = context.home_dir / ".config" / "dotfiles" / "agents"
    assert agents_file.is_file()
    assert agents_file.read_text(encoding="utf-8").strip() == ""


@then('canonical context and all 7 skills remain intact under "{rel_dir}"')
def step_assert_canonical_intact(context, rel_dir: str) -> None:
    root = context.home_dir / rel_dir
    assert (root / "AGENTS.md").is_file()
    skills = [p for p in (root / "skills").iterdir() if p.is_dir() and (p / "SKILL.md").is_file()]
    assert len(skills) == 7


@then("config/mise/config.toml pins only uv and pre-commit without profile duplication")
def step_assert_minimal_mise(context) -> None:
    base_tools = context.mise_tools["config.toml"]
    assert base_tools == {"uv", "pipx:pre-commit"}, base_tools
    for prof in ("config.personal.toml", "config.work.toml", "config.devcontainer.toml"):
        assert base_tools.isdisjoint(context.mise_tools[prof]), prof


@then("features F1 through F8, all guides, and ADRs 0001 through 0008 resolve cleanly")
def step_assert_docs_complete(context) -> None:
    assert context.broken_doc_links == [], context.broken_doc_links
    features_text = (REPO_ROOT / "docs" / "features.md").read_text(encoding="utf-8")
    for idx in range(1, 9):
        assert f"**F{idx}" in features_text
    for guide in ("getting-started.md", "corporate-and-cleanroom.md", "agents-and-skills.md"):
        assert (REPO_ROOT / "docs" / "guides" / guide).is_file()
    adrs = sorted((REPO_ROOT / "docs" / "adr").glob("000[1-8]-*.md"))
    assert len(adrs) == 8


@when('I inspect the fallback and starship prompt configuration for profile "{profile}"')
def step_inspect_prompt_config(context, profile: str) -> None:
    bash_exe = find_bash()
    assert bash_exe is not None
    repo_bash = to_bash_path(REPO_ROOT, bash_exe)

    strip_starship = (
        '_clean_path=""; IFS=:; '
        'for _p in $PATH; do '
        '[ -x "$_p/starship" ] || [ -x "$_p/starship.exe" ] || '
        '_clean_path="${_clean_path:+${_clean_path}:}$_p"; '
        'done; unset IFS; export PATH="$_clean_path"; '
    )
    default_cmd = (
        strip_starship
        + 'unset DOTFILES_PROMPT_PROFILE DOTFILES_PROMPT_TAG; '
        + f'export DOTFILES_PROFILE="{profile}" TERM="xterm-256color"; '
        + f'source "{repo_bash}/shell/env.sh"; '
        + f'source "{repo_bash}/shell/prompt.sh"; '
        + 'printf "TAG=[%s]\\nENV_TAG=[%s]\\n" '
        + '"$(_dotfiles_prompt_tag)" "${DOTFILES_PROMPT_TAG:-}"'
    )
    optin_cmd = (
        strip_starship
        + f'export DOTFILES_PROFILE="{profile}" DOTFILES_PROMPT_PROFILE=1 TERM="xterm-256color"; '
        + f'source "{repo_bash}/shell/env.sh"; '
        + f'source "{repo_bash}/shell/prompt.sh"; '
        + 'printf "TAG=[%s]\\nENV_TAG=[%s]\\n" '
        + '"$(_dotfiles_prompt_tag)" "${DOTFILES_PROMPT_TAG:-}"'
    )
    env_default = isolated_bash_env(context.home_dir, bash_exe)
    env_optin = isolated_bash_env(context.home_dir, bash_exe)
    context.prompt_default_res = subprocess.run(
        [bash_exe, "-i", "-c", default_cmd],
        env=env_default,
        capture_output=True,
        text=True,
        check=False,
    )
    context.prompt_optin_res = subprocess.run(
        [bash_exe, "-i", "-c", optin_cmd],
        env=env_optin,
        capture_output=True,
        text=True,
        check=False,
    )
    context.starship_cfg = tomllib.loads(
        (REPO_ROOT / "config" / "starship" / "starship.toml").read_text(encoding="utf-8")
    )
    context.prompt_profile_name = profile


@then("the prompt hides the profile tag unless DOTFILES_PROMPT_PROFILE=1 is set")
def step_assert_prompt_opt_in(context) -> None:
    assert context.prompt_default_res.returncode == 0, context.prompt_default_res.stderr
    assert context.prompt_optin_res.returncode == 0, context.prompt_optin_res.stderr
    def_out = context.prompt_default_res.stdout
    opt_out = context.prompt_optin_res.stdout
    assert "TAG=[]" in def_out, def_out
    assert "ENV_TAG=[]" in def_out, def_out
    expected = context.prompt_profile_name
    assert f"TAG=[[{expected}] ]" in opt_out, opt_out
    assert f"ENV_TAG=[{expected}]" in opt_out, opt_out

    env_vars = context.starship_cfg.get("env_var", {})
    assert "DOTFILES_PROFILE" not in env_vars, env_vars
    assert "DOTFILES_PROMPT_TAG" in env_vars, env_vars
    assert env_vars["DOTFILES_PROMPT_TAG"].get("variable") == "DOTFILES_PROMPT_TAG"


@when("I inspect mise global settings and shell activation hooks")
def step_inspect_mise_activation(context) -> None:
    context.mise_cfg = tomllib.loads(
        (REPO_ROOT / "config" / "mise" / "config.toml").read_text(encoding="utf-8")
    )
    context.mise_sh = (REPO_ROOT / "shell" / "mise.sh").read_text(encoding="utf-8")
    context.zshrc = (REPO_ROOT / "shell" / "zshrc").read_text(encoding="utf-8")
    context.ps_profile = (REPO_ROOT / "powershell" / "profile.ps1").read_text(encoding="utf-8")


@then("mise disables status chatter in config.toml and activates hooks quietly")
def step_assert_mise_quiet(context) -> None:
    status = context.mise_cfg.get("settings", {}).get("status", {})
    assert status.get("show_env") is False, status
    assert status.get("show_tools") is False, status
    assert 'activate "${_dotfiles_shell}" --quiet' in context.mise_sh
    assert "activate pwsh --quiet" in context.ps_profile
    assert '__MISE_ZSH_ACTIVATE_PATH="$PATH"' in context.zshrc


@when('I source the installed zshrc interactively with profile "{profile}" and an overlay')
def step_source_interactive_zsh(context, profile: str) -> None:
    zsh_exe = shutil.which("zsh")
    if zsh_exe is None:
        context.scenario.skip("zsh not installed on host")
        return

    bash_exe = find_bash()
    assert bash_exe is not None
    repo_bash = to_bash_path(REPO_ROOT, bash_exe)

    overlay_dir = context.home_dir.parent / "zsh_bdd_overlay"
    overlay_dir.mkdir(parents=True, exist_ok=True)
    (overlay_dir / "zshrc").write_text('export ZSH_BDD_OVERLAY="loaded"\n', encoding="utf-8")
    overlay_posix = to_bash_path(overlay_dir, bash_exe)

    inst = subprocess.run(
        [
            bash_exe,
            "-c",
            f'"{repo_bash}/install.sh" --profile {profile} '
            f'--overlay "{overlay_posix}" --skip-mise --yes',
        ],
        env=isolated_bash_env(context.home_dir, bash_exe),
        capture_output=True,
        text=True,
        check=False,
    )
    assert inst.returncode == 0, inst.stderr

    strip_starship_zsh = (
        "_clean_path=(); "
        "for _p in $path; do "
        '[[ -x "$_p/starship" || -x "$_p/starship.exe" ]] || _clean_path+=("$_p"); '
        "done; "
        "path=($_clean_path); "
    )
    zsh_env = isolated_bash_env(context.home_dir, zsh_exe)
    zsh_env["TERM"] = "xterm-256color"

    default_probe = (
        strip_starship_zsh
        + "unset DOTFILES_PROMPT_PROFILE DOTFILES_PROMPT_TAG; "
        + 'source "$HOME/.zshrc"; '
        + 'printf "PROFILE=%s\\nOV=%s\\nTAG=[%s]\\n" '
        + '"$DOTFILES_PROFILE" "${ZSH_BDD_OVERLAY:-}" "$(_dotfiles_prompt_tag)"'
    )
    optin_probe = (
        strip_starship_zsh
        + "export DOTFILES_PROMPT_PROFILE=1; "
        + 'source "$HOME/.zshrc"; '
        + 'printf "OPT_TAG=[%s]\\nENV_TAG=[%s]\\n" '
        + '"$(_dotfiles_prompt_tag)" "${DOTFILES_PROMPT_TAG:-}"'
    )
    context.zsh_default_res = subprocess.run(
        [zsh_exe, "-i", "-c", default_probe],
        env=zsh_env,
        capture_output=True,
        text=True,
        check=False,
    )
    context.zsh_optin_res = subprocess.run(
        [zsh_exe, "-i", "-c", optin_probe],
        env=zsh_env,
        capture_output=True,
        text=True,
        check=False,
    )
    context.zsh_expected_profile = profile


@then("interactive zsh loads the work profile, overlay hooks, and opt-in prompt tag cleanly")
def step_assert_interactive_zsh(context) -> None:
    if shutil.which("zsh") is None:
        return
    assert context.zsh_default_res.returncode == 0, context.zsh_default_res.stderr
    assert context.zsh_optin_res.returncode == 0, context.zsh_optin_res.stderr
    def_out = context.zsh_default_res.stdout
    opt_out = context.zsh_optin_res.stdout
    prof = context.zsh_expected_profile
    assert f"PROFILE={prof}" in def_out, def_out
    assert "OV=loaded" in def_out, def_out
    assert "TAG=[]" in def_out, def_out
    assert f"OPT_TAG=[[{prof}] ]" in opt_out, opt_out
    assert f"ENV_TAG=[{prof}]" in opt_out, opt_out
