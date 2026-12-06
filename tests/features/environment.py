"""Behave environment hooks for managing isolated temporary directories."""

from __future__ import annotations

import tempfile


def before_scenario(context, scenario) -> None:
    context._tmpdir = tempfile.TemporaryDirectory(prefix="dotfiles-bdd-")


def after_scenario(context, scenario) -> None:
    if hasattr(context, "_tmpdir"):
        context._tmpdir.cleanup()
