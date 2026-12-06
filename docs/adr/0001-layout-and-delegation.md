# 0001: dotfiles delegates checks to repo-template

- Status: accepted
- Date: 2026-12-06

## Context

The Nov 27 plan wanted one pre-push gate for every repo, a `help` task for
undocumented aliases, and an AGENTS.md template, working in both PowerShell and
WSL. repo-template already had CI checks, and defining the same checks twice
means they drift.

## Decision

- repo-template owns the checks (`leak-scan`, `noreply-author`) and the
  AGENTS.md template, published through `.pre-commit-hooks.yaml`.
- dotfiles owns only the glue: global mise tasks that install hooks, call the
  pinned repo-template hooks (through the repo's own config, or `try-repo` when
  a repo has none), and run the language checks a repo already uses.
- Scripts are `uv run --script` Python with no dependencies, so the same file
  runs in PowerShell and WSL. Global tool versions (uv, pre-commit) are pinned
  only in `mise/config.toml`; per-repo linters use each repo's own versions.
- Private terms for the leak scan live outside every repo.

## Consequences

- One place to change a check; dotfiles picks it up by bumping one SHA.
- Repos without a pre-commit config still get the gate through a managed
  `pre-push` hook that calls `mise run pre-push`.
- A machine needs mise, uv and this clone before any repo is protected.

## Kill criterion

If after a month the gate has blocked more legitimate pushes than real leaks,
or `mise run pre-push` is skipped more often than run, narrow it to the leak
scan only or drop the tasks and keep the repo-template hooks alone.
