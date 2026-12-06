"""Verify that all Unix shell scripts and executables use LF (not CRLF) line endings."""

from __future__ import annotations

import pathlib
import sys

UNIX_GLOBS = [
    "install.sh",
    "profiles/*",
    "shell/*",
    "bin/*",
    "scripts/check_authors.sh",
]


def find_crlf_files(root: pathlib.Path = pathlib.Path(".")) -> list[pathlib.Path]:
    bad: list[pathlib.Path] = []
    seen: set[pathlib.Path] = set()
    for pattern in UNIX_GLOBS:
        for path in sorted(root.glob(pattern)):
            if not path.is_file() or path in seen:
                continue
            seen.add(path)
            if b"\r" in path.read_bytes():
                bad.append(path)
    return bad


def main() -> int:
    root = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(".")
    bad = find_crlf_files(root)
    if bad:
        for p in bad:
            print(f"{p}: contains CR (CRLF) bytes; expected Unix LF", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
