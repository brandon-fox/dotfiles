Feature: OpenSpec change workflow

  @mocked
  Scenario: OpenSpec scenario without a matching feature scenario is reported
    Given a sandbox OpenSpec change with scenario "widget is shiny"
    And a sandbox feature file with scenario "something else"
    When I run the OpenSpec drift check on the sandbox
    Then the drift check exits non-zero naming "widget is shiny"

  @mocked
  Scenario: OpenSpec scenario with a matching feature scenario passes
    Given a sandbox OpenSpec change with scenario "widget is shiny"
    And a sandbox feature file with scenario "widget is shiny"
    When I run the OpenSpec drift check on the sandbox
    Then the drift check exits zero

  @mocked
  Scenario: Manual OpenSpec scenario is exempt from the drift check
    Given a sandbox OpenSpec change with scenario "reviewer reads the ADR (manual)"
    And a sandbox feature file with scenario "something else"
    When I run the OpenSpec drift check on the sandbox
    Then the drift check exits zero

  @mocked
  Scenario: OpenSpec CLI is pinned and validated in lint
    When I read the repo-local mise.toml
    Then node and the OpenSpec CLI are pinned to exact versions
    And OpenSpec telemetry is disabled
    And the lint task runs the drift check and strict OpenSpec validation
