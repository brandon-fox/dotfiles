Feature: Installing on a company-managed machine is safe and reversible

  @live
  Scenario: Install then uninstall leaves every file as it was
    Given a home folder with company settings
    When I install the work profile and then uninstall it
    Then every file is exactly as it was

  @live
  Scenario: Company git settings keep their values
    Given a home folder with company settings
    When I install the work profile
    Then git still uses "false" for "pull.rebase"
    And git still uses "false" for "fetch.prune"

  @live
  Scenario: A skill with the same name is kept
    Given a home folder with company settings
    When I install the work profile
    Then the company skill "grill-me" is unchanged

  @live
  Scenario: Install stops before changing a damaged file
    Given a home folder with company settings
    And ".bashrc" holds a damaged dotfiles block
    When I install the work profile
    Then the install fails and names ".bashrc"
    And every file is exactly as it was

  @live
  Scenario: A push from a work machine is refused
    Given a home folder with company settings
    When I install the work profile
    Then a clone of the public repo cannot push but can still fetch
