# /// script
# requires-python = ">=3.9"
# ///
"""Synchronize global personal agent context and portable skills across platforms.

Canonical target (installed by default):
  ${XDG_CONFIG_HOME}/agents/AGENTS.md
  ${XDG_CONFIG_HOME}/agents/skills/<skill-name>/SKILL.md

Opt-in harnesses (--agents claude,gemini,codex | all | none):
  claude -> ~/.claude/CLAUDE.md + ~/.claude/skills/
  gemini -> ~/.gemini/GEMINI.md + ~/.gemini/config/skills.json + ~/.gemini/skills/
  codex  -> ~/.codex/AGENTS.md + ~/.codex/skills/
"""

from __future__ import annotations

import argparse
import filecmp
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dotfiles import (  # noqa: E402
    VALID_PROFILES,
    resolve_dotfiles_dir,
    resolve_home,
    resolve_host_path,
    resolve_overlay_dir,
    resolve_profile,
    resolve_xdg_config,
)

BEGIN_MD = "<!-- >>> brandon-fox/dotfiles >>> -->"
END_MD = "<!-- <<< brandon-fox/dotfiles <<< -->"
VALID_AGENTS = ("claude", "gemini", "codex")
MANAGED_MARKER_FILE = ".dotfiles-managed.json"
HARNESS_SPECS: dict[str, tuple[str, str]] = {
    "claude": (".claude", "CLAUDE.md"),
    "gemini": (".gemini", "GEMINI.md"),
    "codex": (".codex", "AGENTS.md"),
}


def parse_agents_spec(raw: str) -> tuple[str, ...]:
    cleaned = raw.strip().lower()
    if cleaned in ("", "none"):
        return ()
    if cleaned == "all":
        return VALID_AGENTS
    out: list[str] = []
    for part in re.split(r"[,\s]+", cleaned):
        item = part.strip().lower()
        if not item:
            continue
        if item not in VALID_AGENTS:
            raise ValueError(
                f"Unknown agent harness {item!r}; expected list from "
                f"{VALID_AGENTS}, 'all', or 'none'"
            )
        if item not in out:
            out.append(item)
    return tuple(out)


def resolve_agents(
    xdg_config: Path,
    explicit: str | None = None,
    *,
    persist: bool = True,
    dry_run: bool = False,
) -> tuple[str, ...]:
    agents_file = xdg_config / "dotfiles" / "agents"
    if explicit is not None:
        parsed = parse_agents_spec(explicit)
        if persist and not dry_run:
            agents_file.parent.mkdir(parents=True, exist_ok=True)
            payload = (",".join(parsed) + "\n") if parsed else ""
            agents_file.write_bytes(payload.encode("utf-8"))
        return parsed

    env_agents = os.environ.get("DOTFILES_AGENTS")
    if env_agents is not None:
        return parse_agents_spec(env_agents)

    if agents_file.is_file():
        return parse_agents_spec(agents_file.read_text(encoding="utf-8", errors="replace"))

    return ()


def compose_context(
    dotfiles_dir: Path,
    profile: str,
    xdg_config: Path,
    overlay_dir: Path | None,
) -> str:
    parts: list[str] = []
    candidates = [
        dotfiles_dir / "context" / "base.md",
        dotfiles_dir / "context" / "profiles" / f"{profile}.md",
    ]
    if overlay_dir is not None:
        candidates.append(overlay_dir / "context.md")
    candidates.append(xdg_config / "dotfiles" / "context.local.md")

    for path in candidates:
        if path.is_file():
            text = path.read_text(encoding="utf-8").replace("\r\n", "\n").strip()
            if text:
                parts.append(text)
    return ("\n\n".join(parts) + "\n") if parts else ""


def upsert_markdown_block(
    target_path: Path,
    managed_content: str,
    *,
    dry_run: bool = False,
) -> str:
    kept: list[str] = []
    if target_path.is_file():
        in_block = False
        # surrogateescape carries bytes that are not UTF-8 through unchanged
        existing = target_path.read_text(encoding="utf-8", errors="surrogateescape")
        existing = existing.replace("\r\n", "\n")
        for line in existing.split("\n"):
            stripped = line.strip()
            if stripped == BEGIN_MD:
                in_block = True
                continue
            if stripped == END_MD:
                in_block = False
                continue
            if not in_block:
                kept.append(line)
        if in_block:
            raise ValueError(f"{target_path} has a damaged dotfiles block; left as it was")

    while kept and kept[-1] == "":
        kept.pop()

    out_lines: list[str] = list(kept)
    if out_lines:
        out_lines.append("")
    out_lines.append(BEGIN_MD)
    out_lines.extend(managed_content.rstrip("\n").splitlines())
    out_lines.append(END_MD)
    rendered = "\n".join(out_lines) + "\n"

    if not dry_run:
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(rendered.encode("utf-8", errors="surrogateescape"))
    return rendered


