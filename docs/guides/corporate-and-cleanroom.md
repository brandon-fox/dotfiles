# Guide: Corporate Lockdowns & Overlays

This guide covers using `brandon-fox/dotfiles` safely inside restricted corporate environments while keeping internal hostnames, CA certificates, private skills, and confidential terminology strictly isolated from the public repository.

## 1. Locked-Down Workstation Setup (Zero Admin, No Public Mixups)

Start from the newest release and install in `work` mode with zero privileged steps:

```bash
git clone https://github.com/brandon-fox/dotfiles.git ~/.dotfiles && cd ~/.dotfiles
git switch --detach "$(git tag -l 'v*' --sort=-v:refname | grep -Em1 '^v[0-9]+\.[0-9]+\.[0-9]+$')" \
  && ./install.sh --profile work --skip-mise
```

`dupdate` then moves this machine from release to release and never to unreleased changes on `main`. Without a newer release it only installs the current one again. It changes nothing if a release was altered after this machine fetched it, or if the clone has local commits or edits. To publish one, see "Publish a release" below.

```powershell
.\install.ps1 -ProfileName work
```

Preview with `--dry-run` first. `./install.sh --uninstall` puts the original files back.

Under `--profile work`:
- On Linux and macOS, existing settings win. Git options set in `~/.gitconfig` or system-wide keep their values, an existing GPG key keeps signing, and an existing mise, starship or git ignore file is kept instead of being replaced. The installer names each file it keeps. System-wide git values are copied at install time, so run `dupdate` or the installer again after your company changes them. Needs git 2.32 or newer. Your overlay and `~/.config/git/config.local` still win over all of these.
- A skill folder with the same name as one of these skills is kept in every profile.
- `DOTFILES_NO_SUDO=1`, `DOTFILES_PROFILE=work`, and `MISE_ENV=work` are exported automatically.
- `UV_SYSTEM_CERTS=true` enables OS certificate trust stores.
- Base [config/mise/config.toml](../../config/mise/config.toml) + [config/mise/config.work.toml](../../config/mise/config.work.toml) install only minimal CLI/Python tooling (`uv`, `pipx:pre-commit`, `python`, `ruff`), leaving heavy or blocked tools absent unless added to `mise.local.toml`.
- Git on Linux and macOS refuses pushes to the usual HTTPS and SSH addresses of `github.com/brandon-fox/*`, `First-ADE/*`, and `vindicta-platform/*`, from any clone and without hooks or Python. Fetching still works. This stops accidents: a separate push URL, a user name in the URL, an SSH host alias, or different capitals get past it. Shorthands from `url.*.insteadOf` are covered if they existed when you last ran the installer.
- `work_push_guard` in [scripts/pre_push.py](../../scripts/pre_push.py) repeats that check where the pre-push hook is installed.

## 2. Create and Attach an External Private Overlay

Store organization-specific environment scripts, TLS CA certificates, internal skill runbooks, and leak-scan terms in a private repo outside `dotfiles`:

```bash
dotfiles-overlay init ~/src/corp-dotfiles-overlay
```

Populate only what your environment needs inside `~/src/corp-dotfiles-overlay/`:

| File | Purpose |
| --- | --- |
| `env.sh` / `profile.ps1` | Internal registries, Artifactory/PyPI URLs, or proxy vars (`HTTP_PROXY`, `HTTPS_PROXY`). |
| `certs/ca-bundle.pem` | Corporate TLS root/intermediate PEM bundle loaded automatically into standard CLI vars. |
| `gitconfig` | Work git `user.name` / work email / internal `url.<base>.insteadOf` rules. |
| `context.md` | Organization coding standards appended to `${XDG_CONFIG_HOME}/agents/AGENTS.md`. |
| `skills/<name>/SKILL.md` | Private internal runbook skills merged non-destructively into agent skill directories. |
| `leak-scan/terms.txt` | Confidential project names, internal host patterns, and tokens checked by `pre-push` and `dotfiles-leak-check`. |

Attach the overlay once and refresh agent context:

```bash
dotfiles-overlay attach ~/src/corp-dotfiles-overlay
dotfiles-agents sync
```

On Windows PowerShell:

```powershell
.\install.ps1 -ProfileName work -Overlay "$env:USERPROFILE\src\corp-dotfiles-overlay"
```

## 3. Corporate CA Certificates & Proxy Hygiene

When `certs/ca-bundle.pem` (or `DOTFILES_CA_BUNDLE` or `~/.config/dotfiles/certs/corp-ca-bundle.pem`) exists, [shell/corp-tls.sh](../../shell/corp-tls.sh) and [powershell/corp-tls.ps1](../../powershell/corp-tls.ps1) export nine CA environment variables without ever weakening TLS verification (`SSL_CERT_FILE`, `MISE_EXTRA_CA_CERTS`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`, `NODE_EXTRA_CA_CERTS`, `GIT_SSL_CAINFO`, `PIP_CERT`, `AWS_CA_BUNDLE`, `UV_SYSTEM_CERTS`), covering `mise`, `uv` and `pip` automatically. `install.sh` uses the same certificate for its own downloads. If the proxy leaves some sites alone, or you also work off the VPN, include the public roots too, because `curl`, `git` and `uv` then trust only this file. When `HTTP_PROXY` / `HTTPS_PROXY` is set, `localhost`, `127.0.0.1`, and `::1` are appended to `NO_PROXY` / `no_proxy` without duplicates.

Inspect or temporarily clear proxy variables using:

```bash
proxy_status
dotfiles-doctor --strict
# Temporarily disable proxy in current shell:
proxy_off
```

```powershell
Get-ProxyStatus
Get-DotfilesStatus
Clear-ProxyEnv
```

## 4. Work Machines Only Receive

A work machine installs and updates from this repo and never contributes back. Make changes on a personal machine, where CI tests the `work` profile with a private overlay and with no network or admin rights. See [ADR 0010](../adr/0010-governance-without-clean-rooms.md).

## Publish a release

1. Raise the version in `.claude-plugin/plugin.json`, `.antigravity-plugin/plugin.json`, `gemini-extension.json` and `CITATION.cff` together, and merge it.
2. Use that version at home for a few days.
3. On GitHub, open Actions, choose `release`, and press Run workflow on `main`. It publishes the newest commit on `main`, and only if that commit's tests passed.

Turn on immutable releases once in the repository settings, so a published version can never change ([ADR 0011](../adr/0011-work-updates-from-releases.md)).
