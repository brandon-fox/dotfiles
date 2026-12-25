"""Static hygiene, line-ending, leak-guard, skills, and manifest tests."""

from __future__ import annotations

import json
import pathlib
import re
import sys
import tomllib

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_leaks  # noqa: E402
import check_lf  # noqa: E402
import check_skills  # noqa: E402


def test_unix_scripts_have_lf_endings() -> None:
    bad = check_lf.find_crlf_files(REPO_ROOT)
    assert bad == [], f"Files with CRLF bytes: {bad}"


def test_skills_frontmatter_valid() -> None:
    errors = check_skills.validate_skills(REPO_ROOT / "skills", strict=True)
    assert errors == []
    skill_dirs = [p.name for p in (REPO_ROOT / "skills").iterdir() if p.is_dir()]
    assert len(skill_dirs) == 6
    assert "grill-me" in skill_dirs


def test_skills_validator_rejects_mismatch(tmp_path: pathlib.Path) -> None:
    bad_skill = tmp_path / "skills" / "demo-skill"
    bad_skill.mkdir(parents=True)
    (bad_skill / "SKILL.md").write_text(
        "---\nname: wrong-name\ndescription: demo\n---\n",
        encoding="utf-8",
    )
    errors = check_skills.validate_skills(tmp_path / "skills")
    assert len(errors) == 1
    assert "wrong-name" in errors[0]


def test_repo_has_no_leaks() -> None:
    findings: list[str] = []
    for path in check_leaks.iter_repo_files(REPO_ROOT):
        findings.extend(check_leaks.scan_file(path, []))
    assert findings == [], f"Unexpected leaks found: {findings}"


def test_leak_scanner_catches_synthetic_leaks(tmp_path: pathlib.Path) -> None:
    # Build synthetic strings dynamically so this test file stays clean.
    win_leak = "C:" + "\\Users\\" + "alice\\work"
    mac_leak = "/Users/" + "alice/src"
    lin_leak = "/home/" + "alice/src"
    email_leak = "alice.dev" + "@gmail.com"
    key_leak = "-----BEGIN OPENSSH " + "PRIVATE KEY-----"

    sample = tmp_path / "sample.txt"
    sample.write_text(
        "\n".join([win_leak, mac_leak, lin_leak, email_leak, key_leak, "corp-secret-codename"]),
        encoding="utf-8",
    )
    denylist = tmp_path / "denylist.regex"
    denylist.write_text("corp-secret-codename\n", encoding="utf-8")

    extra = check_leaks.load_denylist(denylist)
    findings = check_leaks.scan_file(sample, extra)
    assert len(findings) == 6


def test_private_terms_and_internal_hosts_are_caught_without_being_printed(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    term = "-".join(("project", "nightjar"))
    host = f"{term}.intra" + "net"
    allow = "  # leak-guard: " + "allow"
    terms = tmp_path / "terms.txt"
    terms.write_text(f"{term}\n", encoding="utf-8")
    monkeypatch.setenv("LEAK_SCAN_TERMS", str(terms))
    sample = tmp_path / "sample.txt"

    def scan(line: str) -> tuple[int, str]:
        sample.write_text(line + "\n", encoding="utf-8")
        rc = check_leaks.main([str(sample), "--denylist", str(tmp_path / "none")])
        return rc, capsys.readouterr().err

    rc, err = scan(f"url = https://{host}/api")
    assert rc == 1
    assert "internal-host" in err and "terms:1" in err
    assert term not in err

    rc, err = scan(f"mail = dev@{term}.example")
    assert rc == 1
    assert "email" in err and term not in err

    # The allow comment covers the built-in patterns, never the private lists.
    assert scan("url = https://build.intra" + "net/api" + allow)[0] == 0
    rc, err = scan(term + allow)
    assert rc == 1 and term not in err


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("https://svc.build.co" + "rp/api", True),
        ("ssh db01.inter" + "nal", True),
        ("nas.home.ar" + "pa:8080", True),
        ("Deploy from build.acme.co" + "rp.", True),
        ("https://myexample.co" + "rp/api", True),
        ("https://git.example.acme.co" + "rp/x", True),
        ("http://proxy.corp.example.com:8080", False),
        ("api.example.inter" + "nal", False),
        ("http://host.docker.internal:3000", False),
        ("metadata.google.internal", False),
        ("block `.corp` and `.internal` names", False),
        ("the internal corp build", False),
    ],
)
def test_internal_host_pattern(tmp_path: pathlib.Path, text: str, found: bool) -> None:
    sample = tmp_path / "sample.txt"
    sample.write_text(text, encoding="utf-8")
    assert bool(check_leaks.scan_file(sample, [])) is found


def test_configs_and_manifests_parse_cleanly() -> None:
    for json_path in [
        REPO_ROOT / ".antigravity-plugin" / "plugin.json",
        REPO_ROOT / ".claude-plugin" / "plugin.json",
        REPO_ROOT / "gemini-extension.json",
    ]:
        data = json.loads(json_path.read_text(encoding="utf-8"))
        assert data["name"] == "dotfiles"
    assert check_skills.validate_manifests(REPO_ROOT) == []

    for toml_path in [
        REPO_ROOT / "pyproject.toml",
        REPO_ROOT / "tasks.toml",
        REPO_ROOT / "mise.toml",
        *(REPO_ROOT / "config" / "mise").glob("*.toml"),
        REPO_ROOT / "config" / "starship" / "starship.toml",
    ]:
        tomllib.loads(toml_path.read_text(encoding="utf-8"))


def test_ci_actions_pinned_to_sha() -> None:
    workflows = sorted((REPO_ROOT / ".github" / "workflows").glob("*.yml"))
    assert workflows, "Expected workflow files"
    for wf in workflows:
        text = wf.read_text(encoding="utf-8")
        uses_lines = re.findall(r"uses:\s*([^\s#]+)", text)
        assert uses_lines, f"Expected uses: entries in {wf.name}"
        for ref in uses_lines:
            assert re.match(r"^[^@]+@[0-9a-f]{40}$", ref), (
                f"Unpinned action ref in {wf.name}: {ref}"
            )


def test_strict_skill_and_manifest_drift_detection(tmp_path: pathlib.Path) -> None:
    fake = tmp_path / "repo"
    (fake / ".antigravity-plugin").mkdir(parents=True)
    (fake / ".claude-plugin").mkdir(parents=True)
    (fake / "skills" / "demo-skill").mkdir(parents=True)

    (fake / ".antigravity-plugin" / "plugin.json").write_text(
        json.dumps({"name": "dotfiles", "version": "0.2.0", "description": "x"}),
        encoding="utf-8",
    )
    (fake / ".claude-plugin" / "plugin.json").write_text(
        json.dumps({"name": "dotfiles", "version": "0.1.0", "description": "x"}),
        encoding="utf-8",
    )
    (fake / "gemini-extension.json").write_text(
        json.dumps({"name": "dotfiles", "version": "0.2.0", "description": "x"}),
        encoding="utf-8",
    )
    (fake / "skills" / "demo-skill" / "SKILL.md").write_text(
        "---\nname: demo-skill\ndescription: short\n---\n\nSee [bad](missing.md).\n",
        encoding="utf-8",
    )

    manifest_errs = check_skills.validate_manifests(fake)
    assert any("versions do not match" in e for e in manifest_errs), manifest_errs

    skill_errs = check_skills.validate_skills(fake / "skills", strict=True)
    assert any("missing.md" in e for e in skill_errs), skill_errs
    assert any("description too short" in e for e in skill_errs), skill_errs
    assert any("missing '## Steps'" in e for e in skill_errs), skill_errs
