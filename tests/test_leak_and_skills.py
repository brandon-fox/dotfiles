"""Static hygiene, line-ending, leak-guard, skills, and manifest tests."""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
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
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    sample = tmp_path / "sample.txt"

    def scan(line: str) -> tuple[int, str]:
        sample.write_text(line + "\n", encoding="utf-8")
        rc = check_leaks.main([str(sample)])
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


@pytest.fixture
def leak_box(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """An empty repo as the current folder, with a throwaway home and no private lists."""
    home, repo = tmp_path / "home", tmp_path / "repo"
    home.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    for var in ("LEAK_SCAN_TERMS", "DOTFILES_OVERLAY_DIR", "XDG_CONFIG_HOME"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.chdir(repo)
    return repo


LEAK = "/home/" + "alice/src\n"
TERM = "-".join(("project", "nightjar"))


@pytest.mark.parametrize("name", ["r\u00e9sum\u00e9.txt", "\u65e5\u672c.txt", "a b.txt"])
def test_leak_check_reads_unusual_file_names(leak_box: pathlib.Path, name: str) -> None:
    (leak_box / name).write_text(LEAK, encoding="utf-8")
    assert check_leaks.main([]) == 1


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16", "cp1252"])
def test_leak_check_reads_other_encodings(leak_box: pathlib.Path, encoding: str) -> None:
    (leak_box / "f.txt").write_text("caf\u00e9\n" + LEAK, encoding=encoding)
    assert check_leaks.main([]) == 1


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16", "cp1252"])
def test_private_lists_load_in_other_encodings(
    leak_box: pathlib.Path, monkeypatch: pytest.MonkeyPatch, encoding: str
) -> None:
    lists = leak_box.parent
    (lists / "terms.txt").write_text(TERM + "\ncaf\u00e9\n", encoding=encoding)
    denylist = pathlib.Path.home() / ".config" / "dotfiles" / "leak-denylist.regex"
    denylist.parent.mkdir(parents=True)
    denylist.write_text("codename-[0-9]\ncaf\u00e9\n", encoding=encoding)
    monkeypatch.setenv("LEAK_SCAN_TERMS", str(lists / "terms.txt"))
    for text in (TERM, "codename-7", "caf\u00e9"):
        (leak_box / "f.txt").write_text(text, encoding="utf-8")
        assert check_leaks.main([]) == 1, text


def test_leak_check_fails_on_missing_path_and_still_scans_the_rest(
    leak_box: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (leak_box / "f.txt").write_text(LEAK, encoding="utf-8")
    assert check_leaks.main(["gone.txt", "f.txt"]) == 1
    err = capsys.readouterr().err
    assert "gone.txt" in err and "f.txt:1" in err


def test_leak_check_fails_when_the_named_terms_file_is_missing(
    leak_box: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("LEAK_SCAN_TERMS", str(leak_box / "gone.txt"))
    assert check_leaks.main([]) == 1
    assert "LEAK_SCAN_TERMS" in capsys.readouterr().err


@pytest.mark.parametrize("raw", [b"\x89\x00\x01", b"%PDF-1.7\nstream\nGar8O~>\n"])
def test_leak_check_names_a_binary_file_it_did_not_read(
    leak_box: pathlib.Path, capsys: pytest.CaptureFixture[str], raw: bytes
) -> None:
    (leak_box / "logo.bin").write_bytes(raw)
    assert check_leaks.main([]) == 0
    assert "logo.bin" in capsys.readouterr().err


def test_leak_check_reports_an_unreadable_file_and_scans_the_rest(
    leak_box: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (leak_box / "a-locked.txt").write_text("x", encoding="utf-8")
    (leak_box / "b.txt").write_text(LEAK, encoding="utf-8")
    read_bytes = pathlib.Path.read_bytes

    def locked(path: pathlib.Path) -> bytes:
        if path.name == "a-locked.txt":
            raise PermissionError(13, "Permission denied", str(path))
        return read_bytes(path)

    # chmod can't lock a file from root or on Windows.
    monkeypatch.setattr(pathlib.Path, "read_bytes", locked)
    assert check_leaks.main(["a-locked.txt", "b.txt"]) == 1
    err = capsys.readouterr().err
    assert "a-locked.txt" in err and "b.txt:1" in err


@pytest.mark.parametrize("in_git", [True, False])
def test_leak_check_reads_where_a_symlink_points(leak_box: pathlib.Path, in_git: bool) -> None:
    folder = leak_box if in_git else leak_box.parent / "plain"
    folder.mkdir(exist_ok=True)
    try:
        (folder / "link").symlink_to(LEAK.strip())
    except OSError:
        pytest.skip("this machine does not allow symlinks")
    assert check_leaks.main([str(folder)]) == 1


@pytest.mark.parametrize("place", ["dotfiles/overlay/leak-scan", "leak-scan"])
@pytest.mark.parametrize("custom_xdg", [False, True])
def test_private_terms_are_found_without_a_dotfiles_shell(
    leak_box: pathlib.Path, monkeypatch: pytest.MonkeyPatch, place: str, custom_xdg: bool
) -> None:
    config = leak_box.parent / "home" / ".config"
    if custom_xdg:
        config = leak_box.parent / "xdg"
        monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
    (config / place).mkdir(parents=True)
    (config / place / "terms.txt").write_text(TERM, encoding="utf-8")
    (leak_box / "f.txt").write_text(TERM, encoding="utf-8")
    assert check_leaks.main([]) == 1


@pytest.mark.parametrize("as_argument", [False, True])
def test_private_term_in_a_path_is_caught_and_masked(
    leak_box: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    as_argument: bool,
) -> None:
    terms = leak_box.parent / "terms.txt"
    terms.write_text(TERM, encoding="utf-8")
    monkeypatch.setenv("LEAK_SCAN_TERMS", str(terms))
    (leak_box / TERM).mkdir()
    (leak_box / TERM / "f.txt").write_text("nothing private\n", encoding="utf-8")
    if as_argument:  # scanning another repo from outside it
        monkeypatch.chdir(leak_box.parent)
    assert check_leaks.main([str(leak_box)] if as_argument else []) == 1
    err = capsys.readouterr().err
    assert "terms:1" in err and "f.txt" in err and TERM not in err

    # The folders above a repo are not part of what gets published.
    assert check_leaks.main([str(leak_box / TERM)]) == 0


@pytest.mark.parametrize(
    "terms", [["project", TERM], [TERM, "project"], ["jar", "nightj", "ject-n"]]
)
def test_overlapping_private_terms_are_masked_whole(
    leak_box: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    terms: list[str],
) -> None:
    listed = leak_box.parent / "terms.txt"
    listed.write_text("\n".join(terms), encoding="utf-8")
    monkeypatch.setenv("LEAK_SCAN_TERMS", str(listed))
    (leak_box / f"{TERM}.txt").write_text("nothing private\n", encoding="utf-8")
    assert check_leaks.main([f"{TERM}.txt"]) == 1
    err = capsys.readouterr().err
    assert not [term for term in terms if term in err]
    assert "night" not in err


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
