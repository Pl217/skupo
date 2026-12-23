#!/bin/sh
# Fails when the standards/ copy differs from what /standards wrote: every file must match
# its hash in SHA256SUMS, and no file may be missing or extra (lock.json and SHA256SUMS
# themselves aside). Change the standards in the standards repo and run /standards again;
# never edit this folder by hand. POSIX sh and sha256sum only, so it runs in any tools image.
set -eu
cd "$(dirname "$0")"

if ! sha256sum -c SHA256SUMS >/dev/null 2>&1; then
  echo "standards/: a file differs from SHA256SUMS (edited by hand?):" >&2
  sha256sum -c SHA256SUMS 2>&1 | grep -v ': OK$' >&2 || true
  exit 1
fi
listed=$(cut -c67- SHA256SUMS | sort)
present=$(find . -type f ! -name SHA256SUMS ! -name lock.json | sed 's#^\./##' | sort)
if [ "$listed" != "$present" ]; then
  echo "standards/: files differ from SHA256SUMS (extra or missing):" >&2
  printf '%s\n' "$present" > /tmp/standards-present.$$
  printf '%s\n' "$listed" | diff - /tmp/standards-present.$$ >&2 || true
  rm -f /tmp/standards-present.$$
  exit 1
fi
echo "standards/ matches what /standards wrote."
