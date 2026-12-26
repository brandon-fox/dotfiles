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
  Scenario: Leak check reads files with unusual names and encodings
    Given a repo with a leak in a file with an accented name and in a UTF-16 file
    When I run the leak check on that repo
    Then the leak check fails and names both files

  @mocked
  Scenario: Leak check fails on a path that does not exist
    Given a path that does not exist
    When I run the leak check on that path
    Then the leak check fails

  @mocked
  Scenario: Private terms apply outside a dotfiles shell
    Given an overlay that lists a private term, and a shell without the dotfiles
    When I run the leak check on a file that holds the term
    Then the leak check fails

  @mocked
  Scenario: Private term in a file name is caught without being printed
    Given an overlay that lists a private term, and a shell without the dotfiles
    When I run the leak check on a file named after the term
    Then the leak check fails
    And the confidential term is not printed

  @mocked
  Scenario: Repository satisfies First-ADE axioms and SHA-pinned workflows
    When I run the First-ADE axiom validator on the repository
    Then axiom validation passes with zero errors
