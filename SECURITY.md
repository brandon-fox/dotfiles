# Security Policy

## Reporting Vulnerabilities or Accidental Secret Exposure

If you discover a security issue, unintended path exposure, or potential secret in this repository, please open a private security advisory on GitHub (`Security` -> `Advisories` -> `Report a vulnerability`) rather than posting sensitive details publicly.

## Security Guarantees

- **Zero TLS bypass**: Corporate CA certificates are configured strictly via standard trust bundles (`DOTFILES_CA_BUNDLE`), never by disabling TLS verification.
- **Clean-room verification**: PRs and `main` run automated leak scanning, `work`-profile remote push blocking, SHA-pinned GitHub Actions, safe no-checkout `pull_request_target` actor gating, and `--network=none` container testing.
