"""Installing over a company-managed home must lose nothing."""

from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT, find_bash, isolated_bash_env, to_bash_path

BASH_EXE = find_bash()
POSIX = sys.platform != "win32"
pytestmark = pytest.mark.skipif(BASH_EXE is None, reason="No bash executable available")
posix_only = pytest.mark.skipif(not POSIX, reason="needs symlinks and file modes")

ZSHRC = "export COMPANY_ZSH=1"  # no trailing newline, on purpose
GITCONFIG = """[user]
\tname = Test User
[pull]
\trebase = false
[core]
\texcludesFile = ~/company-ignore
\tautocrlf = false
"""
MISE = '[settings]\nstatus.show_env = true\n[tools]\njq = "1.7.1"\n'


def find_python39() -> str | None:
    """A real 3.9, the version Apple ships with its command line tools."""
    candidates = ["/usr/bin/python3", shutil.which("python3.9")]
    if uv := shutil.which("uv"):
        cmd = [uv, "python", "find", "--no-project", "3.9"]
        candidates.append(subprocess.run(cmd, capture_output=True, text=True).stdout.strip())
    probe = "import sys; sys.exit(sys.version_info[:2] != (3, 9))"
    for exe in candidates:
        if exe and pathlib.Path(exe).is_file():
            if subprocess.run([exe, "-c", probe]).returncode == 0:
                return exe
    return None


class CompanyHome:
    """A home folder that already holds employer settings."""

    def __init__(self, root: pathlib.Path, python: str | None = sys.executable) -> None:
        self.home = root / "ho#me"  # git reads an unquoted # as a comment
        self.bin = root / "bin"
        self.bin.mkdir()
        for name in ("python3", "python"):
            body = "exit 1"
            if python:
                body = f'exec "{to_bash_path(pathlib.Path(python), BASH_EXE)}" "$@"'
            self._write(self.bin / name, f"#!/bin/sh\n{body}\n").chmod(0o755)
        self.file(".gitconfig", GITCONFIG)
        self.file(".bashrc", "export COMPANY_BASH=1\n\n")
        self.file(".profile", "export COMPANY_PROFILE=1\n")
        self.file(".config/mise/config.toml", MISE)
        self.file(".config/git/ignore", "*.company\n")
        self.file(".claude/CLAUDE.md", "# Company rules\n\nKeep me.\n\n\n")
        self.file(".claude/skills/grill-me/SKILL.md", "company version\n")
        self.file(".claude/skills/grill-me/notes.md", "my notes\n")
        self.file(".gemini/config/skills.json", '{"entries":[{"path":"~/company-skills"}]}')
        if POSIX:
            self.file("managed/zshrc", ZSHRC).chmod(0o600)
            (self.home / ".zshrc").symlink_to("managed/zshrc")
        else:
            self.file(".zshrc", ZSHRC)

    @staticmethod
    def _write(path: pathlib.Path, text: str) -> pathlib.Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
        return path

    def file(self, rel: str, text: str) -> pathlib.Path:
        return self._write(self.home / rel, text)

    def read(self, rel: str) -> str:
        return (self.home / rel).read_bytes().decode()

    def tree(self) -> dict[str, tuple[object, ...]]:
        """Every path with its type, mode and exact content."""
        found: dict[str, tuple[object, ...]] = {}
        for path in sorted(self.home.rglob("*")):
            rel = path.relative_to(self.home).as_posix()
            mode = path.lstat().st_mode if POSIX else 0
            if path.is_symlink():
                found[rel] = ("link", os.readlink(path))
            elif path.is_dir():
                found[rel] = ("dir", mode)
            else:
                found[rel] = ("file", mode, path.read_bytes())
        return found

    def run(self, script: str) -> subprocess.CompletedProcess[str]:
        assert BASH_EXE is not None
        env = isolated_bash_env(self.home, BASH_EXE)
        path = [d for d in env["PATH"].split(os.pathsep) if not shutil.which("mise", path=d)]
        env["PATH"] = os.pathsep.join([str(self.bin), *path])
        for var in [v for v in env if v.startswith("GIT_CONFIG")]:
            env.pop(var)
        env["GIT_CONFIG_NOSYSTEM"] = "1"
        return subprocess.run(
            [BASH_EXE, "-c", script],
            cwd=self.home, env=env, capture_output=True, text=True, check=False,
        )

    def installer(self, args: str) -> subprocess.CompletedProcess[str]:
        return self.run(f'"{to_bash_path(REPO_ROOT, BASH_EXE)}/install.sh" {args}')

    def install(self, args: str = "--profile work --agents all --yes") -> str:
        res = self.installer(args)
        assert res.returncode == 0, res.stdout + res.stderr
        return res.stdout + res.stderr

    def git(self, key: str) -> str:
        return self.run(f"git config --get {key}").stdout.strip()


