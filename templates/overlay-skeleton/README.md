# Private Dotfiles Overlay

Store corporate or machine-sensitive customizations here (in a **private** repo or local folder), completely outside the public `dotfiles` repository.

## Structure
- `env.sh` — Corporate proxies, internal package index URLs, private env vars
- `aliases.sh` — Internal shell shortcuts
- `bashrc` / `zshrc` — Extra shell-specific hooks
- `profile.ps1` — PowerShell overrides for Windows workstations
- `gitconfig` — Work email, internal git URL rewrites, corporate CA path
- `mise.local.toml` — Internal tools or registries
- `certs/ca-bundle.pem` — Optional corporate CA bundle (auto-detected by `corp-tls.sh` and `corp-tls.ps1`)
- `context.md` — Private organization/machine agent context (merged into `~/.config/agents/AGENTS.md`)
- `skills/` — Private agent skills (`<skill-name>/SKILL.md`), auto-discovered by `dotfiles-agents` and `dotfiles-skills`
- `skills.conf` — Additional private skill directories to discover via `dotfiles-skills`
- `leak-scan/terms.txt` — Confidential terms blocked from ever reaching public repositories

## Attach
```bash
dotfiles-overlay attach /path/to/this/overlay
```
