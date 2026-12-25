# install-and-update Specification

## Purpose

Defines how managed configs are installed without losing edits, how an installed clone reaches the current `main`, and how pinned tools are installed.

## Requirements

### Requirement: Reinstalling never loses an edited config

The installers SHALL keep a copy of any managed config whose content is not a committed version of that config before replacing it, and SHALL NOT overwrite an existing backup.

#### Scenario: Reinstalling twice keeps every edited config
- **WHEN** a managed config is edited and dotfiles are reinstalled, twice
- **THEN** a backup exists for each edit

### Requirement: One command updates an installed clone

The update command SHALL fast-forward the clone to `origin/main` and reinstall with the saved profile. It SHALL change nothing when the clone is not on `main` or cannot fast-forward.

#### Scenario: Update moves an old clone to main and keeps edits
- **WHEN** the clone is behind `main`, a managed config is edited, and the update command runs
- **THEN** the clone is at `origin/main`
- **AND** the edited config has a backup

#### Scenario: Update refuses to run on a topic branch
- **WHEN** the clone is on a topic branch and the update command runs
- **THEN** the command fails and names the branch

### Requirement: Diagnostics report a stale clone

The doctor SHALL report the number of commits the clone is behind `main`, and SHALL report unknown when offline or not on `main`.

#### Scenario: Doctor reports commits behind main
- **WHEN** `main` has one commit the clone lacks
- **THEN** the doctor reports one commit behind

### Requirement: Windows mise bootstrap is pinned and verified

`install.ps1 -InstallMise` SHALL install a pinned mise release only when its sha256 matches, then install the profile's pinned tools.

#### Scenario: Windows installs verified mise and pinned tools (manual)
- **WHEN** `install.ps1 -InstallMise` runs on Windows without mise
- **THEN** the pinned mise is installed in `~/.local/bin`
- **AND** the profile's pinned tools are installed

### Requirement: Existing settings win over dotfiles defaults

A new `install.sh` install SHALL leave git values already set in `~/.gitconfig` in effect, and the private overlay and `config.local` SHALL win over them. The work profile SHALL also leave existing managed-path config files in effect.

#### Scenario: Company git settings keep their values
- **WHEN** the work profile is installed over company git settings
- **THEN** git reports the company values

### Requirement: Existing skills are never replaced

`install.sh` and the agent sync SHALL keep a skill folder they did not create, even when its name matches a shipped skill.

#### Scenario: A skill with the same name is kept
- **WHEN** a skill folder with a shipped name exists before the install
- **THEN** its files are unchanged

### Requirement: Unsafe files stop the install before any change

`install.sh` SHALL change nothing and name the file when a file it must edit is read-only, is a link to a missing file, or holds a damaged managed block.

#### Scenario: Install stops before changing a damaged file
- **WHEN** a shell startup file holds a damaged managed block
- **THEN** the install fails, names the file, and changes nothing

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
