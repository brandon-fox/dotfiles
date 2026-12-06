# /// script
# requires-python = ">=3.9"
# ///
"""mise run help: every mise task and every dotfiles alias, with its description.

Aliases are documented by a trailing `# description` comment on the line that
defines them. An alias without one is listed as undocumented.
"""

from __future__ import annotations

import re
import subprocess
import sys

from _dotfiles import DOTFILES

PATTERNS = {
    "shell/aliases.sh": re.compile(
        r"^alias\s+([\w.-]+)=(['\"])(.*?)\2\s*(?:#\s*(.*))?$"
    ),
    "powershell/aliases.ps1": re.compile(
        r"^(?:function\s+([\w-]+)\s*\{(.*)\}|"
        r"Set-Alias\s+(?:-Name\s+)?([\w-]+)\s+(?:-Value\s+)?(\S+))"
        r"\s*(?:#\s*(.*))?$",
        re.IGNORECASE,
    ),
}


def aliases() -> list[tuple[str, str, str]]:
    rows = []
    for rel, rx in PATTERNS.items():
        path = DOTFILES / rel
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            m = rx.match(line.strip())
            if not m:
                continue
            groups = list(m.groups())
            name = groups[0] or (groups[2] if len(groups) > 2 else None) or ""
            desc = groups[-1] or "(undocumented: add a # comment)"
            rows.append((rel.split("/")[0], name, desc))
    return rows


def main() -> int:
    print("Tasks (mise run <task>)\n", flush=True)
    try:
        subprocess.run(["mise", "tasks", "ls"], check=False)
    except FileNotFoundError:
        print("  (mise not installed; run dotfiles-mise-bootstrap to install)")
    rows = aliases()
    print("\nAliases\n")
    if not rows:
        print("  none defined")
    width = max((len(r[1]) for r in rows), default=0)
    for shell, name, desc in rows:
        print(f"  {name:<{width}}  {desc}  [{shell}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
