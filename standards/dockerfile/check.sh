#!/bin/sh
# Runs hadolint with the standards' settings on every Dockerfile in the repo: Dockerfile,
# Dockerfile.*, *.Dockerfile and *.dockerfile (not *.dockerignore or *.md). Skips .git,
# node_modules, .venv and the standards copies, and the globs given as arguments (the
# [exclude] paths of standards.toml, `**` as `*`).
# Usage: sh standards/dockerfile/check.sh [glob...]   (from the repo root, in the hadolint service)
# Exit codes: 0 no findings (or no Dockerfiles), 1 findings.
set -eu

case "${1-}" in
  -h | --help)
    sed -n '2,7p' "$0" | sed 's/^# \{0,1\}//'
    exit 0
    ;;
  *) ;;
esac

config="$(dirname "$0")/hadolint.yaml"
excludes=$(printf '%s\n' "$@" | sed 's#\*\*#*#g')
found=$(mktemp)
trap 'rm -f "$found"' EXIT

find . \( -name .git -o -name node_modules -o -name .venv -o \( -type d -name standards \
  -exec sh -c 'test -f "$1/SHA256SUMS"' sh {} \; \) \) -prune \
  -o -type f -print | sed 's#^\./##' | sort | while IFS= read -r file; do
  skip=false
  set -f
  for glob in $excludes; do
    # shellcheck disable=SC2254 # the exclude globs are patterns on purpose
    case $file in
      $glob) skip=true ;;
      *) ;;
    esac
  done
  set +f
  if [ "$skip" = true ]; then
    continue
  fi
  case ${file##*/} in
    *.dockerignore | *.md) ;;
    Dockerfile | Dockerfile.* | *.Dockerfile | *.dockerfile) printf '%s\n' "$file" ;;
    *) ;;
  esac
done >"$found"

if [ ! -s "$found" ]; then
  echo "dockerfile: no Dockerfiles."
  exit 0
fi
if tr '\n' '\0' <"$found" | xargs -0 hadolint --no-color --config "$config"; then
  echo "dockerfile: $(wc -l <"$found" | tr -d ' ') Dockerfile(s), no findings."
  exit 0
fi
exit 1
