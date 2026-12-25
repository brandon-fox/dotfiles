# ADR 0010: Personal-Agent Governance without Clean Rooms

- **Status**: Accepted
- **Date**: 2026-12-25
- **Supersedes**: [ADR 0005](0005-personal-agent-governance-and-clean-rooms.md)
- **Specs**: [governance.feature](../../tests/features/governance.feature), [work_install.feature](../../tests/features/work_install.feature)

## Context

[ADR 0005](0005-personal-agent-governance-and-clean-rooms.md) assumed two-way traffic: an improvement made on a work machine would be exported as a patch, audited, and re-tested in a simulated corporate environment. `scripts/cleanroom.py` provided all three commands in about 800 lines.

That traffic does not exist. Nothing made on a work machine can be contributed back, so nobody runs `export-patch`. The simulator mostly repeated installs that other tests already cover. Four of its checks were found nowhere else, or only in part:

1. Private overlay rules and skills reach the agent folder.
2. Private overlay content never lands in the public clone.
3. Internal hostnames are caught without being printed.
4. The install works with no network and no admin rights.

Alternatives considered:

| Option | Why not |
| --- | --- |
| Keep the simulator | A second test runner to maintain, for a workflow that is not allowed. |
| Keep only the container run | It still needs the simulator inside it, and builds an image on every PR. |

## Decision

1. **Work machines only receive.** They install and update from this repo. There is no export path, and `scripts/cleanroom.py`, its commands, its CI job, and the `clean-room-contribute` skill are removed.
2. **The push guard stays.** `scripts/pre_push.py` blocks pushes to personal public GitHub remotes from a `work` profile or with a corporate overlay attached. The `work` install also makes git itself refuse them.
3. **The four checks become ordinary tests.** Checks 1, 2, and 4 are behave scenarios over a company-managed home. Check 4 runs the installer on Linux in a network namespace without routes and with every capability dropped. Check 3 moves into `scripts/check_leaks.py`, which every commit already runs.
4. **Leak findings never quote the match.** They name the rule and the line. `# leak-guard: allow` skips the built-in rules but never the private term lists.
5. **PR and provenance gates are unchanged from ADR 0005.** `.github/workflows/pr-gate.yml` closes pull requests from actors outside `brandon-fox` and `vars.ALLOWED_AGENT_ACTORS`, and enforces noreply authorship and conventional commit subjects. The repository keeps meeting First-ADE axioms A1, A8, and A9.

## Consequences

- About 1,000 fewer lines, one less command on every platform, and one less CI job.
- The no-network check runs on Linux only. macOS and Windows installs are still tested with network access.
- The leak check now reads every line for internal hostnames, so a test fixture that needs one must carry `# leak-guard: allow`.
- Bringing a change home from work would need a new decision, not a flag.
- **Kill criterion**: restore a dedicated runner if a work install breaks twice in a way these scenarios could not have caught.
