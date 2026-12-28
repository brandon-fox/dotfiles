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

A new install SHALL leave git values already set in `~/.gitconfig` in effect. The work profile of `install.sh` SHALL also leave system-wide git values and existing managed-path config files in effect. The private overlay and `config.local` SHALL win over both, and git SHALL load each of them once.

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

### Requirement: Uninstall restores the original files

`install.sh --uninstall` SHALL remove only what the installer added, restore every file it changed or replaced to its original content, and keep content added after the install. It SHALL NOT remove mise or its tools.

#### Scenario: Install then uninstall leaves every file as it was
- **WHEN** the work profile is installed over a home with company settings and then uninstalled
- **THEN** every file, link and directory is exactly as it was

### Requirement: A work machine cannot push to the public accounts

On the work profile, `install.sh` SHALL make git refuse pushes to the standard HTTPS and SSH addresses of the personal public GitHub accounts, without a hook or Python, and SHALL leave fetching unaffected.

#### Scenario: A push from a work machine is refused
- **WHEN** the work profile is installed and a clone of the public repo pushes
- **THEN** git refuses the push
- **AND** the clone can still fetch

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

### Requirement: A new work Mac gets working tools

The work install SHALL deliver every pinned tool on Apple silicon and Intel Macs without Homebrew, Python or admin rights.

#### Scenario: Tools install on a new Mac (manual)

- **GIVEN** a Mac with no Homebrew, no working Python and no admin rights
- **WHEN** `install.sh --profile work --install-mise` runs
- **THEN** uv, pre-commit, python and ruff each start
- **AND** nothing calls `sudo`

### Requirement: Downloads trust only known certificates

The installer SHALL use the overlay's certificate for its own downloads and SHALL refuse a certificate it does not know.

#### Scenario: Downloads work behind a company certificate (manual)

- **GIVEN** a proxy that signs downloads with a private certificate, and that certificate in the overlay
- **WHEN** the tools install
- **THEN** every download succeeds

#### Scenario: An unknown certificate is refused (manual)

- **GIVEN** the same proxy and no certificate in the overlay
- **WHEN** the tools install
- **THEN** the install stops with a certificate error and installs no tool

### Requirement: PowerShell never deletes text after a damaged block

`install.ps1` SHALL change nothing and name the file when the PowerShell profile holds a damaged managed block. The PowerShell agent sync SHALL leave an agent file with a damaged block as it was.

#### Scenario: PowerShell install stops before changing a damaged profile
- **WHEN** the PowerShell profile holds a dotfiles block without an end marker
- **THEN** the install fails, names the file, and changes nothing

### Requirement: Shared git settings work on every accepted git

The shared git settings SHALL use only values that git 2.32 accepts, the oldest version the work profile installs on.

#### Scenario: Shared git settings work on git 2.32
- **WHEN** the shared git settings are read
- **THEN** the conflict style is one that git 2.32 knows

### Requirement: The installer honors the profile in local.env

Without `--profile`, `install.sh` SHALL use the profile that a plain `DOTFILES_PROFILE=` line in `local.env` sets, because a new shell uses it too.

#### Scenario: Work profile set in local.env gets the work install
- **WHEN** only `local.env` names the work profile and dotfiles are installed
- **THEN** git refuses pushes to the public accounts
- **AND** the company's existing configs are kept

### Requirement: Attaching the default overlay path keeps the overlay

`dotfiles-overlay attach` SHALL leave the overlay readable when it is given the default overlay path, whether that path is a link or a folder.

#### Scenario: Attaching the default overlay path again keeps the overlay
- **WHEN** an overlay is attached and the default overlay path is attached after it
- **THEN** the overlay's files can still be read through the default path
