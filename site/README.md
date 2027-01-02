# The website

What people see of Littmann before they have it: a front page, the docs, and a film. It is a folder of plain files, asks no other server for anything, and can be read without JavaScript.

```sh
node site/build.mjs     # into build/site, about 20 seconds; after a change to a page, --no-wasm is enough
node site/serve.mjs     # look at it: http://localhost:4321, until you stop it
node site/check.mjs     # use what is in build/site like a visitor, in Chrome and WebKit, about 8 seconds
```

The build takes Blood with its packages ([Contributing](../CONTRIBUTING.md#set-up)), Node 22 or later, and `wasm-ld` (`brew install lld`). The check takes Google Chrome and, once, `npm install --prefix build/tools puppeteer-core`.

Two things are not in git, and a site can be built without them. The film comes from littmann.dev ([below](#the-film)). The disk image takes the signature of a maintainer, so in your site "Download" leads to the docs. The check says what it left out.

| | |
| :--- | :--- |
| `page/` | The front page, styles, scripts, pictures and films |
| `docs/` | The docs in Markdown. The number says the order, and `start` is the first page |
| `parts/` | What every page has around it |
| `pulse/` | What moves on the front page: the map of an app that beats, waves, and the stethoscope. Blood, as WebAssembly. `page/js/pulse.js` draws it with WebGL2 |
| `demo/` | The window of the Mac app in the page: `apps/ui` as it is, in Blood's own web host |
| `film/` | The film and the loops, from the takes to the sound |

## In which browsers

`check.mjs` goes through the site in Chrome and in the WebKit of this Mac, which Safari is made of. Neither shows a window, and both get real clicks and keys. `--in safari,dia` takes the apps themselves, with everything their user has set: each opens a tab, which has to stay in view for 20 seconds, and closes it. Clicks are made by a page there, so whether the film may play with sound is proved only by the first two. `browsers.mjs` has all four, and `webkit.swift` the windows for WebKit, which lie under the picture of the desktop.

It works from Safari 17.5 on. What Safari does differently, as of 27.2:

- When a page copies a WebGPU canvas several times in one picture, each copy is the first one. Blood's host does that for everything above a text, so panels, dots and outlines were missing in the live app. `page/demo/demo.js` tries it out, and the host draws on a plain canvas then.
- A 2D canvas does not know `fontStretch`. The figures in the lens use the font `Archivo Wide`, which is the wide end of the same file.
- What a script focuses after a click gets a ring. The film is told not to, unless somebody came with the keyboard.

Every browser may take the graphics chip away from a page, and phones do so when nobody has looked at it for a while. The picture of the body takes its place.

## How it goes online

It is at [littmann.dev](https://littmann.dev/), on Cloudflare, and the cask for Homebrew is in [nguyen-ta-cuong/homebrew-tap](https://github.com/nguyen-ta-cuong/homebrew-tap).

```sh
site/publish.sh         # a new version: disk image, notarized by Apple, website and cask. Raise TOOL_VERSION before
site/publish.sh site    # only the website and the page of the tap. The version that is out stays as it is
```

- **Look at a version before it is out,** because it can never change after that: `NOTARY_PROFILE=littmann site/release.sh` makes the disk image, and `publish.sh` takes this very file as long as it is of the last commit. Nothing goes online before the site has passed `check.mjs`.
- **The download** has an address that stays, `/download/latest/littmann.dmg`, and one for each version, which Homebrew and the app take. A version that is out never changes, because both refuse a file with another sum, and stays online as long as `build/releases` has it.
- **`/download/latest.json`** says which version is the latest. Every copy of the app that is out looks there, and gets its new version from `/download/VERSION/littmann.dmg`, so neither address may ever move. It only takes a version that is later than its own, has the signature of our team, and is notarized by Apple.
- **What is new** is on `docs/11-news.md`, and the app shows the same before an update: at most five sentences for a version, of 140 bytes each. `publish.sh` wants them for a new version, and `news.mjs` reads them.
- **The docs** go online as they are in the folder. So `publish.sh site` refuses once that page has a version that is not out: publish the version, and its docs come with it.
- **The app in the front page** is always the one of the version that is out. `publish.sh site` takes it from the website, whatever the sources or `build/site` have by now.
- **The tap** gets its cask from `host/littmann.rb` and its page from `tap/README.md`, when they are different there. Homebrew links the program inside of the app, so an app that has updated itself brings a new program too.
- **`host/`** is what runs at Cloudflare. `films.mjs` sends films in parts, without which Safari does not play them, and `www.mjs` leads from www.littmann.dev to littmann.dev. Everything else is files.
- **`_headers`**, which `build.mjs` writes, tells browsers to load nothing from other servers, and Cloudflare to leave the pages as they are. Without the second, it puts a script for its analytics into them. `serve.mjs` sends the same, so `check.mjs` notices what does not work with it, and `node site/check.mjs https://littmann.dev` looks at what is really online.
- [Releasing](../docs/releasing.md) has all steps for a version, and what may never change.

## What is where on the front page

- **Numbers** come from real runs. `terminal.mjs` has what `littmann` says about Nimbus, `SPEED` in `build.mjs` is from `bench.main`, and version and size are read when the site is built. Nimbus is the made-up app of `bench/ui/sample.blood`.
- **`page/demo/data`** are two snapshots of it, the symbols, the files with its dead code, `launch.json`, and `history.txt`, the sizes of twelve builds. `site/film/shoot.sh data` makes them again, all but the history. Change that by hand, also when Nimbus gets another size.
- **How Nimbus starts** is made up in `bench/ui/launch.blood`, function by function, and all numbers are counted from these. `launch.json` is only loaded when somebody opens the tab **Launch**. What a page cannot do there, such as recording an app, it says in a sentence above the window (`js/front.js`).
- **Without WebGL2** there is a picture of the body, without room for the window there are pictures of it, and with less motion nothing moves by itself.

## The film

`film/plan.mjs` says when everything happens, for the picture and for the sound. The heart beats 62 times in a minute, two beats are a bar, and all cuts are on that grid. `film/shoot.sh` films the real app in the background and renders the film.

It takes Xcode, ImageMagick, ffmpeg, `cwebp`, Google Chrome with `puppeteer-core`, and for the sound a Python with `numpy` and `scipy`. macOS asks once whether the terminal may record the screen and use accessibility. The top of the script has the commands.

**The film is not in git,** where each new one would add 25 MB for good. `page/media/film.json` has its SHA-256, and `shoot.sh film` writes that down. When `page/media/film.mp4` is missing or is another film, `build.mjs` gets the right one from littmann.dev. So until a new film is online, only the checkout in which it was made has it. `publish.sh` refuses to put a site online without it.

If the project lies in Documents, set `FILM_WORK=/tmp/film` for all of its steps: macOS asks before a copy of the app that it has not seen may read there, and no window opens until somebody answers.

A new scene moves all that comes after it by whole or half bars: in `plan.mjs` the words, the takes, `PARTS`, and `trash` and `code` in `sounds`, and in `score.py` the chords and the bells. The takes `trash` and `code` move three images and a source of Nimbus to the Trash of whoever films, and bring them back.

**Nimbus does not exist,** so no simulator can start it, and no App Store has it. In the take `launch` a made-up Xcode ([xcrun](film/shoot/xcrun)) says that it has started the app, and hands the recorder's notes over that `ui sample` has written. In `store` the App Store is that of the tests ([docs/app-store.md](../docs/app-store.md#trying-it-without-an-account)), with the apps in [store.jsonl](film/shoot/store.jsonl). The app is the real one in both. It records, counts, searches, downloads and compares by itself, and tests in `bench/ui` hold the numbers of both to those in the pictures.

These two are cut on what the app does, and that comes at another moment each time. After filming them again, [moments.py](film/shoot/moments.py) finds the seconds for `time` in `plan.mjs`. Those of each click and key are in the `.json` beside the take.

| What | With |
| :--- | :--- |
| "Preparing", then each "Launch 1 of 3", and the result | `launch.mov 380 388 104 20 5 24` |
| When the line around the circle is brightest. Each beat of the film pushes the blood on to one of these | `launch.mov line 6.5 11.4`, and so on for each launch |
| The beginning and the end of the download. The first push ends at about 41 MB, and the second at 83 | `store.mov 1160 255 66 30 9 25 0.3` |

`page/media/film.json` and `film.vtt` say what there is to see and to hear, for whoever cannot. Their words are written by hand, so change them with the cut, the takes and the numbers.

## After a change to the app

The pages show the app in many places: the icon, the live app and its data, photos of its tabs, drawings of the tab Launch and of the App Store, the loops, and the film. All but the film are there twice, for a dark page and for a light one, and the second file has `-light` in its name. `js/front.js` takes the right one. This brings all of them up to date, with a stop before the film, because somebody has to measure two takes for it ([above](#the-film)):

```sh
for step in prepare icons data take stills frames; do site/film/shoot.sh $step; done
# Write the new seconds of `launch` and `store` into film/plan.mjs, and then:
node site/build.mjs && site/film/shoot.sh film
node site/build.mjs --no-wasm && node site/check.mjs
```

After a change to the tab **Launch**, to how Nimbus starts, or to the App Store alone, `site/film/shoot.sh drawings` is enough. It writes `launch.json` and draws both without opening a window.

The download comes with the next version ([Releasing](../docs/releasing.md)).

`film` takes the map of the front page from `build/site`, which is why the site is built before it. Look at the takes before `frames`: the scripts in `film/shoot/takes` click on places, and a button may have moved. On a busy Mac the app takes longer, so look whether the message in `archive` comes within the first three seconds. `shoot.sh take open finding` films some of them again, where a take without a beginning of its own needs the one before it.
