# Agent rules

- Decisions: [docs/adr/](docs/adr/). Behaviour: [features/](features/).
- Checks are enforced by `.pre-commit-config.yaml` and `mise run pre-push`; never use `--no-verify`.
- Commit as the GitHub noreply address, signed, and rebase rather than merge.
