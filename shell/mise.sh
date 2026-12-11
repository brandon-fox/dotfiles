# shellcheck shell=bash
# Profile-aware mise activation with silent no-op fallback if mise is absent.

export MISE_ENV="${MISE_ENV:-${DOTFILES_PROFILE:-personal}}"

_dotfiles_mise_bin=""
if command -v mise >/dev/null 2>&1; then
  _dotfiles_mise_bin="$(command -v mise)"
elif [ -x "${HOME}/.local/bin/mise" ]; then
  _dotfiles_mise_bin="${HOME}/.local/bin/mise"
fi

if [ -n "${_dotfiles_mise_bin}" ]; then
  _dotfiles_shell="bash"
  if [ -n "${ZSH_VERSION:-}" ]; then
    _dotfiles_shell="zsh"
  fi

  case "$-" in
    *i*)
      eval "$("${_dotfiles_mise_bin}" activate "${_dotfiles_shell}" --quiet)"
      ;;
    *)
      _dotfiles_shims="${XDG_DATA_HOME:-${HOME}/.local/share}/mise/shims"
      if [ -d "${_dotfiles_shims}" ] && command -v dotfiles_path_prepend >/dev/null 2>&1; then
        dotfiles_path_prepend "${_dotfiles_shims}"
      fi
      unset _dotfiles_shims
      ;;
  esac
  unset _dotfiles_shell
fi
unset _dotfiles_mise_bin
