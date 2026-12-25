Feature: dotfiles mise tasks

  @live
  Scenario: setup installs hooks in a repo with a pre-commit config
    Given a temporary repo with a .pre-commit-config.yaml
    When I run setup_hooks with mocked pre-commit
    Then pre-commit install is invoked for pre-commit and pre-push

  @live
  Scenario: setup adds a managed hook in a repo without a config
    Given a temporary repo with no .pre-commit-config.yaml
    When I run setup_hooks
    Then .git/hooks/pre-push runs "mise run pre-push"
    And a pre-push hook it did not write is left alone

  @mocked
  Scenario: pre-push leak guard blocks a local home path without printing it
    Given an isolated file containing a synthetic local home path
    When I run the offline leak scanner on that file
    Then it exits non-zero naming the file and line
    And the matched text is not printed

  @live
  Scenario: noreply authorship check blocks a personal author email
    Given a temporary repo configured with a non-noreply author email
    When I run the authorship check script
    Then the authorship check exits non-zero

  @live
  Scenario: noreply authorship check allows a Dependabot-authored commit in history
    Given a temporary repo with a commit authored by Dependabot
    When I run the authorship check script
    Then the authorship check exits zero

  @live
  Scenario: noreply authorship check rejects Dependabot as the local user.email
    Given a temporary repo configured with the Dependabot email as user.email
    When I run the authorship check script
    Then the authorship check exits non-zero

  @mocked
  Scenario: help flags undocumented aliases
    Given an alias file with no trailing "# description" comment
    When I inspect aliases via help.py
    Then that alias is listed as undocumented

  @mocked
  Scenario: init-agent-rules keeps a customised file unless FORCE=1
    Given a temporary repo whose AGENTS.md differs from the template
    When I run init_agent_rules without FORCE
    Then AGENTS.md is unchanged
    And running init_agent_rules with FORCE=1 replaces it

  @mocked
  Scenario: pre-push task runs repo-template gate via try-repo when repo has no config
    Given a temporary repo with no .pre-commit-config.yaml
    When I run pre_push with mocked pre-commit returning 0
    Then pre_push succeeds and invokes try-repo for leak-scan and noreply-author

  @mocked
  Scenario: pre-push task blocks when a gate check fails
    Given a temporary repo with a .pre-commit-config.yaml
    When I run pre_push with mocked pre-commit returning 1
    Then pre_push exits non-zero

  @mocked
  Scenario: tasks.toml exposes all global mise tasks with valid scripts
    When I inspect tasks.toml
    Then all five global tasks have descriptions and existing scripts

  @live
  Scenario: pre-push task delegates to repo-template and blocks on gate failure
    Given a temporary repo with no .pre-commit-config.yaml
    When I run pre_push with a failing gate hook
    Then pre_push exits non-zero reporting the failed hook
