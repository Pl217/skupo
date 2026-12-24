#!/usr/bin/env bash
# Sets the Playwright image in web/tools.Dockerfile to the version of the playwright package
# in web/package.json: the package only runs the browsers of its own version. Changes nothing
# when they match. Run it from the root of the repo; it needs jq and docker.
set -euo pipefail

file=web/tools.Dockerfile
image=mcr.microsoft.com/playwright

version=$(jq -r .devDependencies.playwright web/package.json)
if ! [[ "$version" =~ ^[0-9]+([.][0-9]+){2}$ ]]; then
  echo "::error::web/package.json has no exact version of playwright."
  exit 1
fi
# The Ubuntu release behind the version, such as "resolute", stays.
pinned=$(sed -nE "s#^FROM $image:v([0-9.]+)-([a-z]+)@sha256:[0-9a-f]{64} .*#\1 \2#p" "$file")
if ! [[ "$pinned" =~ ^[0-9.]+\ [a-z]+$ ]]; then
  echo "::error::$file does not have exactly one Playwright image with its version and digest."
  exit 1
fi
read -r current release <<<"$pinned"
if [ "$current" = "$version" ]; then
  echo "The Playwright image already has version $version."
  exit 0
fi

tag=v$version-$release
digest=$(docker buildx imagetools inspect --format '{{.Manifest.Digest}}' "$image:$tag")
if ! [[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]; then
  echo "::error::The registry gave no digest for $image:$tag."
  exit 1
fi
sed -i -E "s#^FROM $image:[^ ]+#FROM $image:$tag@$digest#" "$file"
echo "Playwright image: $current -> $version"
