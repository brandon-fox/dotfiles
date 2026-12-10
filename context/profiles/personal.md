## Profile: Personal (`DOTFILES_PROFILE=personal`)

These defaults govern personal open-source projects (including `brandon-fox/*`, `First-ADE/*`, and `vindicta-platform/*`):

- **Git identity & attribution**: Commit as `32090240+brandon-fox@users.noreply.github.com` (`noreply-author` gate), sign commits (SSH or GitHub-verified API signing), add DCO sign-off (`git commit -s`), and preserve `Co-Authored-By:` trailers when AI tools assist.
- **First-ADE compliance**: Maintain MIT `LICENSE` (`Copyright (c) <year> Brandon Fox`), `README.md` with `# <title>`, `> **Status:** ...` within lines 2–11, `## Independence` disclaimer, `.mailmap`, and pre-push gates (`leak-scan` and `noreply-author`).
- **Public repo hygiene**: Never commit local home paths (`/home/<user>`, `/Users/<user>`, `C:\Users\<user>`), private emails, secrets, employer names, or unpinned GitHub Actions. Run `dotfiles-leak-check` and `dotfiles-cleanroom` before opening PRs.
- **Personal-agent contribution boundary**: Only `brandon-fox` and allowlisted personal agents may submit PRs to personal repositories.
