#!/usr/bin/env bash
# Opens and closes issues as the scraper's report (REPORT, JSON) says. An issue with the same
# title that is still open gets the new text instead of a second issue.
set -euo pipefail
: "${REPORT:?}"

open=$(jq -c '.open[]' <<<"$REPORT")
close=$(jq -r '.close[]' <<<"$REPORT")
# Only the workflow's own issues: anybody can open one with the same title.
known=$(gh issue list --state open --limit 1000 --json number,title,author \
  --jq '[.[] | select(.author.login == "app/github-actions")]')

while IFS= read -r issue; do
  if [ -z "$issue" ]; then continue; fi
  title=$(jq -r .title <<<"$issue")
  body=$(jq -r .body <<<"$issue")
  number=$(title="$title" jq -r 'map(select(.title == env.title))[0].number // empty' <<<"$known")
  if [ -n "$number" ]; then
    gh issue edit "$number" --body-file - <<<"$body"
  else
    gh issue create --title "$title" --body-file - <<<"$body"
  fi
done <<<"$open"

while IFS= read -r title; do
  number=$(title="$title" jq -r 'map(select(.title == env.title))[0].number // empty' <<<"$known")
  if [ -n "$number" ]; then
    gh issue close "$number" --comment "The menu was saved again." </dev/null
  fi
done <<<"$close"
