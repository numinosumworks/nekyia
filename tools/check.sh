#!/bin/sh
# Runs every quick check and stops at the first failure.
set -eu
cd "$(dirname "$0")/.."

# Downloads the packages when this computer does not have them yet. That must not change package.lock.
blood pkg fetch
git diff --exit-code package.lock
blood check
blood lint
blood test
blood build nekyia.main -o target/nekyia
tools/check-errors.sh
python3 tools/make-docs.py target/nekyia --check
# The account in the documents is the one that `connect` makes.
sed -n '/^const ACCOUNT: str = """$/,/^"""$/p' src/connect.blood | sed '1d;$d' | diff - docs/cluster-account.yaml
