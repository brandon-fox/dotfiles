"""Behave step definitions for global mise task scenarios."""

from __future__ import annotations

import io
import os
import pathlib
import re
import subprocess
import sys
import tomllib

from behave import given, then, when

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

import help as help_script  # noqa: E402
import init_agent_rules  # noqa: E402
import pre_push  # noqa: E402
import setup_hooks  # noqa: E402
from conftest import find_bash, to_bash_path  # noqa: E402


def _init_repo(path: pathlib.Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=path, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.name", "Test User"],
        cwd=path,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.email", "32090240+brandon-fox@users.noreply.github.com"],
        cwd=path,
        check=True,
        capture_output=True,
    )


@given("a temporary repo with a .pre-commit-config.yaml")
def step_repo_with_precommit(context) -> None:
    context.repo = pathlib.Path(context._tmpdir.name) / "repo"
    _init_repo(context.repo)
    (context.repo / ".pre-commit-config.yaml").write_text(
        "repos:\n  - repo: https://github.com/brandon-fox/repo-template\n"
        "    rev: dcf0656620b19e1997b6fb906075cdc1aea02256\n"
        "    hooks:\n      - id: leak-scan\n",
        encoding="utf-8",
    )


@given("a temporary repo with no .pre-commit-config.yaml")
def step_repo_without_precommit(context) -> None:
    context.repo = pathlib.Path(context._tmpdir.name) / "repo"
    _init_repo(context.repo)


@given("an isolated file containing a synthetic local home path")
def step_synthetic_leak_file(context) -> None:
    context.leak_token = "/Users/" + "alice/secret_project"
    context.leak_file = pathlib.Path(context._tmpdir.name) / "leak.txt"
    context.leak_file.write_text(f"path = {context.leak_token}\n", encoding="utf-8")


@given("a temporary repo configured with a non-noreply author email")
def step_bad_author_repo(context) -> None:
    context.repo = pathlib.Path(context._tmpdir.name) / "repo"
    _init_repo(context.repo)
    subprocess.run(
        ["git", "config", "user.email", "alice.dev" + "@gmail.com"],
        cwd=context.repo,
        check=True,
        capture_output=True,
    )


@given('an alias file with no trailing "# description" comment')
def step_undoc_alias_file(context) -> None:
    root = pathlib.Path(context._tmpdir.name) / "dotfiles"
    (root / "shell").mkdir(parents=True)
    (root / "shell" / "aliases.sh").write_text("alias undoc_demo='pwd'\n", encoding="utf-8")
    context.fake_dotfiles = root


@given("a temporary repo whose AGENTS.md differs from the template")
def step_custom_agents(context) -> None:
    context.repo = pathlib.Path(context._tmpdir.name) / "repo"
    _init_repo(context.repo)
    (context.repo / "AGENTS.md").write_text("# custom agent rules\n", encoding="utf-8")


@when("I run setup_hooks with mocked pre-commit")
def step_run_setup_mocked(context) -> None:
    calls: list[tuple[str, ...]] = []
    orig_pre_commit = setup_hooks.pre_commit
    orig_root = setup_hooks.repo_root
    orig_cwd = pathlib.Path.cwd()

    def _fake_pre_commit(*args: str, **_kw: object) -> int:
        calls.append(args)
        return 0

    try:
        setup_hooks.pre_commit = _fake_pre_commit
        setup_hooks.repo_root = lambda: context.repo
        os.chdir(context.repo)
        context.exit_code = setup_hooks.main()
        context.pre_commit_calls = calls
    finally:
        os.chdir(orig_cwd)
        setup_hooks.pre_commit = orig_pre_commit
        setup_hooks.repo_root = orig_root


@when("I run setup_hooks")
def step_run_setup_real(context) -> None:
    orig_root = setup_hooks.repo_root
    orig_cwd = pathlib.Path.cwd()
    try:
        setup_hooks.repo_root = lambda: context.repo
        os.chdir(context.repo)
        context.exit_code = setup_hooks.main()
    finally:
        os.chdir(orig_cwd)
        setup_hooks.repo_root = orig_root


@when("I run the offline leak scanner on that file")
def step_run_leak_scanner(context) -> None:
    res = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "check_leaks.py"), str(context.leak_file)],
        capture_output=True,
        text=True,
        check=False,
    )
    context.last_res = res


