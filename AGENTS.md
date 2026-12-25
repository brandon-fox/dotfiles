# Agent rules

- Decisions: [docs/adr/](docs/adr/). Behaviour: [tests/features/](tests/features/).
- Changes: start non-trivial work as an OpenSpec change in [openspec/changes/](openspec/changes/) ([ADR 0009](docs/adr/0009-openspec-change-workflow.md)); every OpenSpec scenario needs a same-named `.feature` scenario or a `(manual)` suffix. Run `mise run openspec-init` once per clone for the `/openspec-*` skills.
- Checks are enforced by `.pre-commit-config.yaml` and `mise run pre-push`; never use `--no-verify`.
- Commit as the GitHub noreply address, signed, and rebase rather than merge.
