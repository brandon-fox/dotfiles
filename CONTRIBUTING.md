# Contributing

Everything here is MIT-licensed and developed in the open. Anyone is free to fork, study, modify, and redistribute this repository under [LICENSE](LICENSE).

## Personal-Agent-Only Contributions

This repository serves as Brandon Fox's personal cross-platform workstation setup, global agent context, and skill suite. To protect public/corporate isolation and provenance:

- Pull requests are accepted exclusively from `@brandon-fox` and explicitly allowlisted personal agents (`ALLOWED_AGENT_ACTORS`). Automated CI (`pr-gate.yml`) closes external pull requests with a notice inviting forks under the MIT License.
- Direct pushes to personal public remotes are blocked when `DOTFILES_PROFILE=work` or a corporate overlay is attached (`scripts/pre_push.py`).

## Requirements for Accepted Changes

1. **Spec before code**: Behavior changes start in `tests/features/*.feature` and architectural boundary changes start in `docs/adr/`.
2. **Signed & signed-off**: Commits must use `32090240+brandon-fox@users.noreply.github.com`, DCO sign-off (`git commit -s`), commit signatures (SSH or GitHub-verified API signing), conventional commit subjects, and `Co-Authored-By:` trailers when AI-assisted.
3. **Clean-room verified**: Every change must pass `pre-commit run --all-files`, `mise run pre-push`, `dotfiles-cleanroom test --mode process`, and CI across Ubuntu (including `--network=none` clean-room container), macOS, and Windows (PowerShell + Git Bash).

## Independence

This project is personal work by Brandon Fox, built on personal time and personal equipment, and is not affiliated with any employer.
