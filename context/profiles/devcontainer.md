## Profile: Devcontainer (`DOTFILES_PROFILE=devcontainer`)

Defaults for ephemeral devcontainers, Codespaces, and sandboxed Linux containers:

- **Follow the mounted workspace**: Respect the attached repository's `AGENTS.md`, `CONTRIBUTING.md`, `.pre-commit-config.yaml`, and git authorship rules (use the personal noreply address in personal repos, or workspace identity in corporate devcontainers).
- **Ephemeral user-space state**: Install tools strictly into `~/.local/bin`, `~/.cache`, and `${XDG_CONFIG_HOME}` without requiring `sudo` or permanent system mutations.
- **Keep toolchains light**: Rely on `MISE_ENV=devcontainer` lightweight CLI utilities unless the repository defines its own `mise.toml` or devcontainer feature.
