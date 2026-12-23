#!/bin/sh
# The Python component's check, run in its tools container from the component folder:
#   docker compose run --rm <service> sh <path-to>/standards/python/check.sh [--no-tests]
# The pre-commit hook and CI run exactly this. Exit 0 when every step passes, 1 otherwise.
set -eu

usage() {
  cat <<'EOF'
Usage: check.sh [--no-tests]

Runs the Python standards' checks in the current folder (a Python component):
the standards/ copy, ruff format --check, ruff check, ty check, then the tests
with coverage (coverage run -m pytest, coverage report).

  --no-tests   skip the tests (for a component without a test setup)
  -h, --help   show this help

Exit codes: 0 all checks passed, 1 a check failed, 2 wrong usage.
EOF
}

tests=yes
case "${1-}" in
  "") ;;
  --no-tests) tests=no ;;
  -h | --help) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac

here=$(cd "$(dirname "$0")" && pwd)
echo "== standards copy"; sh "$here/../check.sh"
echo "== format";         ruff format --check .
echo "== lint";           ruff check .
echo "== types";          ty check
if [ "$tests" = yes ]; then
  echo "== tests + coverage"
  coverage run -m pytest
  coverage report
fi
