# Tasks

## 1. Safe installs (test first)

- [x] 1.1 Write failing tests for repeated edits and reinstalls in Bash and PowerShell
- [x] 1.2 Keep every edited config; skip backups of versions already in git history

## 2. Update and diagnostics (test first)

- [x] 2.1 Write failing tests for update, refusal cases, and commits behind
- [x] 2.2 Add `dotfiles-update`, `Update-Dotfiles`, and the `dupdate` aliases
- [x] 2.3 Report commits behind in `dotfiles-doctor` and `Get-DotfilesStatus`

## 3. Windows tools (test first)

- [x] 3.1 Write failing tests for the corrupt archive and matching version pins
- [x] 3.2 Add `Install-DotfilesMise` and `install.ps1 -InstallMise`
- [x] 3.3 Install pinned tools from `--install-mise` and `-InstallMise`
- [x] 3.4 Install the real pinned mise and tools on a clean Windows home in CI

## 4. Docs

- [x] 4.1 Update the README, feature catalog, getting-started guide, and bootstrap skill

## Workflow follow-up

- [ ] Archive this change after the PR merges
