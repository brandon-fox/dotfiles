#!/usr/bin/env bash
# Install the work profile with real downloads into empty homes. Run by .github/workflows/real-install.yml.
# Set MITM_ARGS to pass extra options to the test proxy, such as an upstream proxy.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MITMPROXY_VERSION="12.3.2"
PORT="${MITM_PORT:-18080}"
WORK="$(mktemp -d)"
proxy_pid=""
trap '[ -z "$proxy_pid" ] || kill "$proxy_pid" 2>/dev/null || true; rm -rf "$WORK"' EXIT

fail() {
  printf 'FAIL: %s\n' "$1" >&2
  exit 1
}

# A locked-down machine: no Homebrew, no working Python, and sudo only leaves a trace
mkdir -p "${WORK}/bin"
for name in python python3 brew; do
  printf '#!/bin/sh\nexit 1\n' > "${WORK}/bin/${name}"
done
printf '#!/bin/sh\necho "$*" >> "%s/sudo.log"\nexit 1\n' "$WORK" > "${WORK}/bin/sudo"
chmod +x "${WORK}/bin/"*

in_home() {
  # Run a command in home $1 with none of this machine's settings. Further NAME=value pairs come first.
  local home="$1"
  shift
  mkdir -p "${WORK}/${home}"
  (cd "${WORK}/${home}" && env -i HOME="${WORK}/${home}" PATH="${WORK}/bin:/usr/bin:/bin:/usr/sbin:/sbin" \
    TERM=dumb GITHUB_TOKEN="${GITHUB_TOKEN:-}" "$@")
}

check_tools() {
  local home="$1" tool
  shift
  for tool in uv pre-commit python ruff; do
    in_home "$home" "$@" MISE_ENV=work "${WORK}/${home}/.local/bin/mise" exec -- "$tool" --version ||
      fail "${tool} did not start in ${home}"
  done
  [ ! -e "${WORK}/sudo.log" ] || fail "sudo was called: $(cat "${WORK}/sudo.log")"
}

printf '\n== Tools install on a new machine\n'
in_home plain ${HTTPS_PROXY:+"HTTPS_PROXY=$HTTPS_PROXY"} ${SSL_CERT_FILE:+"SSL_CERT_FILE=$SSL_CERT_FILE"} \
  "${REPO}/install.sh" --profile work --install-mise --yes
check_tools plain

# A proxy that opens every download and signs it again, as company networks do
mitm=(uvx --no-build --python 3.13 --from "mitmproxy==${MITMPROXY_VERSION}" mitmdump)
"${mitm[@]}" --version  # The first start on a Mac can be slow, so keep it apart from the wait below
# shellcheck disable=SC2086
PYTHONFAULTHANDLER=1 "${mitm[@]}" --listen-host 127.0.0.1 --listen-port "$PORT" \
  --set confdir="${WORK}/mitm" ${MITM_ARGS:-} > "${WORK}/proxy.log" 2>&1 &
proxy_pid=$!
for _ in $(seq 120); do
  ! grep -q "listening at" "${WORK}/proxy.log" || break
  kill -0 "$proxy_pid" 2>/dev/null || break
  sleep 1
done
if ! grep -q "listening at" "${WORK}/proxy.log"; then
  pkill -ABRT -f "listen-port ${PORT}" || true  # makes Python print where it is stuck
  sleep 2
  cat "${WORK}/proxy.log"
  fail "the test proxy did not start"
fi
proxy="http://127.0.0.1:${PORT}"

printf '\n== An unknown certificate is refused\n'
if in_home refused HTTPS_PROXY="$proxy" "${REPO}/install.sh" --profile work --install-mise --yes \
  > "${WORK}/refused.log" 2>&1; then
  fail "the install accepted an unknown certificate"
fi
grep -qi certificate "${WORK}/refused.log" || { cat "${WORK}/refused.log"; fail "no certificate error"; }
[ ! -e "${WORK}/refused/.local/bin/mise" ] || fail "mise was installed over an unknown certificate"

printf '\n== Downloads work behind a company certificate\n'
mkdir -p "${WORK}/overlay/certs"
cp "${WORK}/mitm/mitmproxy-ca-cert.pem" "${WORK}/overlay/certs/ca-bundle.pem"
in_home company HTTPS_PROXY="$proxy" \
  "${REPO}/install.sh" --profile work --overlay "${WORK}/overlay" --install-mise --yes
check_tools company
for host in github.com pypi.org; do
  grep -q "$host" "${WORK}/proxy.log" || fail "nothing from ${host} went through the proxy"
done
printf '\nAll checks passed.\n'