def _expand_skill_root(raw_line: str, home_dir: Path) -> Path:
    line = raw_line.strip()
    if line.startswith("~/"):
        return home_dir / line[2:]
    if line.startswith("${HOME}/"):
        return home_dir / line[len("${HOME}/") :]
    if line.startswith("$HOME/"):
        return home_dir / line[len("$HOME/") :]
    return resolve_host_path(line)


def collect_skill_dirs(
    dotfiles_dir: Path,
    xdg_config: Path,
    overlay_dir: Path | None,
    home_dir: Path,
) -> dict[str, Path]:
    roots: list[Path] = [dotfiles_dir / "skills"]
    if overlay_dir is not None and (overlay_dir / "skills").is_dir():
        roots.append(overlay_dir / "skills")

    conf_files = [xdg_config / "dotfiles" / "skills.conf"]
    if overlay_dir is not None:
        conf_files.append(overlay_dir / "skills.conf")

    for conf in conf_files:
        if not conf.is_file():
            continue
        for raw_line in conf.read_text(encoding="utf-8", errors="replace").splitlines():
            stripped = raw_line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            expanded = _expand_skill_root(stripped, home_dir)
            if expanded.is_dir():
                roots.append(expanded)

    skills: dict[str, Path] = {}
    for root in roots:
        if not root.is_dir():
            continue
        for child in sorted(root.iterdir()):
            if child.is_dir() and (child / "SKILL.md").is_file():
                skills[child.name] = child
    return skills


def _remove_path(path: Path) -> None:
    if path.is_symlink():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def _same_tree(left: Path, right: Path) -> bool:
    names = [{p.relative_to(root) for p in root.rglob("*")} for root in (left, right)]
    files = [str(name) for name in names[0] if (left / name).is_file()]
    # cmpfiles lists files it can't read as errors, so those count as different
    _, differ, errors = filecmp.cmpfiles(left, right, files, shallow=False)
    return names[0] == names[1] and not differ and not errors


def sync_skills_dir(
    skills_map: dict[str, Path],
    target_dir: Path,
    *,
    force_copy: bool = False,
    dry_run: bool = False,
) -> dict[str, list[str]]:
    marker_path = target_dir / MANAGED_MARKER_FILE
    prev_managed: list[str] = []
    prev_copied = False
    if marker_path.is_file():
        try:
            payload = json.loads(marker_path.read_text(encoding="utf-8"))
            raw_list = payload.get("managed", [])
            if isinstance(raw_list, list):
                prev_managed = [str(item) for item in raw_list]
            prev_copied = payload.get("copied") is True
        except (json.JSONDecodeError, OSError):
            prev_managed = []

    use_symlink = (
        sys.platform != "win32"
        and not force_copy
        and not os.environ.get("MSYSTEM")
    )

    def is_ours(name: str) -> bool:
        dest = target_dir / name
        if dest.is_symlink():
            return name in prev_managed or dest.resolve() == skills_map[name].resolve()
        if not dest.exists():
            return True
        # Where skills are links, a real folder in that place is someone's own work
        return name in prev_managed and (
            prev_copied or not use_symlink or _same_tree(dest, skills_map[name])
        )

    removed = [name for name in prev_managed if name not in skills_map]
    synced = sorted(name for name in skills_map if is_ours(name))
    for name in sorted(set(skills_map) - set(synced)):
        print(f"Kept your existing skill: {target_dir / name}", file=sys.stderr)

    if not dry_run:
        target_dir.mkdir(parents=True, exist_ok=True)
        for name in removed:
            stale = target_dir / name
            if stale.exists() or stale.is_symlink():
                _remove_path(stale)

        copied = False
        for name in synced:
            src = skills_map[name]
            dest = target_dir / name
            if dest.exists() or dest.is_symlink():
                _remove_path(dest)
            if use_symlink:
                try:
                    dest.symlink_to(src.resolve())
                    continue
                except OSError:
                    pass
            shutil.copytree(src, dest)
            copied = True

        marker = json.dumps({"copied": copied, "managed": synced}, indent=2) + "\n"
        marker_path.write_bytes(marker.encode("utf-8"))

    return {"synced": synced, "removed": removed}


