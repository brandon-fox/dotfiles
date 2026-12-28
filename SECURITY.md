# Security Policy

## Reporting Vulnerabilities or Accidental Secret Exposure

If you discover a security issue, unintended path exposure, or potential secret in this repository, report it privately through GitHub's private vulnerability reporting:

<https://github.com/brandon-fox/dotfiles/security/advisories/new>

Do not open a public issue or pull request with the details.

## What to Expect

- Acknowledgement within 7 days.
- An assessment and planned fix, or a reason it is out of scope, within 30 days.
- Coordinated disclosure: the advisory is published once a fix is on `main`, with credit to the reporter unless you ask otherwise.

## Supported Versions

The latest commit on `main` and the newest release are supported. A fix lands on `main` first and then ships as a new release. Older releases get no fixes.

## Security Guarantees

- **Zero TLS bypass**: Corporate CA certificates are configured strictly via standard trust bundles (`DOTFILES_CA_BUNDLE`), never by disabling TLS verification.
- **Verification**: PRs and `main` run automated leak scanning, `work`-profile remote push blocking, SHA-pinned GitHub Actions, safe no-checkout `pull_request_target` actor gating, and a work install with no network and no admin rights.
