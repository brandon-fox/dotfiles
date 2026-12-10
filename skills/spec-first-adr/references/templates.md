# ADR & BDD Specification Templates

## ADR Template (`docs/adr/NNNN-title.md`)

```markdown
# ADR NNNN: Short Decision Title

- **Status**: Accepted
- **Date**: YYYY-MM-DD
- **Specs**: [tests/features/example.feature](../../tests/features/example.feature)

## Context
Why this change is needed and what constraints apply.

## Decision
Concrete choices made, boundaries enforced, and paths/interfaces defined.

## Consequences
Trade-offs, maintenance impacts, and verification obligations.
```

## BDD Feature Template (`tests/features/example.feature`)

```gherkin
Feature: Observable capability name

  @live
  Scenario: Primary happy path
    Given an isolated temporary environment
    When the target command runs
    Then the expected state and exit code are observed
```