def upsert_gemini_skills_json(
    gemini_dir: Path,
    canonical_skills_dir: Path,
    *,
    home_dir: Path,
    dry_run: bool = False,
) -> Path:
    cfg_path = gemini_dir / "config" / "skills.json"
    default_canonical = home_dir / ".config" / "agents" / "skills"
    if canonical_skills_dir.resolve() == default_canonical.resolve():
        entry_str = "~/.config/agents/skills"
    else:
        entry_str = canonical_skills_dir.as_posix()

    data: dict[str, object] = {}
    if cfg_path.is_file():
        try:
            loaded = json.loads(cfg_path.read_text(encoding="utf-8"))
        except ValueError:
            loaded = None
        if not isinstance(loaded, dict):
            print(f"Left {cfg_path} alone: it is not a JSON object", file=sys.stderr)
            return cfg_path
        data = loaded

    entries = data.get("entries")
    if not isinstance(entries, list):
        entries = []
    normalized_existing = {
        item.get("path") for item in entries if isinstance(item, dict) and "path" in item
    }
    if entry_str in normalized_existing:
        return cfg_path
    entries.append({"path": entry_str})
    data["entries"] = entries

    if not dry_run:
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        cfg_path.write_bytes((json.dumps(data, indent=2) + "\n").encode("utf-8"))
    return cfg_path


