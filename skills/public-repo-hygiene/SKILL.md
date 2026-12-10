---
name: "public-repo-hygiene"
description: "Scan staged diffs, tracked files, skills, workflows, and git authorship for leaked paths, confidential terms, non-noreply emails, and secrets before pushing."
---

# Public Repo Hygiene

Use this skill before committing or pushing to any public repository (`brandon-fox/*`, `First-ADE/*`, `vindicta-platform/*`).

## Rules
- Never bypass hooks with `--no-verify`.
- Keep machine paths, private usernames, employer terms, and corporate domains out of tracked files and commit messages (store private terms in `~/.config/leak-scan/terms.txt` or `<overlay>/leak-scan/terms.txt`).
- Never push directly from `DOTFILES_PROFILE=work` (or an attached corporate overlay) to personal public GitHub remotes; verify sanitized changes through `dotfiles-cleanroom` in a personal clean room.

## Steps

1. **Run the offline leak and clean-room audits**:
   ```bash
   dotfiles-leak-check
   dotfiles-cleanroom audit
   ```
   Optionally supply a local private regex denylist at `~/.config/dotfiles/leak-denylist.regex` and literal terms at `~/.config/leak-scan/terms.txt`.

2. **Check git authorship and First-ADE axioms**:
   ```bash
   sh scripts/check_authors.sh
   python3 scripts/check_axioms.py
   ```
   Verify `git config user.email` and commit history use `32090240+brandon-fox@users.noreply.github.com` and every workflow action in `.github/workflows/` is pinned to a 40-character commit SHA.

3. **Validate skills and line endings**:
   ```bash
   python3 scripts/check_skills.py --strict
   python3 scripts/check_lf.py
   ```

4. **Remediate before committing**:
   - Replace hardcoded home paths with `$HOME`, `${XDG_CONFIG_HOME}`, or neutral placeholders (`<user>`, `<host>`).
   - Move corporate registries, internal hosts, and work context into a private overlay (`dotfiles-overlay`) or `~/.config/dotfiles/`.

## Verification
- Run `mise run pre-push` and confirm all hooks, axioms, strict skill checks, ruff, pytest, and behave suites pass with exit code `0`.
