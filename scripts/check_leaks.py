"""Scan files for leaked home paths, emails, secrets, internal hosts, and private terms.

Findings name the rule and the line, never the matched text, so output is safe in a CI log.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import re
import subprocess
import sys

HOME_PATH_PATTERNS = [
    ("win-user-path", re.compile(r"[A-Za-z]:[/\\]Users[/\\][A-Za-z0-9._-]+", re.I)),
    ("mac-user-path", re.compile(r"(?<![A-Za-z0-9_])/Users/[A-Za-z0-9._-]+")),
    ("linux-user-path", re.compile(r"(?<![A-Za-z0-9_])/home/[A-Za-z0-9._-]+")),
]

SECRET_PATTERNS = [
    (
        "private-key",
        re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----"),
    ),
    ("github-classic-pat", re.compile(r"ghp_[A-Za-z0-9]{20,}")),
    ("github-fine-pat", re.compile(r"github_pat_[A-Za-z0-9_]{20,}")),
    ("aws-access-key", re.compile(r"AKIA[0-9A-Z]{16}")),
]

INTERNAL_HOST_RE = re.compile(
    r"(?<![A-Za-z0-9_-])[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*"
    r"\.(?:corp|internal|intranet|home\.arpa)(?![A-Za-z0-9-]|\.[A-Za-z0-9])",
    re.I,
)

# Public names and reserved examples, not anyone's internal network.
ALLOWED_HOST_RE = re.compile(
    r"(?:.*\.docker\.internal|metadata\.google\.internal"
    r"|(?:.*\.)?example\.(?:corp|internal|intranet))",
    re.I,
)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
ALLOWED_EMAIL_DOMAINS = (
    "@users.noreply.github.com",
    "@example.com",
    "@example.org",
    "@example.net",
    "@corp.example.com",
)
ALLOWED_EXACT_EMAILS = {"noreply@github.com"}


def load_denylist(path: pathlib.Path | None) -> list[tuple[str, re.Pattern[str]]]:
    if path is None or not path.is_file():
        return []
    patterns: list[tuple[str, re.Pattern[str]]] = []
    for idx, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        patterns.append((f"denylist:{idx}", re.compile(line, re.I)))
    return patterns


def load_literal_terms(path: pathlib.Path | None) -> list[tuple[str, re.Pattern[str]]]:
    if path is None or not path.is_file():
        return []
    patterns: list[tuple[str, re.Pattern[str]]] = []
    for idx, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        patterns.append((f"terms:{idx}", re.compile(re.escape(line), re.I)))
    return patterns


def iter_repo_files(root: pathlib.Path) -> list[pathlib.Path]:
    try:
        proc = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
        )
        files = [root / line for line in proc.stdout.splitlines() if line.strip()]
        return [p for p in files if p.is_file()]
    except (subprocess.SubprocessError, OSError):
        return [
            p
            for p in root.rglob("*")
            if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts
        ]


def scan_file(
    path: pathlib.Path,
    extra_patterns: list[tuple[str, re.Pattern[str]]],
) -> list[str]:
    raw = path.read_bytes()
    if b"\x00" in raw:
        return []
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return []

    findings: list[str] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        # The private lists always apply; the allow comment only covers the built-in rules.
        for label, pat in extra_patterns:
            if pat.search(line):
                findings.append(f"{path}:{lineno}: matched {label}")
        if "# leak-guard: allow" in line:
            continue
        for label, pat in [*HOME_PATH_PATTERNS, *SECRET_PATTERNS]:
            if pat.search(line):
                findings.append(f"{path}:{lineno}: matched {label}")
        for match in INTERNAL_HOST_RE.finditer(line):
            if not ALLOWED_HOST_RE.fullmatch(match.group(0)):
                findings.append(f"{path}:{lineno}: matched internal-host")
        for match in EMAIL_RE.finditer(line):
            email = match.group(0).lower()
            if email in ALLOWED_EXACT_EMAILS or email.endswith(ALLOWED_EMAIL_DOMAINS):
                continue
            findings.append(f"{path}:{lineno}: non-noreply email")
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan files for public repo leaks.")
    parser.add_argument("paths", nargs="*", help="Files or directories to scan.")
    parser.add_argument(
        "--denylist",
        type=pathlib.Path,
        default=pathlib.Path.home() / ".config" / "dotfiles" / "leak-denylist.regex",
        help="Optional local regex denylist file.",
    )
    args = parser.parse_args(argv)

    terms_env = os.environ.get("LEAK_SCAN_TERMS")
    terms_path = (
        pathlib.Path(terms_env)
        if terms_env
        else pathlib.Path.home() / ".config" / "leak-scan" / "terms.txt"
    )
    extra_patterns = load_denylist(args.denylist) + load_literal_terms(terms_path)
    targets: list[pathlib.Path] = []
    if args.paths:
        for raw in args.paths:
            p = pathlib.Path(raw)
            if p.is_dir():
                targets.extend(iter_repo_files(p))
            elif p.is_file():
                targets.append(p)
    else:
        targets = iter_repo_files(pathlib.Path.cwd())

    all_findings: list[str] = []
    for target in targets:
        all_findings.extend(scan_file(target, extra_patterns))

    if all_findings:
        print("\n".join(all_findings), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
