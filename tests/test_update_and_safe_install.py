"""Update command, lossless reinstall, and Windows mise bootstrap tests."""

from __future__ import annotations

import functools
import http.server
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import threading
import time

import pytest

from tests.conftest import (
    REPO_ROOT,
    find_bash,
    find_powershell,
    isolated_bash_env,
    to_bash_path,
)

BASH_EXE = find_bash()
PWSH = find_powershell()
# Newer git repacks in the background after a commit, which races the local clone that follows it.
GIT_ID = ("-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false")
GIT_CONFIG = (*GIT_ID, "-c", "maintenance.auto=false")

needs_bash = pytest.mark.skipif(BASH_EXE is None, reason="No bash executable available")
needs_pwsh = pytest.mark.skipif(PWSH is None, reason="No PowerShell available")
shells = pytest.mark.parametrize(
    "shell",
    [pytest.param("bash", marks=needs_bash), pytest.param("pwsh", marks=needs_pwsh)],
)


def _git(cwd: pathlib.Path, *args: str) -> str:
    res = subprocess.run(
        ["git", *GIT_CONFIG, *args], cwd=cwd, capture_output=True, text=True, check=False
    )
    assert res.returncode == 0, f"git {args}: {res.stderr}"
    return res.stdout.strip()


class Box:
    """An upstream repo, a clone of it, and an isolated home driven by one shell."""

    def __init__(self, root: pathlib.Path, shell: str) -> None:
        self.shell = shell
        self.home = root / "home"
        self.home.mkdir()
        self.upstream = root / "upstream"
        self.clone = root / "clone"
        files = subprocess.run(
            ["git", "ls-files", "-co", "--exclude-standard"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
        for rel in files:
            if not (REPO_ROOT / rel).is_file():
                continue
            dest = self.upstream / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO_ROOT / rel, dest)
        _git(self.upstream, "init", "-q", "-b", "main")
        _git(self.upstream, "add", "-A")
        _git(self.upstream, "commit", "-q", "-m", "one")
        _git(root, "clone", "-q", str(self.upstream), str(self.clone))

    @property
    def mise_config(self) -> pathlib.Path:
        return self.home / ".config" / "mise" / "config.toml"

    def release(self) -> None:
        """Publish an upstream commit that changes a managed config file."""
        cfg = self.upstream / "config" / "mise" / "config.toml"
        with cfg.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write("# released upstream\n")
        _git(self.upstream, "commit", "-q", "-am", "two")

    def publish(self, version: str, *extra: str) -> None:
        _git(self.upstream, "tag", *extra, f"v{version}")

    def version(self) -> str:
        return _git(self.clone, "describe", "--tags", "--exact-match")

    def edit(self, line: str) -> None:
        text = self.mise_config.read_text(encoding="utf-8")
        if self.mise_config.is_symlink():
            self.mise_config.unlink()
        self.mise_config.write_text(f"{text}{line}\n", encoding="utf-8", newline="\n")

    def backups(self) -> list[str]:
        return [
            p.read_text(encoding="utf-8")
            for p in self.mise_config.parent.glob("config.toml.bak*")
        ]

    def _run(self, bash_cmd: str, ps_cmd: str) -> subprocess.CompletedProcess[str]:
        env = isolated_bash_env(self.home, BASH_EXE)
        # Keep a host mise out of the sandbox so no test installs real tools.
        env["PATH"] = os.pathsep.join(
            d for d in env["PATH"].split(os.pathsep) if not shutil.which("mise", path=d)
        )
        if self.shell == "bash":
            assert BASH_EXE is not None
            args = [BASH_EXE, "-c", bash_cmd]
        else:
            assert PWSH is not None
            env["HOME"] = str(self.home)
            env["XDG_CONFIG_HOME"] = str(self.home / ".config")
            env["DOTFILES_DIR"] = str(self.clone)
            args = [PWSH, "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass"]
            args += ["-Command", ps_cmd]
        return subprocess.run(
            args, cwd=self.home, env=env, capture_output=True, text=True, check=False
        )

    @property
    def _ps_home(self) -> str:
        return f"-HomeDir '{self.home}' -ProfilePath '{self.home / 'profile.ps1'}'"

    def install(self, profile: str = "personal") -> subprocess.CompletedProcess[str]:
        clone = to_bash_path(self.clone, BASH_EXE)
        res = self._run(
            f'"{clone}/install.sh" --profile {profile} --yes',
            f"& '{self.clone / 'install.ps1'}' -ProfileName {profile} {self._ps_home}",
        )
        assert res.returncode == 0, res.stderr
        return res

    def update(self) -> subprocess.CompletedProcess[str]:
        clone = to_bash_path(self.clone, BASH_EXE)
        helpers = self.clone / "powershell" / "helpers.ps1"
        return self._run(
            # Git Bash on Windows misreads a command that is only one quoted word.
            f'exec "{clone}/bin/dotfiles-update"',
            f". '{helpers}'; Update-Dotfiles {self._ps_home}",
        )

    def commits_behind(self) -> int | None:
        clone = to_bash_path(self.clone, BASH_EXE)
        helpers = self.clone / "powershell" / "helpers.ps1"
        res = self._run(
            f'"{clone}/bin/dotfiles-doctor" --json',
            f". '{helpers}'; Get-DotfilesStatus -AsJson",
        )
        data = json.loads(res.stdout)
        return data["commits_behind" if self.shell == "bash" else "commitsBehind"]


@shells
def test_reinstall_never_loses_an_edited_config(tmp_path: pathlib.Path, shell: str) -> None:
    box = Box(tmp_path, shell)
    box.install()
    for tool in ("go", "terraform", "zig"):
        box.edit(f'{tool} = "1.0.0"')
        box.install()
    saved = "\n".join(box.backups())
    for tool in ("go", "terraform", "zig"):
        assert f'{tool} = "1.0.0"' in saved, f"{tool} edit was lost"


@shells
def test_update_fast_forwards_keeps_edits_and_profile(
    tmp_path: pathlib.Path, shell: str
) -> None:
    box = Box(tmp_path, shell)
    box.install()
    box.edit('go = "1.24.0"')
    box.release()

    res = box.update()

    assert res.returncode == 0, res.stdout + res.stderr
    assert _git(box.clone, "rev-parse", "HEAD") == _git(box.upstream, "rev-parse", "HEAD")
    assert "# released upstream" in box.mise_config.read_text(encoding="utf-8")
    assert any('go = "1.24.0"' in text for text in box.backups())
    profile = box.home / ".config" / "dotfiles" / "profile"
    assert profile.read_text(encoding="utf-8").strip() == "personal"


@shells
def test_update_leaves_no_backup_of_unedited_configs(tmp_path: pathlib.Path, shell: str) -> None:
    box = Box(tmp_path, shell)
    box.install()
    box.release()
    assert box.update().returncode == 0
    assert box.backups() == []


@shells
def test_uncommitted_blob_in_clone_is_not_treated_as_shipped(
    tmp_path: pathlib.Path, shell: str
) -> None:
    box = Box(tmp_path, shell)
    box.install()
    box.edit('go = "1.24.0"')
    # The same bytes exist in the clone's object store, but were never committed.
    _git(box.clone, "hash-object", "-w", "--no-filters", str(box.mise_config))
    box.install()
    assert any('go = "1.24.0"' in text for text in box.backups())


@needs_bash
def test_update_never_discards_an_edit_made_through_a_link(tmp_path: pathlib.Path) -> None:
    box = Box(tmp_path, "bash")
    box.install()
    if not box.mise_config.is_symlink():
        pytest.skip("configs are copies on this platform")
    with box.mise_config.open("a", encoding="utf-8") as fh:
        fh.write('go = "1.24.0"\n')
    box.release()
    res = box.update()
    assert res.returncode != 0
    assert "Nothing changed" in res.stderr
    assert 'go = "1.24.0"' in box.mise_config.read_text(encoding="utf-8")


@needs_bash
def test_uninstall_saves_an_edit_made_through_a_link(tmp_path: pathlib.Path) -> None:
    box = Box(tmp_path, "bash")
    box.install()
    if not box.mise_config.is_symlink():
        pytest.skip("configs are copies on this platform")
    with box.mise_config.open("a", encoding="utf-8") as fh:
        fh.write('go = "1.24.0"\n')
    res = box._run(f'"{box.clone}/install.sh" --uninstall', "")
    assert res.returncode == 0, res.stderr
    assert not box.mise_config.is_symlink()
    assert any('go = "1.24.0"' in text for text in box.backups())
    assert str(box.mise_config) in res.stdout


@needs_bash
def test_doctor_gives_up_on_a_hanging_fetch(tmp_path: pathlib.Path) -> None:
    box = Box(tmp_path, "bash")
    _git(box.clone, "config", "remote.origin.uploadpack", "sleep 60 #")
    start = time.monotonic()
    assert box.commits_behind() is None
    assert time.monotonic() - start < 40


@needs_bash
@pytest.mark.skipif(sys.platform == "win32", reason="fake mise is a POSIX script")
def test_pinned_tools_use_the_active_profile(tmp_path: pathlib.Path) -> None:
    box = Box(tmp_path, "bash")
    box.install()
    fake = box.home / ".local" / "bin" / "mise"
    fake.parent.mkdir(parents=True, exist_ok=True)
    fake.write_text('#!/bin/sh\n[ "$1" = install ] && echo "tools for $MISE_ENV"\nexit 0\n')
    fake.chmod(0o755)
    update = f'"{box.clone}/bin/dotfiles-update"'
    assert "tools for personal" in box._run(update, "").stdout
    box.release()
    box.publish("0.3.0")
    assert "tools for work" in box._run(f"DOTFILES_PROFILE=work {update}", "").stdout


@shells
def test_update_refuses_to_leave_main_or_discard_work(
    tmp_path: pathlib.Path, shell: str
) -> None:
    box = Box(tmp_path, shell)
    box.release()

    _git(box.clone, "switch", "-q", "-c", "topic")
    on_branch = box.update()
    assert on_branch.returncode != 0
    assert "topic" in on_branch.stdout + on_branch.stderr

    _git(box.clone, "switch", "-q", "main")
    _git(box.clone, "commit", "-q", "--allow-empty", "-m", "local work")
    head = _git(box.clone, "rev-parse", "HEAD")
    diverged = box.update()
    assert diverged.returncode != 0
    assert _git(box.clone, "rev-parse", "HEAD") == head
    assert not box.mise_config.exists(), "installer must not run after a failed update"


@shells
def test_doctor_reports_commits_behind_main(tmp_path: pathlib.Path, shell: str) -> None:
    box = Box(tmp_path, shell)
    assert box.commits_behind() == 0
    box.release()
    assert box.commits_behind() == 1
    _git(box.clone, "switch", "-q", "-c", "topic")
    assert box.commits_behind() is None
    _git(box.clone, "switch", "-q", "main")
    shutil.move(box.upstream, tmp_path / "gone")
    assert box.commits_behind() is None


@needs_bash
def test_work_updates_come_only_from_releases(tmp_path: pathlib.Path) -> None:
    box = Box(tmp_path, "bash")
    box.install("work")
    start = _git(box.clone, "rev-parse", "HEAD")
    assert "No release" in box.update().stderr
    assert box.commits_behind() is None

    box.publish("0.9.0")
    assert "v0.9.0" in box.update().stdout  # the clone on main already has this release
    box.release()
    _git(box.upstream, "tag", "v0.11.0-rc1")
    assert box.commits_behind() == 0, "unreleased commits do not count"
    box.mise_config.unlink()
    res = box.update()
    assert res.returncode == 0, res.stderr
    assert "v0.9.0 is the newest release" in res.stdout
    assert box.mise_config.is_file(), "an install that stopped halfway is repaired"
    assert _git(box.clone, "rev-parse", "HEAD") == start

    # Neither unreleased code nor a withdrawn release stays on the machine
    _git(box.clone, "merge", "-q", "--ff-only", "origin/main")
    _git(box.clone, "tag", "v0.9.5")
    (box.home / ".config/dotfiles/profile").write_text("personal\n", encoding="utf-8")
    local_env = box.home / ".config/dotfiles/local.env"
    local_env.write_text('export DOTFILES_PROFILE="work"\n', encoding="utf-8")
    res = box.update()
    assert res.returncode == 0, res.stderr
    assert box.version() == "v0.9.0"

    box.publish("0.10.0")  # sorts after 0.9.0 only as a version
    assert box.commits_behind() == 1
    res = box.update()
    assert res.returncode == 0, res.stderr
    assert "v0.9.0 -> v0.10.0" in res.stdout
    assert box.version() == "v0.10.0"
    assert "# released upstream" in (box.clone / "config/mise/config.toml").read_text("utf-8")
    assert box.commits_behind() == 0, "a release checkout is not on main"


@needs_bash
def test_work_update_changes_nothing_when_unsafe(tmp_path: pathlib.Path) -> None:
    box = Box(tmp_path, "bash")
    box.publish("0.3.0")
    _git(box.clone, "fetch", "-q", "--tags")
    box.install("work")
    start = _git(box.clone, "rev-parse", "HEAD")
    box.release()

    def refused(reason: str) -> None:
        head = _git(box.clone, "rev-parse", "HEAD")
        res = box.update()
        assert res.returncode != 0
        assert reason in res.stderr and "Nothing changed" in res.stderr
        assert _git(box.clone, "rev-parse", "HEAD") == head

    box.publish("0.3.0", "-f")
    refused("changed after it was published")
    _git(box.upstream, "tag", "-f", "v0.3.0", start)

    tracked = box.clone / "README.md"
    tracked.write_text(tracked.read_text("utf-8") + "mine\n", encoding="utf-8")
    refused("edits")  # also with nothing newer to move to
    box.publish("0.4.0")
    refused("edits")
    _git(box.clone, "checkout", "-q", "README.md")
    _git(box.clone, "commit", "-q", "--allow-empty", "-m", "local work")
    refused("Local commits")
    _git(box.clone, "switch", "-q", "-c", "topic", start)
    refused("topic")
    _git(box.clone, "switch", "-q", "--detach", start)
    shutil.move(box.upstream, tmp_path / "gone")
    refused("reach origin")


@needs_pwsh
def test_powershell_update_refuses_on_the_work_profile(tmp_path: pathlib.Path) -> None:
    box = Box(tmp_path, "pwsh")
    box.install("work")
    box.release()
    head = _git(box.clone, "rev-parse", "HEAD")
    res = box.update()
    assert res.returncode != 0
    assert "dotfiles-update" in res.stdout + res.stderr
    assert _git(box.clone, "rev-parse", "HEAD") == head
    helpers = box.clone / "powershell" / "helpers.ps1"  # profile.ps1 sets the variable in a shell
    status = f"$env:DOTFILES_PROFILE = 'work'; . '{helpers}'; Get-DotfilesStatus -AsJson"
    assert json.loads(box._run("", status).stdout)["commitsBehind"] is None


def test_mise_pins_match_between_bash_and_powershell() -> None:
    sh = (REPO_ROOT / "bin" / "dotfiles-mise-bootstrap").read_text(encoding="utf-8")
    ps = (REPO_ROOT / "powershell" / "helpers.ps1").read_text(encoding="utf-8")
    sh_ver = re.search(r'^MISE_VERSION="([\d.]+)"', sh, re.MULTILINE)
    ps_ver = re.search(r'^\$DotfilesMiseVersion = "([\d.]+)"', ps, re.MULTILINE)
    assert sh_ver and ps_ver and sh_ver.group(1) == ps_ver.group(1)
    assert len(re.findall(r'"windows-(?:x64|arm64)"\s*=\s*"[0-9a-f]{64}"', ps)) == 2


@needs_pwsh
def test_windows_mise_bootstrap_rejects_corrupt_archive(tmp_path: pathlib.Path) -> None:
    ps = (REPO_ROOT / "powershell" / "helpers.ps1").read_text(encoding="utf-8")
    version = re.search(r'^\$DotfilesMiseVersion = "([\d.]+)"', ps, re.MULTILINE)
    assert version
    release = tmp_path / "www" / f"v{version.group(1)}"
    release.mkdir(parents=True)
    for arch in ("x64", "arm64"):
        name = f"mise-v{version.group(1)}-windows-{arch}.zip"
        (release / name).write_bytes(b"not the pinned archive")

    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler, directory=str(tmp_path / "www")
    )
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    bin_dir = tmp_path / "bin"
    try:
        env = os.environ.copy()
        env["MISE_DOWNLOAD_BASE"] = f"http://127.0.0.1:{server.server_port}"
        env["NO_PROXY"] = env["no_proxy"] = "127.0.0.1"
        assert PWSH is not None
        res = subprocess.run(
            [
                PWSH, "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                f". '{REPO_ROOT / 'powershell' / 'helpers.ps1'}'; "
                f"Install-DotfilesMise -InstallDir '{bin_dir}'",
            ],
            env=env, capture_output=True, text=True, check=False,
        )
    finally:
        server.shutdown()
        server.server_close()
    assert res.returncode != 0
    assert "sha256 mismatch" in res.stdout + res.stderr
    assert not list(bin_dir.glob("*")) if bin_dir.exists() else True
