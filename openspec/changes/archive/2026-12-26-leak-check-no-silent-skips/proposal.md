# Proposal

## Why

`dotfiles-leak-check` can pass without having read everything it was given. It skips a file, with no message, when the name has non-English characters, when the text is not UTF-8 (Windows PowerShell 5.1 writes UTF-16), or when the path does not exist. It loses the first private term when the list starts with a byte-order mark, and finds the overlay's terms only from a shell that loaded these dotfiles. A pass has to mean that the files were checked.

## What Changes

- Read UTF-8, UTF-16 with a byte-order mark, and Windows-1252 text, in scanned files and in the private lists.
- Read git's file list in the form that keeps unusual names intact, and check where a symlink points.
- Fail when a path, or the list named by `LEAK_SCAN_TERMS`, does not exist.
- Find the private terms in the same places the shell looks: the overlay first, then the user's own list.
- Check file names for private terms, and mask those terms in the output.
- Say when a binary file was not checked. That alone does not fail the check.

## Impact

- A script that passes a missing path now fails. The pre-commit hook only passes files that exist.
- An overlay folder set only in `local.env` or `local.ps1` is still found only from a dotfiles shell.
- Kill criteria (Brandon judges): if the binary note or the name check gets in the way more than it helps over a month, drop that part.
