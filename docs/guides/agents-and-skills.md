# Guide: Global Agent Context & Portable Skills

`brandon-fox/dotfiles` maintains one canonical agent directory at `${XDG_CONFIG_HOME}/agents/` (`~/.config/agents/AGENTS.md` and `~/.config/agents/skills/`) across every supported OS, with optional non-destructive syncing into local AI coding harnesses.

## 1. Context Layering & Precedence

Running `install.sh`, `install.ps1`, `dotfiles-agents sync` (`mise run sync-agents`), or `Sync-DotfilesAgents` composes `AGENTS.md` in strict order:

1. **[context/base.md](../../context/base.md)**: Universal engineering standards (spec-first BDD/ADRs, Python `uv`/`ruff`/`mypy`/`pytest`/`behave`, POSIX portability, PowerShell 5.1/7+ parity, conventional noreply signed commits, zero `--no-verify` or TLS bypasses).
2. **Profile layer (`context/profiles/<profile>.md`)**:
   - [personal.md](../../context/profiles/personal.md): Full public OSS workflow, strict leak hygiene, First-ADE axioms.
   - [work.md](../../context/profiles/work.md): Repository-local corporate `AGENTS.md`, git identity, registries, and security policy take strict precedence; outbound pushes to personal public remotes remain blocked.
   - [devcontainer.md](../../context/profiles/devcontainer.md): Container workspace assumptions and zero-sudo expectations.
3. **Private overlay layer (`${DOTFILES_OVERLAY_DIR}/context.md`)**: Organization-specific conventions kept outside git.
4. **Machine-local layer (`${XDG_CONFIG_HOME}/dotfiles/context.local.md`)**: Ephemeral workstation notes (see [context.local.md.example](../../templates/context.local.md.example)).

## 2. Opt-In Harness Sync (Non-Destructive)

Default installs populate **only** `~/.config/agents/` so corporate- or IDE-managed tool directories remain untouched. Explicitly opt in (or back out) any combination of `claude`, `gemini`, and `codex`:

```bash
# Enable specific harnesses during or after install (persisted to ~/.config/dotfiles/agents)
dotfiles-agents sync --agents claude,gemini,codex
dotfiles-agents status --json

# Clear opt-in harnesses later without deleting ~/.config/agents/
dotfiles-agents sync --agents none
```

```powershell
# PowerShell equivalent (alias: dagents)
Sync-DotfilesAgents -Agents claude,gemini,codex -AsJson
Sync-DotfilesAgents -Agents none
```

Non-destructive guarantees ([scripts/sync_agents.py](../../scripts/sync_agents.py)):
- Markdown instructions (`AGENTS.md`, `~/.claude/CLAUDE.md`, `~/.gemini/GEMINI.md`, `~/.codex/AGENTS.md`) are injected exclusively between `<!-- >>> brandon-fox/dotfiles >>> -->` and `<!-- <<< brandon-fox/dotfiles <<< -->` markers so existing host rules survive intact.
- `~/.gemini/config/skills.json` preserves pre-existing `entries` while ensuring `~/.config/agents/skills` is registered.
- Skill directories record managed skill names in `.dotfiles-managed.json` so stale dotfiles skills clean up cleanly while unmanaged host or corporate skills inside `~/.claude/skills/` are never deleted.

## 3. Portable 7-Skill Suite ([skills/](../../skills))

| Skill | When to Invoke | Key References / Checks |
| --- | --- | --- |
| **[grill-me](../../skills/grill-me/SKILL.md)** | Ambiguous features, scope tradeoffs, or architecture choices before writing specs or code | Dependency-ordered, one-question-at-a-time interview + [question-patterns.md](../../skills/grill-me/references/question-patterns.md) |
| **[spec-first-adr](../../skills/spec-first-adr/SKILL.md)** | New behaviors or architectural decisions | Gherkin `.feature` spec + ADR in `docs/adr/` + [templates.md](../../skills/spec-first-adr/references/templates.md) |
| **[mise-cross-platform](../../skills/mise-cross-platform/SKILL.md)** | `config/mise/config*.toml`, `tasks.toml`, PEP 723 `uv run --script` helpers | Minimal base `config.toml`, `config.<profile>.toml` layering, `--basetemp` Windows pytest isolation |
| **[clean-room-contribute](../../skills/clean-room-contribute/SKILL.md)** | Contributing safely across personal and confidential corporate environments | `dotfiles-cleanroom test`, `export-patch`, `audit`, `work_push_guard` |
| **[dotfiles-bootstrap](../../skills/dotfiles-bootstrap/SKILL.md)** | Fresh laptop, VM, devcontainer, or Windows PowerShell onboarding | `install.sh`, `install.ps1`, `dotfiles-verify`, `Test-DotfilesSetup` |
| **[corp-tls-proxy-debug](../../skills/corp-tls-proxy-debug/SKILL.md)** | TLS intercept failures, `uv`/`pip`/`git`/`node` CA issues behind corporate proxies | `certs/ca-bundle.pem`, `NO_PROXY`, `proxy_status`, `dotfiles-doctor --strict` |
| **[public-repo-hygiene](../../skills/public-repo-hygiene/SKILL.md)** | Pre-commit, pre-push, noreply signed commit, and First-ADE hygiene audits | `check_leaks.py`, `check_skills.py --strict`, `check_axioms.py`, `mise run pre-push` |

## 4. Authoring Custom or Private Skills

1. For confidential corporate workflows, create `<overlay>/skills/<skill-name>/SKILL.md` inside your private overlay—or list any external skills folder (supports `~/...`, `${HOME}/...`, `$HOME/...`, comments, and blank lines) inside `~/.config/dotfiles/skills.conf`.
2. For public repository skills under `skills/<skill-name>/SKILL.md`, include strict YAML frontmatter (`name` matching folder name, concise single-line `description`), keep all Markdown links relative and valid, and validate before committing:

```bash
dotfiles-skills list
dotfiles-skills check --strict
dotfiles-skills sync
```
