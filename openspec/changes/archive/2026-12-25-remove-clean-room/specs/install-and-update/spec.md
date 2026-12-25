## ADDED Requirements

### Requirement: Private overlay content stays out of the clone

A work install with a private overlay SHALL deliver the overlay's rules and skills to the agent folder, and SHALL NOT add or change any file in the clone.

#### Scenario: Private overlay content stays out of the clone
- **WHEN** the work profile is installed from a clone with a private overlay attached
- **THEN** the agent folder holds the private rules and skill
- **AND** no file in the clone was added or changed

### Requirement: A work install needs no network and no admin rights

`install.sh` SHALL complete the work profile without network access or elevated rights, and the installed setup SHALL pass `dotfiles-verify`.

#### Scenario: Work install needs no network and no admin rights
- **WHEN** the work profile is installed on Linux with no network and no privileges
- **THEN** the install succeeds and `dotfiles-verify` passes
