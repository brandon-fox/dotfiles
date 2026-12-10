# /// script
# requires-python = ">=3.9"
# ///
"""Hermetic clean-room runner and sanitized patch/file auditor for dotfiles."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import uuid

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import check_axioms  # noqa: E402
import check_leaks  # noqa: E402
import check_lf  # noqa: E402
import check_skills  # noqa: E402
import pre_push  # noqa: E402

CORP_SENTINEL = "_".join(("CORP", "CONFIDENTIAL", "SENTINEL", "9F3A"))
INTERNAL_DOMAIN_RE = re.compile(
    r"(?<![A-Za-z0-9_-])[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:corp|internal|intranet|home\.arpa)(?![A-Za-z0-9.-])",
    re.IGNORECASE,
)
SAFE_GIT_REF_RE = re.compile(r"^[A-Za-z0-9._/@][A-Za-z0-9._/^~@-]*$")

SCRUB_EXACT = {
    "DOTFILES_DIR",
    "DOTFILES_OS",
    "DOTFILES_PROFILE",
    "DOTFILES_OVERLAY_DIR",
    "DOTFILES_CA_BUNDLE",
    "DOTFILES_AGENTS",
    "DOTFILES_NO_SUDO",
    "DOTFILES_WORK_OVERLAY_ACTIVE",
    "MISE_ENV",
    "MISE_TRUSTED_CONFIG_PATHS",
    "__MISE_DIFF",
    "__MISE_ORIG_PATH",
    "__MISE_SESSION",
    "__MISE_WATCH",
    "MISE_SHELL",
    "SSL_CERT_FILE",
    "REQUESTS_CA_BUNDLE",
    "CURL_CA_BUNDLE",
    "NODE_EXTRA_CA_CERTS",
    "GIT_SSL_CAINFO",
    "PIP_CERT",
    "AWS_CA_BUNDLE",
    "UV_NATIVE_TLS",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
    "NO_PROXY",
    "no_proxy",
    "DEVCONTAINER",
    "REMOTE_CONTAINERS",
    "CODESPACES",
    "LEAK_SCAN_TERMS",
    "PIP_INDEX_URL",
    "UV_DEFAULT_INDEX",
    "NPM_CONFIG_REGISTRY",
}


def _find_bash() -> str | None:
    if sys.platform == "win32":
        for candidate in (
            r"C:\Program Files\Git\bin\bash.exe",
            r"C:\Program Files\Git\usr\bin\bash.exe",
        ):
            if pathlib.Path(candidate).is_file():
                return candidate
        git_exe = shutil.which("git")
        if git_exe:
            git_bash = pathlib.Path(git_exe).resolve().parent.parent / "bin" / "bash.exe"
            if git_bash.is_file():
                return str(git_bash)
        return None
    return shutil.which("bash")


def _find_powershell() -> str | None:
    return shutil.which("pwsh") or shutil.which("powershell")


def _to_bash_path(path: pathlib.Path, bash_exe: str | None) -> str:
    if sys.platform != "win32":
        return str(path)
    if bash_exe:
        proc = subprocess.run(
            [bash_exe, "-c", f'cygpath -u "{path}"'],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    s = str(path).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/{s[0].lower()}{s[2:]}"
    return s


def scrubbed_env(home_dir: pathlib.Path, bash_exe: str | None = None) -> dict[str, str]:
    """Return a clean environment stripped of host dotfiles, proxy, TLS, and leak vars."""
    env: dict[str, str] = {}
    keep_keys = (
        "PATH",
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "PATHEXT",
        "OS",
        "APPDATA",
        "LOCALAPPDATA",
        "ProgramFiles",
        "ProgramFiles(x86)",
        "CommonProgramFiles",
        "SystemDrive",
        "PROCESSOR_ARCHITECTURE",
        "PSModulePath",
        "LANG",
        "LC_ALL",
        "LC_CTYPE",
    )
    for k in keep_keys:
        if k in os.environ:
            env[k] = os.environ[k]
    for k, v in os.environ.items():
        is_prefixed = k.startswith(("DOTFILES_", "MISE_", "GIT_"))
        if k not in env and k not in SCRUB_EXACT and not is_prefixed:
            if k in ("PYENV_ROOT", "VIRTUAL_ENV", "UV_CACHE_DIR"):
                env[k] = v

    bash_home = _to_bash_path(home_dir, bash_exe)
    env["HOME"] = bash_home
    env["USERPROFILE"] = str(home_dir)
    env["XDG_CONFIG_HOME"] = f"{bash_home}/.config"
    env["XDG_DATA_HOME"] = f"{bash_home}/.local/share"
    env["XDG_CACHE_HOME"] = f"{bash_home}/.cache"
    env["XDG_STATE_HOME"] = f"{bash_home}/.local/state"
    env["TERM"] = "dumb"
    tmp_sub = home_dir / ".tmp"
    tmp_sub.mkdir(parents=True, exist_ok=True)
    env["TMPDIR"] = _to_bash_path(tmp_sub, bash_exe)
    env["TEMP"] = str(tmp_sub)
    env["TMP"] = str(tmp_sub)
    return env


def _load_extra_patterns(terms_path: pathlib.Path | None) -> list[tuple[str, re.Pattern[str]]]:
    denylist = pathlib.Path.home() / ".config" / "dotfiles" / "leak-denylist.regex"
    resolved_terms = terms_path
    if resolved_terms is None:
        env_terms = os.environ.get("LEAK_SCAN_TERMS")
        resolved_terms = (
            pathlib.Path(env_terms)
            if env_terms
            else pathlib.Path.home() / ".config" / "leak-scan" / "terms.txt"
        )
    return check_leaks.load_denylist(denylist) + check_leaks.load_literal_terms(resolved_terms)


def audit_text(
    text: str,
    *,
    source_name: str = "input",
    terms_path: pathlib.Path | None = None,
) -> list[str]:
    extra_patterns = _load_extra_patterns(terms_path)
    findings: list[str] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        allow_builtin = "# leak-guard: allow" in line
        if not allow_builtin:
            for label, pat in [*check_leaks.HOME_PATH_PATTERNS, *check_leaks.SECRET_PATTERNS]:
                if pat.search(line):
                    findings.append(f"{source_name}:{lineno}: matched {label}")
            for match in INTERNAL_DOMAIN_RE.finditer(line):
                dom = match.group(0).lower()
                if "example." in dom:
                    continue
                findings.append(f"{source_name}:{lineno}: internal domain suffix")
            for match in check_leaks.EMAIL_RE.finditer(line):
                email = match.group(0).lower()
                if email in check_leaks.ALLOWED_EXACT_EMAILS:
                    continue
                if any(email.endswith(dom) for dom in check_leaks.ALLOWED_EMAIL_DOMAINS):
                    continue
                findings.append(f"{source_name}:{lineno}: non-noreply email {email!r}")
            if line.lower().startswith("from:"):
                for match in check_leaks.EMAIL_RE.finditer(line):
                    from_email = match.group(0).lower()
                    if (
                        from_email not in check_leaks.ALLOWED_EXACT_EMAILS
                        and not any(
                            from_email.endswith(d) for d in check_leaks.ALLOWED_EMAIL_DOMAINS
                        )
                    ):
                        findings.append(
                            f"{source_name}:{lineno}: non-noreply patch From header"
                        )

        # Never allow skipping confidential terms/denylist hits
        for label, pat in extra_patterns:
            if pat.search(line):
                findings.append(f"{source_name}:{lineno}: matched {label}")

    return findings


def audit_paths(
    paths: list[pathlib.Path],
    *,
    terms_path: pathlib.Path | None = None,
) -> list[str]:
    findings: list[str] = []
    for p in paths:
        if p.is_dir():
            for child in check_leaks.iter_repo_files(p):
                findings.extend(audit_paths([child], terms_path=terms_path))
        elif p.is_file():
            raw = p.read_bytes()
            if b"\x00" in raw:
                continue
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                continue
            findings.extend(audit_text(text, source_name=str(p), terms_path=terms_path))
    return findings


def stage_clean_repo(repo_root: pathlib.Path, stage_dir: pathlib.Path) -> pathlib.Path:
    """Copy tracked and newly added (non-ignored) repo files into an isolated staging directory."""
    stage_dir.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0 and proc.stdout.strip():
        rel_files = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    else:
        rel_files = [
            str(p.relative_to(repo_root))
            for p in repo_root.rglob("*")
            if p.is_file() and ".git" not in p.parts and ".venv" not in p.parts
        ]

    for rel in rel_files:
        src = repo_root / rel
        if not src.is_file():
            continue
        dst = stage_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return stage_dir


def _run_personal_cleanroom(stage_dir: pathlib.Path, work_root: pathlib.Path) -> dict[str, object]:
    bash_exe = _find_bash()
    pwsh_exe = _find_powershell()
    errors: list[str] = []
    details: dict[str, object] = {}

    if bash_exe is not None:
        home_dir = work_root / "personal_unix_home"
        home_dir.mkdir(parents=True, exist_ok=True)
        env = scrubbed_env(home_dir, bash_exe)
        stage_bash = _to_bash_path(stage_dir, bash_exe)

        inst_cmd = (
            f'"{stage_bash}/install.sh" --profile personal '
            "--agents claude,gemini,codex --skip-mise --yes"
        )
        inst = subprocess.run(
            [bash_exe, "-c", inst_cmd],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if inst.returncode != 0:
            errors.append(f"unix install.sh failed: {inst.stderr.strip()}")
        else:
            verify = subprocess.run(
                [bash_exe, "-c", 'source "$HOME/.bashrc" && dotfiles-verify --json'],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            if verify.returncode != 0:
                errors.append(f"unix dotfiles-verify failed: {verify.stdout} {verify.stderr}")
            else:
                vdata = json.loads(verify.stdout)
                if not vdata.get("ok"):
                    errors.append(f"unix dotfiles-verify ok=false: {vdata}")
                details["unix_verify_passed"] = vdata.get("passed")

            for expected_path in (
                home_dir / ".config" / "agents" / "AGENTS.md",
                home_dir / ".config" / "agents" / "skills" / "grill-me" / "SKILL.md",
                home_dir / ".claude" / "CLAUDE.md",
                home_dir / ".gemini" / "GEMINI.md",
                home_dir / ".gemini" / "config" / "skills.json",
                home_dir / ".codex" / "AGENTS.md",
            ):
                if not expected_path.is_file():
                    errors.append(f"missing expected synced file: {expected_path}")

            mise_exe = shutil.which("mise")
            if mise_exe:
                mise_env = dict(env)
                mise_env["MISE_TRUSTED_CONFIG_PATHS"] = os.pathsep.join(
                    (str(stage_dir), str(home_dir / ".config" / "mise"))
                )
                mise_bash = _to_bash_path(pathlib.Path(mise_exe), bash_exe)
                tasks_res = subprocess.run(
                    [bash_exe, "-c", f'source "$HOME/.bashrc" && "{mise_bash}" tasks ls'],
                    env=mise_env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                has_tasks = (
                    tasks_res.returncode == 0
                    and "sync-agents" in tasks_res.stdout
                    and "cleanroom" in tasks_res.stdout
                )
                if not has_tasks:
                    errors.append(
                        f"mise tasks ls missing expected tasks: "
                        f"{tasks_res.stdout} {tasks_res.stderr}"
                    )
                else:
                    details["unix_mise_tasks"] = True

    if sys.platform == "win32" and pwsh_exe is not None:
        win_home = work_root / "personal_win_home"
        win_home.mkdir(parents=True, exist_ok=True)
        win_profile = win_home / "Documents" / "PowerShell" / "profile.ps1"
        win_profile.parent.mkdir(parents=True, exist_ok=True)
        env = scrubbed_env(win_home, bash_exe)
        inst_ps = subprocess.run(
            [
                pwsh_exe,
                "-NoLogo",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                f"& '{stage_dir / 'install.ps1'}' -ProfileName personal "
                f"-Agents claude,gemini,codex -HomeDir '{win_home}' -ProfilePath '{win_profile}'",
            ],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if inst_ps.returncode != 0:
            errors.append(f"install.ps1 failed: {inst_ps.stderr.strip()}")
        else:
            probe_ps = subprocess.run(
                [
                    pwsh_exe,
                    "-NoLogo",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-Command",
                    f". '{win_profile}'; Test-DotfilesSetup -AsJson -HomeDir '{win_home}'",
                ],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            if probe_ps.returncode != 0:
                errors.append(f"Test-DotfilesSetup failed: {probe_ps.stderr.strip()}")
            else:
                vdata = json.loads(probe_ps.stdout)
                if not vdata.get("ok"):
                    errors.append(f"Test-DotfilesSetup ok=false: {vdata}")
                details["win_verify_passed"] = vdata.get("passed")

    if bash_exe is None and pwsh_exe is None:
        errors.append("no bash or powershell executable available")

    return {"ok": len(errors) == 0, "errors": errors, "details": details}


def _run_confidential_work_cleanroom(
    stage_dir: pathlib.Path,
    work_root: pathlib.Path,
) -> dict[str, object]:
    bash_exe = _find_bash()
    pwsh_exe = _find_powershell()
    errors: list[str] = []
    details: dict[str, object] = {}

    overlay_dir = work_root / "confidential_overlay"
    (overlay_dir / "certs").mkdir(parents=True, exist_ok=True)
    (overlay_dir / "leak-scan").mkdir(parents=True, exist_ok=True)
    (overlay_dir / "skills" / "corp-confidential-runbook").mkdir(parents=True, exist_ok=True)
    (overlay_dir / "certs" / "ca-bundle.pem").write_text(
        "-----BEGIN CERTIFICATE-----\nFAKECORPCA\n-----END CERTIFICATE-----\n",
        encoding="utf-8",
    )
    (overlay_dir / "context.md").write_text(
        f"## Corporate Overlay Context\n\n- Confidential marker: {CORP_SENTINEL}\n",
        encoding="utf-8",
    )
    (overlay_dir / "skills" / "corp-confidential-runbook" / "SKILL.md").write_text(
        "---\n"
        'name: "corp-confidential-runbook"\n'
        f'description: "Confidential internal runbook {CORP_SENTINEL}"\n'
        "---\n\n# Internal Runbook\n",
        encoding="utf-8",
    )
    terms_file = overlay_dir / "leak-scan" / "terms.txt"
    terms_file.write_text(f"{CORP_SENTINEL}\n", encoding="utf-8")

    if bash_exe is not None:
        home_dir = work_root / "work_unix_home"
        home_dir.mkdir(parents=True, exist_ok=True)
        env = scrubbed_env(home_dir, bash_exe)
        env["HTTP_PROXY"] = "http://proxy.corp.example.com:8080"
        stage_bash = _to_bash_path(stage_dir, bash_exe)
        overlay_bash = _to_bash_path(overlay_dir, bash_exe)

        work_cmd = (
            f'"{stage_bash}/install.sh" --profile work '
            f'--overlay "{overlay_bash}" --skip-mise --yes'
        )
        inst = subprocess.run(
            [bash_exe, "-c", work_cmd],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if inst.returncode != 0:
            errors.append(f"work install.sh failed: {inst.stderr.strip()}")
        else:
            probe = subprocess.run(
                [
                    bash_exe,
                    "-i",
                    "-c",
                    'source "$HOME/.bashrc"; '
                    'printf "SSL=%s\\nNOPROXY=%s\\n" "${SSL_CERT_FILE:-}" "${NO_PROXY:-}"; '
                    "dotfiles-doctor --json",
                ],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            if probe.returncode != 0:
                errors.append(f"work shell probe failed: {probe.stderr.strip()}")
            else:
                if "ca-bundle.pem" not in probe.stdout or "localhost" not in probe.stdout:
                    errors.append("work shell missing CA bundle or NO_PROXY localhost")
                doc = json.loads(probe.stdout[probe.stdout.index("{") :])
                if not doc.get("overlay_active") or doc.get("ca_status") != "ok":
                    errors.append(f"dotfiles-doctor unexpected state: {doc}")
                details["work_unix_doctor"] = True

            agents_md = home_dir / ".config" / "agents" / "AGENTS.md"
            if (
                not agents_md.is_file()
                or CORP_SENTINEL not in agents_md.read_text(encoding="utf-8")
            ):
                errors.append("overlay context missing from ~/.config/agents/AGENTS.md")
            priv_skill = (
                home_dir
                / ".config"
                / "agents"
                / "skills"
                / "corp-confidential-runbook"
                / "SKILL.md"
            )
            if not priv_skill.is_file():
                errors.append("private overlay skill missing from ~/.config/agents/skills")

    elif pwsh_exe is not None:
        win_home = work_root / "work_win_home"
        win_home.mkdir(parents=True, exist_ok=True)
        win_profile = win_home / "Documents" / "PowerShell" / "profile.ps1"
        win_profile.parent.mkdir(parents=True, exist_ok=True)
        env = scrubbed_env(win_home, bash_exe)
        env["HTTP_PROXY"] = "http://proxy.corp.example.com:8080"
        inst_ps = subprocess.run(
            [
                pwsh_exe,
                "-NoLogo",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                f"& '{stage_dir / 'install.ps1'}' -ProfileName work -Overlay '{overlay_dir}' "
                f"-HomeDir '{win_home}' -ProfilePath '{win_profile}'",
            ],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if inst_ps.returncode != 0:
            errors.append(f"work install.ps1 failed: {inst_ps.stderr.strip()}")

    # Verify zero contamination inside staged public repo
    for p in stage_dir.rglob("*"):
        if p.is_file():
            raw = p.read_bytes()
            if CORP_SENTINEL.encode("utf-8") in raw:
                errors.append(f"sentinel leaked into public stage file: {p}")

    # Verify audit catches synthetic confidential patch without echoing sentinel
    canary_file = work_root / "canary_patch.diff"
    canary_file.write_text(
        f"+ leak line {CORP_SENTINEL} via https://svc.internal.corp/api\n",
        encoding="utf-8",
    )
    audit_findings = audit_paths([canary_file], terms_path=terms_file)
    if len(audit_findings) < 2:
        errors.append("audit failed to catch confidential sentinel and internal domain")
    if any(CORP_SENTINEL in f for f in audit_findings):
        errors.append("audit echoed confidential sentinel in finding output")
    details["audit_caught_canary"] = True

    # Verify work_push_guard blocks personal public remote under work profile
    blocked = pre_push.work_push_guard(
        stage_dir,
        "https://github.com/brandon-fox/dotfiles.git",
        profile="work",
        overlay_active=True,
    )
    allowed = pre_push.work_push_guard(
        stage_dir,
        "https://github.corp.example.com/team/service.git",
        profile="work",
        overlay_active=True,
    )
    if not blocked:
        errors.append("work_push_guard failed to block personal public GitHub remote")
    if allowed:
        errors.append("work_push_guard falsely blocked corporate remote")
    details["work_push_guard_verified"] = True

    return {"ok": len(errors) == 0, "errors": errors, "details": details}


def _run_axioms_and_hygiene_cleanroom(stage_dir: pathlib.Path) -> dict[str, object]:
    errors: list[str] = []
    for p in check_leaks.iter_repo_files(stage_dir):
        errors.extend(check_leaks.scan_file(p, []))
    errors.extend(check_skills.validate_skills(stage_dir / "skills", strict=True))
    for bad_lf in check_lf.find_crlf_files(stage_dir):
        errors.append(f"CRLF found in {bad_lf}")
    errors.extend(check_axioms.validate_axioms(stage_dir))
    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "details": {"axioms_verified": len(errors) == 0},
    }


def run_process_cleanroom(repo_root: pathlib.Path) -> dict[str, object]:
    base_tmp = pathlib.Path(tempfile.gettempdir()) / f"dotfiles-cleanroom-{uuid.uuid4().hex[:8]}"
    base_tmp.mkdir(parents=True, exist_ok=True)
    try:
        stage_dir = stage_clean_repo(repo_root, base_tmp / "stage")
        work_root = base_tmp / "work"
        work_root.mkdir(parents=True, exist_ok=True)

        suites = {
            "personal": _run_personal_cleanroom(stage_dir, work_root),
            "confidential_work": _run_confidential_work_cleanroom(stage_dir, work_root),
            "axioms_and_hygiene": _run_axioms_and_hygiene_cleanroom(stage_dir),
        }
        overall_ok = all(bool(s["ok"]) for s in suites.values())
        return {"ok": overall_ok, "mode": "process", "suites": suites}
    finally:
        shutil.rmtree(base_tmp, ignore_errors=True)


def run_container_cleanroom(repo_root: pathlib.Path) -> dict[str, object]:
    docker_exe = shutil.which("docker")
    if not docker_exe:
        return {
            "ok": False,
            "mode": "container",
            "skipped": True,
            "errors": ["docker CLI not found"],
        }

    base_tmp = pathlib.Path(tempfile.gettempdir()) / f"dotfiles-container-{uuid.uuid4().hex[:8]}"
    base_tmp.mkdir(parents=True, exist_ok=True)
    image_tag = "dotfiles-cleanroom:py312"
    try:
        ctx_dir = base_tmp / "image_ctx"
        ctx_dir.mkdir(parents=True, exist_ok=True)
        (ctx_dir / "Dockerfile").write_text(
            "FROM python:3.12-slim\n"
            "RUN apt-get update && apt-get install -y --no-install-recommends "
            "bash git zsh && rm -rf /var/lib/apt/lists/*\n",
            encoding="utf-8",
        )
        build = subprocess.run(
            [docker_exe, "build", "-q", "-t", image_tag, str(ctx_dir)],
            capture_output=True,
            text=True,
            check=False,
        )
        if build.returncode != 0:
            return {
                "ok": False,
                "mode": "container",
                "errors": [f"docker build failed: {build.stderr.strip()}"],
            }

        stage_dir = stage_clean_repo(repo_root, base_tmp / "stage")
        uid_gid = (
            f"{os.getuid()}:{os.getgid()}"
            if hasattr(os, "getuid") and hasattr(os, "getgid")
            else "65534:65534"
        )

        run_res = subprocess.run(
            [
                docker_exe,
                "run",
                "--rm",
                "--network=none",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--read-only",
                "--user",
                uid_gid,
                "--tmpfs",
                "/tmp:rw,exec,nosuid,nodev,mode=1777,size=256m",
                "-v",
                f"{stage_dir}:/workspace:ro",
                "-w",
                "/workspace",
                "-e",
                "HOME=/tmp/clean-home",
                "-e",
                "TMPDIR=/tmp",
                "-e",
                "PYTHONDONTWRITEBYTECODE=1",
                image_tag,
                "python3",
                "scripts/cleanroom.py",
                "test",
                "--mode",
                "process",
                "--json",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if run_res.returncode != 0:
            err_msg = (
                f"container cleanroom exited {run_res.returncode}: "
                f"{run_res.stdout} {run_res.stderr}"
            ).strip()
            return {
                "ok": False,
                "mode": "container",
                "errors": [err_msg],
            }
        inner = json.loads(run_res.stdout)
        return {
            "ok": bool(inner.get("ok")),
            "mode": "container",
            "network": "none",
            "suites": inner.get("suites", {}),
        }
    finally:
        shutil.rmtree(base_tmp, ignore_errors=True)


def _confine_cli_path(raw: str, *, allow_config_home: bool = False) -> pathlib.Path:
    if "\x00" in raw:
        raise ValueError("Invalid NUL byte in path")
    resolved_raw = os.path.abspath(os.path.realpath(raw))
    cand = os.path.normcase(resolved_raw)
    raw_bases = [
        os.getcwd(),
        tempfile.gettempdir(),
        str(SCRIPT_DIR.parent),
    ]
    for env_key in ("RUNNER_TEMP", "PYTEST_DEBUG_TEMPROOT"):
        env_val = os.environ.get(env_key, "").strip()
        if env_val:
            raw_bases.append(env_val)
    if allow_config_home:
        raw_bases.append(str(pathlib.Path.home() / ".config"))
    allowed = [os.path.normcase(os.path.abspath(os.path.realpath(b))) for b in raw_bases]
    if not any(
        cand == base or cand.startswith(base.rstrip(os.sep) + os.sep) for base in allowed
    ):
        raise ValueError(f"Path outside allowed workspace/temp boundaries: {raw}")
    return pathlib.Path(resolved_raw)


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if not raw_argv or raw_argv[0].startswith("-"):
        raw_argv = ["test", *raw_argv]

    parser = argparse.ArgumentParser(description="Hermetic dotfiles clean-room and leak auditor.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_audit = sub.add_parser(
        "audit",
        help="Scan files or patches for confidential leaks and non-noreply emails.",
    )
    p_audit.add_argument(
        "paths",
        nargs="*",
        help="Files or directories to scan (use '-' for stdin).",
    )
    p_audit.add_argument("--terms", default=None, help="Path to literal confidential terms file.")
    p_audit.add_argument("--json", action="store_true", help="Output JSON result.")

    p_export = sub.add_parser("export-patch", help="Audit and export a sanitized unified diff.")
    p_export.add_argument("--base", default="HEAD", help="Git base ref to diff against.")
    p_export.add_argument("--out", default=None, help="Output file path (defaults to stdout).")
    p_export.add_argument("--terms", default=None, help="Path to literal confidential terms file.")

    p_test = sub.add_parser(
        "test",
        help="Run hermetic personal, confidential-work, and hygiene clean rooms.",
    )
    p_test.add_argument("--mode", choices=("auto", "process", "container"), default="auto")
    p_test.add_argument("--require-container", action="store_true")
    p_test.add_argument("--json", action="store_true")

    args = parser.parse_args(raw_argv)

    try:
        if args.command == "audit":
            terms_p = (
                _confine_cli_path(args.terms, allow_config_home=True) if args.terms else None
            )
            findings: list[str] = []
            if args.paths == ["-"]:
                findings = audit_text(sys.stdin.read(), source_name="stdin", terms_path=terms_p)
            elif args.paths:
                safe_paths = [_confine_cli_path(p) for p in args.paths]
                findings = audit_paths(safe_paths, terms_path=terms_p)
            else:
                repo_files = check_leaks.iter_repo_files(pathlib.Path.cwd())
                findings = audit_paths(repo_files, terms_path=terms_p)
            if args.json:
                print(json.dumps({"ok": len(findings) == 0, "findings": findings}, indent=2))
            elif findings:
                print("\n".join(findings), file=sys.stderr)
            return 0 if not findings else 1

        if args.command == "export-patch":
            base_ref = args.base.strip()
            if (
                not base_ref
                or base_ref.startswith("-")
                or not SAFE_GIT_REF_RE.fullmatch(base_ref)
            ):
                raise ValueError(f"Invalid git base ref: {args.base}")
            proc = subprocess.run(
                ["git", "diff", "--binary", "--end-of-options", base_ref, "--"],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode != 0:
                print(proc.stderr, file=sys.stderr)
                return proc.returncode
            terms_p = (
                _confine_cli_path(args.terms, allow_config_home=True) if args.terms else None
            )
            findings = audit_text(proc.stdout, source_name="diff", terms_path=terms_p)
            if findings:
                print("\n".join(findings), file=sys.stderr)
                return 1
            digest = hashlib.sha256(proc.stdout.encode("utf-8")).hexdigest()
            if args.out:
                out_path = _confine_cli_path(args.out)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(proc.stdout, encoding="utf-8", newline="\n")
                print(
                    f"Wrote clean patch ({len(proc.stdout)} bytes, sha256={digest}) -> {out_path}"
                )
            else:
                sys.stdout.write(proc.stdout)
            return 0
    except ValueError as exc:
        print(f"cleanroom path error: {exc}", file=sys.stderr)
        return 2

    repo_root = pathlib.Path(os.environ.get("DOTFILES_DIR") or SCRIPT_DIR.parent).resolve()
    if args.mode == "process":
        report = run_process_cleanroom(repo_root)
    elif args.mode == "container":
        report = run_container_cleanroom(repo_root)
    else:
        report = run_process_cleanroom(repo_root)
        if report["ok"] and args.require_container:
            c_rep = run_container_cleanroom(repo_root)
            report = {
                "ok": bool(report["ok"] and c_rep["ok"]),
                "process": report,
                "container": c_rep,
            }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        status_str = "PASS" if report.get("ok") else "FAIL"
        print(f"cleanroom ({report.get('mode', args.mode)}): {status_str}")
        if not report.get("ok"):
            print(json.dumps(report, indent=2), file=sys.stderr)

    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
