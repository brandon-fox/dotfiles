## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: Existing settings win over dotfiles defaults

A new install SHALL leave git values already set in `~/.gitconfig` in effect. The work profile of `install.sh` SHALL also leave system-wide git values and existing managed-path config files in effect. The private overlay and `config.local` SHALL win over both, and git SHALL load each of them once.

#### Scenario: Company git settings keep their values
- **WHEN** the work profile is installed over company git settings
- **THEN** git reports the company values
