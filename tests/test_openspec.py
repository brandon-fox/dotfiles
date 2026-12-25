"""Tests for the OpenSpec-to-behave drift check and the OpenSpec CLI pin."""

from __future__ import annotations

import pathlib
import sys
import tomllib

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_openspec  # noqa: E402


def _write(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _repo(tmp_path: pathlib.Path, spec: str, feature: str) -> pathlib.Path:
    _write(tmp_path / "openspec" / "changes" / "demo" / "specs" / "cap" / "spec.md", spec)
    _write(tmp_path / "tests" / "features" / "demo.feature", feature)
    return tmp_path


def test_unmapped_scenario_is_reported(tmp_path: pathlib.Path) -> None:
    repo = _repo(
        tmp_path,
        "#### Scenario: widget is shiny\n- **WHEN** x\n- **THEN** y\n",
        "Feature: demo\n  Scenario: something else\n",
    )
    assert check_openspec.unmapped_scenarios(repo) == [
        "openspec/changes/demo/specs/cap/spec.md: widget is shiny"
    ]


def test_scenario_matching_a_feature_scenario_passes(tmp_path: pathlib.Path) -> None:
    repo = _repo(
        tmp_path,
        "#### Scenario: widget is shiny\n",
        "Feature: demo\n\n  @mocked\n  Scenario: widget is shiny\n",
    )
    assert check_openspec.unmapped_scenarios(repo) == []


def test_manual_scenario_is_exempt(tmp_path: pathlib.Path) -> None:
    repo = _repo(tmp_path, "#### Scenario: reviewer reads the ADR (manual)\n", "Feature: demo\n")
    assert check_openspec.unmapped_scenarios(repo) == []


def test_archived_changes_are_ignored(tmp_path: pathlib.Path) -> None:
    _write(
        tmp_path / "openspec" / "changes" / "archive" / "old" / "specs" / "cap" / "spec.md",
        "#### Scenario: gone\n",
    )
    _write(tmp_path / "tests" / "features" / "demo.feature", "Feature: demo\n")
    assert check_openspec.unmapped_scenarios(tmp_path) == []


def test_main_specs_are_checked(tmp_path: pathlib.Path) -> None:
    _write(tmp_path / "openspec" / "specs" / "cap" / "spec.md", "#### Scenario: lives on\n")
    _write(tmp_path / "tests" / "features" / "demo.feature", "Feature: demo\n")
    assert check_openspec.unmapped_scenarios(tmp_path) == ["openspec/specs/cap/spec.md: lives on"]


def test_repo_openspec_scenarios_all_map_to_feature_scenarios() -> None:
    assert check_openspec.unmapped_scenarios(REPO_ROOT) == []


def test_openspec_cli_and_node_are_pinned_exactly() -> None:
    data = tomllib.loads((REPO_ROOT / "mise.toml").read_text(encoding="utf-8"))
    tools = data["tools"]
    for name in ("node", "npm:@fission-ai/openspec"):
        version = tools[name]
        assert version.count(".") == 2 and version.replace(".", "").isdigit(), (name, version)
    assert data["env"]["OPENSPEC_TELEMETRY"] == "0"
    assert "openspec validate --all --strict" in data["tasks"]["lint"]["run"]


def test_behave_scenario_aliases_count_as_matches(tmp_path: pathlib.Path) -> None:
    for header in ("Example", "Scenario Template", "Scenario Outline"):
        repo = _repo(
            tmp_path,
            "#### Scenario: widget is shiny\n",
            f"Feature: d\n  {header}: widget is shiny\n",
        )
        assert check_openspec.unmapped_scenarios(repo) == [], header


def test_scenario_text_inside_docstring_does_not_count(tmp_path: pathlib.Path) -> None:
    feature = (
        'Feature: d\n  Scenario: real\n    Given text\n      """\n'
        '      Scenario: ghost\n      """\n'
    )
    repo = _repo(tmp_path, "#### Scenario: ghost\n", feature)
    assert check_openspec.unmapped_scenarios(repo) == [
        "openspec/changes/demo/specs/cap/spec.md: ghost"
    ]


def test_active_capability_named_archive_is_checked(tmp_path: pathlib.Path) -> None:
    _write(
        tmp_path / "openspec" / "changes" / "demo" / "specs" / "archive" / "spec.md",
        "#### Scenario: kept\n",
    )
    _write(tmp_path / "tests" / "features" / "demo.feature", "Feature: demo\n")
    assert check_openspec.unmapped_scenarios(tmp_path) == [
        "openspec/changes/demo/specs/archive/spec.md: kept"
    ]
