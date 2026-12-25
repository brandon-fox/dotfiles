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

  @live
  Scenario: Reinstalling twice keeps every edited config
    Given an installed clone of the dotfiles repo
    When I add "go" to the managed mise config and reinstall
    And I add "zig" to the managed mise config and reinstall
    Then a mise config backup contains "go"
    And a mise config backup contains "zig"

  @live
  Scenario: Update moves an old clone to main and keeps edits
    Given an installed clone of the dotfiles repo
    And main has one new commit
    When I add "go" to the managed mise config and run the update command
    Then the clone is at main
    And a mise config backup contains "go"

  @live
  Scenario: Update refuses to run on a topic branch
    Given an installed clone of the dotfiles repo
    And the clone is on branch "topic"
    When I run the update command
    Then the update fails and names "topic"

  @live
  Scenario: Doctor reports commits behind main
    Given an installed clone of the dotfiles repo
    And main has one new commit
    Then the doctor reports 1 commit behind
