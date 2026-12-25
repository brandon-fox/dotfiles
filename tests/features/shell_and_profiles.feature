Feature: Minimal profiles, shell idempotency, and living documentation

  @live
  Scenario: Profile precedence and local.env profile override re-evaluate cleanly
    Given an isolated temporary home directory
    And a local.env overriding DOTFILES_PROFILE to "work" with custom UV_SYSTEM_CERTS
    When I load the shell environment twice
    Then DOTFILES_PROFILE is "work" with DOTFILES_NO_SUDO "1" and UV_SYSTEM_CERTS "false"
    And DOTFILES_DIR bin appears only once on PATH

  @live
  Scenario: Dry-run installation previews changes without modifying a clean home directory
    Given an isolated temporary home directory
    When I install dotfiles with dry-run for profile "personal"
    Then dry-run output previews actions and home remains empty

  @live
  Scenario: Opt-in agent harnesses can be deselected back to none without removing canonical context
    Given an isolated temporary home directory
    When I install dotfiles with profile "personal" and agents "claude"
    And I update opt-in agent harnesses to "none"
    Then the persisted agents selection is empty
    And canonical context and all 6 skills remain intact under ".config/agents"

  @mocked
  Scenario: Base mise config stays minimal and avoids duplicating profile toolchains
    When I inspect base and profile mise configurations
    Then config/mise/config.toml pins only uv and pre-commit without profile duplication

  @mocked
  Scenario: Feature catalog, guides, and ADRs have valid relative links
    When I validate documentation structure and relative links
    Then features F1 through F8, all guides, and ADRs 0001 through 0010 resolve cleanly

  @live
  Scenario: Prompt hides profile tag by default and shows it only when opted in
    Given an isolated temporary home directory
    When I inspect the fallback and starship prompt configuration for profile "work"
    Then the prompt hides the profile tag unless DOTFILES_PROMPT_PROFILE=1 is set

  @live
  Scenario: Mise shell activation suppresses repetitive status chatter
    When I inspect mise global settings and shell activation hooks
    Then mise disables status chatter in config.toml and activates hooks quietly

  @live
  Scenario: Interactive zsh loads profile, opt-in prompt tag, and overlay hooks cleanly
    Given an isolated temporary home directory
    When I source the installed zshrc interactively with profile "work" and an overlay
    Then interactive zsh loads the work profile, overlay hooks, and opt-in prompt tag cleanly