def sync_all(
    *,
    dotfiles_dir: Path,
    home_dir: Path,
    xdg_config: Path,
    profile: str,
    overlay_dir: Path | None,
    agents: tuple[str, ...],
    force_copy: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    canonical_dir = xdg_config / "agents"
    canonical_context = canonical_dir / "AGENTS.md"
    canonical_skills = canonical_dir / "skills"

    context_text = compose_context(dotfiles_dir, profile, xdg_config, overlay_dir)
    upsert_markdown_block(canonical_context, context_text, dry_run=dry_run)
    skill_map = collect_skill_dirs(dotfiles_dir, xdg_config, overlay_dir, home_dir)
    canonical_res = sync_skills_dir(
        skill_map, canonical_skills, force_copy=force_copy, dry_run=dry_run
    )

    harness_reports: dict[str, dict[str, object]] = {}
    for agent in agents:
        dirname, ctx_name = HARNESS_SPECS[agent]
        harness_dir = home_dir / dirname
        ctx_file = harness_dir / ctx_name
        skills_dir = harness_dir / "skills"
        upsert_markdown_block(ctx_file, context_text, dry_run=dry_run)
        report: dict[str, object] = {
            "context_file": str(ctx_file),
            "skills_dir": str(skills_dir),
        }
        if agent == "gemini":
            report["skills_json"] = str(
                upsert_gemini_skills_json(
                    harness_dir, canonical_skills, home_dir=home_dir, dry_run=dry_run
                )
            )
        report.update(
            sync_skills_dir(skill_map, skills_dir, force_copy=force_copy, dry_run=dry_run)
        )
        harness_reports[agent] = report

    return {
        "profile": profile,
        "overlay_dir": str(overlay_dir) if overlay_dir else "",
        "canonical_context": str(canonical_context),
        "canonical_skills_dir": str(canonical_skills),
        "skills": canonical_res["synced"],
        "removed_skills": canonical_res["removed"],
        "agents": list(agents),
        "harnesses": harness_reports,
        "dry_run": dry_run,
    }


def status_report(
    *,
    dotfiles_dir: Path,
    home_dir: Path,
    xdg_config: Path,
    profile: str,
    overlay_dir: Path | None,
    agents: tuple[str, ...],
) -> dict[str, Any]:
    canonical_context = xdg_config / "agents" / "AGENTS.md"
    canonical_skills = xdg_config / "agents" / "skills"
    skill_map = collect_skill_dirs(dotfiles_dir, xdg_config, overlay_dir, home_dir)

    context_ok = (
        canonical_context.is_file()
        and BEGIN_MD in canonical_context.read_text(encoding="utf-8", errors="replace")
    )
    synced_skills = (
        sorted(
            d.name
            for d in canonical_skills.iterdir()
            if d.is_dir() and (d / "SKILL.md").is_file()
        )
        if canonical_skills.is_dir()
        else []
    )
    return {
        "profile": profile,
        "overlay_dir": str(overlay_dir) if overlay_dir else "",
        "canonical_context": str(canonical_context),
        "canonical_context_ok": context_ok,
        "canonical_skills_dir": str(canonical_skills),
        "available_skills": sorted(skill_map.keys()),
        "synced_skills": synced_skills,
        "configured_agents": list(agents),
    }


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if not raw_argv or raw_argv[0].startswith("-"):
        raw_argv = ["sync", *raw_argv]

    parser = argparse.ArgumentParser(description="Sync global agent context and portable skills.")
    sub = parser.add_subparsers(dest="command", required=True)

    def _add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--dotfiles-dir", default=None, help="Path to dotfiles repository.")
        p.add_argument("--profile", default=None, choices=VALID_PROFILES, help="Override profile.")
        p.add_argument("--overlay", default=None, help="Override private overlay directory.")

    p_sync = sub.add_parser("sync", help="Sync canonical ~/.config/agents and opted-in harnesses.")
    _add_common(p_sync)
    p_sync.add_argument(
        "--agents",
        default=None,
        help="Opt-in harnesses: comma list of claude,gemini,codex, or 'all'/'none'.",
    )
    p_sync.add_argument("--copy", action="store_true", help="Copy skills instead of symlinking.")
    p_sync.add_argument("--dry-run", action="store_true", help="Preview without modifying files.")
    p_sync.add_argument("--json", action="store_true", help="Output JSON summary.")

    p_status = sub.add_parser("status", help="Inspect agent context and synced skills state.")
    _add_common(p_status)
    p_status.add_argument("--json", action="store_true", help="Output JSON status.")

    p_list = sub.add_parser("list", help="List discovered public and overlay/extra skills.")
    _add_common(p_list)

    args = parser.parse_args(raw_argv)

    try:
        home_dir = resolve_home()
        xdg_config = resolve_xdg_config(home_dir)
        dotfiles_dir = resolve_dotfiles_dir(args.dotfiles_dir)
        profile = resolve_profile(xdg_config, args.profile)
        overlay_dir = resolve_overlay_dir(xdg_config, args.overlay)

        if args.command == "list":
            skills = collect_skill_dirs(dotfiles_dir, xdg_config, overlay_dir, home_dir)
            for name, path in skills.items():
                print(f"{name}\t{path.as_posix()}")
        elif args.command == "status":
            agents = resolve_agents(xdg_config, None, persist=False)
            report = status_report(
                dotfiles_dir=dotfiles_dir,
                home_dir=home_dir,
                xdg_config=xdg_config,
                profile=profile,
                overlay_dir=overlay_dir,
                agents=agents,
            )
            if args.json:
                print(json.dumps(report, indent=2))
            else:
                ctx_ok = report["canonical_context_ok"]
                synced_count = len(report["synced_skills"])
                skills_dir = report["canonical_skills_dir"]
                print(f"Profile          : {report['profile']}")
                print(f"Canonical AGENTS : {report['canonical_context']} (ok={ctx_ok})")
                print(f"Canonical Skills : {skills_dir} ({synced_count} synced)")
                print(
                    f"Opt-in Harnesses : {', '.join(report['configured_agents']) or '<none>'}"
                )
        else:
            agents = resolve_agents(
                xdg_config,
                args.agents,
                persist=(args.agents is not None),
                dry_run=args.dry_run,
            )
            res = sync_all(
                dotfiles_dir=dotfiles_dir,
                home_dir=home_dir,
                xdg_config=xdg_config,
                profile=profile,
                overlay_dir=overlay_dir,
                agents=agents,
                force_copy=args.copy,
                dry_run=args.dry_run,
            )
            if args.json:
                print(json.dumps(res, indent=2))
            else:
                prefix = "[dry-run] " if args.dry_run else ""
                print(
                    f"{prefix}Synced {len(res['skills'])} skills and {profile} context -> "
                    f"{res['canonical_context']}"
                )
                for agent in res["agents"]:
                    print(f"{prefix}Wired opt-in harness: {agent}")
    except ValueError as exc:
        print(f"sync-agents error: {exc}", file=sys.stderr)
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
