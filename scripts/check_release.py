"""Stop a release unless every test passed and the version numbers match.

Reads the check runs of the commit as a JSON list on stdin and prints the version.
"""

from __future__ import annotations

import json
import pathlib
import re
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
VERSION_FILES = (
    ".claude-plugin/plugin.json",
    ".antigravity-plugin/plugin.json",
    "gemini-extension.json",
    "CITATION.cff",
)
REQUIRED = (
    "lint",
    "test (ubuntu-latest)",
    "test (macos-15-intel)",
    "test (windows-latest)",
    "gitleaks",
    "workflow-security",
)
FINE = ("success", "neutral", "skipped", None)  # None is still running


def read_version(root: pathlib.Path) -> str:
    found: dict[str, str] = {}
    for rel in VERSION_FILES:
        text = (root / rel).read_text(encoding="utf-8")
        match = (
            re.fullmatch(r"\d+\.\d+\.\d+", str(json.loads(text).get("version")))
            if rel.endswith(".json")
            else re.search(r"^version: (\d+\.\d+\.\d+)$", text, re.MULTILINE)
        )
        found[rel] = match.group(match.lastindex or 0) if match else "no version"
    if len(set(found.values())) != 1 or "no version" in found.values():
        raise SystemExit(f"The version numbers differ: {found}")
    return found[VERSION_FILES[0]]


def problems(runs: list[dict[str, object]]) -> list[str]:
    # Scheduled and repeated runs share a name, so the newest one counts. Our own runs do not.
    ordered = sorted(runs, key=lambda run: str(run["started_at"]))
    results = {str(run["name"]): run["conclusion"] for run in ordered if run["name"] != "release"}
    bad = [f"{name}: missing" for name in REQUIRED if name not in results]
    for name, result in results.items():
        if result not in FINE:
            bad.append(f"{name}: {result}")
        elif name in REQUIRED and result != "success":
            bad.append(f"{name}: {result or 'not finished'}")
    return bad


def main() -> int:
    version = read_version(REPO_ROOT)
    bad = problems(json.load(sys.stdin))
    if bad:
        raise SystemExit("Not published. These checks did not pass:\n" + "\n".join(bad))
    print(version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