@when("I run the authorship check script")
def step_run_authorship(context) -> None:
    bash_exe = find_bash()
    assert bash_exe is not None
    script = to_bash_path(REPO_ROOT / "scripts" / "check_authors.sh", bash_exe)
    context.last_res = subprocess.run(
        [bash_exe, script],
        cwd=context.repo,
        capture_output=True,
        text=True,
        check=False,
    )


@when("I inspect aliases via help.py")
def step_inspect_aliases(context) -> None:
    orig_dotfiles = help_script.DOTFILES
    try:
        help_script.DOTFILES = context.fake_dotfiles
        context.alias_rows = help_script.aliases()
    finally:
        help_script.DOTFILES = orig_dotfiles


@when("I run init_agent_rules without FORCE")
def step_run_init_no_force(context) -> None:
    orig_root = init_agent_rules.repo_root
    orig_urlopen = init_agent_rules.urllib.request.urlopen
    orig_force = os.environ.pop("FORCE", None)
    try:
        init_agent_rules.repo_root = lambda: context.repo
        init_agent_rules.urllib.request.urlopen = lambda *a, **k: io.BytesIO(
            b"# canonical template\n"
        )
        context.exit_code = init_agent_rules.main()
    finally:
        init_agent_rules.repo_root = orig_root
        init_agent_rules.urllib.request.urlopen = orig_urlopen
        if orig_force is not None:
            os.environ["FORCE"] = orig_force


@then("pre-commit install is invoked for pre-commit and pre-push")
def step_precommit_invoked(context) -> None:
    assert context.exit_code == 0
    assert any(
        "install" in call and "pre-commit" in call and "pre-push" in call
        for call in context.pre_commit_calls
    )


@then('.git/hooks/pre-push runs "mise run pre-push"')
def step_hook_runs_mise(context) -> None:
    assert context.exit_code == 0
    hook = context.repo / ".git" / "hooks" / "pre-push"
    assert "exec mise run pre-push" in hook.read_text(encoding="utf-8")


@then("a pre-push hook it did not write is left alone")
def step_unmanaged_hook_left_alone(context) -> None:
    hook = context.repo / ".git" / "hooks" / "pre-push"
    custom = "#!/bin/sh\necho unmanaged\n"
    hook.write_text(custom, encoding="utf-8")
    orig_root = setup_hooks.repo_root
    orig_cwd = pathlib.Path.cwd()
    try:
        setup_hooks.repo_root = lambda: context.repo
        os.chdir(context.repo)
        rc = setup_hooks.main()
    finally:
        os.chdir(orig_cwd)
        setup_hooks.repo_root = orig_root
    assert rc == 1
    assert hook.read_text(encoding="utf-8") == custom


@then("it exits non-zero naming the file and line")
def step_leak_names_file_line(context) -> None:
    assert context.last_res.returncode != 0
    assert "leak.txt:1:" in context.last_res.stderr


@then("the matched text is not printed")
def step_leak_not_printed(context) -> None:
    combined = context.last_res.stdout + context.last_res.stderr
    assert context.leak_token not in combined


@then("the authorship check exits non-zero")
def step_authorship_nonzero(context) -> None:
    assert context.last_res.returncode != 0


@then("that alias is listed as undocumented")
def step_alias_undoc(context) -> None:
    assert any(
        name == "undoc_demo" and "undocumented" in desc
        for _, name, desc in context.alias_rows
    )


@then("AGENTS.md is unchanged")
def step_agents_unchanged(context) -> None:
    assert (context.repo / "AGENTS.md").read_text(encoding="utf-8") == "# custom agent rules\n"


@then("running init_agent_rules with FORCE=1 replaces it")
def step_agents_force_replaced(context) -> None:
    orig_root = init_agent_rules.repo_root
    orig_urlopen = init_agent_rules.urllib.request.urlopen
    orig_force = os.environ.get("FORCE")
    try:
        init_agent_rules.repo_root = lambda: context.repo
        init_agent_rules.urllib.request.urlopen = lambda *a, **k: io.BytesIO(
            b"# canonical template\n"
        )
        os.environ["FORCE"] = "1"
        rc = init_agent_rules.main()
    finally:
        init_agent_rules.repo_root = orig_root
        init_agent_rules.urllib.request.urlopen = orig_urlopen
        if orig_force is None:
            os.environ.pop("FORCE", None)
        else:
            os.environ["FORCE"] = orig_force
    assert rc == 0
    assert (context.repo / "AGENTS.md").read_text(encoding="utf-8") == "# canonical template\n"


