# shellcheck shell=bash
# Portable cross-platform shell helper functions.

mkcd() {
  [ -n "${1:-}" ] || { printf 'usage: mkcd <dir>\n' >&2; return 1; }
  mkdir -p "$1" && cd "$1" || return 1
}

up() {
  _count="${1:-1}"
  _i=0
  _target=""
  while [ "$_i" -lt "$_count" ]; do
    _target="${_target}../"
    _i=$((_i + 1))
  done
  cd "${_target:-.}" || return 1
  unset _count _i _target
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

dotenv_load() {
  _env_file="${1:-.env}"
  if [ ! -r "$_env_file" ]; then
    printf 'dotenv_load: file not readable: %s\n' "$_env_file" >&2
    unset _env_file
    return 1
  fi
  while IFS= read -r _line || [ -n "$_line" ]; do
    case "$_line" in
      ''|'#'*) continue ;;
    esac
    _line="${_line#export }"
    case "$_line" in
      *=*)
        _key="${_line%%=*}"
        _val="${_line#*=}"
        _key="$(printf '%s' "$_key" | tr -d '[:space:]')"
        # Strip matching surrounding single or double quotes
        case "$_val" in
          \"*\") _val="${_val#\"}"; _val="${_val%\"}" ;;
          \'*\') _val="${_val#\'}"; _val="${_val%\'}" ;;
        esac
        export "${_key}=${_val}"
        ;;
    esac
  done < "$_env_file"
  unset _env_file _line _key _val
}
