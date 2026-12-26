"""Behave step definitions for agent context, portable skills, and governance."""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile

from behave import given, then, when

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "tests"))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_axioms  # noqa: E402
import check_skills  # noqa: E402
import pre_push  # noqa: E402
from conftest import find_bash, isolated_bash_env, to_bash_path  # noqa: E402


def _ensure_workdir(context) -> pathlib.Path:
    if not hasattr(context, "_tmpdir"):
        context._tmpdir = tempfile.TemporaryDirectory(prefix="dotfiles-bdd-")
    return pathlib.Path(context._tmpdir.name)


def _run_bash(context, cmd: str) -> subprocess.CompletedProcess[str]:
    bash_exe = find_bash()
    assert bash_exe is not None, "Bash executable is required for BDD steps"
    env = isolated_bash_env(context.home_dir, bash_exe)
    env.update(getattr(context, "extra_env", {}))
    res = subprocess.run(
        [bash_exe, "-c", cmd],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    context.last_res = res
    return res


@given('pre-existing user instructions in "{file_a}" and "{file_b}"')
def step_preexisting_agent_files(context, file_a: str, file_b: str) -> None:
    for rel in (file_a, file_b):
        p = context.home_dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("# Host Corporate Rule\nKeep this custom instruction.\n", encoding="utf-8")


@given('an unmanaged custom skill in "{skill_rel}"')
def step_unmanaged_skill(context, skill_rel: str) -> None:
    p = context.home_dir / skill_rel
    p.mkdir(parents=True, exist_ok=True)
    (p / "SKILL.md").write_text(
        '---\nname: "host-corp-skill"\ndescription: "Pre-existing host skill"\n---\n',
        encoding="utf-8",
    )


@given("a private overlay directory with custom context and a private skill")
def step_overlay_with_context_and_skill(context) -> None:
    work = _ensure_workdir(context)
    overlay = work / "overlay_ctx"
    (overlay / "certs").mkdir(parents=True, exist_ok=True)
    (overlay / "skills" / "private-helper").mkdir(parents=True, exist_ok=True)
    (overlay / "context.md").write_text(
        "## Private Overlay Rules\n\nFollow private overlay guidance.\n",
        encoding="utf-8",
    )
    (overlay / "skills" / "private-helper" / "SKILL.md").write_text(
        '---\nname: "private-helper"\ndescription: "Private overlay skill"\n---\n',
        encoding="utf-8",
    )
    context.overlay_dir = overlay


@when('I install dotfiles with profile "{profile}" and agents "{agents}"')
def step_install_profile_and_agents(context, profile: str, agents: str) -> None:
    bash_exe = find_bash()
    repo_bash = to_bash_path(REPO_ROOT, bash_exe)
    res = _run_bash(
        context,
        f'"{repo_bash}/install.sh" --profile {profile} --agents {agents} --skip-mise --yes',
    )
    assert res.returncode == 0, res.stderr


@when("I run strict skill validation on the repository")
def step_run_strict_skills(context) -> None:
    context.strict_skill_errors = check_skills.validate_skills(REPO_ROOT / "skills", strict=True)


@given('a temporary repo with remote "{remote_url}"')
def step_temp_repo_with_remote(context, remote_url: str) -> None:
    work = _ensure_workdir(context)
    repo = work / f"repo_{len(list(work.glob('repo_*')))}"
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "remote", "add", "origin", remote_url],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    context.repo = repo


@when('I evaluate work_push_guard under profile "{profile}"')
def step_eval_work_push_guard(context, profile: str) -> None:
    orig_env_url = os.environ.pop("PRE_COMMIT_REMOTE_URL", None)
    try:
        context.push_guard_failures = pre_push.work_push_guard(
            context.repo,
            profile=profile,
            overlay_active=(profile == "work"),
        )
    finally:
        if orig_env_url is not None:
            os.environ["PRE_COMMIT_REMOTE_URL"] = orig_env_url


