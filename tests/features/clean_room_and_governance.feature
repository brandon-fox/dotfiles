Feature: Hermetic clean rooms and personal-agent governance

  @live
  Scenario: Hermetic clean-room suite verifies personal and simulated confidential corporate spaces
    When I run dotfiles-cleanroom in process mode
    Then the clean-room run succeeds for personal, confidential_work, and hygiene suites

  @mocked
  Scenario: Work profile blocks direct pushes to personal public GitHub remotes
    Given a temporary repo with remote "https://github.com/brandon-fox/dotfiles.git"
    When I evaluate work_push_guard under profile "work"
    Then the push guard blocks the push
    Given a temporary repo with remote "https://github.corp.example.com/team/service.git"
    When I evaluate work_push_guard under profile "work"
    Then the push guard allows the push

  @mocked
  Scenario: Clean-room audit rejects confidential terms and internal hosts without printing secrets
    Given a patch containing a confidential leak-scan term and an internal corp host
    When I run dotfiles-cleanroom audit on that patch
    Then the audit exits non-zero
    And the confidential term is not echoed in the audit output

  @mocked
  Scenario: Repository satisfies First-ADE axioms and SHA-pinned workflows
    When I run the First-ADE axiom validator on the repository
    Then axiom validation passes with zero errors
