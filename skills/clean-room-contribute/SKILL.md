---
name: "clean-room-contribute"
description: "Verify dotfiles, skills, and sanitized patches inside hermetic personal and simulated confidential clean rooms before personal-agent commits or PRs."
---

# Clean-Room Verification & Personal-Agent Contributions

Use this skill when validating changes in a hermetic clean room (`dotfiles-cleanroom`), extracting sanitized improvements learned in confidential workspaces, or preparing a PR for a personal repository (`brandon-fox/*`, `First-ADE/*`).

## Rules
- **Never push directly from `work`**: When `DOTFILES_PROFILE=work` (or a corporate overlay is attached), `pre-push` blocks pushes to personal public GitHub remotes. Re-author and re-verify changes from a personal clean-room workspace.
- **No confidential provenance**: Strip all internal hostnames (`.corp`, `.internal`, `.intranet`, `.lan`), real user home paths, work emails, tokens, and `LEAK_SCAN_TERMS` entries before bringing ideas or patches into a personal workspace.
- **Personal-agent attribution & signing**: Commits to `brandon-fox/dotfiles` must use `32090240+brandon-fox@users.noreply.github.com`, DCO sign-off (`git commit -s`), signed commits (or GitHub-verified API signatures), and conventional commit subjects.

## Steps

1. **Confirm active profile is NOT `work`**:
   ```bash
   dotfiles-doctor --json
   ```
   Ensure `profile` is `personal` (or `devcontainer`) and no confidential overlay is attached when working on public repos.

2. **Audit proposed diffs or files for confidential leaks**:
   ```bash
   dotfiles-cleanroom audit <path-or-patch>
   # Or generate a scrubbed unified diff after checking:
   dotfiles-cleanroom export-patch --base origin/main --out /tmp/sanitized.patch
   ```
   Remediate any non-noreply email, local home path, internal domain, or `LEAK_SCAN_TERMS` match before proceeding.

3. **Run the hermetic clean-room test suite**:
   ```bash
   # Process clean room (scrubbed env, personal + simulated confidential corporate + axioms)
   dotfiles-cleanroom test --mode process --json

   # Network-isolated container clean room (requires Docker)
   dotfiles-cleanroom test --mode container --require-container --json
   ```

4. **Run full repo gates before pushing**:
   ```bash
   mise run pre-push
   ```

## Verification
- Confirm `dotfiles-cleanroom test` exits `0` with `ok: true` across `personal`, `confidential_work`, and `axioms_and_hygiene`.
- Confirm `git log -n 3 --show-signature` and `scripts/check_axioms.py` pass cleanly before opening or merging a PR.
