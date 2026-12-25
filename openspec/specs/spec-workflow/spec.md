# spec-workflow Specification

## Purpose

Defines how changes to the dotfiles repo are proposed and validated with OpenSpec while behave feature files stay the executable source of truth.

## Requirements

### Requirement: OpenSpec scenarios map to executable behave scenarios

The drift check SHALL report every scenario in `openspec/specs/` or an active change that has no behave scenario with exactly the same name, unless the scenario name ends with `(manual)`.

#### Scenario: OpenSpec scenario without a matching feature scenario is reported
- **WHEN** an OpenSpec spec names a scenario that no `.feature` file contains
- **THEN** the drift check exits non-zero and names the spec file and scenario

#### Scenario: OpenSpec scenario with a matching feature scenario passes
- **WHEN** every OpenSpec scenario name appears as a `.feature` scenario
- **THEN** the drift check exits zero

#### Scenario: Manual OpenSpec scenario is exempt from the drift check
- **WHEN** an OpenSpec scenario name ends with `(manual)`
- **THEN** the drift check does not require a matching `.feature` scenario

### Requirement: OpenSpec CLI is pinned and validated

The repo-local `mise.toml` SHALL pin `node` and `npm:@fission-ai/openspec` to exact versions, disable OpenSpec telemetry, and run `openspec validate --all --strict` in `mise run lint`.

#### Scenario: OpenSpec CLI is pinned and validated in lint
- **WHEN** the repo-local `mise.toml` is read
- **THEN** `node` and `npm:@fission-ai/openspec` have exact `X.Y.Z` versions
- **AND** `OPENSPEC_TELEMETRY` is `0`
- **AND** the lint task runs the drift check and `openspec validate --all --strict`
