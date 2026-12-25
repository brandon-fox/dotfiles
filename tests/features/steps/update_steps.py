"""Behave step definitions for safe reinstalls and the update command."""

from __future__ import annotations

import pathlib
import sys
import tempfile

from behave import given, then, when

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

from tests.test_update_and_safe_install import Box, _git  # noqa: E402


@given("an installed clone of the dotfiles repo")
def step_installed_clone(context) -> None:
    tmp = tempfile.TemporaryDirectory(prefix="dotfiles-bdd-", ignore_cleanup_errors=True)
    context.add_cleanup(tmp.cleanup)
    context.box = Box(pathlib.Path(tmp.name), "bash")
    context.box.install()


@given("main has one new commit")
def step_new_commit(context) -> None:
    context.box.release()


@given('the clone is on branch "{name}"')
def step_on_branch(context, name: str) -> None:
    _git(context.box.clone, "switch", "-q", "-c", name)


@when('I add "{tool}" to the managed mise config and reinstall')
def step_edit_reinstall(context, tool: str) -> None:
    context.box.edit(f'{tool} = "1.0.0"')
    context.box.install()


@when('I add "{tool}" to the managed mise config and run the update command')
def step_edit_update(context, tool: str) -> None:
    context.box.edit(f'{tool} = "1.0.0"')
    context.update = context.box.update()
    assert context.update.returncode == 0, context.update.stderr


@when("I run the update command")
def step_update(context) -> None:
    context.update = context.box.update()


@then('a mise config backup contains "{tool}"')
def step_backup_contains(context, tool: str) -> None:
    assert any(f'{tool} = "1.0.0"' in text for text in context.box.backups())


@then("the clone is at main")
def step_clone_at_main(context) -> None:
    box = context.box
    assert _git(box.clone, "rev-parse", "HEAD") == _git(box.upstream, "rev-parse", "HEAD")


@then('the update fails and names "{text}"')
def step_update_fails(context, text: str) -> None:
    assert context.update.returncode != 0
    assert text in context.update.stderr


@then("the doctor reports {count:d} commit behind")
def step_doctor_behind(context, count: int) -> None:
    assert context.box.commits_behind() == count
