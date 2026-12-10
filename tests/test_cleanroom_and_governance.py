"""Tests for hermetic clean rooms, confidential auditing, work push guard, and First-ADE axioms."""

from __future__ import annotations

import io
import pathlib
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import check_axioms  # noqa: E402
import cleanroom  # noqa: E402
import pre_push  # noqa: E402


def test_cleanroom_audit_catches_leaks_and_internal_domains_without_echo(
    tmp_path: pathlib.Path,
) -> None:
    canary = "_".join(("CONFIDENTIAL", "TOKEN", "8841"))
    terms_file = tmp_path / "terms.txt"
    terms_file.write_text(f"{canary}\n", encoding="utf-8")

    bad_patch = "\n".join(
        [
            "From: Dev Person <dev@" + "corp-test.invalid>",
            "+ url = https://billing.internal.corp/api",
            f"+ key = {canary}",
            "+ email = personal.user" + "@gmail.com",
        ]
    )
    findings = cleanroom.audit_text(bad_patch, source_name="patch", terms_path=terms_file)
    assert len(findings) >= 4
    assert all(canary not in line for line in findings)

    good_patch = "\n".join(
        [
            "From: Brandon Fox <32090240+brandon-fox@users.noreply.github.com>",
            "+ proxy = http://proxy.corp.example.com:8080",
            "+ doc = uses $HOME/.config/agents/AGENTS.md",
        ]
    )
    assert cleanroom.audit_text(good_patch, source_name="patch", terms_path=terms_file) == []


def test_cleanroom_export_patch_blocks_dirty_and_exports_clean(tmp_path: pathlib.Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.name", "Brandon Fox"],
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
    target = repo / "app.txt"
    target.write_text("line1\n", encoding="utf-8")
    subprocess.run(["git", "add", "app.txt"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "chore: initial"],
        cwd=repo,
        check=True,
        capture_output=True,
    )

    canary = "_".join(("PROJ", "CANARY", "1122"))
    terms = tmp_path / "terms.txt"
    terms.write_text(f"{canary}\n", encoding="utf-8")

    target.write_text(f"line1\n{canary}\n", encoding="utf-8")
    out_patch = tmp_path / "out.patch"
    bad_proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "cleanroom.py"),
            "export-patch",
            "--terms",
            str(terms),
            "--out",
            str(out_patch),
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad_proc.returncode != 0
    assert not out_patch.exists()

    target.write_text("line1\nclean addition\n", encoding="utf-8")
    good_proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "cleanroom.py"),
            "export-patch",
            "--terms",
            str(terms),
            "--out",
            str(out_patch),
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )
    assert good_proc.returncode == 0, good_proc.stderr
    assert out_patch.is_file()
    assert "clean addition" in out_patch.read_text(encoding="utf-8")


def test_cleanroom_process_suite_passes(tmp_path: pathlib.Path) -> None:
    report = cleanroom.run_process_cleanroom(REPO_ROOT)
    assert report["ok"] is True, report
    assert report["suites"]["personal"]["ok"] is True
    assert report["suites"]["confidential_work"]["ok"] is True
    assert report["suites"]["axioms_and_hygiene"]["ok"] is True


