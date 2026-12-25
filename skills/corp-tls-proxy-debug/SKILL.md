---
name: "corp-tls-proxy-debug"
description: "Diagnose and fix TLS/SSL certificate and proxy failures on corporate workstations without disabling TLS verification."
---

# Corporate TLS & Proxy Debugging

Use this skill when tools (`git`, `curl`, `uv`, `pip`, `node`, `mise`) fail behind a corporate proxy or TLS inspection appliance.

## Rules
- **Never** disable TLS verification (`GIT_SSL_NO_VERIFY`, `NODE_TLS_REJECT_UNAUTHORIZED=0`, `--insecure`, or `-k`) as a permanent fix.
- Keep corporate CA bundles, internal hostnames, and proxy URLs outside public repositories (in `~/.config/dotfiles/certs/` or a private overlay).
- Keep `localhost`, `127.0.0.1`, and `::1` in `NO_PROXY` / `no_proxy` so local servers and agent MCP transports do not traverse the proxy.

## Steps

1. **Run diagnostics**:
   ```bash
   dotfiles-doctor --json
   ```
   Check `ca_bundle`, `ca_status`, `proxy_active`, and `no_proxy_ok` (on Windows PowerShell, run `Get-DotfilesStatus` and `Get-ProxyStatus`).

2. **Verify the corporate root CA bundle**:
   - Export or concatenate your organization's root + intermediate PEM certificates to:
     `~/.config/dotfiles/certs/corp-ca-bundle.pem` (or `<overlay>/certs/ca-bundle.pem`). If the proxy leaves some sites alone, or you also work off the VPN, include the public roots too, because `curl`, `git` and `uv` then trust only this file.
   - Reload your shell so `shell/corp-tls.sh` (or `powershell/corp-tls.ps1`) exports `SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`, `NODE_EXTRA_CA_CERTS`, `GIT_SSL_CAINFO`, `PIP_CERT`, `AWS_CA_BUNDLE`, and `UV_SYSTEM_CERTS=true`.

3. **Verify `NO_PROXY` hygiene**:
   - Confirm `localhost,127.0.0.1,::1` and internal suffixes are present in `NO_PROXY` and `no_proxy`.

4. **Test end-to-end TLS connectivity**:
   ```bash
   curl -I https://pypi.org/simple/
   git ls-remote https://github.com/brandon-fox/dotfiles.git HEAD
   ```

## Verification
- Confirm `dotfiles-doctor --json` reports `"ca_status": "ok"`, `"no_proxy_ok": true`, and `"errors": 0`.
- Confirm `dotfiles-verify --json` exits `0` with no CA or proxy warnings under `--strict`.
