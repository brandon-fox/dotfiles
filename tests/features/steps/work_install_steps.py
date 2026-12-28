"""Behave step definitions for installing on a company-managed machine."""

from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

from behave import given, then, when

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

from scripts.check_leaks import iter_repo_files  # noqa: E402
from tests.conftest import to_bash_path  # noqa: E402
from tests.test_work_install import BASH_EXE, MISE, PWSH, CompanyHome, ps_install  # noqa: E402

REPO_URL = "https://github.com/brandon-fox/dotfiles.git"


@given("a home folder with company settings")
def step_company_home(context) -> None:
    tmp = tempfile.TemporaryDirectory(prefix="dotfiles-bdd-", ignore_cleanup_errors=True)
    context.add_cleanup(tmp.cleanup)
    context.company = CompanyHome(pathlib.Path(tmp.name))
    context.before = context.company.tree()


@given('"{rel}" holds a damaged dotfiles block')
def step_damaged(context, rel: str) -> None:
    context.company.file(rel, "# >>> brandon-fox/dotfiles >>>\nexport COMPANY=1\n")
    context.before = context.company.tree()


@when("I install the work profile")
def step_install(context) -> None:
    context.result = context.company.installer("--profile work --agents all --yes")


@when("I install the work profile and then uninstall it")
def step_round_trip(context) -> None:
    context.company.install()
    assert context.company.tree() != context.before
    context.company.uninstall()


@then("every file is exactly as it was")
def step_unchanged(context) -> None:
    assert context.company.tree() == context.before


@then('the install fails and names "{rel}"')
def step_install_fails(context, rel: str) -> None:
    assert context.result.returncode != 0
    assert rel in context.result.stderr


@then('git still uses "{value}" for "{key}"')
def step_git_value(context, value: str, key: str) -> None:
    assert context.company.git(key) == value


@then('the company skill "{name}" is unchanged')
def step_skill(context, name: str) -> None:
    assert context.result.returncode == 0, context.result.stderr
    assert context.company.read(f".claude/skills/{name}/SKILL.md") == "company version\n"


@then("a clone of the public repo cannot push but can still fetch")
def step_push_blocked(context) -> None:
    res = context.company.run(
        f"git init -q r && cd r && git remote add origin {REPO_URL} && "
        "git remote get-url --push origin && git remote get-url origin"
    )
    push, fetch = res.stdout.split()
    assert "push-blocked-on-work-profile" in push
    assert fetch == REPO_URL


def _files(root: pathlib.Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }


@given("a copy of the repo and a private overlay")
def step_copy_and_overlay(context) -> None:
    box = context.company
    box.repo = box.home.parent / "clone"
    for src in iter_repo_files(REPO_ROOT):
        dst = box.repo / src.relative_to(REPO_ROOT)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    context.repo_before = _files(box.repo)
    context.overlay = box.home.parent / "overlay"
    box._write(context.overlay / "context.md", "Private rule 4417\n")
    box._write(
        context.overlay / "skills" / "private-runbook" / "SKILL.md",
        '---\nname: "private-runbook"\ndescription: "Private runbook 4417"\n---\n',
    )


@when("I install the work profile with the private overlay")
def step_install_overlay(context) -> None:
    overlay = to_bash_path(context.overlay, BASH_EXE)
    context.company.install(f'--profile work --agents all --overlay "{overlay}" --yes')


@then("the agent folder holds the private rules and skill")
def step_private_arrived(context) -> None:
    box = context.company
    assert "Private rule 4417" in box.read(".config/agents/AGENTS.md")
    assert "4417" in box.read(".config/agents/skills/private-runbook/SKILL.md")


@then("no file in the repo copy was added or changed")
def step_clone_unchanged(context) -> None:
    after = _files(context.company.repo)
    changed = {k for k in after | context.repo_before if after.get(k) != context.repo_before.get(k)}
    assert not changed, changed


@when("I install the work profile with no network and no admin rights")
def step_install_isolated(context) -> None:
    if sys.platform != "linux":
        context.scenario.skip("needs Linux network namespaces")
        return
    uid, gid = os.getuid(), os.getgid()
    box = context.company
    # A new network namespace has no routes; without capabilities even root is an ordinary user.
    sandbox = (
        *(("sudo", "-n") if uid else ()), "unshare", "--net",
        "setpriv", f"--reuid={uid}", f"--regid={gid}", "--clear-groups",
        "--no-new-privs", "--inh-caps=-all", "--bounding-set=-all",
    )
    if box.run("true", sandbox).returncode and not os.environ.get("CI"):
        context.scenario.skip("needs root or passwordless sudo")
        return
    context.result = box.run(
        "set -e; [ \"$(wc -l < /proc/net/route)\" -le 1 ]; "
        "grep -Eq '^CapEff:[[:space:]]+0+$' /proc/self/status; "
        "grep -Eq '^NoNewPrivs:[[:space:]]+1$' /proc/self/status; "
        f'"{REPO_ROOT}/install.sh" --profile work --agents all --yes >&2; '
        '. "$HOME/.bashrc"; dotfiles-verify --json',
        sandbox,
    )


@then("the installed setup passes its own checks")
def step_verify_ok(context) -> None:
    assert context.result.returncode == 0, context.result.stdout + context.result.stderr
    assert json.loads(context.result.stdout)["ok"] is True, context.result.stdout


@when("I install with PowerShell")
def step_install_powershell(context) -> None:
    if PWSH is None:
        context.scenario.skip("needs PowerShell")
        return
    context.result = ps_install(context.company.home)


@when("I read the shared git settings")
def step_read_git_defaults(context) -> None:
    cmd = ["git", "config", "-f", str(REPO_ROOT / "config/git/defaults"), "merge.conflictStyle"]
    context.style = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()


@then("the conflict style is one that git 2.32 knows")
def step_conflict_style(context) -> None:
    assert context.style in ("merge", "diff3"), context.style


@given("only local.env names the work profile")
def step_local_env_work(context) -> None:
    context.company.file(".config/dotfiles/profile", "personal\n")
    context.company.file(".config/dotfiles/local.env", 'export DOTFILES_PROFILE="work"\n')


@when("I install without naming a profile")
def step_install_no_profile(context) -> None:
    context.company.install("--agents all --yes")


@then("the company's own mise config is kept")
def step_mise_kept(context) -> None:
    assert context.company.read(".config/mise/config.toml") == MISE


@given("an attached private overlay")
def step_attached_overlay(context) -> None:
    box = context.company
    box._write(box.home.parent / "overlay" / "gitconfig", "[user]\n\tname = Overlay\n")
    box.attach("../overlay")


@when("I attach the default overlay path")
def step_attach_default(context) -> None:
    context.company.attach(".config/dotfiles/overlay")


@then("the overlay can still be read through the default path")
def step_overlay_readable(context) -> None:
    assert "Overlay" in context.company.read(".config/dotfiles/overlay/gitconfig")
