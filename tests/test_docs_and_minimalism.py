"""Documentation integrity, ADR coverage, and minimalism/YAGNI guardrails."""

from __future__ import annotations

import pathlib
import re
import tomllib

from tests.conftest import REPO_ROOT

LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def _iter_doc_markdown_files() -> list[pathlib.Path]:
    return [
        REPO_ROOT / "README.md",
        REPO_ROOT / "CONTRIBUTING.md",
        REPO_ROOT / "SECURITY.md",
        *sorted((REPO_ROOT / "docs").rglob("*.md")),
        *sorted((REPO_ROOT / "skills").rglob("*.md")),
    ]


def test_all_markdown_relative_links_resolve() -> None:
    broken: list[str] = []
    for md_path in _iter_doc_markdown_files():
        text = md_path.read_text(encoding="utf-8")
        in_fence = False
        for lineno, line in enumerate(text.splitlines(), start=1):
            if line.strip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for raw_target in LINK_RE.findall(line):
                target = raw_target.split("#", 1)[0].strip()
                if not target or target.startswith(("http://", "https://", "mailto:")):
                    continue
                resolved = md_path.parent / target
                if not resolved.exists():
                    broken.append(f"{md_path.relative_to(REPO_ROOT)}:{lineno}: {raw_target}")
    assert broken == [], f"Broken Markdown links: {broken}"


def test_feature_catalog_guides_and_adrs_complete() -> None:
    readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    features_text = (REPO_ROOT / "docs" / "features.md").read_text(encoding="utf-8")
    for idx in range(1, 9):
        assert f"**F{idx}" in features_text, f"docs/features.md missing F{idx}"
        assert f"F{idx} " in readme_text, f"README.md missing F{idx} reference"

    for guide in ("getting-started.md", "corporate-and-cleanroom.md", "agents-and-skills.md"):
        assert (REPO_ROOT / "docs" / "guides" / guide).is_file()
        assert f"docs/guides/{guide}" in readme_text

    adrs = sorted((REPO_ROOT / "docs" / "adr").glob("000[1-8]-*.md"))
    assert len(adrs) == 8
    for adr in adrs:
        text = adr.read_text(encoding="utf-8")
        assert "## Context" in text, f"{adr.name} missing ## Context"
        assert "## Decision" in text, f"{adr.name} missing ## Decision"
        assert "## Consequences" in text, f"{adr.name} missing ## Consequences"
        assert f"docs/adr/{adr.name}" in readme_text


def test_minimalism_and_yagni_guardrails() -> None:
    mise_dir = REPO_ROOT / "config" / "mise"
    base_tools = set(tomllib.loads((mise_dir / "config.toml").read_text(encoding="utf-8"))["tools"])
    work_tools = set(
        tomllib.loads((mise_dir / "config.work.toml").read_text(encoding="utf-8"))["tools"]
    )
    devc_tools = set(
        tomllib.loads((mise_dir / "config.devcontainer.toml").read_text(encoding="utf-8"))["tools"]
    )
    pers_tools = set(
        tomllib.loads((mise_dir / "config.personal.toml").read_text(encoding="utf-8"))["tools"]
    )

    assert len(base_tools) <= 3
    assert base_tools == {"uv", "pipx:pre-commit"}
    assert base_tools.isdisjoint(work_tools)
    assert base_tools.isdisjoint(devc_tools)
    assert base_tools.isdisjoint(pers_tools)
    assert "pipx:pipenv" in pers_tools
    assert "pipx:pipenv" in work_tools

    makefile_path = REPO_ROOT / "Makefile"
    assert makefile_path.is_file()
    makefile_text = makefile_path.read_text(encoding="utf-8")
    for target in ("help:", "dry-run:", "install:", "doctor:", "verify:", "lint:", "test:", "bdd:"):
        assert target in makefile_text, f"Makefile missing {target}"

    getting_started = (REPO_ROOT / "docs" / "guides" / "getting-started.md").read_text(
        encoding="utf-8"
    )
    for token in ("`pip`", "`uv`", "`pipenv`", "`make`", "`mise`"):
        assert token in getting_started, f"getting-started.md missing {token}"

    pre_push_src = (REPO_ROOT / "scripts" / "pre_push.py").read_text(encoding="utf-8")
    assert "from _dotfiles import" in pre_push_src
    assert "resolve_overlay_dir" in pre_push_src

    conftest_src = (REPO_ROOT / "tests" / "conftest.py").read_text(encoding="utf-8")
    assert "from _dotfiles import" in conftest_src
    assert "def find_bash(" not in conftest_src
    assert "def find_powershell(" not in conftest_src


def test_oss_scanners_and_dependabot_wiring() -> None:
    import sys

    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import check_axioms

    dependabot = (REPO_ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")
    assert 'package-ecosystem: "uv"' in dependabot
    assert 'package-ecosystem: "github-actions"' in dependabot

    security_wf = (REPO_ROOT / ".github" / "workflows" / "security.yml").read_text(encoding="utf-8")
    for token in ("gitleaks:", "actionlint", "zizmor", "codeql:", "scorecard:"):
        assert token in security_wf, f"Missing {token} in security.yml"
    assert "persist-credentials: false" in security_wf

    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert "mypy" in pyproject["tool"]
    assert (REPO_ROOT / "PSScriptAnalyzerSettings.psd1").is_file()
    assert check_axioms.validate_axioms(REPO_ROOT) == []
