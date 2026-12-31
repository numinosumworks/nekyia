#!/bin/sh
# Shows the faults that the review of the release scripts found, see docs/reviews/release.md. Each
# line says what must happen. It exits 1 while one of the faults is there.
#
# Use: tools/review-release.sh
#
# It works on a copy in a temporary folder, with a throwaway key and pretend programs for git and gh.
# It needs OpenSSL 3 or newer, and nothing goes to the network.
set -eu
export LC_ALL=C
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -r "$work"' EXIT
failed=0

# expect TEXT COMMAND...: the command must succeed.
expect() {
    text=$1
    shift
    if "$@"; then echo "ok: $text"; else echo "FAULT: $text"; failed=1; fi
}

# A copy that knows a throwaway key.
copy="$work/copy"
mkdir -p "$copy/tools" "$copy/src" "$work/bin" "$work/built"
openssl genpkey -algorithm ed25519 -out "$work/key" 2> /dev/null
line=$(openssl pkey -in "$work/key" -pubout | sed -n 2p)
public=$(openssl pkey -in "$work/key" -pubout -outform DER | tail -c 32 | od -An -v -tx1 | tr -d ' \n')
cp tools/sign-release.sh tools/fetch-release.sh "$copy/tools/"
cp src/main.blood "$copy/src/"
sed "s|^const RELEASE_KEY: str = .*|const RELEASE_KEY: str = \"$public\"|" src/release.blood > "$copy/src/release.blood"
sed "s|^PUBLIC_KEY=.*|PUBLIC_KEY='$line'|" install.sh > "$copy/install.sh"
version=$(sed -n 's/^const VERSION: str = "\(.*\)"$/\1/p' src/main.blood)

# unsigned FILE PROCESSOR PROGRAM: writes what tools/make-release.sh writes.
unsigned() {
    {
        printf 'nekyia release 1\nversion %s\nprocessor %s\n' "$version" "$2"
        echo "size $(wc -c < "$3" | tr -d ' ')"
        echo "sha256 $(openssl dgst -sha256 -r "$3" | cut -d ' ' -f 1)"
        cat "$3"
    } > "$1"
}
# all FOLDER PROGRAM: the four files of a complete download.
all() {
    mkdir "$1"
    for processor in x86_64 arm64; do
        for suffix in '' -older; do unsigned "$1/nekyia-linux-$processor$suffix.unsigned" "$processor" "$2"; done
    done
}
sign() { sh "$copy/tools/sign-release.sh" "$1" < "$work/key" > "$work/out" 2>&1; }
all_or_none() { [ "$1" = 0 ] || [ "$1" = 4 ]; }
none() { [ -z "$(find "$1" -name '*.release')" ]; }

echo program > "$work/program"
all "$work/good" "$work/program"
sign "$work/good" || { cat "$work/out" >&2; echo "signing does not work here, so nothing was tested" >&2; exit 2; }

# Finding 1: the disk is full while the signed file is written. A limit on the size of files does the
# same: the program just fits, and the signed file is a little larger.
unit=$(sh -c 'trap "" XFSZ; ulimit -f 1; head -c 4096 /dev/zero > "$1" 2> /dev/null; wc -c < "$1"' x "$work/unit" | tr -d ' ')
head -c $((unit * 100)) /dev/zero > "$work/large"
all "$work/full" "$work/large"
if sh -c 'trap "" XFSZ; ulimit -f 100; exec sh "$1" "$2" < "$3"' x "$copy/tools/sign-release.sh" "$work/full" "$work/key" > "$work/out" 2>&1; then
    echo "the limit on files did not work, so finding 1 was not tested" >&2
    exit 2
fi
expect "1: no .release file stays when it could not be written completely" none "$work/full"

# Finding 1: a file from an earlier time must not look like the result of this one.
echo more >> "$work/good/nekyia-linux-x86_64.unsigned"
if sign "$work/good"; then echo "a damaged file was signed" >&2; exit 2; fi
expect "1: no .release file from an earlier time stays when signing is refused" [ ! -e "$work/good/nekyia-linux-x86_64.release" ]

# Finding 2: a download that is not complete.
cat > "$work/bin/git" <<'PRETEND'
#!/bin/sh
[ "$1" != rev-parse ] || echo 0000
PRETEND
cat > "$work/bin/gh" <<'PRETEND'
#!/bin/sh
if [ "$2" = view ]; then echo "release workflow_dispatch main 0000 success"; exit; fi
while [ $# -gt 0 ]; do
    case $1 in --name) name=${2#release-} ;; --dir) folder=$2 ;; esac
    shift
done
[ "$name" != "${MISSING:-}" ] || exit 1
cp "$BUILT/nekyia-linux-$name.unsigned" "$folder/"
PRETEND
chmod +x "$work/bin/git" "$work/bin/gh"
for processor in x86_64 arm64; do unsigned "$work/built/nekyia-linux-$processor.unsigned" "$processor" "$work/program"; done
export BUILT="$work/built"
fetch() { PATH="$work/bin:$PATH" sh "$copy/tools/fetch-release.sh" 1 "$1" > "$work/out" 2>&1; }
refuses() { ! "$@"; }

expect "2: a download without the two files for older processors is not called complete" refuses fetch "$work/two"
if MISSING=arm64 fetch "$work/half"; then echo "a failed download was not noticed" >&2; exit 2; fi
if [ -d "$work/half" ]; then
    expect "2: a folder with half of the files is not signed" refuses sign "$work/half"
else
    echo "ok: 2: a failed download leaves no folder behind"
fi

# Finding 8: the line `ok` cannot be written, such as in `sign-release.sh FOLDER > FILE` on a full disk.
all "$work/closed" "$work/program"
sh "$copy/tools/sign-release.sh" "$work/closed" < "$work/key" >&- 2> /dev/null || true
count=$(find "$work/closed" -name '*.release' | wc -l | tr -d ' ')
expect "8: there are four .release files or none when the output cannot be written" all_or_none "$count"

# Finding 9: a wrong folder, with signed files of an earlier version and nothing to sign.
mkdir "$work/earlier"
echo signed > "$work/earlier/nekyia-linux-x86_64.release"
if sign "$work/earlier"; then echo "a folder with nothing to sign was signed" >&2; exit 2; fi
expect "9: a folder with nothing to sign keeps its .release files" [ -e "$work/earlier/nekyia-linux-x86_64.release" ]
exit "$failed"
