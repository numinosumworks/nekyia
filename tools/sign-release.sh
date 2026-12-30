#!/bin/sh
# Signs every NAME.unsigned in FOLDER that tools/make-release.sh wrote, as NAME.release. It works on
# Linux and macOS, and needs OpenSSL 3 or newer.
#
# Get the files with tools/fetch-release.sh, which checks that they come from `main`. This script
# cannot see where a file came from.
#
# Use: COMMAND_THAT_SHOWS_THE_KEY | tools/sign-release.sh FOLDER
#
# The key comes from standard input, so that it is in no file and in no list of commands. It is an
# Ed25519 key, made with: openssl genpkey -algorithm ed25519
set -eu
export LC_ALL=C
cd "$(dirname "$0")/.."
folder=$1
key=$(cat)
with_key() { printf '%s\n' "$key" | openssl "$@"; }

# The program and install.sh must know exactly this key, or nobody could install the release.
line=$(with_key pkey -pubout | sed -n 2p)
[ -n "$line" ] || { echo "standard input has no key" >&2; exit 1; }
public=$(with_key pkey -pubout -outform DER | tail -c 32 | od -An -v -tx1 | tr -d ' \n')
grep -q "^const RELEASE_KEY: str = \"$public\"\$" src/release.blood || { echo "src/release.blood has another key" >&2; exit 1; }
grep -qxF "PUBLIC_KEY='$line'" install.sh || { echo "install.sh has another key" >&2; exit 1; }
version=$(sed -n 's/^const VERSION: str = "\(.*\)"$/\1/p' src/main.blood)

work=$(mktemp -d)
trap 'rm -r "$work"' EXIT
printf '%s\n' '-----BEGIN PUBLIC KEY-----' "$line" '-----END PUBLIC KEY-----' > "$work/public"
for unsigned in "$folder"/*.unsigned; do
    [ -f "$unsigned" ] || { echo "$folder has no file to sign" >&2; exit 1; }
    head -n 5 "$unsigned" > "$work/text"
    tail -n +6 "$unsigned" > "$work/program"
    name=$(basename "$unsigned" .unsigned)
    processor=${name#nekyia-linux-}
    {
        echo "nekyia release 1"
        echo "version $version"
        echo "processor ${processor%-older}"
        echo "size $(wc -c < "$work/program" | tr -d ' ')"
        echo "sha256 $(openssl dgst -sha256 -r "$work/program" | cut -d ' ' -f 1)"
    } > "$work/expected"
    cmp -s "$work/text" "$work/expected" || { echo "$unsigned is damaged, or for another version or processor. Nothing more was signed" >&2; exit 1; }
    with_key pkeyutl -sign -inkey /dev/stdin -rawin -in "$work/text" -out "$work/signature"
    openssl pkeyutl -verify -pubin -inkey "$work/public" -rawin -in "$work/text" -sigfile "$work/signature" > /dev/null
    {
        cat "$work/text"
        echo "signature $(openssl base64 -A -in "$work/signature")"
        cat "$work/program"
    } > "$folder/$name.release"
    echo "ok: $folder/$name.release, version $version"
done
