#!/usr/bin/env bash
# Build Linux VM installation bundles from a committed revision.
set -euo pipefail

if (( $# < 1 || $# > 2 )); then
  echo "Usage: bash scripts/package.sh OUTPUT_DIRECTORY [GIT_REVISION]" >&2
  exit 2
fi

mkdir -p -- "$1"
output=$(cd -- "$1" && pwd)
cd -- "$(dirname -- "$0")/.."
commit=$(git rev-parse --verify --end-of-options "${2:-HEAD}^{commit}")
version=$(git show "$commit:VERSION")
if [[ ! $version =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$ ]]; then
  echo "Invalid package VERSION in revision $commit" >&2
  exit 1
fi

name="puregamma-event-collector-$version"
stage=$(mktemp -d "$output/.collector-package.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
export TZ=UTC

# Limit archive inputs to distributable files from the commit, even in a live checkout.
files=(VERSION README.md README_V4.md INSTALL.md .env.example compose.yaml compose.override.yaml
       compose.email.yaml config/sources.json group/Dockerfile
       'src/*.py' 'scripts/*.sh' 'scripts/*.py' 'tests/*.py'
       'market/*.md' market/diagrams/render.py 'market/diagrams/*.mmd' 'market/diagrams-png/*.png')
git -c tar.umask=0022 archive --format=tar --prefix="$name/" "$commit" -- "${files[@]}" |
  gzip -n -9 >"$stage/$name.tar.gz"
git archive --format=zip -9 --prefix="$name/" --output="$stage/$name.zip" "$commit" -- "${files[@]}"
(cd "$stage" && sha256sum "$name.tar.gz" "$name.zip" > SHA256SUMS)
mv -- "$stage/$name.tar.gz" "$stage/$name.zip" "$stage/SHA256SUMS" "$output/"
printf 'Built %s from %s in %s\n' "$name" "$commit" "$output"
