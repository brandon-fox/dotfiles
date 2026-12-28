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

  @live
  Scenario: Private overlay content stays out of the clone
    Given a home folder with company settings
    And a copy of the repo and a private overlay
    When I install the work profile with the private overlay
    Then the agent folder holds the private rules and skill
    And no file in the repo copy was added or changed

  @live
  Scenario: Work install needs no network and no admin rights
    Given a home folder with company settings
    When I install the work profile with no network and no admin rights
    Then the installed setup passes its own checks

  @live
  Scenario: PowerShell install stops before changing a damaged profile
    Given a home folder with company settings
    And "profile.ps1" holds a damaged dotfiles block
    When I install with PowerShell
    Then the install fails and names "profile.ps1"
    And every file is exactly as it was

  Scenario: Shared git settings work on git 2.32
    When I read the shared git settings
    Then the conflict style is one that git 2.32 knows

  @live
  Scenario: Work profile set in local.env gets the work install
    Given a home folder with company settings
    And only local.env names the work profile
    When I install without naming a profile
    Then a clone of the public repo cannot push but can still fetch
    And the company's own mise config is kept

  @live
  Scenario: Attaching the default overlay path again keeps the overlay
    Given a home folder with company settings
    And an attached private overlay
    When I attach the default overlay path
    Then the overlay can still be read through the default path
