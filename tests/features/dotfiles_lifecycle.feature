Feature: Cross-platform dotfiles lifecycle

  @mocked
  Scenario: Dry-run mise bootstrap never requires network access
    Given an isolated temporary home directory
    When I run the bash command "bin/dotfiles-mise-bootstrap --dry-run"
    Then the command succeeds
    And stdout contains "[dry-run]"

  @mocked
  Scenario: Public repository passes leak and skill hygiene checks
    When I run leak and skill validation on the repository
    Then both validations pass

  @live
  Scenario: Idempotent installation preserves existing shell configuration
    Given an isolated temporary home directory with existing ".bashrc" content
    When I install dotfiles with profile "personal"
    And I install dotfiles again with profile "personal"
    Then the managed dotfiles block appears once in ".bashrc"
    And the existing ".bashrc" content is preserved
    And running "dotfiles-doctor --json" succeeds with profile "personal"
