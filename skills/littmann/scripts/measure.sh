#!/bin/bash
# A part of the skill of Littmann, littmann.dev/docs/agents. A scan passes it, since it uses nothing of the app that it is for.
# measure.sh NAME [XCODEBUILD ARGUMENTS...]
#
# Archives an iOS app and measures it with littmann. Two builds that are measured with the same
# arguments differ in nothing but the code, so run it once before a change and once after it:
#
#   measure.sh base -scheme MyApp
#   measure.sh head -scheme MyApp
#
# Run it in the folder with the Xcode project. The arguments after NAME go to `xcodebuild archive`
# as they are. The archive, its log, its linker maps and the snapshot NAME.json stay outside of the
# repository, in a folder of $TMPDIR or in $LITTMANN_DIR. All worktrees of a repository share it.
# The sources are those of the whole repository, or of the folder it runs in when that is in none, or
# of $LITTMANN_PROJECT. A -workspace that lies elsewhere says where the packages are that they need.
set -euo pipefail

name=${1:-}
case $name in
  '' | -* | */*) echo "usage: measure.sh NAME [xcodebuild arguments], such as: measure.sh base -scheme MyApp" >&2; exit 2 ;;
esac
shift
command -v littmann > /dev/null || { echo "measure.sh: there is no littmann on the PATH" >&2; exit 2; }

# All of the repository, so that code beside the app counts when littmann looks for unused files.
root=${LITTMANN_PROJECT:-$(git rev-parse --show-toplevel 2> /dev/null || pwd)}
[ -d "$root" ] || { echo "measure.sh: there is no folder $root" >&2; exit 2; }
shared=$(git rev-parse --path-format=absolute --git-common-dir 2> /dev/null || true)
case $shared in */.git) repository=${shared%/.git} ;; *) repository=$root ;; esac
workspace=()
fetched=
for ((i = 1; i < $#; i++)); do
  j=$((i + 1))
  case ${!i} in
    -workspace) workspace=(--workspace "${!j}") ;;
    -clonedSourcePackagesDirPath) fetched=${!j} ;;
  esac
done
# Without that variable, macOS still knows the folder that only this user can read. Everybody can read /tmp.
temp=${TMPDIR:-$(getconf DARWIN_USER_TEMP_DIR)}
out=${LITTMANN_DIR:-${temp%/}/littmann/$(basename "$repository")}
mkdir -p "$out"

echo "building, with the log in $out/$name.log" >&2
rm -rf "$out/$name.xcarchive"
if ! xcodebuild archive "$@" -destination 'generic/platform=iOS' -archivePath "$out/$name.xcarchive" -derivedDataPath "$out/dd" \
    LD_GENERATE_MAP_FILE=YES CODE_SIGNING_ALLOWED=NO -quiet > "$out/$name.log" 2>&1; then
  grep -E 'error:|requires|contains [0-9]+ projects' "$out/$name.log" | sort -u | head -20 >&2 || true
  echo "measure.sh: the build failed" >&2
  exit 1
fi

# Xcode writes the map of the next build over this one, so it is read right away. One that belongs to
# something else is left out by littmann. Those of packages in one piece (Kit.o) are of no binary in the app.
maps=()
while IFS= read -r -d '' map; do
  IFS= read -r first < "$map" || true
  case $first in *.o) ;; *) maps+=(--linkmap "$map") ;; esac
done < <(find "$out/dd" -name '*-LinkMap-normal-arm64.txt' -print0)

# A library can ask for an image or a file of the app by its name. This is where the build has put the packages from a server.
packages=()
if [ -d "${fetched:-$out/dd/SourcePackages}/checkouts" ]; then packages=(--packages "${fetched:-$out/dd/SourcePackages}/checkouts"); fi

littmann summary "$out/$name.xcarchive" --project "$root" ${workspace[@]+"${workspace[@]}"} ${packages[@]+"${packages[@]}"} ${maps[@]+"${maps[@]}"} \
  --estimate-deflate --top-n 30 --quiet --format markdown --save-snapshot "$out/$name.json"
