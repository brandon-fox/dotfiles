"""Behave step definitions for installing on a company-managed machine."""

from __future__ import annotations

import pathlib
import sys
import tempfile

from behave import given, then, when

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

from tests.test_work_install import CompanyHome  # noqa: E402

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
