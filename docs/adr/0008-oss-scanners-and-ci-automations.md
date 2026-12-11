# 0008: Free OSS Scanners and Value-Driven CI Automations

## Status
Accepted

## Context
As a public MIT-licensed repository on GitHub, `brandon-fox/dotfiles` qualifies for free GitHub-native security analysis and open-source GitHub Actions scanners across Python, POSIX/Bash/Zsh, Windows PowerShell 5.1/7+, GitHub Actions YAML, Markdown links, and `uv.lock` dependencies. At the same time, [ADR 0007](0007-minimalism-and-yagni-boundaries.md) rejects slow, redundant, or noisy tooling that inflates CI latency without catching real defects in this repository's stack.

## Decision
Integrate **only** zero-cost, zero-extra-secret scanners and automations with direct signal for this repository:

| Layer | Integrated Scanners & Automations | Configuration / Where Enforced |
| --- | --- | --- |
| **GitHub-native public OSS security** | Secret Scanning + Push Protection, Dependency Graph, Dependabot Alerts & Security Updates, grouped weekly Dependabot (`uv` + 40-char SHA `github-actions`, 7-day cooldown) | GitHub repo `security_and_analysis`, [.github/dependabot.yml](../../.github/dependabot.yml), same-repo bot allowlist in [pr-gate.yml](../../.github/workflows/pr-gate.yml) |
| **SAST & quality** | GitHub CodeQL (`python`, `actions`) + SonarQube Cloud Automatic Analysis | [security.yml](../../.github/workflows/security.yml), GitHub SonarCloud App |
| **Secrets & history** | Enforced Gitleaks full-history/PR scan + local offline leak/author hooks | `gitleaks` job in [security.yml](../../.github/workflows/security.yml), [scripts/check_leaks.py](../../scripts/check_leaks.py) |
| **Workflow hardening** | `zizmor` (local `uv` lint + CI SARIF upload) + `actionlint` (`shellcheck` & `pyflakes` on `run:` blocks) | `workflow-security` job in [security.yml](../../.github/workflows/security.yml), [mise.toml](../../mise.toml) |
| **Supply chain & posture** | `dependency-review-action` (moderate+ CVE & SPDX license gate on PRs) + OpenSSF Scorecard (`main` & weekly SARIF) | `dependency-review` & `scorecard` jobs in [security.yml](../../.github/workflows/security.yml) |
| **Language & doc gates** | `mypy`, `ruff`, `shellcheck`, `zsh -n`, `PSScriptAnalyzer`, Windows PowerShell 5.1 check, `lychee` link check, PR size guard (`<= 400` soft / `<= 1000` hard) | [ci.yml](../../.github/workflows/ci.yml), [pyproject.toml](../../pyproject.toml), [PSScriptAnalyzerSettings.psd1](../../PSScriptAnalyzerSettings.psd1) |

Every external `uses:` across `.github/workflows/` remains pinned to a 40-char commit SHA with `persist-credentials: false` on every checkout, enforced by [check_axioms.py](../../scripts/check_axioms.py).

## Rejected Alternatives (Kill Criteria)
- **Kitchen-sink meta-linters (`MegaLinter`, `Super-Linter`)**: Heavy multi-GB containers duplicating targeted fast checks (`ruff`, `mypy`, `shellcheck`, `actionlint`, `zizmor`, `PSScriptAnalyzer`).
- **Container image / OS CVE scanners (`Trivy`, `Grype`, `Anchore`)**: No container images or OS artifacts are published from this repository; ephemeral clean-room images are tested in-job only.
- **Extra-token SaaS scanners (`Snyk`, `Socket`, `Codecov`, `FOSSA`)**: Redundant with GitHub CodeQL, Dependency Review, Dependabot, SonarCloud, and OpenSSF Scorecard, and would violate the zero-unnecessary-secret baseline.
- **PR/issue churn & App merge bots (`actions/stale`, labelers, custom App rebase queues)**: No external contributors beyond `brandon-fox`, authorized personal agents, and same-repo Dependabot PRs.

## Consequences
- Every security finding flows natively into GitHub Security Alerts / Code Scanning via SARIF or fails PR checks directly, with zero paid plans or third-party CI tokens required.
- Weekly grouped Dependabot PRs keep both Python wheels (`uv.lock`) and 40-char Action SHAs current without bypassing [pr-gate.yml](../../.github/workflows/pr-gate.yml) fork/external-actor protections.
