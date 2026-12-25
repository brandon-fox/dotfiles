## Profile: Work (`DOTFILES_PROFILE=work`)

Strict isolation and precedence rules apply on corporate or confidential workstations:

- **Corporate precedence**: Inside any corporate repository, local `AGENTS.md` / `CLAUDE.md` / `GEMINI.md`, corporate engineering standards, and your corporate git identity override personal defaults. Do not rewrite corporate repo commits to personal GitHub noreply addresses.
- **No direct pushes to personal public remotes**: Direct pushes from `work` profiles (or with an attached corporate overlay) to personal public GitHub remotes (`github.com/brandon-fox/*`, `First-ADE/*`, `vindicta-platform/*`) are blocked by `pre-push`.
- **Zero confidential leakage**: Never copy proprietary code, internal hostnames (`.corp`, `.internal`), credentials, or employer terms into public contexts or patches. Nothing made on a work machine is contributed back to personal repos.
- **Corporate TLS & proxies**: Rely on `DOTFILES_CA_BUNDLE` (from `~/.config/dotfiles/certs/corp-ca-bundle.pem` or `${DOTFILES_OVERLAY_DIR}/certs/ca-bundle.pem`) and `NO_PROXY` localhost exclusions rather than disabling TLS verification.
