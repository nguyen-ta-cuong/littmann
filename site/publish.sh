#!/bin/bash
# Puts Littmann online: the disk image, the website at littmann.dev, and the cask for Homebrew.
#
#   site/publish.sh          a new version. Raise TOOL_VERSION in core/ir/values.blood before
#   site/publish.sh site     only the website and the page of the tap (site/tap). The version that is out stays as it is
#
# It takes the "Developer ID Application" identity, the notary profile `littmann` (see release.sh), `gh`, which is logged in
# to the account with the tap, and `wrangler`, which is logged in to the Cloudflare account with the domain.
# site/host has what Cloudflare runs. `wrangler deploy --config site/host/www.jsonc` was needed once, for www.littmann.dev.
set -euo pipefail
cd "$(dirname "$0")/.."
address=https://littmann.dev tap=nguyen-ta-cuong/homebrew-tap
version=$(sed -n 's/^pub const TOOL_VERSION: str = "\(.*\)"$/\1/p' core/ir/values.blood)
wrangler=(npx --yes wrangler@4); export WRANGLER_SEND_METRICS=false
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
fail() { echo "publish.sh: $1" >&2; exit 1; }
sum() { shasum -a 256 build/Littmann.dmg | cut -d' ' -f1; }

# What is out is what the website says, because the app and Homebrew get it from there.
curl -fsS -m 20 "$address/download/latest.json" > "$work/live.json" || fail "$address does not say which version is out"
live() { node -p 'JSON.parse(require("fs").readFileSync(process.argv[1]))[process.argv[2]]' "$work/live.json" "$1"; }
out=$(live version) out_sum=$(live sha256)
gh repo clone "$tap" "$work/tap" -- -q
cask=$work/tap/Casks/littmann.rb
# Puts into the tap what is different there: its page, and the cask when a version and the sum of its file are given.
to_homebrew() {
    local what="the README" me
    cp site/tap/README.md "$work/tap/README.md"
    if [ $# -gt 0 ]; then
        what="Littmann to $1"
        sed -e "s/@VERSION@/$1/" -e "s/@SHA256@/$2/" site/host/littmann.rb > "$cask"
    fi
    git -C "$work/tap" add README.md Casks
    ! git -C "$work/tap" diff --cached --quiet || return 0
    me=$(gh api user --jq '"\(.id)+\(.login)@users.noreply.github.com"')
    git -C "$work/tap" -c user.name="${tap%/*}" -c user.email="$me" -c commit.gpgsign=false commit -qm "Update $what"
    git -C "$work/tap" push -q
}
described=$(node site/news.mjs)
case ${1:-version} in
version)
    # Whoever has a version does not get another one with the same number. Only Homebrew may still lack it, when the last run
    # broke off.
    if [ "$out" = "$version" ]; then
        ! grep -q "^  sha256 \"$out_sum\"$" "$cask" || fail "version $version is out already. Raise TOOL_VERSION in core/ir/values.blood, or publish only the site"
        to_homebrew "$version" "$out_sum"
        echo "$address had Littmann $version already, and now Homebrew has it too"; exit
    fi
    # The app shows this to everybody who has an older one.
    [ "$described" = "$version" ] || fail "the docs are about version $described, and TOOL_VERSION is $version"
    node site/news.mjs "$version" > /dev/null
    # What release.sh has made of these very sources goes out as it is, so that somebody can look at it first.
    if git diff --quiet HEAD && [ "$(cat build/Littmann.commit 2> /dev/null)" = "$(git rev-parse HEAD)" ] && cmp -s "build/releases/$version/littmann.dmg" build/Littmann.dmg; then
        echo "publishes the build/Littmann.dmg that was made of $(git rev-parse --short HEAD)"
    else NOTARY_PROFILE=${NOTARY_PROFILE:-littmann} site/release.sh; fi ;;
site)
    [ "$described" = "$out" ] || fail "the docs are about version $described already, and only $out is out. Publish the new version, and the docs come with it"
    # Homebrew refuses a file that is not the one it knows.
    [ "$out" = "$version" ] && [ "$(sum)" = "$out_sum" ] || fail "build/Littmann.dmg is not version $out, which is out. Take it from $address/download/$out/littmann.dmg, and about.json beside it into build/releases/$out, or publish a new version" ;;
*) sed -n '2,11s/^# \{0,1\}//p' "$0"; exit 2 ;;
esac
xcrun stapler validate -q build/Littmann.dmg || fail "Apple has not notarized build/Littmann.dmg"

# The app in the page is the one of the version that is out, whatever the sources are by now. It comes from the website, since
# build/site can have one from before that version.
app=()
if [ "$out" = "$version" ]; then
    curl -fsS -m 60 -o "$work/surface.wasm" "$address/demo/surface.wasm" || fail "$address did not send the app in its front page"
    app=(--app "$work/surface.wasm")
fi
node site/build.mjs --url $address ${app[@]+"${app[@]}"}
# Git has only the sum of the film, and a site for one's own Mac may do without it.
film=$(node -p 'JSON.parse(require("fs").readFileSync("site/page/media/film.json")).sha256')
[ "$(shasum -a 256 build/site/media/film.mp4 2> /dev/null | cut -d' ' -f1)" = "$film" ] || fail "the site does not have the film that site/page/media/film.json names. Copy site/page/media/film.mp4 from the checkout in which it was made"
node site/check.mjs
"${wrangler[@]}" deploy --config site/host/wrangler.jsonc | grep -E "Uploaded|Deployed|custom domain"

# The new file has to be there before Homebrew sends anybody to it. latest.json is there within seconds, and the image of 0.2.3 itself answered with errors for five minutes.
there() { curl -fsS -m 10 $address/download/latest.json 2> /dev/null | grep -q "$(sum)" && curl -fsS -m 60 "$address/download/$version/littmann.dmg" 2> /dev/null | shasum -a 256 | grep -q "^$(sum) "; }
for i in $(seq 90); do
    ! there || break
    [ "$i" -lt 90 ] || fail "$address does not have the new disk image yet. Run this again, and it goes on with Homebrew"
    sleep 5
done
if [ "$out" = "$version" ]; then to_homebrew; else to_homebrew "$version" "$(sum)"; fi
echo "$address has Littmann $version, and so has Homebrew"