@when("I run pre_push with mocked pre-commit returning {code:d}")
def step_run_pre_push_mocked(context, code: int) -> None:
    calls: list[tuple[str, ...]] = []
    orig_pc = pre_push.pre_commit
    orig_root = pre_push.repo_root
    orig_range = pre_push.push_range
    orig_cwd = pathlib.Path.cwd()
    try:

        def _fake_pc(*args: str, check: bool = False) -> int:
            calls.append(args)
            return code

        pre_push.pre_commit = _fake_pc
        pre_push.repo_root = lambda: context.repo
        pre_push.push_range = lambda: ["--all-files"]
        os.chdir(context.repo)
        context.pre_push_rc = pre_push.main()
        context.pre_push_calls = calls
    finally:
        os.chdir(orig_cwd)
        pre_push.pre_commit = orig_pc
        pre_push.repo_root = orig_root
        pre_push.push_range = orig_range


@then("pre_push succeeds and invokes try-repo for leak-scan and noreply-author")
def step_pre_push_try_repo_ok(context) -> None:
    assert context.pre_push_rc == 0
    assert any("try-repo" in c and "leak-scan" in c for c in context.pre_push_calls)
    assert any("try-repo" in c and "noreply-author" in c for c in context.pre_push_calls)


@then("pre_push exits non-zero")
def step_pre_push_fails(context) -> None:
    assert context.pre_push_rc != 0


@when("I inspect tasks.toml")
def step_inspect_tasks_toml(context) -> None:
    context.tasks_data = tomllib.loads((REPO_ROOT / "tasks.toml").read_text(encoding="utf-8"))


@then("all six global tasks have descriptions and existing scripts")
def step_all_tasks_valid(context) -> None:
    for name in ("setup", "pre-push", "help", "init-agent-rules", "sync-agents", "cleanroom"):
        assert name in context.tasks_data, f"Missing task {name}"
        task = context.tasks_data[name]
        assert task.get("description", "").strip()
        match = re.search(r"scripts/([A-Za-z0-9_]+\.py)", task.get("run", ""))
        assert match and (REPO_ROOT / "scripts" / match.group(1)).is_file()


@when("I run pre_push with a failing gate hook")
def step_run_pre_push_failing(context) -> None:
    orig_root = pre_push.repo_root
    orig_pre_commit = pre_push.pre_commit
    orig_range = pre_push.push_range
    orig_cwd = pathlib.Path.cwd()
    try:
        pre_push.repo_root = lambda: context.repo
        pre_push.push_range = lambda: ["--all-files"]
        pre_push.pre_commit = lambda *a, **k: 1
        os.chdir(context.repo)
        context.pre_push_rc = pre_push.main()
    finally:
        os.chdir(orig_cwd)
        pre_push.repo_root = orig_root
        pre_push.pre_commit = orig_pre_commit
        pre_push.push_range = orig_range


@then("pre_push exits non-zero reporting the failed hook")
def step_pre_push_failed(context) -> None:
    assert context.pre_push_rc == 1


@given("a temporary repo with a Pipfile referencing ruff and pytest")
def step_repo_with_pipfile(context) -> None:
    context.repo = pathlib.Path(context._tmpdir.name) / "pipenv_repo"
    _init_repo(context.repo)
    (context.repo / "tests").mkdir()
    (context.repo / "Pipfile").write_text(
        '[dev-packages]\nruff = "*"\npytest = "*"\n',
        encoding="utf-8",
    )


@when("I run pre_push python_checks with pipenv available")
def step_run_python_checks_pipenv(context) -> None:
    calls: list[tuple[str, ...]] = []
    orig_which = pre_push.shutil.which
    orig_run = pre_push.run

    def _fake_which(cmd: str) -> str | None:
        if cmd == "pipenv":
            return "/usr/local/bin/pipenv"
        if cmd == "uv":
            return None
        return orig_which(cmd)

    def _fake_run(*args: str, **_kwargs: object) -> int:
        calls.append(args)
        return 0

    try:
        pre_push.shutil.which = _fake_which  # type: ignore[assignment]
        pre_push.run = _fake_run
        context.python_check_failures = pre_push.python_checks(context.repo)
        context.python_check_calls = calls
    finally:
        pre_push.shutil.which = orig_which
        pre_push.run = orig_run


@then("pre_push invokes pipenv run for ruff and pytest")
def step_assert_pipenv_invoked(context) -> None:
    assert context.python_check_failures == []
    assert ("pipenv", "run", "ruff", "check", ".") in context.python_check_calls
    assert any(
        len(c) >= 3 and c[:3] == ("pipenv", "run", "pytest")
        for c in context.python_check_calls
    )
