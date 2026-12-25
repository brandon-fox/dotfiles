"""Fail when an OpenSpec scenario has no behave scenario of the same name.

OpenSpec scenarios are prose; tests/features/*.feature are the executable truth.
Every scenario in openspec/specs and in active changes must name a behave
scenario exactly, or end with "(manual)" when it cannot be automated.
"""

from __future__ import annotations

import pathlib
import re
import sys

OPENSPEC_SCENARIO = re.compile(r"^####\s+Scenario:\s*(.+?)\s*$", re.MULTILINE)
FEATURE_SCENARIO = re.compile(r"^\s*(?:Scenario(?: Outline| Template)?|Example):\s*(.+?)\s*$")
DOCSTRING_FENCES = ('"""', "```")
MANUAL_SUFFIX = "(manual)"


def _spec_files(root: pathlib.Path) -> list[pathlib.Path]:
    base = root / "openspec"
    files = sorted((base / "specs").rglob("spec.md"))
    files += [
        p
        for p in sorted((base / "changes").rglob("spec.md"))
        if p.relative_to(base / "changes").parts[0] != "archive"
    ]
    return files


def _feature_scenarios(text: str) -> set[str]:
    names: set[str] = set()
    in_docstring = False
    for line in text.splitlines():
        if line.strip().startswith(DOCSTRING_FENCES):
            in_docstring = not in_docstring
            continue
        match = None if in_docstring else FEATURE_SCENARIO.match(line)
        if match:
            names.add(match.group(1))
    return names


def unmapped_scenarios(root: pathlib.Path = pathlib.Path(".")) -> list[str]:
    feature_names = {
        name
        for feature in sorted((root / "tests" / "features").rglob("*.feature"))
        for name in _feature_scenarios(feature.read_text(encoding="utf-8"))
    }
    missing: list[str] = []
    for spec in _spec_files(root):
        for name in OPENSPEC_SCENARIO.findall(spec.read_text(encoding="utf-8")):
            if name.endswith(MANUAL_SUFFIX) or name in feature_names:
                continue
            missing.append(f"{spec.relative_to(root).as_posix()}: {name}")
    return missing


def main() -> int:
    root = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(".")
    missing = unmapped_scenarios(root)
    for item in missing:
        print(f"{item}: no tests/features scenario with this name", file=sys.stderr)
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
