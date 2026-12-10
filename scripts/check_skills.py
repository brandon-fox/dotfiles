"""Validate skills/<name>/SKILL.md frontmatter, structure, links, hygiene, and plugin manifests."""

from __future__ import annotations

import argparse
import json
import pathlib
import re

try:
    import check_leaks
except ImportError:  # pragma: no cover - invoked from repo root via scripts package
    from scripts import check_leaks  # type: ignore[no-redef]

MAX_SKILL_MD_BYTES = 16_384
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
SCHEME_PREFIX_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def _parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n(.*)$", text, re.S)
    if not match:
        return {}, text
    head, body = match.group(1), match.group(2)
    meta: dict[str, str] = {}
    lines = head.splitlines()
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        key, sep, rest = line.partition(":")
        if not sep or not key or not key.isidentifier():
            idx += 1
            continue
        raw_val = rest.strip()
        if raw_val in (">-", ">", "|", "|-"):
            collected: list[str] = []
            idx += 1
            while idx < len(lines) and (
                lines[idx].startswith((" ", "\t")) or not lines[idx].strip()
            ):
                if lines[idx].strip():
                    collected.append(lines[idx].strip())
                idx += 1
            meta[key] = " ".join(collected).strip()
            continue
        if len(raw_val) >= 2 and (
            (raw_val[0] == '"' and raw_val[-1] == '"')
            or (raw_val[0] == "'" and raw_val[-1] == "'")
        ):
            raw_val = raw_val[1:-1]
        meta[key] = raw_val
        idx += 1
    return meta, body


def _validate_relative_links(skill_dir: pathlib.Path, md: pathlib.Path, body: str) -> list[str]:
    errors: list[str] = []
    skill_root = skill_dir.resolve()
    for target in MD_LINK_RE.findall(body):
        cleaned = target.strip().split()[0]
        if not cleaned or cleaned.startswith("#") or SCHEME_PREFIX_RE.match(cleaned):
            continue
        rel_part = cleaned.split("#", 1)[0]
        if not rel_part:
            continue
        if rel_part.startswith("/"):
            errors.append(f"{md}: absolute link {cleaned!r} must be relative to skill directory")
            continue
        candidate = (md.parent / rel_part).resolve()
        try:
            candidate.relative_to(skill_root)
        except ValueError:
            errors.append(f"{md}: relative link {cleaned!r} escapes skill directory")
            continue
        if not candidate.exists():
            errors.append(f"{md}: broken relative link {cleaned!r}")
    return errors


def validate_manifests(repo_root: pathlib.Path) -> list[str]:
    errors: list[str] = []
    manifest_paths = [
        repo_root / ".antigravity-plugin" / "plugin.json",
        repo_root / ".claude-plugin" / "plugin.json",
        repo_root / "gemini-extension.json",
    ]
    loaded: list[tuple[pathlib.Path, dict[str, object]]] = []
    for path in manifest_paths:
        if not path.is_file():
            errors.append(f"Missing plugin manifest: {path}")
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{path}: invalid JSON: {exc}")
            continue
        loaded.append((path, data))
    if len(loaded) == len(manifest_paths):
        names = {str(d.get("name", "")) for _, d in loaded}
        versions = {str(d.get("version", "")) for _, d in loaded}
        descriptions = {str(d.get("description", "")) for _, d in loaded}
        if names != {"dotfiles"}:
            errors.append(f"Manifest names inconsistent or not 'dotfiles': {sorted(names)}")
        if len(versions) != 1 or not next(iter(versions)):
            errors.append(f"Manifest versions do not match across plugin files: {sorted(versions)}")
        if len(descriptions) != 1 or not next(iter(descriptions)):
            errors.append("Manifest descriptions do not match across plugin files")
    return errors


def validate_skills(
    skills_root: pathlib.Path = pathlib.Path("skills"),
    *,
    strict: bool = False,
) -> list[str]:
    errors: list[str] = []
    if not skills_root.is_dir():
        return [f"Missing skills directory: {skills_root}"]

    for skill in sorted(skills_root.iterdir()):
        if not skill.is_dir():
            continue
        md = skill / "SKILL.md"
        if not md.is_file():
            errors.append(f"{skill}: missing SKILL.md")
            continue
        raw = md.read_bytes()
        if len(raw) > MAX_SKILL_MD_BYTES:
            errors.append(f"{md}: size {len(raw)} bytes exceeds {MAX_SKILL_MD_BYTES} byte limit")
        text = raw.decode("utf-8")
        meta, body = _parse_frontmatter(text)
        if meta.get("name") != skill.name:
            errors.append(f"{md}: frontmatter name {meta.get('name')!r} != {skill.name!r}")
        desc = meta.get("description", "").strip()
        if not desc:
            errors.append(f"{md}: empty description")

        if strict:
            if not NAME_RE.match(skill.name):
                errors.append(
                    f"{md}: skill directory name {skill.name!r} must be lowercase hyphenated"
                )
            if desc and len(desc) < 30:
                errors.append(f"{md}: description too short (< 30 chars) in strict mode")
            if not re.search(r"^#\s+\S+", body, re.M):
                errors.append(f"{md}: missing top-level '# Title' heading")
            if not re.search(r"^##\s+(?:Steps|Workflow)\b", body, re.M):
                errors.append(f"{md}: missing '## Steps' or '## Workflow' section")
            if not re.search(r"^##\s+Verification\b", body, re.M):
                errors.append(f"{md}: missing '## Verification' section")

        errors.extend(_validate_relative_links(skill, md, body))

        for path in sorted(skill.rglob("*")):
            if path.is_file():
                errors.extend(check_leaks.scan_file(path, []))

    if strict:
        repo_root = skills_root.resolve().parent
        if (repo_root / ".antigravity-plugin" / "plugin.json").is_file():
            errors.extend(validate_manifests(repo_root))

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate dotfiles agent skills.")
    parser.add_argument("skills_dir", nargs="?", default="skills", help="Skills root directory.")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Enforce strict section and manifest rules.",
    )
    args = parser.parse_args(argv)

    errors = validate_skills(pathlib.Path(args.skills_dir), strict=args.strict)
    if errors:
        print("\n".join(errors))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