def test_work_push_guard_blocks_personal_public_remotes(tmp_path: pathlib.Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    assert pre_push.work_push_guard(
        repo,
        "https://github.com/brandon-fox/dotfiles.git",
        profile="work",
        overlay_active=False,
    ) == ["work-profile-public-push-guard"]
    assert pre_push.work_push_guard(
        repo,
        "git@" + "github.com:First-ADE/first-ade.git",
        profile="work",
        overlay_active=True,
    ) == ["work-profile-public-push-guard"]
    assert pre_push.work_push_guard(
        repo,
        "https://github.corp.example.com/team/service.git",
        profile="work",
        overlay_active=True,
    ) == []
    assert pre_push.work_push_guard(
        repo,
        "https://github.com/brandon-fox/dotfiles.git",
        profile="personal",
        overlay_active=False,
    ) == []


def test_first_ade_axioms_validator_passes_repo_and_catches_regressions(
    tmp_path: pathlib.Path,
) -> None:
    assert check_axioms.validate_axioms(REPO_ROOT) == []

    bad_repo = tmp_path / "bad_repo"
    bad_repo.mkdir()
    (bad_repo / "README.md").write_text("Not a heading\nNo status here\n", encoding="utf-8")
    (bad_repo / "LICENSE").write_text(
        "MIT License\nCopyright (c) 2026 Someone Else\n",
        encoding="utf-8",
    )
    (bad_repo / ".github" / "workflows").mkdir(parents=True)
    (bad_repo / ".github" / "workflows" / "test.yml").write_text(
        "jobs:\n  x:\n    steps:\n      - uses: actions/checkout@v4\n",
        encoding="utf-8",
    )
    errs = check_axioms.validate_axioms(bad_repo)
    assert any("A8: LICENSE" in e for e in errs)
    assert any("A8: README.md missing '## Independence'" in e for e in errs)
    assert any("A9: README.md line 1" in e for e in errs)
    assert any("A9: README.md missing '> **Status:**'" in e for e in errs)
    assert any("SEC: unpinned workflow action" in e for e in errs)


def test_cleanroom_confine_cli_path_honors_runner_temp(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_sys_temp = tmp_path / "sys-tmp"
    fake_runner_temp = tmp_path / "runner-tmp"
    outside = tmp_path / "outside.txt"
    fake_sys_temp.mkdir()
    fake_runner_temp.mkdir()
    target = fake_runner_temp / "pytest-run" / "terms.txt"
    target.parent.mkdir()
    target.write_text("CANARY\n", encoding="utf-8")
    outside.write_text("x\n", encoding="utf-8")

    monkeypatch.setattr(cleanroom.tempfile, "gettempdir", lambda: str(fake_sys_temp))
    monkeypatch.setenv("RUNNER_TEMP", str(fake_runner_temp))

    resolved = cleanroom._confine_cli_path(str(target))
    assert resolved == target.resolve()
    with pytest.raises(ValueError):
        cleanroom._confine_cli_path(str(outside))


def test_cleanroom_export_patch_rejects_unsafe_base_ref() -> None:
    assert cleanroom.main(["export-patch", "--base=--output=out.patch"]) == 2
    assert cleanroom.main(["export-patch", "--base=HEAD;id"]) == 2


def test_win_path_to_msys_avoids_tmp_mount_aliasing() -> None:
    sample = "C:\\Us" + "ers\\runneradmin\\AppData\\Local\\Temp\\stage"
    expected = "/c/Us" + "ers/runneradmin/AppData/Local/Temp/stage"
    assert cleanroom._win_path_to_msys(sample) == expected
    assert cleanroom._win_path_to_msys(r"D:\a\_temp\work") == "/d/a/_temp/work"


def test_cleanroom_audit_stdin_and_allow_cannot_bypass_confidential_terms(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    canary = "_".join(("CONFIDENTIAL", "TERM", "7712"))
    terms = tmp_path / "terms.txt"
    terms.write_text(f"{canary}\n", encoding="utf-8")

    # '# leak-guard: allow' bypasses built-in home-path regex, NEVER confidential terms
    home_allow = "+ p = " + "/home/" + "alice/src  # leak-guard: allow\n"
    canary_allow = f"+ token = {canary}  # leak-guard: allow\n"
    assert cleanroom.audit_text(home_allow, terms_path=terms) == []
    canary_hits = cleanroom.audit_text(canary_allow, terms_path=terms)
    assert len(canary_hits) == 1
    assert canary not in canary_hits[0]

    monkeypatch.setattr(sys, "stdin", io.StringIO(canary_allow))
    rc = cleanroom.main(["audit", "-", "--terms", str(terms), "--json"])
    assert rc == 1
    out = capsys.readouterr().out
    assert canary not in out


def test_confine_cli_path_blocks_nul_and_external_paths(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(ValueError, match="NUL"):
        cleanroom._confine_cli_path("bad\x00path")

    nested_tmp = tmp_path / "scoped_tmp"
    nested_tmp.mkdir()
    outside_file = tmp_path / "outside.diff"
    outside_file.write_text("diff\n", encoding="utf-8")
    monkeypatch.setattr(cleanroom.tempfile, "gettempdir", lambda: str(nested_tmp))
    monkeypatch.delenv("RUNNER_TEMP", raising=False)
    monkeypatch.delenv("PYTEST_DEBUG_TEMPROOT", raising=False)
    assert cleanroom.main(["audit", str(outside_file)]) == 2


def test_work_push_guard_detects_windows_local_ps1_overlay(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    xdg = tmp_path / "xdg"
    (xdg / "dotfiles").mkdir(parents=True)
    overlay = tmp_path / "corp_overlay"
    overlay.mkdir()
    (xdg / "dotfiles" / "local.ps1").write_text(
        f'$env:DOTFILES_OVERLAY_DIR = "{overlay}"\n',
        encoding="utf-8",
    )

    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    monkeypatch.delenv("DOTFILES_OVERLAY_DIR", raising=False)
    monkeypatch.delenv("DOTFILES_PROFILE", raising=False)
    monkeypatch.delenv("DOTFILES_WORK_OVERLAY_ACTIVE", raising=False)

    assert pre_push.has_active_overlay() is True
    assert pre_push.work_push_guard(
        tmp_path,
        "https://github.com/brandon-fox/dotfiles.git",
        profile="devcontainer",
    ) == ["work-profile-public-push-guard"]
