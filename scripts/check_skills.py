"""Fail unless every skills/<name>/SKILL.md has frontmatter name == <name> and a description."""

from __future__ import annotations

import pathlib
import re
import sys


def validate_skills(skills_root: pathlib.Path = pathlib.Path("skills")) -> list[str]:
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
        text = md.read_text(encoding="utf-8")
        head = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
        meta = dict(re.findall(r'^(\w+):\s*"?(.*?)"?\s*$', head.group(1), re.M)) if head else {}
        if meta.get("name") != skill.name:
            errors.append(f"{md}: frontmatter name {meta.get('name')!r} != {skill.name!r}")
        if not meta.get("description", "").strip():
            errors.append(f"{md}: empty description")
    return errors


def main() -> int:
    root = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path("skills")
    errors = validate_skills(root)
    if errors:
        print("\n".join(errors))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
