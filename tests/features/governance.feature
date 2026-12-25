Feature: Leak checks, push guard, and personal-agent governance

  @mocked
  Scenario: Work profile blocks direct pushes to personal public GitHub remotes
    Given a temporary repo with remote "https://github.com/brandon-fox/dotfiles.git"
    When I evaluate work_push_guard under profile "work"
    Then the push guard blocks the push
    Given a temporary repo with remote "https://github.corp.example.com/team/service.git"
    When I evaluate work_push_guard under profile "work"
    Then the push guard allows the push

  @mocked
  Scenario: Leak check rejects private terms and internal hosts without printing them
    Given a file containing a confidential leak-scan term and an internal corp host
    When I run the leak check on that file
    Then the leak check fails
    And the confidential term is not printed

  @mocked
  Scenario: Repository satisfies First-ADE axioms and SHA-pinned workflows
    When I run the First-ADE axiom validator on the repository
    Then axiom validation passes with zero errors
