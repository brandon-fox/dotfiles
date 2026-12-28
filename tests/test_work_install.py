"""Installing over a company-managed home, and removing it again, must lose nothing."""

from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT, find_bash, find_powershell, isolated_bash_env, to_bash_path

BASH_EXE = find_bash()
PWSH = find_powershell()
POSIX = sys.platform != "win32"
pytestmark = pytest.mark.skipif(BASH_EXE is None, reason="No bash executable available")
posix_only = pytest.mark.skipif(not POSIX, reason="needs symlinks and file modes")

ZSHRC = "export COMPANY_ZSH=1"  # no trailing newline, on purpose
GITCONFIG = """[user]
\tname = Test User
\tsigningkey = ABC123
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
        self.repo = REPO_ROOT
        self.home = root / "ho#me"  # git reads an unquoted # as a comment
        self.bin = root / "bin"
        self.bin.mkdir()
        self.system = root / "system-gitconfig"
        self.system.write_text("[fetch]\n\tprune = false\n", encoding="utf-8", newline="\n")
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

    def run(self, script: str, sandbox: tuple[str, ...] = ()) -> subprocess.CompletedProcess[str]:
        assert BASH_EXE is not None
        env = isolated_bash_env(self.home, BASH_EXE)
        path = [d for d in env["PATH"].split(os.pathsep) if not shutil.which("mise", path=d)]
        env["PATH"] = os.pathsep.join([str(self.bin), *path])
        for var in [v for v in env if v.startswith("GIT_CONFIG")]:
            env.pop(var)
        env["GIT_CONFIG_SYSTEM"] = str(self.system)
        if sandbox:  # sudo drops the environment and logs arguments, so pass no secrets
            keep = ("PATH", "HOME", "XDG_", "GIT_CONFIG_SYSTEM", "LANG", "TERM")
            passed = (f"{k}={v}" for k, v in env.items() if k.startswith(keep))
            sandbox = (*sandbox, "env", "-i", *passed)
        return subprocess.run(
            [*sandbox, BASH_EXE, "-c", script],
            cwd=self.home, env=env, capture_output=True, text=True, check=False,
        )

    def installer(self, args: str) -> subprocess.CompletedProcess[str]:
        return self.run(f'"{to_bash_path(self.repo, BASH_EXE)}/install.sh" {args}')

    def install(self, args: str = "--profile work --agents all --yes") -> str:
        res = self.installer(args)
        assert res.returncode == 0, res.stdout + res.stderr
        return res.stdout + res.stderr

    def uninstall(self, args: str = "") -> str:
        return self.install(f"--uninstall {args}")

    def attach(self, overlay: str) -> None:
        tool = f"{to_bash_path(self.repo, BASH_EXE)}/bin/dotfiles-overlay"
        res = self.run(f'"{tool}" attach "{overlay}"')
        assert res.returncode == 0, res.stdout + res.stderr

    def git(self, key: str) -> str:
        return self.run(f"git config --get {key}").stdout.strip()


def run_powershell(script: str) -> subprocess.CompletedProcess[str]:
    assert PWSH is not None
    return subprocess.run(
        [PWSH, "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        capture_output=True, text=True, check=False,
    )


def ps_install(home: pathlib.Path) -> subprocess.CompletedProcess[str]:
    return run_powershell(
        f"& '{REPO_ROOT / 'install.ps1'}' -ProfileName personal -HomeDir '{home}' "
        f"-ProfilePath '{home / 'profile.ps1'}'"
    )


pythons = pytest.mark.parametrize("python", [sys.executable, None], ids=["python", "no-python"])


@pythons
def test_install_then_uninstall_restores_every_file(
    tmp_path: pathlib.Path, python: str | None
) -> None:
    box = CompanyHome(tmp_path, python)
    before = box.tree()
    box.install()
    assert "brandon-fox/dotfiles" in box.read(".zshrc")
    box.install()  # an update reinstalls over itself
    box.uninstall()
    assert box.tree() == before


def test_uninstall_restores_a_personal_home_and_an_empty_one(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    before = box.tree()
    box.install("--profile personal --yes")
    assert box.read(".config/mise/config.toml.bak") == MISE
    box.uninstall()
    assert box.tree() == before

    shutil.rmtree(box.home)
    box.home.mkdir()
    box.install()
    box.uninstall()
    assert box.tree() == {}


def test_uninstall_keeps_what_was_added_after_the_install(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    box.install()
    for rel in (".zshrc", ".bash_profile", ".claude/CLAUDE.md"):
        with (box.home / rel).open("ab") as fh:
            fh.write(b"added later\n")
    box.run("git config --global user.email later@example.com")
    box.file(".config/dotfiles/local.env", "export MINE=1\n")
    box.file(".claude/skills/mine/SKILL.md", "mine\n")

    box.uninstall()

    assert box.read(".zshrc") == f"{ZSHRC}\nadded later\n"
    assert box.read(".bash_profile") == "added later\n"
    assert box.read(".claude/CLAUDE.md").endswith("added later\n")
    assert "brandon-fox" not in box.read(".claude/CLAUDE.md")
    assert box.git("user.email") == "later@example.com"
    assert box.read(".config/dotfiles/local.env") == "export MINE=1\n"
    assert box.read(".claude/skills/mine/SKILL.md") == "mine\n"


def test_uninstall_keeps_an_edited_config(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    box.install("--profile personal --yes")
    starship = box.home / ".config" / "starship.toml"
    starship.unlink()
    box.file(".config/starship.toml", "# my prompt\n")
    box.uninstall()
    assert box.read(".config/starship.toml") == "# my prompt\n"


@pytest.mark.parametrize("profile", ["work", "personal"])
def test_a_config_added_after_the_install_survives(tmp_path: pathlib.Path, profile: str) -> None:
    box = CompanyHome(tmp_path)
    box.install(f"--profile {profile} --yes")
    (box.home / ".config/starship.toml").unlink()
    box.file(".config/starship.toml", "# mine\n")
    box.install(f"--profile {profile} --yes")
    if profile == "work":
        assert box.read(".config/starship.toml") == "# mine\n"
    box.uninstall()
    assert box.read(".config/starship.toml") == "# mine\n"


@posix_only
def test_uninstall_keeps_your_own_skill_link_and_overlay_setting(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    env = 'export DOTFILES_OVERLAY_DIR="/corp"\nexport Z=1\n'
    box.file(".config/dotfiles/local.env", env)
    box.file(".config/agents/mine.md", "mine\n")  # someone else's folder is not an older install
    gemini = '{"entries":[{"path":"~/company/agents/skills"}]}'
    box.file(".gemini/config/skills.json", gemini)
    box.install()
    link = box.home / ".claude/skills/mise-cross-platform"
    link.unlink()
    link.symlink_to(tmp_path)
    box.uninstall()
    assert link.is_symlink()
    assert box.read(".config/dotfiles/local.env") == env
    assert box.read(".gemini/config/skills.json") == gemini


def test_uninstall_reports_what_it_cannot_undo(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    box.install("--profile work --yes")
    box.file(".gemini/config/skills.json", '{"entries":[{"path":"~/.config/agents/skills"}]}')
    script = f'"{to_bash_path(REPO_ROOT, BASH_EXE)}/install.sh" --uninstall'
    before = box.tree()
    res = box.run(f'XDG_CONFIG_HOME="$HOME/other" {script}')
    assert res.returncode == 1
    assert "XDG_CONFIG_HOME=" in res.stderr
    assert box.tree() == before
    assert "Remove it by hand" in box.uninstall()


def test_dry_runs_change_nothing(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    before = box.tree()
    box.install("--profile work --agents ' all ' --dry-run --yes")
    assert box.tree() == before
    box.install()
    installed = box.tree()
    assert "[dry-run]" in box.uninstall("--dry-run")
    assert box.tree() == installed


def test_existing_git_settings_win(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    box.install()
    assert box.git("pull.rebase") == "false"
    assert box.git("core.excludesFile") == "~/company-ignore"
    assert box.git("core.autocrlf") == "false"
    assert box.git("fetch.prune") == "false", "system-wide company setting was overridden"
    assert box.git("gpg.format") == "openpgp", "an existing GPG key must keep signing"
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
    box.uninstall()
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


@pythons
def test_a_skill_dropped_from_the_repo_is_removed(
    tmp_path: pathlib.Path, python: str | None
) -> None:
    box = CompanyHome(tmp_path, python)
    box.repo = tmp_path / "clone"
    ignore = shutil.ignore_patterns(".git", ".venv", "*_cache", "__pycache__")
    shutil.copytree(REPO_ROOT, box.repo, symlinks=True, ignore=ignore)
    for name in ("dropped", "mine"):
        box._write(box.repo / "skills" / name / "SKILL.md", f"{name}\n")
    box.install()
    skills = box.home / ".claude" / "skills"
    assert (skills / "dropped" / "SKILL.md").is_file()
    if POSIX:  # where skills are links, a real folder is the user's own
        (skills / "mine").unlink()
        box.file(".claude/skills/mine/SKILL.md", "my version\n")

    shutil.rmtree(box.repo / "skills" / "dropped")
    box.install()

    assert not os.path.lexists(skills / "dropped")
    assert (skills / "mine").is_dir()
    assert (skills / "corp-tls-proxy-debug" / "SKILL.md").is_file()


def test_files_of_an_unselected_agent_are_ignored(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    (box.home / ".codex" / "AGENTS.md").mkdir(parents=True)  # not editable, and not ours to edit
    before = box.tree()
    box.install("--profile work --agents claude --yes")
    box.uninstall()
    assert box.tree() == before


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


@pytest.mark.parametrize("system", ["[fetch]\n\tprune\n", "[fetch]\n\tprune = true\n"])
def test_company_switches_written_either_way_are_kept(tmp_path: pathlib.Path, system: str) -> None:
    box = CompanyHome(tmp_path)
    box._write(box.system, system + "[rerere]\n\tenabled = false\n")
    box.install()
    assert box.run("git config --type=bool --get fetch.prune").stdout.strip() == "true"
    assert box.git("rerere.enabled") == "false"


def test_ssh_signing_key_keeps_the_ssh_default(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    box.file(".gitconfig", "[user]\n\tsigningkey = ~/.ssh/id_ed25519.pub\n")
    box.install()
    assert box.git("gpg.format") == "ssh"


def test_signing_with_the_default_gpg_key_still_works(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    box.file(".gitconfig", "[commit]\n\tgpgsign = true\n")
    box.install()
    assert box.git("gpg.format") == "openpgp"


def test_include_from_powershell_is_recognised(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    path = f"{REPO_ROOT.as_posix()}/config/git/defaults"
    box.file(".gitconfig", f"[include]\r\n\tpath = {path}\r\n{GITCONFIG}")
    box.install()
    assert box.git("fetch.prune") == "false"
    box.uninstall()
    assert box.read(".gitconfig") == GITCONFIG


def test_push_block_covers_url_shorthands(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    host = "git@" + "github.com:"
    box.file(".gitconfig", f'[url "{host}"]\n\tinsteadOf = gh:\n')
    box.install()
    for url, blocked in (("gh:brandon-fox/x", True), ("gh:someone/x", False)):
        shown = box.run(
            f"rm -rf r; git init -q r; cd r; git remote add o {url}; git remote get-url --push o"
        ).stdout
        assert ("push-blocked" in shown) == blocked


def test_work_profile_refuses_a_git_that_is_too_old(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    real = box.run("command -v git").stdout.strip()
    fake = f'#!/bin/sh\nunset GIT_CONFIG_GLOBAL\nexec "{real}" "$@"\n'
    box._write(box.bin / "git", fake).chmod(0o755)
    before = box.tree()
    # Git for Windows puts its own git first when bash starts, so set PATH inside the shell
    path = f'PATH="{to_bash_path(box.bin, BASH_EXE)}:$PATH"'
    script = f'"{to_bash_path(REPO_ROOT, BASH_EXE)}/install.sh" --profile work --yes'
    assert "2.32" in box.run(f"{path} {script}").stderr
    assert box.tree() == before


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
    box.uninstall()
    assert box.git("alias.mine") == "status"
    assert "dotfiles" not in box.read(".gitconfig")


def test_profile_from_the_environment_gets_work_protection(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    res = box.run(f'DOTFILES_PROFILE=work "{to_bash_path(REPO_ROOT, BASH_EXE)}/install.sh" --yes')
    assert res.returncode == 0, res.stderr
    assert box.read(".config/dotfiles/profile").strip() == "work"
    assert box.read(".config/mise/config.toml") == MISE


@pythons
def test_overlay_wins_over_company_settings_and_detaches(
    tmp_path: pathlib.Path, python: str | None
) -> None:
    box = CompanyHome(tmp_path, python)
    links = POSIX and python is not None
    if not links:
        box._write(box.bin / "ln", "#!/bin/sh\nexit 1\n").chmod(0o755)  # copies, not links
    box.file(".config/dotfiles/local.env", "export MINE=1")
    before = box.tree()
    overlay = tmp_path / "overlay"
    settings = "[fetch]\n\tprune = true\n[user]\n\tname = Work\n[http]\n\textraHeader = X-Test: 1\n"
    box._write(overlay / "gitconfig", settings)
    box._write(overlay / "skills" / "corp-tls-proxy-debug" / "SKILL.md", "private\n")
    box.install(
        f'--profile work --agents claude --overlay "{to_bash_path(overlay, BASH_EXE)}" --yes'
    )
    assert box.git("fetch.prune") == "true"
    assert box.git("user.name") == "Work", "the overlay is the place for a work identity"
    assert box.run("git config --get-all http.extraHeader").stdout == "X-Test: 1\n", "sent once"
    assert box.read(".claude/skills/corp-tls-proxy-debug/SKILL.md") == "private\n"
    box.uninstall()
    after = box.tree()
    # Copies from an overlay stay behind rather than being guessed at
    assert after == before if links else before.items() <= after.items()


def test_first_install_downloads_with_the_company_certificate(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    overlay = tmp_path / "overlay"
    box._write(overlay / "certs" / "ca-bundle.pem", "company\n")
    show = 'cat "$MISE_EXTRA_CA_CERTS" "$CURL_CA_BUNDLE"; echo "system=$UV_SYSTEM_CERTS"'
    fake = f'#!/bin/sh\n[ "$1" != install ] || {{ {show}; }}\n'
    box._write(box.bin / "mise", fake).chmod(0o755)
    attach = f'--overlay "{to_bash_path(overlay, BASH_EXE)}"'
    install = f"--profile work {attach} --install-mise --yes"
    assert "company\ncompany\nsystem=true\n" in box.install(install)

    # An open shell still holds the old certificate, and this overlay folder cannot become a link
    link = box.home / ".config/dotfiles/overlay"
    if link.is_symlink():
        link.unlink()  # Git Bash on Windows makes a folder in the first place
    box.file(".config/dotfiles/overlay/gitconfig", "")
    old = box.file("old.pem", "old\n")
    stale = f'export DOTFILES_CA_BUNDLE="{to_bash_path(old, BASH_EXE)}"; '
    stale += 'export MISE_EXTRA_CA_CERTS="$DOTFILES_CA_BUNDLE"; '
    stale += 'export CURL_CA_BUNDLE="$DOTFILES_CA_BUNDLE"; '
    script = f'"{to_bash_path(REPO_ROOT, BASH_EXE)}/install.sh"'
    assert "company\ncompany\n" in box.run(f"{stale}{script} {install}").stdout

    # A path relative to the current folder still works for the tools, which install from home
    box.file("work/relative.pem", "relative\n")
    relative = "cd work && DOTFILES_CA_BUNDLE=relative.pem "
    plain = "--profile work --install-mise --yes"
    assert "relative\nrelative\n" in box.run(f"{relative}{script} {plain}").stdout

    # What local.env sets wins, as it does in a new shell
    saved = 'export DOTFILES_CA_BUNDLE="$HOME/old.pem"\nexport UV_SYSTEM_CERTS=false\n'
    box.file(".config/dotfiles/local.env", saved)
    assert "old\nold\nsystem=false\n" in box.install(plain)

    # A fallback in local.env keeps the value that is already set, and a preview runs none of it
    fallback = 'export UV_SYSTEM_CERTS="${UV_SYSTEM_CERTS:-false}"\ntouch "$HOME/ran"\n'
    box.file(".config/dotfiles/local.env", fallback)
    preview = "--profile work --skip-mise --dry-run"
    assert box.run(f"{script} {preview}").returncode == 0
    assert not (box.home / "ran").exists()
    kept = box.run(f"UV_SYSTEM_CERTS=true {script} {plain}")
    assert "system=true\n" in kept.stdout


def test_include_from_an_older_install_moves_only_on_a_work_machine(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    include = f"[include]\n\tpath = {REPO_ROOT.as_posix()}/config/git/config\n"
    box.file(".gitconfig", f"{GITCONFIG}\n{include}")
    box.install("--profile personal --yes")
    assert box.read(".gitconfig") == f"{GITCONFIG}\n{include}"
    assert box.git("rerere.enabled") == "true", "the old entry point still loads the defaults"
    box.install()
    assert box.git("pull.rebase") == "false"
    assert box.read(".gitconfig").count("/config/git/") == 1
    box.uninstall()
    assert box.read(".gitconfig") == GITCONFIG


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


@pytest.mark.parametrize(
    "url",
    ["https://github.com/brandon-fox/dotfiles.git", "git@" + "github.com:brandon-fox/dotfiles.git"],
)
def test_push_from_a_work_machine_is_refused(tmp_path: pathlib.Path, url: str) -> None:
    box = CompanyHome(tmp_path)
    push = (
        f"git init -q r && cd r && git remote add origin {url} && "
        "git remote get-url --push origin && git remote get-url origin"
    )
    box.install()
    res = box.run(push)
    pushed_to, fetched_from = res.stdout.split()
    assert "push-blocked-on-work-profile" in pushed_to
    assert fetched_from == url, "updates must still arrive"
    refused = box.run(
        "cd r && git -c user.name=t -c user.email=t@example.com -c commit.gpgsign=false "
        "commit -q --allow-empty -m x && git push origin HEAD"
    )
    assert refused.returncode != 0
    assert "push-blocked-on-work-profile" in refused.stderr

    box.install("--profile personal --yes")
    assert box.run("cd r && git remote get-url --push origin").stdout.strip() == url


def test_installer_works_with_python_39(tmp_path: pathlib.Path) -> None:
    python = find_python39()
    if python is None:
        # Apple's own Python is on every macOS runner, so a missing one there is a broken check
        assert not (os.environ.get("CI") and sys.platform == "darwin")
        pytest.skip("Python 3.9 not available")
    box = CompanyHome(tmp_path, python)
    before = box.tree()
    box.install()
    marker = json.loads(box.read(".config/agents/skills/.dotfiles-managed.json"))
    assert "grill-me" in marker["managed"]
    box.uninstall()
    assert box.tree() == before


def test_agent_sync_keeps_unreadable_bytes_and_broken_json(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    (box.home / ".claude" / "CLAUDE.md").write_bytes(b"caf\xe9\n")
    box.file(".gemini/config/skills.json", "{not json")
    before = box.tree()
    box.install()
    assert (box.home / ".claude" / "CLAUDE.md").read_bytes().startswith(b"caf\xe9\n")
    assert box.read(".gemini/config/skills.json") == "{not json"
    box.uninstall()
    assert box.tree() == before


@pytest.mark.skipif(PWSH is None, reason="No PowerShell available")
@pythons
def test_powershell_install_keeps_git_settings_and_skills(
    tmp_path: pathlib.Path, python: str | None
) -> None:
    assert PWSH is not None
    box = CompanyHome(tmp_path, python)
    env = {**os.environ, "HOME": str(box.home), "USERPROFILE": str(box.home)}
    hide = "" if python else "function Resolve-DotfilesPython { $null }; "
    helpers = REPO_ROOT / "powershell" / "helpers.ps1"
    for script in (
        f"& '{REPO_ROOT / 'install.ps1'}' -ProfileName work -HomeDir '{box.home}' "
        f"-ProfilePath '{box.home / 'profile.ps1'}'",
        f". '{helpers}'; {hide}Sync-DotfilesAgents -HomeDir '{box.home}' -Agents claude "
        f"-ProfileName work -DotfilesDir '{REPO_ROOT}'",
    ):
        res = subprocess.run(
            [PWSH, "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
            env=env, capture_output=True, text=True, check=False,
        )
        assert res.returncode == 0, res.stdout + res.stderr
    assert box.git("pull.rebase") == "false"
    assert box.git("rerere.enabled") == "true"
    assert box.read(".claude/skills/grill-me/SKILL.md") == "company version\n"
    assert box.read(".claude/skills/grill-me/notes.md") == "my notes\n"
    assert (box.home / ".claude" / "skills" / "corp-tls-proxy-debug" / "SKILL.md").is_file()


@pytest.mark.skipif(PWSH is None, reason="No PowerShell available")
def test_powershell_agent_sync_leaves_a_damaged_file_alone(tmp_path: pathlib.Path) -> None:
    box = CompanyHome(tmp_path)
    damaged = "# Mine\n<!-- >>> brandon-fox/dotfiles >>> -->\nold\nmy notes\n"
    box.file(".claude/CLAUDE.md", damaged)
    res = run_powershell(
        f"$ErrorActionPreference = 'Stop'; . '{REPO_ROOT / 'powershell' / 'helpers.ps1'}'; "
        f"function Resolve-DotfilesPython {{ $null }}; Sync-DotfilesAgents -HomeDir '{box.home}' "
        f"-Agents claude -ProfileName personal -DotfilesDir '{REPO_ROOT}'"
    )
    assert res.returncode != 0
    assert "CLAUDE.md" in res.stdout + res.stderr
    assert box.read(".claude/CLAUDE.md") == damaged


@pytest.mark.skipif(PWSH is None, reason="No PowerShell available")
def test_powershell_install_keeps_text_after_a_marker_with_an_ansi_space(
    tmp_path: pathlib.Path,
) -> None:
    # Windows PowerShell 5.1 reads this byte as a no-break space, the block check does not.
    profile = tmp_path / "profile.ps1"
    profile.write_bytes(b"# >>> brandon-fox/dotfiles >>>\xa0\nSet-Alias mine dir\n")
    res = run_powershell(
        "if ($PSVersionTable.PSVersion.Major -gt 5) { "
        "$PSDefaultParameterValues['Get-Content:Encoding'] = "
        "[System.Text.Encoding]::GetEncoding(28591) }; "
        f"& '{REPO_ROOT / 'install.ps1'}' -ProfileName personal -HomeDir '{tmp_path}' "
        f"-ProfilePath '{profile}'"
    )
    assert b"Set-Alias mine dir" in profile.read_bytes(), res.stdout + res.stderr


@pythons
def test_profile_in_local_env_decides_the_install(
    tmp_path: pathlib.Path, python: str | None
) -> None:
    box = CompanyHome(tmp_path, python)
    box.file(
        ".config/dotfiles/local.env", 'touch "$HOME/ran"\nexport DOTFILES_PROFILE="work"  # mine\n'
    )
    assert "gitconfig.work" not in box.read(".gitconfig")
    assert "Kept your existing" in box.install("--yes --dry-run")
    assert not (box.home / "ran").exists(), "a preview runs nothing of yours"
    box.install("--yes")
    assert "gitconfig.work" in box.read(".gitconfig")
    assert "Profile: Work" in box.read(".config/agents/AGENTS.md")
    assert box.read(".config/dotfiles/profile") == "work\n"
    # An explicit flag still wins
    box.install("--profile personal --yes")
    assert "gitconfig.work" not in box.read(".gitconfig")


def test_a_real_overlay_folder_in_the_default_place_can_be_attached(
    tmp_path: pathlib.Path,
) -> None:
    box = CompanyHome(tmp_path)
    box.file(".config/dotfiles/overlay/gitconfig", "[user]\n\tname = Overlay\n")
    box.attach(".config/dotfiles/overlay")
    assert "Overlay" in box.read(".config/dotfiles/overlay/gitconfig")
