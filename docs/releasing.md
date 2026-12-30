# Releasing

How a version goes out: a disk image that Apple has notarized, the website with the docs of that version, the Homebrew cask, and a release on GitHub. Only maintainers can do this, because it takes the signing identity, the domain and the tap. The last section is for people who build a version of their own.

## What may never change

- **A version that is out.** Its disk image stays at `https://littmann.dev/download/VERSION/littmann.dmg` with the same bytes. Homebrew and the app both compare its checksum. A mistake is fixed with the next version.
- **`https://littmann.dev/download/latest.json`.** Every copy of the app since 0.1.4 reads it to learn about new versions. Fields can be added to it, and none can go or change its meaning.
- **The signature.** The app takes a new version only when it is signed by the same team and notarized. [The Mac app](mac-app.md) describes the checks. A certificate ends after some years. What was signed before stays valid, and a new certificate of the same team continues the line.

## What you need

- A clean checkout of `main` in which CI is green.
- Xcode 26 or later, Node 22 or later, `wasm-ld` (`brew install lld`), and Google Chrome with the library that drives it, `npm install --prefix build/tools puppeteer-core`.
- A "Developer ID Application" identity in the keychain, and a notary profile: `xcrun notarytool store-credentials littmann`.
- `gh`, logged in to an account that can push to the tap, and `wrangler`, logged in to the account with the domain.
- All earlier versions in `build/releases`, each as `VERSION/littmann.dmg`, and from 0.1.4 on with an `about.json` beside it. The website offers what is in there, so without them old downloads would disappear. Below `https://littmann.dev/download/VERSION/` are the same files, from 0.1.1 on.
- A new film as `site/page/media/film.mp4`, when there is one. Git has only its checksum ([the page about the website](../site/README.md#the-film)).

## Steps

1. **Say what is new.** [`site/docs/11-news.md`](../site/docs/11-news.md) gets a section with at most five sentences of 140 bytes each, since the app shows them before an update. In [`CHANGELOG.md`](../CHANGELOG.md), what stands under `[Unreleased]` moves below `## [VERSION] - DATE`, where step 9 looks for it, and the links at its end get the version too.
2. **Raise the version** in `TOOL_VERSION`, [`core/ir/values.blood`](../core/ir/values.blood). The program, the app and the website all take it from there.
3. **Renew what the website shows** when the window or the made-up app changed. `site/film/shoot.sh data` makes the data of the live demo, and [the page about the website](../site/README.md) has the steps for pictures and films.
4. **Prove it.** Run all tests, and the referees that [Testing](testing.md) lists for a release. When [`update.blood`](../apps/mac/update.blood) or [`update.m`](../apps/mac/update.m) changed, try the new updater as well, because step 10 only shows that the old one works: when the new one is broken, nobody who has this version ever gets another one. In a copy of the sources, set `TOOL_VERSION` to `0.0.1`, and take the question about its own signature out of `obstacle` in `update.blood`, since Apple has not notarized this copy. Build it with `SIGN_ID="Developer ID Application: …" apps/mac/bundle.sh`, start it with a home folder of its own, and have it update itself to the version that is out. That one then starts with your real home folder.
5. **Commit and push.** The disk image is made of a commit, and only of one.
6. **Make the disk image:**

   ```sh
   NOTARY_PROFILE=littmann site/release.sh
   ```

   It builds, signs and notarizes the app and the image, and leaves the image at `build/Littmann.dmg`. A copy is in `build/releases/VERSION`, with the `about.json` that the website needs. It refuses a version that is out.
7. **Look at it as somebody who downloads it.** Attach the image at a place of its own, since an older one may still be there, and copy the app out of it. Start it with a home folder of its own, open an archive, and try what is new:

   ```sh
   hdiutil attach build/Littmann.dmg -nobrowse -mountpoint /tmp/littmann-dmg
   ditto /tmp/littmann-dmg/Littmann.app /tmp/littmann-app/Littmann.app
   hdiutil detach /tmp/littmann-dmg
   open -n /tmp/littmann-app/Littmann.app --env HOME=/tmp/somebody
   ```

8. **Publish:**

   ```sh
   site/publish.sh
   ```

   It takes that very image as long as that was made of the last commit. After another commit it makes a new one, which nobody has looked at, so go back to step 6 then. It builds the website, tries it in Chrome and WebKit, puts it online, waits until the new file is there, and then tells Homebrew. Nothing goes online when the version is out already, when the docs are about another version, when Apple has not notarized the image, or when the film is not the right one.
9. **Tag the commit that the image was made of, and make the release on GitHub,** with the image and its checksum:

   ```sh
   version=$(sed -n 's/^pub const TOOL_VERSION: str = "\(.*\)"$/\1/p' core/ir/values.blood)
   git tag -a "v$version" -m "Littmann $version" "$(cat build/Littmann.commit)" && git push origin "v$version"
   (cd "build/releases/$version" && shasum -a 256 littmann.dmg > littmann.dmg.sha256)
   awk -v v="$version" 'index($0, "## [" v "]") == 1 { on = 1; next } /^## |^\[/ { on = 0 } on' CHANGELOG.md > build/notes.md
   test -s build/notes.md && gh release create "v$version" "build/releases/$version/littmann.dmg" "build/releases/$version/littmann.dmg.sha256" --title "Littmann $version" --notes-file build/notes.md
   ```

10. **Check what people get.** The download has the bytes of `build/Littmann.dmg`, an older copy of the app updates itself, `brew upgrade` finds the version, and `node site/check.mjs https://littmann.dev` passes.

A change to the website alone, or to the [page of the tap](../site/tap/README.md), goes online with `site/publish.sh site`. It refuses while the docs describe a version that is not out.

## A version of your own

The code, the docs and the website are under the Apache License 2.0. Its section 6 leaves out the name, and the icon stands for this project. So a version that you hand out needs its own:

- a name, the same in `APP` ([`bar.blood`](../apps/ui/bar.blood)), in `KEPT_ABOUT` ([`state.blood`](../apps/ui/state.blood)) and in `name` ([`bundle.sh`](../apps/mac/bundle.sh)),
- an icon in place of [`AppIcon.icon`](../apps/mac/AppIcon.icon), and another drawing in `emblem` ([`start_view.blood`](../apps/ui/start_view.blood)), which shows the stethoscope of the icon on the start screen,
- a bundle id, `BUNDLE_ID=com.example.sizes apps/mac/bundle.sh`, and the same in `APP_ID` ([`update.blood`](../apps/mac/update.blood)),
- a signature, `SIGN_ID="Developer ID Application: …"`. Without one, the app runs on the Mac that built it, and nowhere else without a warning.

Updates only work between copies that the same team has signed and Apple has notarized, and the app knows one address for them, that of littmann.dev. It is in [`update.blood`](../apps/mac/update.blood), in [`update.m`](../apps/mac/update.m), and in the words of the window in [`upgrade.blood`](../apps/ui/upgrade.blood).
