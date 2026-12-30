#!/bin/sh
# Builds the program for this processor and writes it as a release without a signature. The owner
# signs it with tools/sign-release.sh, on a computer that has the key.
#
# Use: tools/make-release.sh FOLDER [--older]
#
# --older builds for processors that the normal release does not run on (BL5).
set -eu
cd "$(dirname "$0")/.."
folder=$1
suffix=
if [ "${2:-}" = --older ]; then
    suffix=-older
    export BLOOD_CPU=generic
fi

version=$(sed -n 's/^const VERSION: str = "\(.*\)"$/\1/p' src/main.blood)
echo "$version" | grep -Eq '^(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*)){2}$' || { echo "the version $version is not like 1.2.3, and nobody could install it" >&2; exit 1; }
case $(uname -m) in
    x86_64) processor=x86_64 ;;
    aarch64) processor=arm64 ;;
    *) echo "no release for $(uname -m)" >&2; exit 1 ;;
esac

work=$(mktemp -d)
trap 'rm -r "$work"' EXIT
blood build nekyia.main -o "$work/nekyia"
file="$folder/nekyia-linux-$processor$suffix.unsigned"
{
    echo "nekyia release 1"
    echo "version $version"
    echo "processor $processor"
    echo "size $(wc -c < "$work/nekyia" | tr -d ' ')"
    echo "sha256 $(sha256sum "$work/nekyia" | cut -d ' ' -f 1)"
    cat "$work/nekyia"
} > "$file"
echo "ok: $file, version $version"
