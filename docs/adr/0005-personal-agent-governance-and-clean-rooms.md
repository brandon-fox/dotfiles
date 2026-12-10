# ADR 0005: Personal-Agent Governance and Hermetic Clean Rooms

- **Status**: Accepted
- **Date**: 2026-12-10
- **Specs**: [tests/features/clean_room_and_governance.feature](../../tests/features/clean_room_and_governance.feature)

## Context

Using the same public dotfiles repository across personal open-source projects and confidential corporate environments requires strong two-way safeguards:

1. **Preventing outbound confidential leaks**: Changes or lessons learned while working in corporate workspaces (`DOTFILES_PROFILE=work` or with a private corporate overlay attached) must never be pushed directly from corporate workstations or carry proprietary identifiers, internal domains, or non-noreply authorship into the public repo.
2. **Hermetic multi-environment verification**: Features such as `mise`, shell profiles, TLS/CA wiring, global context composition, and agent skills must be proven inside isolated clean rooms representing both personal setups and air-gapped / proxy-intercepted confidential corporate environments.
3. **Personal-agent-only contribution policy**: The public repository stays MIT-licensed and First-ADE compliant (readable and forkable by anyone), while PRs and commits merged into `main` come exclusively from `brandon-fox` and explicitly allowlisted personal agents with verified noreply authorship.

## Decision

1. **Corporate outbound push guard**: `scripts/pre_push.py` detects `work` profile and corporate overlay context and blocks pushes directed at personal public GitHub remotes (`github.com/brandon-fox/*`, `First-ADE/*`, `vindicta-platform/*`), while permitting pushes to non-personal corporate remotes.
2. **Hermetic clean-room runner (`dotfiles-cleanroom`)**:
   - `test` stages only git-tracked files into a fresh directory and executes personal, simulated confidential corporate (with synthetic canary terms, CA bundle, `HTTP_PROXY`, overlay `context.md`, and private skills), and First-ADE hygiene suites inside a scrubbed environment (`--mode process`) or an unprivileged `--network=none` container (`--mode container`).
   - `audit` and `export-patch` scan patches and files against `check_leaks`, `LEAK_SCAN_TERMS`, internal domain suffixes (`.corp`, `.internal`, `.intranet`, `.lan`), and non-noreply `From:` headers without echoing matched confidential tokens.
3. **GitHub PR & provenance gates (`.github/workflows/pr-gate.yml`)**:
   - `actor-gate` (`pull_request_target`, without checking out untrusted PR code) closes pull requests opened by actors outside `brandon-fox` and `vars.ALLOWED_AGENT_ACTORS` with a polite MIT-fork notice.
   - `provenance-gate` enforces `32090240+brandon-fox@users.noreply.github.com` authorship and conventional commit subjects on PR commits.
   - Repository metadata complies with First-ADE axioms A1, A8, and A9 (`LICENSE`, `README.md` status & Independence, `.mailmap`, `CITATION.cff`, `CONTRIBUTING.md`, `SECURITY.md`, `.github/workflows/ade-axioms.yml`).

## Consequences

- Confidential terms and corporate hosts cannot cross silently from a `work` machine into `brandon-fox/dotfiles`.
- Every PR and push to `main` is tested against real `mise`, cross-platform shells, and a network-isolated clean-room container.
- External contributors are directed clearly to fork under the MIT license rather than opening PRs against this personal workstation repo.
