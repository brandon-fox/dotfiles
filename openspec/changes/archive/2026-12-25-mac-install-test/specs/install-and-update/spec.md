## ADDED Requirements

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
