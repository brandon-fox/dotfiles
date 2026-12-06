#!/usr/bin/env bash
set -euo pipefail

DOTFILES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-${HOME}/.config}"

PROFILE=""
OVERLAY=""
INSTALL_MISE=0
DRY_RUN=0
ASSUME_YES=0

usage() {
  cat <<'EOF'
Usage: install.sh [options]

Options:
  --profile <personal|work|devcontainer>  Set dotfiles profile
  --overlay <dir>                         Attach private overlay directory
  --install-mise                          Install mise into ~/.local/bin (user-space)
  --skip-mise                             Skip mise installation (default)
  --dry-run                               Print actions without modifying files
  --yes                                   Non-interactive mode
  -h, --help                              Show this help
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --profile)
      PROFILE="${2:-}"
      [ -n "$PROFILE" ] || { printf 'Missing value for --profile\n' >&2; exit 2; }
      shift 2
      ;;
    --overlay)
      OVERLAY="${2:-}"
      [ -n "$OVERLAY" ] || { printf 'Missing value for --overlay\n' >&2; exit 2; }
      shift 2
      ;;
    --install-mise)
      INSTALL_MISE=1
      shift
      ;;
    --skip-mise)
      INSTALL_MISE=0
      shift
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --yes|-y)
      ASSUME_YES=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      printf 'Unknown option: %s\n' "$1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

# Auto-detect non-interactive or devcontainer environment
if [ ! -t 0 ]; then
  ASSUME_YES=1
fi
: "${ASSUME_YES}"

detect_default_profile() {
  if [ -n "${REMOTE_CONTAINERS:-}" ] || [ -n "${CODESPACES:-}" ] || [ -n "${DEVCONTAINER:-}" ] || [ -f "/.dockerenv" ]; then
    printf 'devcontainer\n'
  else
    printf 'personal\n'
  fi
}

if [ -z "$PROFILE" ] && [ ! -r "${XDG_CONFIG_HOME}/dotfiles/profile" ]; then
  PROFILE="$(detect_default_profile)"
fi

if [ -n "$PROFILE" ]; then
  case "$PROFILE" in
    personal|work|devcontainer) ;;
    *)
      printf 'Invalid profile "%s" (expected personal, work, or devcontainer)\n' "$PROFILE" >&2
      exit 2
      ;;
  esac
fi

run_cmd() {
  if [ "$DRY_RUN" -eq 1 ]; then
    printf '[dry-run] %s\n' "$*"
  else
    "$@"
  fi
}

install_config_file() {
  src="$1"
  dest="$2"
  dest_dir="$(dirname "$dest")"

  if [ "$DRY_RUN" -eq 1 ]; then
    printf '[dry-run] install %s -> %s\n' "$src" "$dest"
    return 0
  fi

  mkdir -p "$dest_dir"

  # Already linked to exact source
  if [ -L "$dest" ] && [ "$(readlink "$dest" 2>/dev/null || true)" = "$src" ]; then
    return 0
  fi

  # Already identical regular file
  if [ -f "$dest" ] && [ ! -L "$dest" ] && cmp -s "$src" "$dest"; then
    return 0
  fi

  # Backup pre-existing unmanaged file once
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    if [ ! -e "${dest}.bak" ]; then
      mv "$dest" "${dest}.bak"
    else
      rm -rf "$dest"
    fi
  fi

  if [ -n "${MSYSTEM:-}" ] || ! ln -s "$src" "$dest" 2>/dev/null; then
    cp "$src" "$dest"
  fi
}

upsert_managed_block() {
  target_file="$1"
  source_line="$2"
  begin_marker="# >>> brandon-fox/dotfiles >>>"
  end_marker="# <<< brandon-fox/dotfiles <<<"

  if [ "$DRY_RUN" -eq 1 ]; then
    printf '[dry-run] update managed block in %s\n' "$target_file"
    return 0
  fi

  mkdir -p "$(dirname "$target_file")"
  tmp_file="${target_file}.tmp.$$"

  if [ -f "$target_file" ]; then
    awk -v begin="$begin_marker" -v end="$end_marker" '
      $0 == begin { skip = 1; next }
      $0 == end { skip = 0; next }
      !skip { print }
    ' "$target_file" > "$tmp_file"
  else
    : > "$tmp_file"
  fi

  # Ensure trailing newline before appending managed block if file non-empty
  if [ -s "$tmp_file" ]; then
    printf '\n' >> "$tmp_file"
  fi

  {
    printf '%s\n' "$begin_marker"
    printf 'export DOTFILES_DIR="%s"\n' "$DOTFILES_DIR"
    printf '%s\n' "$source_line"
    printf '%s\n' "$end_marker"
  } >> "$tmp_file"

  mv "$tmp_file" "$target_file"
}

