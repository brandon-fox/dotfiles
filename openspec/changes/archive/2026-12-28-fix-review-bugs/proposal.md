# Proposal

## Why

A review of `main` on 2026-12-26 reproduced four bugs. They should be fixed before 0.3.0 reaches the work Mac, which can't send a fix back. SonarCloud also fails on `main` over an option that only tests use, and the release workflow refuses a commit with a failed check.

## What Changes

- **Lost text on Windows.** `install.ps1` and the PowerShell agent sync stop when a dotfiles block has no end marker. Today they delete everything after it, with no backup.
- **Older git.** Conflicts use `diff3` instead of `zdiff3`. Git before 2.35 rejects `zdiff3` and then refuses commands such as `git checkout`, but the work install accepts git 2.32.
- **Work profile set in `local.env`.** `install.sh` reads it there too. Today it does a personal install, with no push refusal, while the shell runs as `work`.
- **Overlay.** Attaching the default overlay path keeps the overlay working. Today it becomes a link to itself, or the command fails.
- **Leak check.** The `--denylist` option goes away. The list at `~/.config/dotfiles/leak-denylist.regex` still applies.
- `SECURITY.md` says that the newest release is supported too.

## Impact

- `diff3` shows a few more lines in a conflict, because it repeats lines both sides changed the same way.
- `install.sh` reads only a plain, unindented `DOTFILES_PROFILE=` line from `local.env`, because a preview must not run your files. `--profile` still wins.
- Out of scope: requiring the real Mac install test for a release.
- Kill criteria (Brandon judges): if SonarCloud still fails on the PR, bring `--denylist` back and dismiss the finding there instead.
