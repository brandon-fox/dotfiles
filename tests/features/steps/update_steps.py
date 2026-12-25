"""Behave step definitions for safe reinstalls and the update command."""

from __future__ import annotations

import pathlib
import sys
import tempfile

from behave import given, then, when

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

from scripts import check_release  # noqa: E402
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


@given('a work clone on release "{version}"')
def step_work_clone(context, version: str) -> None:
    tmp = tempfile.TemporaryDirectory(prefix="dotfiles-bdd-", ignore_cleanup_errors=True)
    context.add_cleanup(tmp.cleanup)
    context.box = Box(pathlib.Path(tmp.name), "bash")
    context.box.publish(version)
    _git(context.box.clone, "fetch", "-q", "--tags")
    _git(context.box.clone, "switch", "-q", "--detach", f"v{version}")
    context.box.install("work")


@given('release "{version}" is published')
def step_publish(context, version: str) -> None:
    context.box.publish(version)


@given('release "{version}" is moved to other code')
def step_move_release(context, version: str) -> None:
    context.box.publish(version, "-f")


@then('the update says "{text}"')
def step_update_says(context, text: str) -> None:
    assert context.update.returncode == 0, context.update.stderr
    assert text in context.update.stdout


@then('the clone is on release "{version}"')
def step_on_release(context, version: str) -> None:
    assert context.box.version() == f"v{version}"


@given('a commit on main where the check "{name}" failed')
def step_failed_check(context, name: str) -> None:
    context.runs = [
        {"name": check, "conclusion": "failure" if check == name else "success", "started_at": ""}
        for check in check_release.REQUIRED
    ]


@when("I ask to publish it")
def step_ask_publish(context) -> None:
    context.problems = check_release.problems(context.runs)


@then('the release is refused and names "{name}"')
def step_release_refused(context, name: str) -> None:
    assert any(name in problem for problem in context.problems)
