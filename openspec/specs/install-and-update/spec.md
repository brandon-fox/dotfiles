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
