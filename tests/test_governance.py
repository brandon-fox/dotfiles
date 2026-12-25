"""Tests for the work push guard and First-ADE axioms."""

from __future__ import annotations

import pathlib
import sys

import pytest

from tests.conftest import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import _dotfiles  # noqa: E402
import check_axioms  # noqa: E402
import pre_push  # noqa: E402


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


def test_win_path_to_msys_avoids_tmp_mount_aliasing() -> None:
    sample = "C:\\Us" + "ers\\runneradmin\\AppData\\Local\\Temp\\stage"
    expected = "/c/Us" + "ers/runneradmin/AppData/Local/Temp/stage"
    assert _dotfiles.win_path_to_msys(sample) == expected
    assert _dotfiles.win_path_to_msys(r"D:\a\_temp\work") == "/d/a/_temp/work"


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
