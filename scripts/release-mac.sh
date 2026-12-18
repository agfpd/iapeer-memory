#!/bin/bash
# Run from the repository root on a trusted Mac, only for reviewed main commits.
set -euo pipefail
[[ $(uname -s) == Darwin && $(bun -v) == 1.3.13 ]]
tag=$1 core=$2 facade=$3
[[ $tag =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ && $core =~ ^[a-f0-9]{64}$ && $facade =~ ^[a-f0-9]{64}$ ]]
sha=$(git rev-parse --verify "refs/tags/$tag^{commit}")
git merge-base --is-ancestor "$sha" origin/main
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/src"
git archive "$sha" | tar -x -C "$tmp/src"
cd "$tmp/src"
export IAPEER_ROOT="$tmp/root" IAPEER_MEMORY_SUPPRESS_IAP_SEND=1
bun install --frozen-lockfile
(cd package && bun run vendor:peer-profile:check)
bun run test
bun run typecheck
# Reproduce the accepted bytes from this exact source. Never upload this copy.
(cd core && npm pack --silent --pack-destination "$tmp")
(cd package && npm pack --silent --pack-destination "$tmp")
cd "$tmp"
printf '%s  agfpd-iapeer-memory-core-%s.tgz\n%s  agfpd-iapeer-memory-%s.tgz\n' \
  "$core" "${tag#v}" "$facade" "${tag#v}" | shasum -a 256 -c -
receipt=$(printf 'mac-v1 %s %s %s %s\n' "$tag" "$sha" "$core" "$facade" | shasum -a 256 | cut -d' ' -f1)
echo "Mac OK: $tag $sha (Bun $(bun -v), npm $(npm -v))"
echo "gh workflow run publish.yml --ref main -f tag=$tag -f core_sha256=$core -f facade_sha256=$facade -f mac_receipt=$receipt -f dry_run=true"
