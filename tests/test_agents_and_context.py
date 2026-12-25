"""Tests for global agent context composition, opt-in harness sync, and skill ownership."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT, find_bash, isolated_bash_env, to_bash_path

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import sync_agents  # noqa: E402


def test_default_sync_canonical_only_and_preserves_harnesses(
    tmp_path: pathlib.Path,
    monkeypatch,
) -> None:
    home_dir = tmp_path / "home"
    xdg_cfg = home_dir / ".config"
    home_dir.mkdir()
    monkeypatch.setenv("HOME", str(home_dir))
    monkeypatch.setenv("USERPROFILE", str(home_dir))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg_cfg))
    monkeypatch.delenv("DOTFILES_AGENTS", raising=False)
    monkeypatch.delenv("DOTFILES_OVERLAY_DIR", raising=False)

    res = sync_agents.sync_all(
        dotfiles_dir=REPO_ROOT,
        home_dir=home_dir,
        xdg_config=xdg_cfg,
        profile="personal",
        overlay_dir=None,
        agents=sync_agents.resolve_agents(xdg_cfg, None),
    )

    assert res["agents"] == []
    assert (xdg_cfg / "agents" / "AGENTS.md").is_file()
    assert len(res["skills"]) == 7
    assert "grill-me" in res["skills"]
    assert not (home_dir / ".claude").exists()
    assert not (home_dir / ".gemini").exists()
    assert not (home_dir / ".codex").exists()


def test_opt_in_harnesses_non_destructive_and_stale_skill_cleanup(tmp_path: pathlib.Path) -> None:
    home_dir = tmp_path / "home"
    xdg_cfg = home_dir / ".config"
    claude_md = home_dir / ".claude" / "CLAUDE.md"
    gemini_md = home_dir / ".gemini" / "GEMINI.md"
    gemini_skills_json = home_dir / ".gemini" / "config" / "skills.json"
    unmanaged_skill = home_dir / ".claude" / "skills" / "host-corp-skill"
    stale_managed_skill = home_dir / ".claude" / "skills" / "retired-dotfiles-skill"

    claude_md.parent.mkdir(parents=True)
    gemini_md.parent.mkdir(parents=True)
    gemini_skills_json.parent.mkdir(parents=True)
    unmanaged_skill.mkdir(parents=True)
    stale_managed_skill.mkdir(parents=True)

    claude_md.write_text("# Host Claude Rule\nDo not delete.\n", encoding="utf-8")
    gemini_md.write_text("# Host Gemini Rule\nKeep me.\n", encoding="utf-8")
    gemini_skills_json.write_text(
        json.dumps({"entries": [{"path": "~/custom-team-skills"}]}),
        encoding="utf-8",
    )
    (unmanaged_skill / "SKILL.md").write_text(
        "---\nname: host-corp-skill\ndescription: keep\n---\n",
        encoding="utf-8",
    )
    (stale_managed_skill / "SKILL.md").write_text(
        "---\nname: retired-dotfiles-skill\ndescription: old\n---\n",
        encoding="utf-8",
    )
    (home_dir / ".claude" / "skills" / sync_agents.MANAGED_MARKER_FILE).write_text(
        json.dumps({"managed": ["retired-dotfiles-skill"]}),
        encoding="utf-8",
    )

    agents = sync_agents.resolve_agents(xdg_cfg, "claude,gemini,codex")
    sync_agents.sync_all(
        dotfiles_dir=REPO_ROOT,
        home_dir=home_dir,
        xdg_config=xdg_cfg,
        profile="personal",
        overlay_dir=None,
        agents=agents,
    )
    # Run twice to confirm idempotency
    sync_agents.sync_all(
        dotfiles_dir=REPO_ROOT,
        home_dir=home_dir,
        xdg_config=xdg_cfg,
        profile="personal",
        overlay_dir=None,
        agents=sync_agents.resolve_agents(xdg_cfg, None),
    )

    for p in (claude_md, gemini_md, home_dir / ".codex" / "AGENTS.md"):
        raw = p.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"Unexpected UTF-8 BOM in {p}"
        text = raw.decode("utf-8")
        assert text.count(sync_agents.BEGIN_MD) == 1
        assert text.count(sync_agents.END_MD) == 1

    assert "Do not delete." in claude_md.read_text(encoding="utf-8")
    assert "Keep me." in gemini_md.read_text(encoding="utf-8")
    assert (unmanaged_skill / "SKILL.md").is_file()
    assert not stale_managed_skill.exists()

    g_data = json.loads(gemini_skills_json.read_text(encoding="utf-8"))
    paths = [entry["path"] for entry in g_data["entries"]]
    assert "~/custom-team-skills" in paths
    assert "~/.config/agents/skills" in paths


def test_context_layering_with_overlay_and_local_override(tmp_path: pathlib.Path) -> None:
    home_dir = tmp_path / "home"
    xdg_cfg = home_dir / ".config"
    overlay_dir = tmp_path / "overlay"
    overlay_dir.mkdir(parents=True)
    (xdg_cfg / "dotfiles").mkdir(parents=True)

    (overlay_dir / "context.md").write_text(
        "## Overlay Rules\nOverlay marker text.\n",
        encoding="utf-8",
    )
    (xdg_cfg / "dotfiles" / "context.local.md").write_text(
        "## Local Notes\nLocal machine note.\n", encoding="utf-8"
    )

    composed = sync_agents.compose_context(REPO_ROOT, "work", xdg_cfg, overlay_dir)
    assert "Global Engineering Context" in composed
    assert "Profile: Work" in composed
    assert "Overlay marker text." in composed
    assert "Local machine note." in composed
    assert composed.index("Profile: Work") < composed.index("Overlay marker text.")
    assert composed.index("Overlay marker text.") < composed.index("Local machine note.")


def test_rejects_unknown_agent_harness(tmp_path: pathlib.Path, monkeypatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / ".config"))
    with pytest.raises(ValueError, match="Unknown agent harness"):
        sync_agents.resolve_agents(tmp_path / ".config", "claude,unknown-tool")
    assert sync_agents.main(["sync", "--agents", "claude,unknown-tool"]) == 2


@pytest.mark.skipif(find_bash() is None, reason="No bash executable available")
def test_install_sh_posix_fallback_without_python(tmp_path: pathlib.Path) -> None:
    bash_exe = find_bash()
    assert bash_exe is not None
    home_dir = tmp_path / "home"
    home_dir.mkdir()
    minimal_bin = tmp_path / "minimal_bin"
    minimal_bin.mkdir()
    # Expose basic POSIX tools while hiding python3/python
    env = isolated_bash_env(home_dir, bash_exe)
    repo_bash = to_bash_path(REPO_ROOT, bash_exe)

    # Override python3/python with failing shims in minimal_bin prepended to PATH
    for py_name in ("python3", "python"):
        shim = minimal_bin / py_name
        shim.write_text("#!/bin/sh\nexit 127\n", encoding="utf-8")
        shim.chmod(0o755)
    env["PATH"] = f"{to_bash_path(minimal_bin, bash_exe)}:{env['PATH']}"

    res = subprocess.run(
        [
            bash_exe,
            "-c",
            f'"{repo_bash}/install.sh" --profile personal --agents claude,gemini --skip-mise --yes',
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    assert (home_dir / ".config" / "agents" / "AGENTS.md").is_file()
    assert (home_dir / ".config" / "agents" / "skills" / "grill-me" / "SKILL.md").is_file()
    assert (home_dir / ".claude" / "CLAUDE.md").is_file()
    assert (home_dir / ".gemini" / "config" / "skills.json").is_file()


def test_skills_conf_copy_mode_dry_run_and_corrupt_json_recovery(
    tmp_path: pathlib.Path,
    monkeypatch,
    capsys,
) -> None:
    home_dir = tmp_path / "home"
    xdg_cfg = home_dir / ".config"
    dot_cfg = xdg_cfg / "dotfiles"
    dot_cfg.mkdir(parents=True)

    extra_a = tmp_path / "home" / "team-skills"
    extra_b = tmp_path / "home" / "env-skills"
    (extra_a / "alpha-skill").mkdir(parents=True)
    (extra_b / "beta-skill").mkdir(parents=True)
    (extra_a / "alpha-skill" / "SKILL.md").write_text(
        '---\nname: "alpha-skill"\ndescription: "alpha"\n---\n', encoding="utf-8"
    )
    (extra_b / "beta-skill" / "SKILL.md").write_text(
        '---\nname: "beta-skill"\ndescription: "beta"\n---\n', encoding="utf-8"
    )
    (dot_cfg / "skills.conf").write_text(
        "# comment line\n\n~/team-skills\n${HOME}/env-skills\n$HOME/missing-dir\n",
        encoding="utf-8",
    )

    # Seed corrupted JSON files to confirm resilient recovery
    claude_skills = home_dir / ".claude" / "skills"
    claude_skills.mkdir(parents=True)
    (claude_skills / sync_agents.MANAGED_MARKER_FILE).write_text("{corrupt", encoding="utf-8")
    gemini_cfg = home_dir / ".gemini" / "config" / "skills.json"
    gemini_cfg.parent.mkdir(parents=True)
    gemini_cfg.write_text("{not json", encoding="utf-8")

    # Dry-run with corrupted markers must succeed without modifying targets
    dry = sync_agents.sync_all(
        dotfiles_dir=REPO_ROOT,
        home_dir=home_dir,
        xdg_config=xdg_cfg,
        profile="personal",
        overlay_dir=None,
        agents=("claude", "gemini"),
        force_copy=True,
        dry_run=True,
    )
    assert dry["dry_run"] is True
    assert "alpha-skill" in dry["skills"] and "beta-skill" in dry["skills"]
    assert not (xdg_cfg / "agents" / "AGENTS.md").exists()

    # Live --copy sync produces real directories (not symlinks) and leaves malformed JSON alone
    monkeypatch.setenv("HOME", str(home_dir))
    monkeypatch.setenv("USERPROFILE", str(home_dir))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg_cfg))
    monkeypatch.delenv("DOTFILES_OVERLAY_DIR", raising=False)
    monkeypatch.delenv("DOTFILES_PROFILE", raising=False)

    assert (
        sync_agents.main(
            ["sync", "--agents", "claude,gemini", "--copy", "--dotfiles-dir", str(REPO_ROOT)]
        )
        == 0
    )
    capsys.readouterr()

    canon_alpha = xdg_cfg / "agents" / "skills" / "alpha-skill"
    assert canon_alpha.is_dir() and not canon_alpha.is_symlink()
    assert gemini_cfg.read_text(encoding="utf-8") == "{not json"

    assert sync_agents.main(["status", "--json", "--dotfiles-dir", str(REPO_ROOT)]) == 0
    status_out = json.loads(capsys.readouterr().out)
    assert status_out["canonical_context_ok"] is True
    assert status_out["configured_agents"] == ["claude", "gemini"]

    assert sync_agents.main(["list", "--dotfiles-dir", str(REPO_ROOT)]) == 0
    assert "alpha-skill" in capsys.readouterr().out

    # A shipped skill that changed still updates copies this tool made
    (extra_a / "alpha-skill" / "SKILL.md").write_text(
        '---\nname: "alpha-skill"\ndescription: "alpha two"\n---\n', encoding="utf-8"
    )
    assert sync_agents.main(["sync", "--dotfiles-dir", str(REPO_ROOT)]) == 0
    assert "alpha two" in (canon_alpha / "SKILL.md").read_text(encoding="utf-8")
    capsys.readouterr()

    # Deselecting back to none empties persisted agents while leaving canonical context intact
    assert sync_agents.main(["sync", "--agents", "none", "--dotfiles-dir", str(REPO_ROOT)]) == 0
    assert (dot_cfg / "agents").read_text(encoding="utf-8") == ""
    assert (xdg_cfg / "agents" / "AGENTS.md").is_file()
