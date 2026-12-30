#!/bin/sh
# Puts the build after the advice where Xcode would put it: the app first, and the Info.plist last. It is
# smaller than the one before, so macOS asks nobody for a permission to notify.
set -eu
home=${FILM_HOME:?}
last=$(ls -d "$home"/Library/Developer/Xcode/Archives/*/Nimbus.xcarchive)
archives=$(dirname "$last")
to="$archives/Nimbus $(date -j -f %Y-%m-%d "$(basename "$archives")" +%d-%m-%Y), 12.10.xcarchive"
rm -rf "$to"
mkdir -p "$to/Products/Applications"
cp -cR "$home/../home-work/fixed-app/Nimbus.app" "$to/Products/Applications/Nimbus.app"
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString 7.4.1" -c "Set :CFBundleVersion 4125" "$to/Products/Applications/Nimbus.app/Info.plist"
touch "$to/Products/Applications/Nimbus.app"
cp "$archives/Nimbus.xcarchive/Info.plist" "$to/Info.plist"
