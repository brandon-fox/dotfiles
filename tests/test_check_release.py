"""Tests for the checks that run before a version is published."""

from __future__ import annotations

import json
import pathlib

import pytest

from scripts import check_release


def _runs(**changed: str | None) -> list[dict[str, object]]:
    results: dict[str, str | None] = dict.fromkeys(check_release.REQUIRED, "success")
    results.update({"actor-gate": "skipped", "CodeQL": "neutral", "release": None})
    results.update({name.replace("_", " "): result for name, result in changed.items()})
    return [_run(name, result) for name, result in results.items()]


def _run(name: str, conclusion: str | None, started: str = "2026-01-02") -> dict[str, object]:
    return {"name": name, "conclusion": conclusion, "started_at": started}


def _versions(root: pathlib.Path, last: str) -> pathlib.Path:
    for rel in check_release.VERSION_FILES:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps({"version": "0.3.0"}) if path.suffix == ".json" else f"version: {last}\n"
        path.write_text(text, encoding="utf-8")
    return root


def test_the_repo_has_one_version() -> None:
    assert check_release.read_version(check_release.REPO_ROOT)


def test_different_version_numbers_stop_the_release(tmp_path: pathlib.Path) -> None:
    assert check_release.read_version(_versions(tmp_path, "0.3.0")) == "0.3.0"
    with pytest.raises(SystemExit, match="CITATION.cff"):
        check_release.read_version(_versions(tmp_path, "0.2.0"))


def test_only_a_commit_with_passing_tests_is_released() -> None:
    assert check_release.problems(_runs()) == []
    assert check_release.problems(_runs(lint="failure")) == ["lint: failure"]
    assert check_release.problems(_runs(lint=None)) == ["lint: not finished"]
    assert check_release.problems(_runs(gitleaks="cancelled")) == ["gitleaks: cancelled"]
    assert check_release.problems(_runs(other="failure")) == ["other: failure"]
    missing = [run for run in _runs() if run["name"] != "lint"]
    assert check_release.problems(missing) == ["lint: missing"]


def test_only_the_newest_run_of_a_check_counts() -> None:
    old_pass = [*_runs(gitleaks="failure"), _run("gitleaks", "success", "2026-01-01")]
    assert check_release.problems(old_pass) == ["gitleaks: failure"]
    old_failure = [*_runs(), _run("gitleaks", "failure", "2026-01-01")]
    assert check_release.problems(old_failure) == []
    refused_before = [*_runs(), _run("release", "failure", "2026-01-03")]
    assert check_release.problems(refused_before) == [], "an earlier refusal does not block"


def test_required_checks_exist_in_the_workflows() -> None:
    text = "".join(
        (check_release.REPO_ROOT / ".github/workflows" / name).read_text(encoding="utf-8")
        for name in ("ci.yml", "security.yml")
    )
    for name in check_release.REQUIRED:
        job, _, target = name.partition(" (")
        assert f"\n  {job}:\n" in text and target.rstrip(")") in text, name
