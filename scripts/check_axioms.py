# /// script
# requires-python = ">=3.9"
# ///
"""Validate First-ADE axioms (A1, A8, A9), governance metadata, and SHA-pinned GitHub workflows."""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

REQUIRED_GOVERNANCE_FILES = (
    ".mailmap",
    "CITATION.cff",
    "CONTRIBUTING.md",
    "SECURITY.md",
    ".github/CODEOWNERS",
    ".github/workflows/ade-axioms.yml",
    ".github/workflows/pr-gate.yml",
)

USES_RE = re.compile(r"uses:\s*[\"']?([^\s\"'#]+)[\"']?")
SHA_PIN_RE = re.compile(r"^[^@]+@[0-9a-f]{40}$")


def validate_axioms(root: pathlib.Path = pathlib.Path(".")) -> list[str]:
    errors: list[str] = []

    # A1: Required base files
    for req in ("README.md", "LICENSE"):
        if not (root / req).is_file():
            errors.append(f"A1: missing required file {req}")

    # A8: MIT LICENSE with Brandon Fox copyright + README ## Independence section
    license_path = root / "LICENSE"
    if license_path.is_file():
        lic_text = license_path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        if not re.search(r"^MIT License\b", lic_text, re.M):
            errors.append("A8: LICENSE must start with MIT License")
        if not re.search(r"^Copyright \(c\) [0-9]{4} Brandon Fox\s*$", lic_text, re.M):
            errors.append("A8: LICENSE missing 'Copyright (c) <year> Brandon Fox'")

    readme_path = root / "README.md"
    if readme_path.is_file():
        readme_lines = (
            readme_path.read_text(encoding="utf-8", errors="replace")
            .replace("\r\n", "\n")
            .splitlines()
        )
        # A9: Level-1 title on line 1 and '> **Status:**' within lines 2..11
        if not readme_lines or not re.match(r"^#\s+\S+", readme_lines[0]):
            errors.append("A9: README.md line 1 must be a level-1 Markdown heading")
        status_window = readme_lines[1:11]
        if not any(re.match(r"^>\s*\*\*Status:\*\*", line) for line in status_window):
            errors.append("A9: README.md missing '> **Status:**' line within lines 2-11")
        if not any(re.match(r"^##\s+Independence\b", line) for line in readme_lines):
            errors.append("A8: README.md missing '## Independence' section")

    # Governance & attribution files
    for rel in REQUIRED_GOVERNANCE_FILES:
        if not (root / rel).is_file():
            errors.append(f"GOV: missing governance file {rel}")

    # Workflow SHA pinning across all .github/workflows/*.y*ml
    wf_dir = root / ".github" / "workflows"
    if wf_dir.is_dir():
        for wf in sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml"))):
            wf_text = wf.read_text(encoding="utf-8", errors="replace")
            for match in USES_RE.finditer(wf_text):
                ref = match.group(1)
                if ref.startswith("./"):
                    continue
                if not SHA_PIN_RE.match(ref):
                    errors.append(f"SEC: unpinned workflow action in {wf.name}: {ref}")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate First-ADE axioms and repo governance.")
    parser.add_argument("root", nargs="?", default=".", help="Repository root directory.")
    args = parser.parse_args(argv)

    errors = validate_axioms(pathlib.Path(args.root))
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
