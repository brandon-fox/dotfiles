# Contributing

Everything here is MIT-licensed and developed in the open. Anyone is free to fork, study, modify, and redistribute this repository under [LICENSE](LICENSE).

## Personal-Agent-Only Contributions

This repository serves as Brandon Fox's personal cross-platform workstation setup, global agent context, and skill suite. To protect public/corporate isolation and provenance:

- Pull requests are accepted exclusively from `@brandon-fox` and explicitly allowlisted personal agents (`ALLOWED_AGENT_ACTORS`). Automated CI (`pr-gate.yml`) closes external pull requests with a notice inviting forks under the MIT License.
- A `work` install refuses pushes to personal public remotes. The [work guide](docs/guides/corporate-and-cleanroom.md) lists what gets past it.

## Requirements for Accepted Changes

1. **Spec before code**: Non-trivial changes start as an OpenSpec proposal in [openspec/changes/](openspec/changes/) with Given/When/Then scenarios, approved before any code ([ADR 0009](docs/adr/0009-openspec-change-workflow.md)). Each scenario has a matching one in `tests/features/*.feature`. Structural choices also get a record in `docs/adr/`.
2. **Authorship**: CI requires the author address `32090240+brandon-fox@users.noreply.github.com` and a conventional commit subject. By convention, commits are also signed, signed off (`git commit -s`), and carry `Co-Authored-By:` when AI-assisted. CI does not check those three.
3. **Verified**: Every change must pass `pre-commit run --all-files`, `mise run pre-push`, and CI across Ubuntu, macOS, and Windows (PowerShell + Git Bash).

## Independence

This project is personal work by Brandon Fox, built on personal time and personal equipment, and is not affiliated with any employer.
