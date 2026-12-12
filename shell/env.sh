# shellcheck shell=bash
# Core cross-platform environment setup (bash and zsh compatible).

export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-${HOME}/.config}"
export XDG_DATA_HOME="${XDG_DATA_HOME:-${HOME}/.local/share}"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-${HOME}/.cache}"
export XDG_STATE_HOME="${XDG_STATE_HOME:-${HOME}/.local/state}"

if [ -z "${DOTFILES_DIR:-}" ]; then
  if [ -n "${BASH_VERSION:-}" ]; then
    _dotfiles_src="${BASH_SOURCE[0]}"
  elif [ -n "${ZSH_VERSION:-}" ]; then
    # shellcheck disable=SC2296
    _dotfiles_src="${(%):-%x}"
  else
    _dotfiles_src="$0"
  fi
  DOTFILES_DIR="$(cd "$(dirname "$_dotfiles_src")/.." && pwd)"
  unset _dotfiles_src
fi
export DOTFILES_DIR

dotfiles_path_prepend() {
  _dir="$1"
  [ -n "$_dir" ] || return 0
  [ -d "$_dir" ] || return 0
  case ":${PATH}:" in
    *":${_dir}:"*) ;;
    *) export PATH="${_dir}:${PATH}" ;;
  esac
  unset _dir
}

_dotfiles_detect_os() {
  if [ -n "${REMOTE_CONTAINERS:-}" ] || [ -n "${CODESPACES:-}" ] || [ -n "${DEVCONTAINER:-}" ] || [ -f "/.dockerenv" ]; then
    printf 'devcontainer\n'
    return 0
  fi
  if [ -n "${WSL_DISTRO_NAME:-}" ] || { [ -r /proc/version ] && grep -qi 'microsoft' /proc/version 2>/dev/null; }; then
    printf 'wsl\n'
    return 0
  fi
  if [ -n "${MSYSTEM:-}" ]; then
    printf 'gitbash\n'
    return 0
  fi
  case "$(uname -s 2>/dev/null || printf 'unknown')" in
    Darwin) printf 'macos\n' ;;
    MINGW*|MSYS*|CYGWIN*) printf 'gitbash\n' ;;
    Linux) printf 'linux\n' ;;
    *) printf 'unknown\n' ;;
  esac
}

export DOTFILES_OS="${DOTFILES_OS:-$(_dotfiles_detect_os)}"
unset -f _dotfiles_detect_os

# Resolve profile: env var -> ~/.config/dotfiles/profile -> auto
_dotfiles_profile_file="${XDG_CONFIG_HOME}/dotfiles/profile"
if [ -z "${DOTFILES_PROFILE:-}" ]; then
  if [ -r "$_dotfiles_profile_file" ]; then
    DOTFILES_PROFILE="$(tr -d '[:space:]' < "$_dotfiles_profile_file")"
  elif [ "$DOTFILES_OS" = "devcontainer" ]; then
    DOTFILES_PROFILE="devcontainer"
  else
    DOTFILES_PROFILE="personal"
  fi
fi
export DOTFILES_PROFILE
unset _dotfiles_profile_file

if [ -r "${DOTFILES_DIR}/profiles/${DOTFILES_PROFILE}.env" ]; then
  # shellcheck source=/dev/null
  . "${DOTFILES_DIR}/profiles/${DOTFILES_PROFILE}.env"
fi

# Local machine overrides (gitignored / outside repo)
_dotfiles_local_env="${XDG_CONFIG_HOME}/dotfiles/local.env"
_dotfiles_prev_profile="${DOTFILES_PROFILE}"
if [ -r "$_dotfiles_local_env" ]; then
  # shellcheck source=/dev/null
  . "$_dotfiles_local_env"
fi
if [ "${DOTFILES_PROFILE}" != "${_dotfiles_prev_profile}" ] && [ -r "${DOTFILES_DIR}/profiles/${DOTFILES_PROFILE}.env" ]; then
  # shellcheck source=/dev/null
  . "${DOTFILES_DIR}/profiles/${DOTFILES_PROFILE}.env"
  # Re-apply local.env so explicit local overrides still win over profile defaults
  if [ -r "$_dotfiles_local_env" ]; then
    # shellcheck source=/dev/null
    . "$_dotfiles_local_env"
  fi
fi
unset _dotfiles_local_env _dotfiles_prev_profile

# Optional prompt profile tag (opt-in via DOTFILES_PROMPT_PROFILE=1 for multi-profile hosts)
case "${DOTFILES_PROMPT_PROFILE:-}" in
  1|true|yes|on) export DOTFILES_PROMPT_TAG="${DOTFILES_PROFILE}" ;;
  *) unset DOTFILES_PROMPT_TAG ;;
esac

# Resolve private overlay directory (optional, optional leak-scan terms, outside public repo)
export DOTFILES_OVERLAY_DIR="${DOTFILES_OVERLAY_DIR:-${XDG_CONFIG_HOME}/dotfiles/overlay}"
if [ -r "${DOTFILES_OVERLAY_DIR}/env.sh" ]; then
  # shellcheck source=/dev/null
  . "${DOTFILES_OVERLAY_DIR}/env.sh"
fi

if [ -z "${LEAK_SCAN_TERMS:-}" ]; then
  if [ -r "${DOTFILES_OVERLAY_DIR}/leak-scan/terms.txt" ]; then
    export LEAK_SCAN_TERMS="${DOTFILES_OVERLAY_DIR}/leak-scan/terms.txt"
  elif [ -r "${XDG_CONFIG_HOME}/leak-scan/terms.txt" ]; then
    export LEAK_SCAN_TERMS="${XDG_CONFIG_HOME}/leak-scan/terms.txt"
  fi
fi

# User-space tool & dotfiles helper bins
dotfiles_path_prepend "${DOTFILES_DIR}/bin"
dotfiles_path_prepend "${HOME}/.local/bin"
