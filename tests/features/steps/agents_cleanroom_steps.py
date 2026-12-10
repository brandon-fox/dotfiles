"""Behave step definitions for agent context, portable skills, clean rooms, and governance."""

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
import cleanroom  # noqa: E402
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


@when("I run dotfiles-cleanroom in process mode")
def step_run_cleanroom_process(context) -> None:
    context.cleanroom_report = cleanroom.run_process_cleanroom(REPO_ROOT)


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


@given("a patch containing a confidential leak-scan term and an internal corp host")
def step_canary_patch(context) -> None:
    work = _ensure_workdir(context)
    canary = "_".join(("BDD", "CONFIDENTIAL", "CANARY", "7712"))
    context.canary_term = canary
    terms = work / "bdd_terms.txt"
    terms.write_text(f"{canary}\n", encoding="utf-8")
    patch = work / "bdd.patch"
    patch.write_text(
        f"+ secret={canary}\n+ url=https://svc.internal.corp/api\n",
        encoding="utf-8",
    )
    context.bdd_terms = terms
    context.bdd_patch = patch


@when("I run dotfiles-cleanroom audit on that patch")
def step_run_audit_patch(context) -> None:
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "cleanroom.py"),
            "audit",
            "--terms",
            str(context.bdd_terms),
            str(context.bdd_patch),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    context.audit_res = proc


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


@then('all 7 portable skills are synced to "{rel_dir}"')
def step_all_7_skills_synced(context, rel_dir: str) -> None:
    root = context.home_dir / rel_dir
    expected = {
        "grill-me",
        "spec-first-adr",
        "mise-cross-platform",
        "clean-room-contribute",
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


@then("strict skill validation passes for all 7 skills")
def step_strict_skills_pass(context) -> None:
    assert context.strict_skill_errors == [], context.strict_skill_errors
    skills = [p.name for p in (REPO_ROOT / "skills").iterdir() if p.is_dir()]
    assert len(skills) == 7


@then("the clean-room run succeeds for personal, confidential_work, and hygiene suites")
def step_cleanroom_succeeds(context) -> None:
    assert context.cleanroom_report["ok"] is True, context.cleanroom_report
    suites = context.cleanroom_report["suites"]
    for name in ("personal", "confidential_work", "axioms_and_hygiene"):
        assert suites[name]["ok"] is True, suites[name]


@then("the push guard blocks the push")
def step_push_guard_blocks(context) -> None:
    assert len(context.push_guard_failures) >= 1


@then("the push guard allows the push")
def step_push_guard_allows(context) -> None:
    assert context.push_guard_failures == []


@then("the audit exits non-zero")
def step_audit_fails(context) -> None:
    assert context.audit_res.returncode != 0


@then("the confidential term is not echoed in the audit output")
def step_audit_no_echo(context) -> None:
    combined = context.audit_res.stdout + context.audit_res.stderr
    assert context.canary_term not in combined


@then("axiom validation passes with zero errors")
def step_axioms_pass(context) -> None:
    assert context.axiom_errors == [], context.axiom_errors
