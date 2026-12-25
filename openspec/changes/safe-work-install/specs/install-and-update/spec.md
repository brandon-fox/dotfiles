## ADDED Requirements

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
