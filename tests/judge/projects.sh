#!/bin/sh
# Fetches the public projects of projects.txt, each at the commit that is named there, so that a number can be measured again.
#
#   tests/judge/projects.sh FOLDER              all 45, which take 3.5 GB
#   tests/judge/projects.sh FOLDER NAME...      only these
#
# Each becomes a folder in FOLDER, with that one commit and nothing from before it, and without its submodules. Pictures, sounds, fonts and archives are
# left out, as they were when the numbers were measured. Where a rule is about them, `git sparse-checkout disable` in the folder fetches them.
# What is there already at its commit stays as it is, so this can go on after it broke off. Nothing of what comes is run.
set -eu
list="$(cd "$(dirname "$0")" && pwd)/projects.txt"
fail() { echo "projects.sh: $1" >&2; exit 1; }
[ $# -gt 0 ] || { sed -n '2,5s/^# \{0,1\}//p' "$0"; exit 2; }
mkdir -p "$1"
folder=$(cd "$1" && pwd)
shift
# shellcheck disable=SC2046 # no name has a space in it
[ $# -gt 0 ] || set -- $(sed -e '/^#/d' -e 's/ .*//' "$list")

# Has the commit $2 in the clone at $1. Files in Git LFS stay pointers, whatever the settings of this Mac say.
# In a clone that says that some of its files are left out, `dead-code` calls nothing certain. The numbers were measured without that, so the clone says it only
# while git writes the files.
take() {
    git -C "$1" fetch -q --depth 1 --filter=blob:none --no-recurse-submodules origin "$2"
    git -C "$1" config --worktree core.sparseCheckout true
    git -C "$1" -c advice.detachedHead=false -c filter.lfs.smudge= -c filter.lfs.process= -c filter.lfs.required=false checkout -q --no-recurse-submodules --detach "$2"
    git -C "$1" config --worktree core.sparseCheckout false
}
for name in "$@"; do
    line=$(grep "^$name " "$list") || fail "projects.txt has no $name"
    address=$(echo "$line" | cut -d' ' -f2) commit=$(echo "$line" | cut -d' ' -f3)
    at="$folder/$name"
    if [ -e "$at/.git" ]; then
        [ "$(git -C "$at" rev-parse HEAD)" != "$commit" ] || continue
        take "$at" "$commit"
    else
        [ ! -e "$at" ] || fail "$at is there, and is no clone"
        # It gets its name once all of it is here.
        rm -rf "$at.part"
        git init -q "$at.part"
        git -C "$at.part" remote add origin "$address"
        git -C "$at.part" sparse-checkout set --no-cone '/*' '!*.png' '!*.jpg' '!*.jpeg' '!*.gif' '!*.pdf' '!*.mp4' '!*.mov' '!*.mp3' '!*.wav' '!*.caf' \
            '!*.ttf' '!*.otf' '!*.webp' '!*.psd' '!*.sketch' '!*.zip' '!*.a'
        take "$at.part" "$commit"
        mv "$at.part" "$at"
    fi
    echo "$name at $commit"
done