ensure_git_include() {
  gitconfig="${HOME}/.gitconfig"
  git_include="${DOTFILES_DIR}/config/git/config"

  if [ "$DRY_RUN" -eq 1 ]; then
    printf '[dry-run] ensure git [include] %s in %s\n' "$git_include" "$gitconfig"
    return 0
  fi

  if [ -f "$gitconfig" ] && grep -Fq "$git_include" "$gitconfig"; then
    return 0
  fi

  if [ -f "$gitconfig" ] && [ -s "$gitconfig" ]; then
    printf '\n' >> "$gitconfig"
  fi
  {
    printf '[include]\n'
    printf '\tpath = %s\n' "$git_include"
  } >> "$gitconfig"
}

# 1. Create base XDG directories
run_cmd mkdir -p "${XDG_CONFIG_HOME}/dotfiles" "${XDG_CONFIG_HOME}/mise" "${XDG_CONFIG_HOME}/git" "${HOME}/.local/bin"

# 2. Persist profile if specified or not yet set
if [ -n "$PROFILE" ]; then
  if [ "$DRY_RUN" -eq 1 ]; then
    printf '[dry-run] write profile "%s" -> %s/dotfiles/profile\n' "$PROFILE" "$XDG_CONFIG_HOME"
  else
    printf '%s\n' "$PROFILE" > "${XDG_CONFIG_HOME}/dotfiles/profile"
  fi
fi

# 3. Link or copy managed tool configs
for mise_cfg in "${DOTFILES_DIR}/config/mise"/config*.toml; do
  [ -f "$mise_cfg" ] || continue
  install_config_file "$mise_cfg" "${XDG_CONFIG_HOME}/mise/$(basename "$mise_cfg")"
done
install_config_file "${DOTFILES_DIR}/config/git/ignore" "${XDG_CONFIG_HOME}/git/ignore"
install_config_file "${DOTFILES_DIR}/config/starship/starship.toml" "${XDG_CONFIG_HOME}/starship.toml"

# 4. Inject managed pointer blocks into shell rc files
# shellcheck disable=SC2016
upsert_managed_block "${HOME}/.bashrc" '[ -r "${DOTFILES_DIR}/shell/bashrc" ] && . "${DOTFILES_DIR}/shell/bashrc"'
# shellcheck disable=SC2016
upsert_managed_block "${HOME}/.bash_profile" '[ -r "${DOTFILES_DIR}/shell/bash_profile" ] && . "${DOTFILES_DIR}/shell/bash_profile"'
# shellcheck disable=SC2016
upsert_managed_block "${HOME}/.zshrc" '[ -r "${DOTFILES_DIR}/shell/zshrc" ] && . "${DOTFILES_DIR}/shell/zshrc"'

# 5. Wire gitconfig include safely
ensure_git_include

# 6. Attach private overlay if requested
if [ -n "$OVERLAY" ]; then
  if [ "$DRY_RUN" -eq 1 ]; then
    printf '[dry-run] %s/bin/dotfiles-overlay attach %s\n' "$DOTFILES_DIR" "$OVERLAY"
  else
    env DOTFILES_DIR="$DOTFILES_DIR" XDG_CONFIG_HOME="$XDG_CONFIG_HOME" "${DOTFILES_DIR}/bin/dotfiles-overlay" attach "$OVERLAY"
  fi
fi

# 7. Optional user-space mise install
if [ "$INSTALL_MISE" -eq 1 ]; then
  if [ "$DRY_RUN" -eq 1 ]; then
    "${DOTFILES_DIR}/bin/dotfiles-mise-bootstrap" --dry-run
  else
    "${DOTFILES_DIR}/bin/dotfiles-mise-bootstrap"
  fi
fi

printf 'Dotfiles installed from %s\n' "$DOTFILES_DIR"
printf 'Next: start a new shell or run "%s/bin/dotfiles-doctor"\n' "$DOTFILES_DIR"
