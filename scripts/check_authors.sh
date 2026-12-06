#!/bin/sh
# Allow only the brandon-fox noreply address (and GitHub's web-flow committer) as git identity.
ok='^(32090240\+brandon-fox@users\.noreply\.github\.com|noreply@github\.com)$'
fail=0
email=$(git config user.email || true)
if [ -n "$email" ] && ! printf '%s\n' "$email" | grep -Eq "$ok"; then
  echo "git user.email is not the noreply address: $email"
  fail=1
fi
if git rev-parse -q --verify HEAD >/dev/null 2>&1; then
  bad=$(git log --format='%ae%n%ce' | sort -u | grep -Ev "$ok" || true)
  if [ -n "$bad" ]; then
    echo "history has non-noreply identities:"
    echo "$bad"
    fail=1
  fi
fi
exit $fail
