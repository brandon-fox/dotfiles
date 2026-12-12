#!/bin/sh
# Allow only the brandon-fox noreply address (and GitHub's web-flow committer) as git identity.
# History may also hold the Dependabot and github-actions bot noreply identities: a squash
# merge keeps the PR author, so merging a bot PR puts its address into main. This mirrors the
# bot allowlist in .github/workflows/pr-gate.yml (provenance-gate). user.email stays strict.
ok='^(32090240\+brandon-fox@users\.noreply\.github\.com|noreply@github\.com)$'
ok_history='^(32090240\+brandon-fox@users\.noreply\.github\.com|noreply@github\.com|49699333\+dependabot\[bot\]@users\.noreply\.github\.com|41898282\+github-actions\[bot\]@users\.noreply\.github\.com)$'
fail=0
email=$(git config user.email || true)
if [ -n "$email" ] && ! printf '%s\n' "$email" | grep -Eq "$ok"; then
  echo "git user.email is not the noreply address: $email"
  fail=1
fi
if git rev-parse -q --verify HEAD >/dev/null 2>&1; then
  bad=$(git log --format='%ae%n%ce' | sort -u | grep -Ev "$ok_history" || true)
  if [ -n "$bad" ]; then
    echo "history has non-noreply identities:"
    echo "$bad"
    fail=1
  fi
fi
exit $fail
