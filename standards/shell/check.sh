#!/bin/sh
# Runs ShellCheck with the standards' settings on every shell script in the repo: *.sh,
# *.bash, .githooks/*, and files without an extension whose first line is a sh, bash,
# dash or ksh shebang. Skips .git, node_modules, .venv and the standards copies, and the
# globs given as arguments (the [exclude] paths of standards.toml, `**` as `*`).
# Usage: sh standards/shell/check.sh [glob...]   (from the repo root, in the shellcheck service)
# Exit codes: 0 no findings (or no scripts), 1 findings.
set -eu

case "${1-}" in
  -h | --help)
    sed -n '2,7p' "$0" | sed 's/^# \{0,1\}//'
    exit 0
    ;;
  *) ;;
esac

rc="$(dirname "$0")/shellcheckrc"
excludes=$(printf '%s\n' "$@" | sed 's#\*\*#*#g')
found=$(mktemp)
trap 'rm -f "$found"' EXIT

shebang='^#![[:space:]]*(/usr/bin/env[[:space:]]+)?([^[:space:]]*/)?(sh|bash|dash|ksh)([[:space:]]|$)'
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
  case $file in
    *.sh | *.bash | .githooks/*) printf '%s\n' "$file" ;;
    *)
      case ${file##*/} in
        *.*) ;;
        *)
          if head -n 1 "$file" | grep -Eq "$shebang"; then
            printf '%s\n' "$file"
          fi
          ;;
      esac
      ;;
  esac
done >"$found"

if [ ! -s "$found" ]; then
  echo "shell: no shell scripts."
  exit 0
fi
if tr '\n' '\0' <"$found" | xargs -0 shellcheck --rcfile "$rc"; then
  echo "shell: $(wc -l <"$found" | tr -d ' ') script(s), no findings."
  exit 0
fi
exit 1
