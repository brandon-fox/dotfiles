# /// script
# requires-python = ">=3.9"
# ///
"""mise run setup: wire the pre-push gate into the current repository. Safe to re-run.

With a .pre-commit-config.yaml the repo owns its checks: install pre-commit's
commit and push hooks. Without one, install a git pre-push hook that runs
`mise run pre-push`. Never overwrites a hook this task did not write.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from _dotfiles import (
    REPO_TEMPLATE,
    REPO_TEMPLATE_REV,
    output,
    pre_commit,
    repo_root,
)

MARKER = "# managed by dotfiles: mise run setup"
HOOK = (
    "#!/bin/sh\n"
    f"{MARKER}\n"
    'export PATH="${HOME}/.local/bin:${PATH}"\n'
    "exec mise run pre-push\n"
)


def main() -> int:
    root = repo_root()
    os.chdir(root)
    config = root / ".pre-commit-config.yaml"
    if config.is_file():
        pre_commit(
            "install",
            "--hook-type",
            "pre-commit",
            "--hook-type",
            "pre-push",
            check=True,
        )
        if "brandon-fox/repo-template" not in config.read_text(encoding="utf-8"):
            print(
                "\nThis repo's pre-commit config does not use the pre-push gate yet. Add:\n"
            )
            print(
                f"  - repo: {REPO_TEMPLATE}\n    rev: {REPO_TEMPLATE_REV}\n"
                "    hooks: [{id: leak-scan}, {id: noreply-author}]"
            )
        return 0

    hook = Path(output("git", "rev-parse", "--git-path", "hooks")) / "pre-push"
    if hook.exists() and MARKER not in hook.read_text(
        encoding="utf-8", errors="replace"
    ):
        print(
            f"A pre-push hook not written by this task already exists ({hook.name}). Left alone."
        )
        return 1
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text(HOOK, encoding="utf-8", newline="\n")
    hook.chmod(0o755)
    print("Installed a pre-push hook that runs `mise run pre-push`.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
