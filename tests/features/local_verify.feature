Feature: Local workstation setup confirmation

  @live
  Scenario: dotfiles-verify confirms a freshly installed home and catches missing configs
    Given an isolated temporary home directory
    When I install dotfiles with profile "personal"
    And I run local verification via "dotfiles-verify --json"
    Then local verification reports ok true with 0 failures
    When the managed mise config is removed
    And I run local verification via "dotfiles-verify --json"
    Then local verification reports ok false