@given("a file containing a confidential leak-scan term and an internal corp host")
def step_canary_patch(context) -> None:
    work = _ensure_workdir(context)
    canary = "_".join(("BDD", "CONFIDENTIAL", "CANARY", "7712"))
    context.canary_term = canary
    terms = work / "bdd_terms.txt"
    terms.write_text(f"{canary}\n", encoding="utf-8")
    patch = work / "bdd.patch"
    patch.write_text(
        f"+ secret={canary}\n+ url=https://svc.internal.corp/api\n",  # leak-guard: allow
        encoding="utf-8",
    )
    context.bdd_terms = terms
    context.bdd_patch = patch


@when("I run the leak check on that file")
def step_run_audit_patch(context) -> None:
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "check_leaks.py"),
            str(context.bdd_patch),
        ],
        env={**os.environ, "LEAK_SCAN_TERMS": str(context.bdd_terms)},
        capture_output=True,
        text=True,
        check=False,
    )
    context.audit_res = proc


def _run_leak_check(context, target: pathlib.Path, cwd: pathlib.Path) -> None:
    home = _ensure_workdir(context) / "leak-home"
    home.mkdir(exist_ok=True)
    skip = ("LEAK_SCAN_TERMS", "DOTFILES_OVERLAY_DIR", "XDG_CONFIG_HOME")
    env = {k: v for k, v in os.environ.items() if k not in skip}
    env.update(HOME=str(home), USERPROFILE=str(home))
    context.audit_res = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "check_leaks.py"), str(target)],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@given("a repo with a leak in a file with an accented name and in a UTF-16 file")
def step_unusual_files(context) -> None:
    repo = _ensure_workdir(context) / "unusual"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    leak = "/home/" + "alice/src\n"
    (repo / "r\u00e9sum\u00e9.txt").write_text(leak, encoding="utf-8")
    (repo / "powershell.txt").write_text(leak, encoding="utf-16")
    context.leak_target = repo


@when("I run the leak check on that repo")
@when("I run the leak check on that path")
def step_leak_check_target(context) -> None:
    _run_leak_check(context, context.leak_target, _ensure_workdir(context))


@then("the leak check fails and names both files")
def step_names_both(context) -> None:
    assert context.audit_res.returncode == 1, context.audit_res.stderr
    lines = context.audit_res.stderr.splitlines()
    assert len(lines) == 2, lines
    assert any("powershell.txt:1" in line for line in lines), lines


@given("a path that does not exist")
def step_missing_path(context) -> None:
    context.leak_target = _ensure_workdir(context) / "no-such-file.txt"


@given("an overlay that lists a private term, and a shell without the dotfiles")
def step_overlay_terms(context) -> None:
    context.canary_term = "-".join(("project", "nightjar"))
    terms = _ensure_workdir(context) / "leak-home/.config/dotfiles/overlay/leak-scan/terms.txt"
    terms.parent.mkdir(parents=True)
    terms.write_text(context.canary_term + "\n", encoding="utf-8")


@when("I run the leak check on a file that holds the term")
def step_leak_check_content(context) -> None:
    work = _ensure_workdir(context)
    (work / "notes.txt").write_text(context.canary_term, encoding="utf-8")
    _run_leak_check(context, work / "notes.txt", work)


@when("I run the leak check on a file named after the term")
def step_leak_check_name(context) -> None:
    work = _ensure_workdir(context)
    named = work / f"{context.canary_term}.txt"
    named.write_text("nothing private\n", encoding="utf-8")
    _run_leak_check(context, named, work)


@when("I run the First-ADE axiom validator on the repository")
def step_run_axiom_validator(context) -> None:
    context.axiom_errors = check_axioms.validate_axioms(REPO_ROOT)


@then('canonical agent context exists under "{rel_path}"')
def step_canonical_context_exists(context, rel_path: str) -> None:
    p = context.home_dir / rel_path
    assert p.is_file(), f"Missing {p}"
    text = p.read_text(encoding="utf-8")
    assert "Global Engineering Context" in text
    assert "Profile: Personal" in text


