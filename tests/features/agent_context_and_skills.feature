Feature: Global personal agent context and portable skills

  @live
  Scenario: Default installation populates canonical agent directory without touching opt-in harnesses
    Given an isolated temporary home directory
    When I install dotfiles with profile "personal"
    Then canonical agent context exists under ".config/agents/AGENTS.md"
    And all 7 portable skills are synced to ".config/agents/skills"
    And opt-in harness directories ".claude", ".gemini", and ".codex" are not created

  @live
  Scenario: Opt-in harness wiring preserves pre-existing instructions and registers Gemini skills
    Given an isolated temporary home directory
    And pre-existing user instructions in ".claude/CLAUDE.md" and ".gemini/GEMINI.md"
    And an unmanaged custom skill in ".claude/skills/host-corp-skill"
    When I install dotfiles with profile "personal" and agents "claude,gemini,codex"
    Then managed agent context blocks appear once in ".claude/CLAUDE.md", ".gemini/GEMINI.md", and ".codex/AGENTS.md"
    And pre-existing user instructions in ".claude/CLAUDE.md" and ".gemini/GEMINI.md" are preserved
    And ".gemini/config/skills.json" points to canonical skills
    And unmanaged skill ".claude/skills/host-corp-skill" is preserved

  @live
  Scenario: Work profile merges private overlay context and private skills cleanly
    Given an isolated temporary home directory
    And a private overlay directory with custom context and a private skill
    When I install dotfiles with profile "work" and the private overlay
    Then ".config/agents/AGENTS.md" includes work precedence rules and overlay context
    And ".config/agents/skills" includes both public skills and the private overlay skill

  @mocked
  Scenario: Portable skill suite including grill-me passes strict validation
    When I run strict skill validation on the repository
    Then strict skill validation passes for all 7 skills
