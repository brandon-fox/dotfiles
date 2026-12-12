"""Unit and integration tests for global mise task runners in scripts/."""

from __future__ import annotations

import io
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tomllib
import urllib.error

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import _dotfiles  # noqa: E402
import help as help_script  # noqa: E402
import init_agent_rules  # noqa: E402
import pre_push  # noqa: E402
import setup_hooks  # noqa: E402


def _init_temp_git_repo(repo: pathlib.Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.name", "Test User"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.email", "32090240+brandon-fox@users.noreply.github.com"],
        cwd=repo,
        check=True,
        capture_output=True,
    )


def test_all_dotfiles_aliases_are_documented(monkeypatch) -> None:
    monkeypatch.setattr(help_script, "DOTFILES", REPO_ROOT)
    rows = help_script.aliases()
    shells = {row[0] for row in rows}
    names = {row[1] for row in rows}
    assert "shell" in shells
    assert "powershell" in shells
    assert "mr" in names and "mh" in names
    undocumented = [row for row in rows if "undocumented" in row[2]]
    assert undocumented == [], f"Undocumented aliases: {undocumented}"


def test_help_flags_undocumented_alias(tmp_path: pathlib.Path, monkeypatch) -> None:
    (tmp_path / "shell").mkdir()
    (tmp_path / "shell" / "aliases.sh").write_text("alias foo='echo bar'\n", encoding="utf-8")
    monkeypatch.setattr(help_script, "DOTFILES", tmp_path)
    rows = help_script.aliases()
    assert rows == [("shell", "foo", "(undocumented: add a # comment)")]


def test_help_handles_missing_mise(monkeypatch, capsys) -> None:
    def _raise(*args, **kwargs):
        raise FileNotFoundError("mise")

    monkeypatch.setattr(help_script, "DOTFILES", REPO_ROOT)
    monkeypatch.setattr(help_script.subprocess, "run", _raise)
    assert help_script.main() == 0
    out = capsys.readouterr().out
    assert "mise not installed" in out
    assert "Aliases" in out


def test_setup_hooks_installs_and_preserves_unmanaged_hook(
    tmp_path: pathlib.Path,
    monkeypatch,
) -> None:
    repo = tmp_path / "repo"
    _init_temp_git_repo(repo)
    monkeypatch.chdir(repo)
    monkeypatch.setattr(setup_hooks, "repo_root", lambda: repo)

    assert setup_hooks.main() == 0
    hook = repo / ".git" / "hooks" / "pre-push"
    text = hook.read_text(encoding="utf-8")
    assert setup_hooks.MARKER in text
    assert "${HOME}/.local/bin" in text
    assert "exec mise run pre-push" in text

    custom = "#!/bin/sh\necho custom-hook\n"
    hook.write_text(custom, encoding="utf-8")
    assert setup_hooks.main() == 1
    assert hook.read_text(encoding="utf-8") == custom


def test_pre_push_windows_basetemp_and_behave_discovery(tmp_path: pathlib.Path) -> None:
    win_args = pre_push._pytest_args("win32")
    assert win_args[0] == "pytest"
    assert any(arg.startswith("--basetemp=") for arg in win_args)

    lin_args = pre_push._pytest_args("linux")
    assert lin_args == ("pytest", "-q")

    (tmp_path / "tests" / "features" / "steps").mkdir(parents=True)
    assert pre_push._behave_spec(tmp_path) == (True, ("behave", "tests/features"))

    (tmp_path / "features" / "steps").mkdir(parents=True)
    assert pre_push._behave_spec(tmp_path) == (True, ("behave",))


def test_init_agent_rules_preserves_custom_unless_force(
    tmp_path: pathlib.Path,
    monkeypatch,
) -> None:
    repo = tmp_path / "repo"
    _init_temp_git_repo(repo)
    agents = repo / "AGENTS.md"
    agents.write_text("# custom rules\n", encoding="utf-8")

    class _Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(init_agent_rules, "repo_root", lambda: repo)
    monkeypatch.setattr(
        init_agent_rules.urllib.request,
        "urlopen",
        lambda *args, **kwargs: _Resp(b"# canonical rules\n"),
    )
    monkeypatch.delenv("FORCE", raising=False)
    assert init_agent_rules.main() == 0
    assert agents.read_text(encoding="utf-8") == "# custom rules\n"

    monkeypatch.setenv("FORCE", "1")
    assert init_agent_rules.main() == 0
    assert agents.read_text(encoding="utf-8") == "# canonical rules\n"