@then('all 6 portable skills are synced to "{rel_dir}"')
def step_all_skills_synced(context, rel_dir: str) -> None:
    root = context.home_dir / rel_dir
    expected = {
        "grill-me",
        "spec-first-adr",
        "mise-cross-platform",
        "dotfiles-bootstrap",
        "corp-tls-proxy-debug",
        "public-repo-hygiene",
    }
    actual = {p.name for p in root.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()}
    assert expected.issubset(actual), f"Missing skills: {expected - actual}"


@then('opt-in harness directories "{dir_a}", "{dir_b}", and "{dir_c}" are not created')
def step_opt_in_not_created(context, dir_a: str, dir_b: str, dir_c: str) -> None:
    for d in (dir_a, dir_b, dir_c):
        assert not (context.home_dir / d).exists(), f"Unexpected harness dir created: {d}"


@then('managed agent context blocks appear once in "{f1}", "{f2}", and "{f3}"')
def step_managed_blocks_appear_once(context, f1: str, f2: str, f3: str) -> None:
    for rel in (f1, f2, f3):
        text = (context.home_dir / rel).read_text(encoding="utf-8")
        assert text.count("<!-- >>> brandon-fox/dotfiles >>> -->") == 1
        assert text.count("<!-- <<< brandon-fox/dotfiles <<< -->") == 1


@then('pre-existing user instructions in "{f1}" and "{f2}" are preserved')
def step_preexisting_preserved(context, f1: str, f2: str) -> None:
    for rel in (f1, f2):
        text = (context.home_dir / rel).read_text(encoding="utf-8")
        assert "Keep this custom instruction." in text


@then('"{rel_path}" points to canonical skills')
def step_gemini_skills_json(context, rel_path: str) -> None:
    data = json.loads((context.home_dir / rel_path).read_text(encoding="utf-8"))
    paths = [entry.get("path") for entry in data.get("entries", [])]
    assert any(p and "agents/skills" in p for p in paths), paths


@then('unmanaged skill "{skill_rel}" is preserved')
def step_unmanaged_preserved(context, skill_rel: str) -> None:
    assert (context.home_dir / skill_rel / "SKILL.md").is_file()


@then('"{rel_path}" includes work precedence rules and overlay context')
def step_work_context_merged(context, rel_path: str) -> None:
    text = (context.home_dir / rel_path).read_text(encoding="utf-8")
    assert "Profile: Work" in text
    assert "Follow private overlay guidance." in text


@then('"{rel_dir}" includes both public skills and the private overlay skill')
def step_work_skills_merged(context, rel_dir: str) -> None:
    root = context.home_dir / rel_dir
    assert (root / "grill-me" / "SKILL.md").is_file()
    assert (root / "private-helper" / "SKILL.md").is_file()


@then("strict skill validation passes for all 6 skills")
def step_strict_skills_pass(context) -> None:
    assert context.strict_skill_errors == [], context.strict_skill_errors
    skills = [p.name for p in (REPO_ROOT / "skills").iterdir() if p.is_dir()]
    assert len(skills) == 6


@then("the push guard blocks the push")
def step_push_guard_blocks(context) -> None:
    assert len(context.push_guard_failures) >= 1


@then("the push guard allows the push")
def step_push_guard_allows(context) -> None:
    assert context.push_guard_failures == []


@then("the leak check fails")
def step_audit_fails(context) -> None:
    assert context.audit_res.returncode != 0


@then("the confidential term is not printed")
def step_audit_no_echo(context) -> None:
    combined = context.audit_res.stdout + context.audit_res.stderr
    assert context.canary_term not in combined


@then("axiom validation passes with zero errors")
def step_axioms_pass(context) -> None:
    assert context.axiom_errors == [], context.axiom_errors
