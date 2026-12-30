#!/bin/sh
# Makes build/Littmann.dmg, which the website offers: the app, with the program `littmann` and the skill for agents in it.
#
#   site/release.sh                                        for this Mac only
#   NOTARY_PROFILE=littmann site/release.sh                for everybody
#
# For everybody, it is signed with the "Developer ID Application" identity in the keychain (or the one that SIGN_ID
# names), and Apple notarizes it, which takes a few minutes. The profile is the one that
# `xcrun notarytool store-credentials littmann` has saved. Without it the signature is ad hoc, and only the Mac that it
# was made on opens the app without asking.
set -eu

cd "$(dirname "$0")/.."
command -v blood > /dev/null || PATH="$HOME/.blood/bin:$PATH"
version=$(sed -n 's/^pub const TOOL_VERSION: str = "\(.*\)"$/\1/p' core/ir/values.blood)
# What is out stays as it is, because the app and Homebrew know the sum of that file, and site/build.mjs puts all of build/releases online.
if [ -n "${NOTARY_PROFILE:-}" ]; then
    case $(curl -sS -m 20 -I -o /dev/null -w '%{http_code}' "https://littmann.dev/download/$version/littmann.dmg") in
    404) ;;
    200) echo "release.sh: version $version is out already. Raise TOOL_VERSION in core/ir/values.blood" >&2; exit 1 ;;
    *) echo "release.sh: littmann.dev does not say whether version $version is out" >&2; exit 1 ;;
    esac
fi
if [ -n "${NOTARY_PROFILE:-}" ] && [ -z "${SIGN_ID:-}" ]; then
    SIGN_ID=$(security find-identity -v -p codesigning | sed -n 's/.*"\(Developer ID Application: .*\)"$/\1/p' | head -1)
    test -n "$SIGN_ID" || { echo "release.sh: no \"Developer ID Application\" identity in the keychain" >&2; exit 1; }
    export SIGN_ID
fi
# What it is made of, if that is a commit as it is.
sources() { git diff --quiet HEAD 2> /dev/null && git rev-parse HEAD || true; }
from=$(sources)
made=$(mktemp -d)
trap 'rm -rf "$made"' EXIT
disk="$made/disk"
mkdir "$disk"

sh apps/mac/bundle.sh "$disk"
ln -s /Applications "$disk/Applications"

# Has Apple look at a file, and says what it did not like.
notarize() {
    xcrun notarytool submit "$1" --keychain-profile "$NOTARY_PROFILE" --wait --output-format json > "$made/said.json"
    if ! grep -q '"status" *: *"Accepted"' "$made/said.json"; then
        cat "$made/said.json" >&2
        xcrun notarytool log "$(sed -n 's/.*"id" *: *"\([^"]*\)".*/\1/p' "$made/said.json" | head -1)" --keychain-profile "$NOTARY_PROFILE" >&2
        echo "release.sh: Apple did not accept $(basename "$1")" >&2
        exit 1
    fi
}
if [ -n "${NOTARY_PROFILE:-}" ]; then
    # The app gets a ticket of its own, so that it also opens where there is no network.
    ditto -c -k --keepParent "$disk/Littmann.app" "$made/app.zip"
    notarize "$made/app.zip"
    xcrun stapler staple -q "$disk/Littmann.app"
fi

mkdir -p build
hdiutil create -quiet -volname Littmann -srcfolder "$disk" -fs HFS+ -format ULFO -ov "$made/Littmann.dmg"
if [ -n "${SIGN_ID:-}" ]; then codesign --timestamp --sign "$SIGN_ID" "$made/Littmann.dmg"; fi
if [ -n "${NOTARY_PROFILE:-}" ]; then
    notarize "$made/Littmann.dmg"
    xcrun stapler staple -q "$made/Littmann.dmg"
    # What the Mac of somebody who downloads it will say.
    spctl --assess --type open --context context:primary-signature "$made/Littmann.dmg"
    spctl --assess --type execute "$disk/Littmann.app"
fi
mv "$made/Littmann.dmg" build/Littmann.dmg
if [ -n "${NOTARY_PROFILE:-}" ]; then
    # site/build.mjs gives each of these an address of its own.
    mkdir -p "build/releases/$version"
    cp build/Littmann.dmg "build/releases/$version/littmann.dmg"
    # The app asks for the first of these before it offers the version to somebody, and the front page says the other one.
    printf '{ "macos": "%s", "app_bytes": %s }\n' "$(plutil -extract LSMinimumSystemVersion raw "$disk/Littmann.app/Contents/Info.plist")" \
        "$(find "$disk/Littmann.app" -type f -exec stat -f %z {} + | awk '{ n += $1 } END { print n }')" > "build/releases/$version/about.json"
    # So site/publish.sh can take this very file after somebody has looked at it.
    rm -f build/Littmann.commit
    if [ -n "$from" ] && [ "$(sources)" = "$from" ]; then echo "$from" > build/Littmann.commit; fi
fi
echo "build/Littmann.dmg, $(stat -f %z build/Littmann.dmg | awk '{ printf "%.1f MB", $1 / 1000000 }'), $([ -n "${NOTARY_PROFILE:-}" ] && echo "notarized by Apple" || echo "for this Mac only")"
