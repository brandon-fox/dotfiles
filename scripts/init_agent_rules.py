# /// script
# requires-python = ">=3.9"
# ///
"""mise run init-agent-rules: put the canonical AGENTS.md into the current repository.

The template is repo-template's AGENTS.md at the pinned commit, so there is one
copy to maintain. An existing AGENTS.md is never overwritten unless FORCE=1.
"""

from __future__ import annotations

import os
import sys
import urllib.error
import urllib.request

from _dotfiles import REPO_TEMPLATE_REV, repo_root

URL = (
    "https://raw.githubusercontent.com/brandon-fox/repo-template/"
    f"{REPO_TEMPLATE_REV}/AGENTS.md"
)


def main() -> int:
    target = repo_root() / "AGENTS.md"
    try:
        with urllib.request.urlopen(URL, timeout=30) as resp:
            template = resp.read().decode("utf-8")
    except (urllib.error.URLError, OSError) as exc:
        print(
            f"Failed to fetch AGENTS.md template from {URL}: {exc}\n"
            "If offline or behind a corporate proxy, check HTTPS_PROXY and "
            "DOTFILES_CA_BUNDLE / SSL_CERT_FILE.",
            file=sys.stderr,
        )
        return 1

    if target.exists():
        current = target.read_text(encoding="utf-8")
        if current == template:
            print("AGENTS.md is already the current template.")
            return 0
        if os.environ.get("FORCE") != "1":
            print(
                "AGENTS.md exists and differs from the template. "
                "Left alone; rerun with FORCE=1 to replace it."
            )
            return 0
    target.write_text(template, encoding="utf-8", newline="\n")
    print(
        "Wrote AGENTS.md. It points to CONTRIBUTING.md, docs/adr/, specs/ and "
        ".pre-commit-config.yaml: create or trim those to match this repo."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
