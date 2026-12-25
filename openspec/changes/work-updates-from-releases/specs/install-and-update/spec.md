## MODIFIED Requirements

### Requirement: One command updates an installed clone

The update command SHALL fast-forward the clone to `origin/main` and reinstall with the saved profile, except on the work profile, which follows releases. It SHALL change nothing when the clone is not on `main` or cannot fast-forward.

#### Scenario: Update moves an old clone to main and keeps edits
- **WHEN** the clone is behind `main`, a managed config is edited, and the update command runs
- **THEN** the clone is at `origin/main`
- **AND** the edited config has a backup

#### Scenario: Update refuses to run on a topic branch
- **WHEN** the clone is on a topic branch and the update command runs
- **THEN** the command fails and names the branch

### Requirement: Diagnostics report a stale clone

The doctor SHALL report the number of commits the clone is behind `main`, or behind the newest release on the work profile, and SHALL report unknown when offline or on another branch.

#### Scenario: Doctor reports commits behind main
- **WHEN** `main` has one commit the clone lacks
- **THEN** the doctor reports one commit behind

## ADDED Requirements

### Requirement: Work updates come only from releases

On the work profile, `dotfiles-update` SHALL move the clone only to the newest `vX.Y.Z` release, also when it holds newer unreleased code or a withdrawn release. When the clone already has the newest release, it SHALL keep the clone as it is and only reinstall. It SHALL change nothing when no release exists, when a release tag changed after this machine fetched it, or when the clone holds local commits or edits.

#### Scenario: Work skips changes that are not released
- **WHEN** `main` has commits newer than the newest release and the update command runs
- **THEN** it names the newest release and the clone stays on it

#### Scenario: Work moves to a new release
- **WHEN** a newer release is published and the update command runs
- **THEN** the clone is on that release
- **AND** the command prints the old and new version

#### Scenario: A moved version is refused
- **WHEN** a release tag points to different code than the copy on this machine
- **THEN** the update fails, names the tag, and changes nothing

### Requirement: Only tested commits are released

The release workflow SHALL publish a commit on `main` only when its required checks passed, no other check failed, and every version number in the repository matches.

#### Scenario: A release needs passing tests
- **WHEN** a required check failed or is missing on the commit
- **THEN** nothing is published