pythons = pytest.mark.parametrize("python", [sys.executable, None], ids=["python", "no-python"])


def test_dry_run_changes_nothing(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    before = box.tree()
    box.install("--profile work --agents ' all ' --dry-run --yes")
    assert box.tree() == before


def test_existing_git_settings_win(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    box.install()
    assert box.git("pull.rebase") == "false"
    assert box.git("core.excludesFile") == "~/company-ignore"
    assert box.git("core.autocrlf") == "false"
    assert box.git("rerere.enabled") == "true", "unset options still get the dotfiles default"


def test_work_install_keeps_existing_configs_and_skills(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    out = box.install()
    assert box.read(".config/mise/config.toml") == MISE
    assert box.read(".config/git/ignore") == "*.company\n"
    assert box.read(".claude/skills/grill-me/SKILL.md") == "company version\n"
    assert box.read(".claude/skills/grill-me/notes.md") == "my notes\n"
    assert out.count("Kept your existing") >= 3
    assert (box.home / ".config" / "agents" / "skills" / "grill-me" / "SKILL.md").is_file()


@posix_only
@pythons
@pytest.mark.parametrize("mode", [0o644, 0], ids=["readable", "unreadable"])
def test_reinstall_keeps_a_skill_you_replaced_with_your_own(
    tmp_path: pathlib.Path, python: str | None, mode: int
) -> None:
    box = CompanyHome(tmp_path, python)
    box.install()
    skill = ".claude/skills/corp-tls-proxy-debug"
    (box.home / skill).unlink()
    # Same size as the shipped file, so comparing them has to read it
    size = (REPO_ROOT / "skills" / "corp-tls-proxy-debug" / "SKILL.md").stat().st_size
    mine = box.file(f"{skill}/SKILL.md", "x" * size)
    mine.chmod(mode)
    box.install()
    mine.chmod(0o644)
    assert mine.read_text() == "x" * size


@posix_only
def test_git_bash_still_updates_copies_from_an_older_install(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path, None)
    box._write(box.bin / "cygpath", '#!/bin/sh\necho "$2"\n').chmod(0o755)
    skill = ".config/agents/skills/grill-me/SKILL.md"
    box.file(skill, "older version\n")
    marker = '{\n  "managed": [\n    "grill-me"\n  ]\n}\n'
    box.file(".config/agents/skills/.dotfiles-managed.json", marker)
    res = box.run(f'MSYSTEM=MINGW64 "{REPO_ROOT}/install.sh" --profile work --yes')
    assert res.returncode == 0, res.stderr
    assert box.read(skill) != "older version\n"


def test_new_bash_profile_does_not_hide_profile(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    box.install()
    show = '. "$HOME/.bash_profile"; echo "got=$COMPANY_PROFILE"'
    assert box.run(show).stdout.strip() == "got=1"
    # Another tool adding a line must not make the next update drop it
    with (box.home / ".bash_profile").open("ab") as fh:
        fh.write(b"export TOOL=1\n")
    box.install()
    assert box.run(show).stdout.strip() == "got=1"


@posix_only
def test_install_writes_through_a_linked_rc_file(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    box.install()
    assert (box.home / ".zshrc").is_symlink()
    assert "brandon-fox/dotfiles" in box.read("managed/zshrc")


@pytest.mark.parametrize("older", [False, True], ids=["new", "older-install"])
def test_an_include_added_later_survives(tmp_path: pathlib.Path, older: bool) -> None:
    box = CompanyHome(tmp_path)
    box.file("mine/config/git/config", "[alias]\n\tmine = status\n")
    if older:
        include = f"[include]\n\tpath = {to_bash_path(REPO_ROOT, BASH_EXE)}/config/git/config\n"
        box.file(".gitconfig", f"{GITCONFIG}\n{include}")
    else:
        box.install()
    box.run("git config --global --add include.path '~/mine/config/git/config'")
    box.install()
    assert box.git("alias.mine") == "status"


def test_profile_from_the_environment_gets_work_protection(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    res = box.run(f'DOTFILES_PROFILE=work "{to_bash_path(REPO_ROOT, BASH_EXE)}/install.sh" --yes')
    assert res.returncode == 0, res.stderr
    assert box.read(".config/dotfiles/profile").strip() == "work"
    assert box.read(".config/mise/config.toml") == MISE


@pythons
def test_overlay_wins_over_company_settings(tmp_path: pathlib.Path, python: str | None) -> None:
    box = CompanyHome(tmp_path, python)
    box._write(box.bin / "ln", "#!/bin/sh\nexit 1\n").chmod(0o755)  # copies, not links
    overlay = tmp_path / "overlay"
    box._write(overlay / "gitconfig", "[fetch]\n\tprune = true\n[user]\n\tname = Work\n")
    box._write(overlay / "skills" / "corp-tls-proxy-debug" / "SKILL.md", "private\n")
    box.install(
        f'--profile work --agents claude --overlay "{to_bash_path(overlay, BASH_EXE)}" --yes'
    )
    assert box.git("fetch.prune") == "true"
    assert box.git("user.name") == "Work", "the overlay is the place for a work identity"
    assert box.read(".claude/skills/corp-tls-proxy-debug/SKILL.md") == "private\n"


def test_include_from_an_older_install_moves_only_on_a_work_machine(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    include = f"[include]\n\tpath = {to_bash_path(REPO_ROOT, BASH_EXE)}/config/git/config\n"
    box.file(".gitconfig", f"{GITCONFIG}\n{include}")
    box.install("--profile personal --yes")
    assert box.read(".gitconfig") == f"{GITCONFIG}\n{include}"
    box.install()
    assert box.git("pull.rebase") == "false"
    assert box.read(".gitconfig").count("/config/git/config") == 1


@pytest.mark.parametrize("damage", ["swapped", "markdown", "read-only", "dangling"])
def test_install_changes_nothing_when_a_file_is_unsafe_to_edit(
    tmp_path: pathlib.Path, damage: str
) -> None:
    box = CompanyHome(tmp_path)
    if damage == "swapped":
        block = "# <<< brandon-fox/dotfiles <<<\na\n# >>> brandon-fox/dotfiles >>>\nmine\n"
        box.file(".bashrc", block)
    elif damage == "markdown":
        box.file(".claude/CLAUDE.md", "  <!-- >>> brandon-fox/dotfiles >>> -->\r\nmine\r\n")
    elif not POSIX or (damage == "read-only" and os.geteuid() == 0):
        pytest.skip("needs POSIX and a non-root user")
    elif damage == "read-only":
        (box.home / ".bashrc").chmod(0o400)
    else:
        (box.home / ".bashrc").unlink()
        (box.home / ".bashrc").symlink_to("missing/bashrc")
    before = box.tree()
    res = box.installer("--profile work --agents claude --yes")
    assert res.returncode != 0
    assert "Nothing changed" in res.stderr
    assert ("CLAUDE.md" if damage == "markdown" else ".bashrc") in res.stderr
    assert box.tree() == before
    if damage == "markdown":
        box.install("--profile work --yes")  # not selected, so not our file to check
        assert box.read(".claude/CLAUDE.md").endswith("mine\r\n")


def test_installer_works_with_python_39(tmp_path: pathlib.Path) -> None:
    python = find_python39()
    if python is None:
        # Apple's own Python is on every macOS runner, so a missing one there is a broken check
        assert not (os.environ.get("CI") and sys.platform == "darwin")
        pytest.skip("Python 3.9 not available")
    box = CompanyHome(tmp_path, python)
    box.install()
    marker = json.loads(box.read(".config/agents/skills/.dotfiles-managed.json"))
    assert "grill-me" in marker["managed"]


def test_agent_sync_keeps_unreadable_bytes_and_broken_json(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    (box.home / ".claude" / "CLAUDE.md").write_bytes(b"caf\xe9\n")
    box.file(".gemini/config/skills.json", "{not json")
    box.install()
    assert (box.home / ".claude" / "CLAUDE.md").read_bytes().startswith(b"caf\xe9\n")
    assert box.read(".gemini/config/skills.json") == "{not json"
