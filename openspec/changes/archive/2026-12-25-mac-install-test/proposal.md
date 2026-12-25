# Proposal

## Why

CI never installs a tool on a Mac, so the first real test of `install.sh --install-mise` would be a work machine that cannot send a fix back. Writing the test already found a gap: the installer ignored the company certificate in the overlay and only a new shell used it, so a first install behind a company proxy would fail. See [ADR 0002](../../../../docs/adr/0002-zero-dependency-bootstrap-and-overlays.md).

## What Changes

- Add `tests/real_install.sh`, which installs the work profile with real downloads into empty homes, with no Homebrew, no working Python and no `sudo`. It repeats the install through a proxy that signs every download with a private certificate.
- Add the `real-install` workflow, which runs it on Apple silicon and Intel for pull requests that touch the installer, and weekly.
- `install.sh` uses the overlay's certificate for its own downloads.
- Set `MISE_EXTRA_CA_CERTS`, because mise documents `SSL_CERT_FILE` for its Linux builds only.
- Replace the deprecated `UV_NATIVE_TLS` with `UV_SYSTEM_CERTS`.

## Impact

- GitHub retires Mac versions, so the runner names need a bump about once a year.
- Kill criteria (Brandon judges): drop the Apple silicon job if it fails to get a machine more than twice in a month.
