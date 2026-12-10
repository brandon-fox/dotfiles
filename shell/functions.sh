# shellcheck shell=bash
# Portable cross-platform shell helper functions.

mkcd() {
  [ -n "${1:-}" ] || { printf 'usage: mkcd <dir>\n' >&2; return 1; }
  mkdir -p "$1" && cd "$1" || return 1
}

pathlist() {
  printf '%s\n' "${PATH}" | tr ':' '\n'
}

proxy_status() {
  printf 'HTTP_PROXY=%s\n' "${HTTP_PROXY:-${http_proxy:-<unset>}}"
  printf 'HTTPS_PROXY=%s\n' "${HTTPS_PROXY:-${https_proxy:-<unset>}}"
  printf 'NO_PROXY=%s\n' "${NO_PROXY:-${no_proxy:-<unset>}}"
  printf 'DOTFILES_CA_BUNDLE=%s\n' "${DOTFILES_CA_BUNDLE:-<unset>}"
}

proxy_off() {
  unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
  printf 'Cleared proxy environment variables for current shell.\n'
}
