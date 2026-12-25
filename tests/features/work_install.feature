Feature: Installing on a company-managed machine is safe

  @live
  Scenario: Company git settings keep their values
    Given a home folder with company settings
    When I install the work profile
    Then git still uses "false" for "pull.rebase"
    And git still uses "false" for "core.autocrlf"

  @live
  Scenario: A skill with the same name is kept
    Given a home folder with company settings
    When I install the work profile
    Then the company skill "grill-me" is unchanged

  @live
  Scenario: Install stops before changing a damaged file
    Given a home folder with company settings
    And ".bashrc" holds a damaged dotfiles block
    When I try to install the work profile
    Then the install fails and names ".bashrc"
    And every file is exactly as it was
