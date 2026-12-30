#!/bin/sh
# Signs the four files NAME.unsigned in FOLDER that tools/make-release.sh wrote, as NAME.release. It
# signs all of them or none. It works on Linux and macOS, and needs OpenSSL 3 or newer.
#
# Get the files with tools/fetch-release.sh, which checks that they come from `main`. This script
# cannot see where a file came from.
#
# Use: COMMAND_THAT_SHOWS_THE_KEY | tools/sign-release.sh FOLDER [--part]
#
# The key comes from standard input, so that it is in no file and in no list of commands. It is an
# Ed25519 key, made with: openssl genpkey -algorithm ed25519
# --part signs the files that are there, also when they are not all four. Only for tests.
set +x # Showing the commands would show the key.
set -eu
export LC_ALL=C
cd "$(dirname "$0")/.."
folder=$1
unset key # Otherwise a variable with this name from outside would go to every program.
key=$(cat)
with_key() { printf '%s\n' "$key" | openssl "$@"; }

work=$(mktemp -d)
trap 'rm -r "$work"; rm -f "$folder"/nekyia-linux-*.part' EXIT

names=
for processor in x86_64 arm64; do
    for name in "nekyia-linux-$processor" "nekyia-linux-$processor-older"; do
        if [ -f "$folder/$name.unsigned" ]; then names="$names $name"; elif [ "${2:-}" != --part ]; then echo "$folder/$name.unsigned is missing" >&2; exit 1; fi
    done
done
[ -n "$names" ] || { echo "$folder has no file to sign" >&2; exit 1; }
for file in "$folder"/*.unsigned; do
    case "$names " in *" $(basename "$file" .unsigned) "*) ;; *) echo "$file is not a file of a release" >&2; exit 1 ;; esac
done

# The program and install.sh must know exactly this key, or nobody could install the release.
line=$(with_key pkey -pubout | sed -n 2p)
[ -n "$line" ] || { echo "standard input has no key that this openssl can read. It must be OpenSSL 3 or newer, and this is $(openssl version)" >&2; exit 1; }
public=$(with_key pkey -pubout -outform DER | tail -c 32 | od -An -v -tx1 | tr -d ' \n')
grep -q "^const RELEASE_KEY: str = \"$public\"\$" src/release.blood || { echo "src/release.blood has another key" >&2; exit 1; }
grep -qxF "PUBLIC_KEY='$line'" install.sh || { echo "install.sh has another key" >&2; exit 1; }
version=$(sed -n 's/^const VERSION: str = "\(.*\)"$/\1/p' src/main.blood)

# The folder and the key are right. What is there afterwards comes from this time.
rm -f "$folder"/*.release
printf '%s\n' '-----BEGIN PUBLIC KEY-----' "$line" '-----END PUBLIC KEY-----' > "$work/public"
for name in $names; do
    unsigned="$folder/$name.unsigned"
    processor=${name#nekyia-linux-}
    head -n 5 "$unsigned" > "$work/text"
    tail -n +6 "$unsigned" > "$work/program"
    sum=$(openssl dgst -sha256 -r "$work/program")
    {
        echo "nekyia release 1"
        echo "version $version"
        echo "processor ${processor%-older}"
        echo "size $(wc -c < "$work/program" | tr -d ' ')"
        echo "sha256 ${sum%% *}"
    } > "$work/expected"
    cmp -s "$work/text" "$work/expected" || { echo "$unsigned is damaged, or for another version or processor. Nothing was signed" >&2; exit 1; }
    with_key pkeyutl -sign -inkey /dev/stdin -rawin -in "$work/text" -out "$work/signature"
    signature=$(openssl base64 -A -in "$work/signature")
    part="$folder/$name.part"
    {
        cat "$work/text"
        echo "signature $signature"
        cat "$work/program"
    } > "$part"

    # Reads the finished file in the way that install.sh does.
    head -n 5 "$part" > "$work/text"
    sed -n '6{s/^signature //p;q;}' "$part" | openssl base64 -d -A > "$work/signature"
    openssl pkeyutl -verify -pubin -inkey "$work/public" -rawin -in "$work/text" -sigfile "$work/signature" > /dev/null
    tail -n +7 "$part" | cmp -s - "$work/program" || { echo "$part was not written well. Nothing was signed" >&2; exit 1; }
done
for name in $names; do mv "$folder/$name.part" "$folder/$name.release"; done
for name in $names; do echo "ok: $folder/$name.release, version $version"; done
