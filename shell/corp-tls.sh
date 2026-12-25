# shellcheck shell=bash
# Corporate TLS / CA bundle & proxy NO_PROXY hygiene (no-op on standard machines).

_dotfiles_resolve_ca_bundle() {
  if [ -n "${DOTFILES_CA_BUNDLE:-}" ] && [ -r "${DOTFILES_CA_BUNDLE}" ]; then
    printf '%s\n' "${DOTFILES_CA_BUNDLE}"
    return 0
  fi
  if [ -n "${DOTFILES_OVERLAY_DIR:-}" ] && [ -r "${DOTFILES_OVERLAY_DIR}/certs/ca-bundle.pem" ]; then
    printf '%s\n' "${DOTFILES_OVERLAY_DIR}/certs/ca-bundle.pem"
    return 0
  fi
  if [ -r "${XDG_CONFIG_HOME:-${HOME}/.config}/dotfiles/certs/corp-ca-bundle.pem" ]; then
    printf '%s\n' "${XDG_CONFIG_HOME:-${HOME}/.config}/dotfiles/certs/corp-ca-bundle.pem"
    return 0
  fi
  return 1
}

if _dotfiles_ca_path="$(_dotfiles_resolve_ca_bundle)"; then
  export DOTFILES_CA_BUNDLE="${_dotfiles_ca_path}"
  export SSL_CERT_FILE="${SSL_CERT_FILE:-${_dotfiles_ca_path}}"
  # mise reads SSL_CERT_FILE on Linux only
  export MISE_EXTRA_CA_CERTS="${MISE_EXTRA_CA_CERTS:-${_dotfiles_ca_path}}"
  export REQUESTS_CA_BUNDLE="${REQUESTS_CA_BUNDLE:-${_dotfiles_ca_path}}"
  export CURL_CA_BUNDLE="${CURL_CA_BUNDLE:-${_dotfiles_ca_path}}"
  export NODE_EXTRA_CA_CERTS="${NODE_EXTRA_CA_CERTS:-${_dotfiles_ca_path}}"
  export GIT_SSL_CAINFO="${GIT_SSL_CAINFO:-${_dotfiles_ca_path}}"
  export PIP_CERT="${PIP_CERT:-${_dotfiles_ca_path}}"
  export AWS_CA_BUNDLE="${AWS_CA_BUNDLE:-${_dotfiles_ca_path}}"
  export UV_SYSTEM_CERTS="${UV_SYSTEM_CERTS:-true}"
fi
unset _dotfiles_ca_path
unset -f _dotfiles_resolve_ca_bundle

_dotfiles_append_no_proxy() {
  _list="$1"
  _host="$2"
  case ",${_list}," in
    *",${_host},"*) printf '%s\n' "${_list}" ;;
    ",,") printf '%s\n' "${_host}" ;;
    *)
      if [ -z "${_list}" ]; then
        printf '%s\n' "${_host}"
      else
        printf '%s,%s\n' "${_list}" "${_host}"
      fi
      ;;
  esac
  unset _list _host
}

if [ -n "${HTTP_PROXY:-}${HTTPS_PROXY:-}${http_proxy:-}${https_proxy:-}" ]; then
  _np="${NO_PROXY:-${no_proxy:-}}"
  for _h in localhost 127.0.0.1 ::1; do
    _np="$(_dotfiles_append_no_proxy "${_np}" "${_h}")"
  done
  export NO_PROXY="${_np}"
  export no_proxy="${_np}"
  unset _np _h
fi
unset -f _dotfiles_append_no_proxy
