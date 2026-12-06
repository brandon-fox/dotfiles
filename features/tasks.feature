Feature: dotfiles mise tasks

  Scenario: setup installs hooks in a repo with a pre-commit config
    Given a repo with a .pre-commit-config.yaml
    When I run "mise run setup"
    Then the pre-commit and pre-push hooks are installed

  Scenario: setup adds a managed hook in a repo without a config
    Given a repo with no .pre-commit-config.yaml
    When I run "mise run setup"
    Then .git/hooks/pre-push runs "mise run pre-push"
    And a pre-push hook it did not write is left alone

  Scenario: pre-push blocks a leak
    Given an outgoing commit that adds a local home path
    When I run "mise run pre-push"
    Then it exits non-zero naming the file and line
    And the matched text is not printed

  Scenario: pre-push blocks a personal author email
    Given an outgoing commit authored with a non-noreply address
    When I run "mise run pre-push"
    Then it exits non-zero naming the commit

  Scenario: help flags undocumented aliases
    Given an alias with no trailing "# description" comment
    When I run "mise run help"
    Then that alias is listed as undocumented

  Scenario: init-agent-rules keeps a customised file
    Given a repo whose AGENTS.md differs from the template
    When I run "mise run init-agent-rules"
    Then AGENTS.md is unchanged
    And running it with FORCE=1 replaces it
