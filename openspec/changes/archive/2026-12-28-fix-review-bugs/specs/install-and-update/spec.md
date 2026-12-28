## ADDED Requirements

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
