---
name: "corp-tls-proxy-debug"
description: "Diagnose and fix TLS/SSL certificate and proxy failures on corporate workstations without disabling TLS verification."
---

# Corporate TLS & Proxy Debugging

Use this skill when tools (`git`, `curl`, `uv`, `pip`, `node`, `mise`) fail behind a corporate proxy or TLS inspection appliance.

## Rules
- **Never** disable TLS verification (`GIT_SSL_NO_VERIFY`, `NODE_TLS_REJECT_UNAUTHORIZED=0`, `--insecure`, or `-k`) as a permanent fix.
- Keep corporate CA bundles and internal proxy URLs outside this public repository (in `~/.config/dotfiles/certs/` or a private overlay).

## Steps

1. **Run diagnostics**:
   ```bash
   dotfiles-doctor --json
   ```
   Check `ca_bundle`, `ca_status`, `proxy_active`, and `no_proxy_ok`.

2. **Verify the corporate root CA bundle**:
   - Export or concatenate your organization's root + intermediate PEM certificates to:
     `~/.config/dotfiles/certs/corp-ca-bundle.pem` (or `<overlay>/certs/ca-bundle.pem`).
   - Reload your shell so `shell/corp-tls.sh` (or `powershell/corp-tls.ps1`) exports:
     - `SSL_CERT_FILE`
     - `REQUESTS_CA_BUNDLE`
     - `CURL_CA_BUNDLE`
     - `NODE_EXTRA_CA_CERTS`
     - `GIT_SSL_CAINFO`
     - `PIP_CERT`
     - `AWS_CA_BUNDLE`
     - `UV_NATIVE_TLS=true`

3. **Verify `NO_PROXY` hygiene**:
   - Ensure `localhost`, `127.0.0.1`, `::1`, and internal corporate suffixes are excluded from proxying so local dev servers and MCP stdio/HTTP bridges do not route through the corporate proxy.

4. **Verify end-to-end TLS**:
   ```bash
   curl -I https://pypi.org/simple/
   git ls-remote https://github.com/brandon-fox/dotfiles.git HEAD
   ```
