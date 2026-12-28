#!/usr/bin/env bash
# Commits the menus that the check job of update.yml or update-agreed.yml changed, and pushes them.
# PATCH is that job's `git diff`, packed with xz and base64. The job read pages from other
# websites, so the patch is not trusted: it may only add or change menu files.
set -euo pipefail
: "${PATCH?}" "${GITHUB_REF:?}"

if [ -z "$PATCH" ]; then
  echo "No menu changed."
  exit 0
fi

patch=$(mktemp)
if ! base64 -d <<<"$PATCH" 2>/dev/null | xz -d 2>/dev/null >"$patch" ||
  ! git apply --index "$patch" 2>/dev/null; then
  echo "::error::The new prices do not apply to the branch. Run the workflow again."
  exit 1
fi
other=$(git diff --cached --raw --no-renames |
  grep -vE '^:(100644|000000) 100644 [0-9a-f]+ [0-9a-f]+ [AM][[:space:]]data/menus/[a-z0-9-]+[.]json$' ||
  [ $? -eq 1 ])
if [ -n "$other" ]; then
  echo "::error::Nothing was committed: the check changed more than menus."
  exit 1
fi

git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git commit -q -F - <<EOF
Update menus ($(TZ=Europe/Belgrade date +%F))

New prices, and the last day each menu was seen, noted by the update
workflow.
EOF
git push -q origin "HEAD:$GITHUB_REF"
