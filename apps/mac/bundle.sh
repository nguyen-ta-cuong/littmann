#!/bin/sh
# Builds Littmann.app into build/, or into the folder given: `apps/mac/bundle.sh [FOLDER]`. The program `littmann` and the
# skill for agents are in it, so that whoever has a new version of the app has one of these too.
#
# The icon is AppIcon.icon, a document of Apple's Icon Composer, which macOS 26 and later draw as glass.
# Xcode 26 or later makes of it what they need, and a picture for older ones.
#
# The signature is ad hoc, which is enough for the Mac it was built on, also for notifications. (macOS
# 27 refuses those to an app without a signature of its own, and to any app that runs from /tmp.) An app
# with such a signature cannot replace itself with a newer version. To give the app to others, set SIGN_ID
# to a "Developer ID Application" identity and have Apple notarize the result.
set -eu

cd "$(dirname "$0")/../.."
name=Littmann
app="${1:-build}/$name.app"
version=$(sed -n 's/^pub const TOOL_VERSION: str = "\(.*\)"$/\1/p' core/ir/values.blood)
test -n "$version" || { echo "bundle.sh: no version in core/ir/values.blood" >&2; exit 1; }

# The app that is there stays until there is a new one.
made=$(mktemp -d)
trap 'rm -rf "$made"' EXIT
blood ${BLOOD_DB:+--db "$BLOOD_DB"} build viewer.mac.main -o "$made/$name"
blood ${BLOOD_DB:+--db "$BLOOD_DB"} build littmann.main -o "$made/littmann-program"

# The oldest macOS it runs on is what the program itself was built for.
oldest=$(vtool -show-build "$made/$name" | awk '$1 == "minos" { print $2; exit }')
mkdir "$made/icon"
# In full, because a helper of this tool stays around in a folder of its own.
xcrun actool "$PWD/apps/mac/AppIcon.icon" --compile "$made/icon" --app-icon AppIcon --platform macosx --minimum-deployment-target "$oldest" --optimization space \
    --output-partial-info-plist "$made/icon.plist" > "$made/icon.txt" 2>&1 || true
test -s "$made/icon/Assets.car" -a -s "$made/icon/AppIcon.icns" || { cat "$made/icon.txt" >&2; echo "bundle.sh: no icon, which takes Xcode 26 or later" >&2; exit 1; }

rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Helpers" "$app/Contents/Resources"
mv "$made/$name" "$app/Contents/MacOS/$name"
mv "$made/littmann-program" "$app/Contents/Helpers/littmann"
cp -R skills/littmann "$app/Contents/Resources/skill"
sh licenses/all.sh > "$app/Contents/Resources/Licenses.txt"
mv "$made/icon/Assets.car" "$made/icon/AppIcon.icns" "$app/Contents/Resources/"
cat > "$app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key><string>en</string>
    <key>CFBundleDocumentTypes</key>
    <array>
        <dict>
            <key>CFBundleTypeName</key><string>iOS app</string>
            <key>CFBundleTypeRole</key><string>Viewer</string>
            <key>LSHandlerRank</key><string>Alternate</string>
            <key>CFBundleTypeExtensions</key><array><string>ipa</string><string>xcarchive</string></array>
        </dict>
    </array>
    <key>CFBundleExecutable</key><string>$name</string>
    <key>CFBundleIconFile</key><string>AppIcon</string>
    <key>CFBundleIconName</key><string>AppIcon</string>
    <key>CFBundleIdentifier</key><string>${BUNDLE_ID:-dev.littmann.viewer}</string>
    <key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
    <key>CFBundleName</key><string>$name</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>$version</string>
    <key>CFBundleVersion</key><string>$version</string>
    <key>LSApplicationCategoryType</key><string>public.app-category.developer-tools</string>
    <key>LSMinimumSystemVersion</key><string>$oldest</string>
    <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST
plutil -lint -s "$app/Contents/Info.plist"
# The program first, because the signature of the app is over that of everything in it. Apple only takes what has a time in
# its signature.
for part in "$app/Contents/Helpers/littmann" "$app"; do codesign --force --options runtime ${SIGN_ID:+--timestamp} --sign "${SIGN_ID:--}" "$part"; done
codesign --verify --strict --deep "$app"
echo "$app $version, for macOS $oldest and later, $(du -sh "$app" | cut -f1 | tr -d ' ')"