def test_init_agent_rules_handles_network_error(
    tmp_path: pathlib.Path,
    monkeypatch,
    capsys,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(init_agent_rules, "repo_root", lambda: repo)

    def _offline(*args, **kwargs):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(init_agent_rules.urllib.request, "urlopen", _offline)
    assert init_agent_rules.main() == 1
    assert "DOTFILES_CA_BUNDLE" in capsys.readouterr().err
    assert len(_dotfiles.REPO_TEMPLATE_REV) == 40


def test_tasks_toml_defines_all_tasks_with_existing_scripts() -> None:
    data = tomllib.loads((REPO_ROOT / "tasks.toml").read_text(encoding="utf-8"))
    expected = {"setup", "pre-push", "help", "init-agent-rules", "sync-agents", "cleanroom"}
    assert expected.issubset(set(data.keys()))
    for name in expected:
        task = data[name]
        assert task.get("description", "").strip(), f"Task {name} missing description"
        assert task.get("dir") == "{{cwd}}", f"Task {name} must run in {{cwd}}"
        match = re.search(r"scripts/([A-Za-z0-9_]+\.py)", task.get("run", ""))
        assert match, f"Task {name} run command does not reference scripts/*.py"
        assert (REPO_ROOT / "scripts" / match.group(1)).is_file()


def test_pre_push_gate_delegates_and_blocks_on_failure(
    tmp_path: pathlib.Path,
    monkeypatch,
) -> None:
    repo = tmp_path / "repo"
    _init_temp_git_repo(repo)
    calls: list[tuple[str, ...]] = []

    def _record(rc: int):
        def _fn(*a: str, **_k: object) -> int:
            calls.append(a)
            return rc

        return _fn

    # Without .pre-commit-config.yaml -> uses try-repo for each GATE_HOOK
    monkeypatch.setattr(pre_push, "push_range", lambda: ["--all-files"])
    monkeypatch.setattr(pre_push, "pre_commit", _record(0))
    assert pre_push.gate(repo) == []
    assert any("try-repo" in c and "leak-scan" in c for c in calls)
    assert any("try-repo" in c and "noreply-author" in c for c in calls)

    # With .pre-commit-config.yaml referencing repo-template -> runs pre-push stage
    calls.clear()
    (repo / ".pre-commit-config.yaml").write_text(
        "repos:\n  - repo: https://github.com/brandon-fox/repo-template\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(pre_push, "pre_commit", _record(1))
    failed = pre_push.gate(repo)
    assert failed == ["pre-commit (pre-push stage)"]
    assert any("run" in c and "pre-push" in c for c in calls)

    # main() returns 1 when gate fails and 0 when clean
    monkeypatch.chdir(repo)
    monkeypatch.setattr(pre_push, "repo_root", lambda: repo)
    assert pre_push.main() == 1
    monkeypatch.setattr(pre_push, "pre_commit", lambda *a, **k: 0)
    assert pre_push.main() == 0


def test_live_mise_tasks_ls_when_mise_installed() -> None:
    mise_exe = shutil.which("mise")
    if not mise_exe:
        exe_name = "mise.exe" if sys.platform == "win32" else "mise"
        local = pathlib.Path.home() / ".local" / "bin" / exe_name
        if local.is_file():
            mise_exe = str(local)
    if not mise_exe:
        return
    env = os.environ.copy()
    env["DOTFILES_DIR"] = str(REPO_ROOT)
    env["MISE_GLOBAL_CONFIG_FILE"] = str(REPO_ROOT / "config" / "mise" / "config.toml")
    env["MISE_TRUSTED_CONFIG_PATHS"] = os.pathsep.join(
        (str(REPO_ROOT), str(REPO_ROOT / "config" / "mise"))
    )
    proc = subprocess.run(
        [mise_exe, "tasks", "ls"],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    for name in ("setup", "pre-push", "help", "init-agent-rules", "sync-agents", "cleanroom"):
        assert name in proc.stdout
