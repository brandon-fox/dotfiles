---
name: "public-repo-hygiene"
description: "Scan staged diffs, tracked files, and git authorship for leaked local paths, usernames, personal emails, and secrets before pushing to a public repository."
---

# Public Repo Hygiene

Use this skill before committing or pushing to any public repository.

## Scan Targets
- Staged diff and all tracked files (`scripts/check_leaks.py` / `dotfiles-leak-check`)
- Local `git config user.email` and repository commit history (`scripts/check_authors.sh`)
- Workflow files under `.github/workflows/` (ensure third-party actions are pinned to 40-character commit SHAs)

## Steps

1. **Run the leak scanner**:
   ```bash
   dotfiles-leak-check
   ```
   Optionally supply a local private denylist at `~/.config/dotfiles/leak-denylist.regex` containing machine names, usernames, or employer terms that must never enter public commits.

2. **Check git authorship**:
   ```bash
   sh scripts/check_authors.sh
   ```
   Verify `user.email` is a GitHub noreply address rather than a personal or corporate email.

3. **Remediate before committing**:
   - Replace hardcoded home paths with `$HOME`, `${XDG_CONFIG_HOME}`, or neutral placeholders (`<user>`, `<host>`).
   - Move corporate registries, internal hosts, and work git emails into a private overlay (`dotfiles-overlay`) or `~/.config/dotfiles/local.*`.
   - Re-run `dotfiles-leak-check` after edits until it exits `0`.
