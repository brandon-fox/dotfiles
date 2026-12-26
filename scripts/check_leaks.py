"""Scan files for leaked home paths, emails, secrets, internal hosts, and private terms.

Findings name the rule and the line, never the matched text, so output is safe in a CI log.
Nothing is skipped in silence: a missing path fails, and an unread binary file is named.
"""

from __future__ import annotations

import argparse
import codecs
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


def decode(raw: bytes) -> str | None:
    """Text as UTF-8, UTF-16 (Windows PowerShell's default) or Windows-1252; None if binary."""
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return raw.decode("utf-16", errors="replace")
    if b"\x00" in raw or raw.startswith(b"%PDF-"):
        return None
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def read_list(path: pathlib.Path) -> str:
    text = decode(path.read_bytes())
    if text is None:
        raise SystemExit("A private list is not a text file. Save it as UTF-8.")
    return text


def load_denylist(path: pathlib.Path | None) -> list[tuple[str, re.Pattern[str]]]:
    if path is None or not path.is_file():
        return []
    patterns: list[tuple[str, re.Pattern[str]]] = []
    for idx, raw_line in enumerate(read_list(path).splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        patterns.append((f"denylist:{idx}", re.compile(line, re.I)))
    return patterns


def load_literal_terms(path: pathlib.Path | None) -> list[tuple[str, re.Pattern[str]]]:
    if path is None or not path.is_file():
        return []
    patterns: list[tuple[str, re.Pattern[str]]] = []
    for idx, raw_line in enumerate(read_list(path).splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        patterns.append((f"terms:{idx}", re.compile(re.escape(line), re.I)))
    return patterns


def find_terms_file() -> pathlib.Path | None:
    """Look where the shell startup files look, so the terms apply from any shell."""
    named = os.environ.get("LEAK_SCAN_TERMS")
    if named:
        return pathlib.Path(named)
    config = pathlib.Path(os.environ.get("XDG_CONFIG_HOME") or pathlib.Path.home() / ".config")
    overlay = pathlib.Path(os.environ.get("DOTFILES_OVERLAY_DIR") or config / "dotfiles/overlay")
    candidates = [folder / "leak-scan" / "terms.txt" for folder in (overlay, config)]
    return next((path for path in candidates if path.is_file()), None)


def iter_repo_files(root: pathlib.Path) -> list[pathlib.Path]:
    try:
        proc = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=root,
            capture_output=True,
            check=True,
        )
        files = [root / os.fsdecode(name) for name in proc.stdout.split(b"\0") if name]
        return [p for p in files if p.is_file() or p.is_symlink()]
    except (subprocess.SubprocessError, OSError):
        return [
            p
            for p in root.rglob("*")
            if (p.is_file() or p.is_symlink())
            and ".git" not in p.parts
            and "__pycache__" not in p.parts
        ]


def mask(text: str, patterns: list[tuple[str, re.Pattern[str]]]) -> str:
    """Hide every match. All matches are found before any is hidden, since terms can overlap."""
    hidden = {i for _, pat in patterns for m in pat.finditer(text) for i in range(*m.span())}
    masked = "".join("\0" if i in hidden else char for i, char in enumerate(text))
    return re.sub("\0+", "***", masked)


def scan_file(
    path: pathlib.Path,
    extra_patterns: list[tuple[str, re.Pattern[str]]],
    root: pathlib.Path | None = None,
) -> list[str]:
    """Scan one file. Its name counts only below root (default: the current folder)."""
    shown = mask(str(path), extra_patterns)
    if not path.is_file() and not path.is_symlink():
        return [f"{shown}: not found, so not checked"]

    full = pathlib.Path(os.path.abspath(path))
    base = pathlib.Path(os.path.abspath(root or "."))
    name = full.relative_to(base).as_posix() if full.is_relative_to(base) else full.name
    findings = [
        f"{shown}: file name matched {label}" for label, pat in extra_patterns if pat.search(name)
    ]
    if path.is_symlink():
        findings.extend(scan_text(os.readlink(path), f"{shown}:link", extra_patterns))
    if path.is_file():
        try:
            text = decode(path.read_bytes())
        except OSError:
            return [*findings, f"{shown}: could not be read, so not checked"]
        if text is None:
            print(f"{shown}: note: binary file, not checked", file=sys.stderr)
        else:
            findings.extend(scan_text(text, shown, extra_patterns))
    return findings


def scan_text(
    text: str, shown: str, extra_patterns: list[tuple[str, re.Pattern[str]]]
) -> list[str]:
    findings: list[str] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        # The private lists always apply; the allow comment only covers the built-in rules.
        for label, pat in extra_patterns:
            if pat.search(line):
                findings.append(f"{shown}:{lineno}: matched {label}")
        if "# leak-guard: allow" in line:
            continue
        for label, pat in [*HOME_PATH_PATTERNS, *SECRET_PATTERNS]:
            if pat.search(line):
                findings.append(f"{shown}:{lineno}: matched {label}")
        for match in INTERNAL_HOST_RE.finditer(line):
            if not ALLOWED_HOST_RE.fullmatch(match.group(0)):
                findings.append(f"{shown}:{lineno}: matched internal-host")
        for match in EMAIL_RE.finditer(line):
            email = match.group(0).lower()
            if email in ALLOWED_EXACT_EMAILS or email.endswith(ALLOWED_EMAIL_DOMAINS):
                continue
            findings.append(f"{shown}:{lineno}: non-noreply email")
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

    terms_path = find_terms_file()
    if terms_path and not terms_path.is_file():
        print("LEAK_SCAN_TERMS names a file that does not exist.", file=sys.stderr)
        return 1
    extra_patterns = load_denylist(args.denylist) + load_literal_terms(terms_path)

    all_findings: list[str] = []
    for target in map(pathlib.Path, args.paths or ["."]):
        if target.is_dir():
            for path in iter_repo_files(target.absolute()):
                all_findings.extend(scan_file(path, extra_patterns, target))
        else:
            all_findings.extend(scan_file(target, extra_patterns))

    if all_findings:
        print("\n".join(all_findings), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
