## ADDED Requirements

### Requirement: No file is skipped in silence

The leak check SHALL read every text file it is given, whatever its name, in UTF-8, in UTF-16 with a byte-order mark, or in Windows-1252. It SHALL check where a symlink points. It SHALL fail when a path does not exist or cannot be opened, and SHALL name each binary file it did not check.

#### Scenario: Leak check reads files with unusual names and encodings
- **WHEN** a repo holds a leak in a file with an accented name and another in a UTF-16 file
- **THEN** the leak check fails and names both files

#### Scenario: Leak check fails on a path that does not exist
- **WHEN** the leak check is given a path that does not exist
- **THEN** the leak check fails

### Requirement: Private terms always apply

The leak check SHALL use the list in `LEAK_SCAN_TERMS`, or else the overlay's list, or else the user's own list, from any shell. The overlay is the folder in `DOTFILES_OVERLAY_DIR`, or else the default one, so a folder set only in `local.env` or `local.ps1` needs a shell that loaded the dotfiles. It SHALL fail when `LEAK_SCAN_TERMS` names a missing file. It SHALL also check file names, and SHALL NOT print a private term that is part of a path.

#### Scenario: Private terms apply outside a dotfiles shell
- **WHEN** the default overlay lists a private term and the shell has not loaded the dotfiles
- **THEN** a file that holds the term fails the leak check

#### Scenario: Private term in a file name is caught without being printed
- **WHEN** a file's name holds a private term
- **THEN** the leak check fails
- **AND** the private term is not in its output
