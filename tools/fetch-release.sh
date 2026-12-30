#!/bin/sh
# Downloads the files of one run of the workflow `release`, to sign them with tools/sign-release.sh.
# It refuses a run that was not started by hand on `main`, or that built another commit than the one
# here: a pull request can change the workflow, and make files that look like real ones.
#
# Use: tools/fetch-release.sh RUN_ID NEW_FOLDER
set -eu
cd "$(dirname "$0")/.."
run=$1
folder=$2
repository=numinosumworks/nekyia

[ ! -e "$folder" ] || { echo "$folder is already there. Use a new folder" >&2; exit 1; }
[ -z "$(git status --porcelain)" ] || { echo "this checkout has changes that are not on main" >&2; exit 1; }
git fetch --quiet "https://github.com/$repository.git" main
commit=$(git rev-parse HEAD)
[ "$commit" = "$(git rev-parse FETCH_HEAD)" ] || { echo "this checkout is not the newest main" >&2; exit 1; }

found=$(gh run view "$run" --repo "$repository" --json workflowName,event,headBranch,headSha,conclusion --jq '[.workflowName, .event, .headBranch, .headSha, .conclusion] | join(" ")')
[ "$found" = "release workflow_dispatch main $commit success" ] || { echo "run $run is not a finished release build of this commit on main: $found" >&2; exit 1; }

mkdir "$folder"
trap 'rm -r "$folder"' EXIT # Half a download must not stay.
for processor in x86_64 arm64; do gh run download "$run" --repo "$repository" --name "release-$processor" --dir "$folder"; done
for processor in x86_64 arm64; do
    for name in "nekyia-linux-$processor" "nekyia-linux-$processor-older"; do
        [ -f "$folder/$name.unsigned" ] || { echo "run $run has no $name.unsigned" >&2; exit 1; }
    done
done
trap - EXIT
echo "ok: $folder has the files of run $run, commit $commit"
