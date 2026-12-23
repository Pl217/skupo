#!/bin/sh
# Runs zizmor offline, with the standards' settings, on the repo's GitHub Actions files:
# workflows (.github/workflows/*.yml, *.yaml), actions (action.yml, action.yaml, in any
# folder) and the Dependabot config. Skips .git, node_modules, .venv and the standards
# copies; the files are passed to zizmor one by one, so it never walks those folders itself.
# Usage: sh standards/actions/check.sh   (from the repo root, in the zizmor service)
# Exit codes: 0 no findings (or no GitHub Actions files), 1 findings.
set -eu

case "${1-}" in
  -h | --help)
    sed -n '2,7p' "$0" | sed 's/^# \{0,1\}//'
    exit 0
    ;;
  *) ;;
esac

config="$(dirname "$0")/zizmor.yml"
found=$(mktemp)
trap 'rm -f "$found"' EXIT

audited='^\.github/workflows/[^/]+\.ya?ml$|(^|/)action\.ya?ml$|^\.github/dependabot\.ya?ml$'
find . \( -name .git -o -name node_modules -o -name .venv -o \( -type d -name standards \
  -exec sh -c 'test -f "$1/SHA256SUMS"' sh {} \; \) \) -prune \
  -o -type f -print | sed 's#^\./##' | grep -E "$audited" | sort >"$found" || true

if [ ! -s "$found" ]; then
  echo "actions: no GitHub Actions files."
  exit 0
fi
if tr '\n' '\0' <"$found" | xargs -0 zizmor --offline --no-progress --config "$config"; then
  exit 0
fi
exit 1
