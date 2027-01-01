---
name: Start here
title: Start *here.*
about: Install Littmann, open an iOS app in it, and find out what makes it big. It takes about two minutes.
lead: Install it, open an app, and see what makes it big. That takes about two minutes.
---
## Install {#install}

Littmann runs on Macs with Apple silicon and macOS 15 or later.

1. [Download](/{{DOWNLOAD}}) `littmann.dmg`, open it, and drag **Littmann** into **Applications**.
2. Start it. The newest archives that Xcode made on this Mac are on the start screen already.

Or let [Homebrew](https://brew.sh/) do it, which sets up the program `littmann` for the terminal as well:

```bash
brew install --cask nguyen-ta-cuong/tap/littmann
```

The app is notarized by Apple. On its start screen it asks once whether it may look for [new versions](/docs/app/#updates) of itself, and does so only after a yes.

Littmann is open source, under the Apache License 2.0. Its [sources](https://github.com/nguyen-ta-cuong/littmann) are on GitHub.

The program `littmann` and a skill for coding agents are inside the app. You do not need them for the app itself. [Command line](/docs/cli/#install) and [Agents](/docs/agents/#install) say how to set them up.

## Open an app {#open}

Click an archive on the start screen, or drop one of these on the window:

| | |
| :--- | :--- |
| `.xcarchive` | What Xcode makes with **Product → Archive**. The best choice, because Littmann can find the project and the linker map that belong to it. |
| `.ipa` | What you upload or hand out. It has a download size as well. |
| `.app` | A build folder. Debug builds are much larger than what people download, so use a Release build. |

Archives and `.ipa` files also open from the Finder, and all three with `open -a Littmann MyApp.xcarchive`.

No build at hand? **App Store** on the start screen finds what is in the App Store of your country, your own app as well, and says how large it is. With your Apple Account, it [downloads](/docs/app/#store) what is free or what you have bought, and opens it here.

## Read the map {#map}

Every rectangle is a file, a module or an image, and it is as large as what it takes on a device. Blue is code and everything in a framework, yellow is the images in the asset catalogs of the app, green is an app inside the app, such as a widget or a watch app. Everything else is gray.

Red blood cells are what can go. They fill as much of a rectangle as the app could do without: all of an image that nothing uses, and two thirds of a font that is there three times. Point at it, and Littmann says how much that is.

Click a folder to go into it, and press <kbd>esc</kbd> to come out again. Click a file to see its path, its size and what was found about it.

On the right are the [findings](/docs/findings/), the largest first. Each one is a red cell too, the larger the more it takes, and says what could go and how sure Littmann is. “Up to 8.7 MB can go” on the left is all of them together, and all the red on the map.

## Add the project {#project}

With the folder of the Xcode project, Littmann finds what nothing in it uses, and names the files to change instead of the files in the app.

When it knows where the app was built, it says **Found project MyApp** on the left. Click **Use**. Otherwise click **Add** next to **Project folder**.

## Get a linker map {#linkmap}

Without one, the main executable is a single blue block. With one, it falls apart into modules: yours, and every package that was linked in.

1. In the build settings of the project, set **Write Link Map File** (`LD_GENERATE_MAP_FILE`) to **Yes** for Release. In those of one target it is only for that one, and the [frameworks](/docs/launch/#linkmaps) of the app have none.
2. Archive again.
3. Open the archive. Littmann says **Found MyApp LinkMap**. Click **Use**.

That is a yes for all builds of this app, so later ones get their linker maps without a click. Xcode writes each linker map over the last one. Leave Littmann open while you work, and it reads every new archive before that happens.

> [!NOTE] A linker map belongs to exactly one build. Littmann compares it with the app, and leaves out one that does not fit.

## What next {#next}

- [What the app can do](/docs/app/), with all keys.
- [All sixteen rules](/docs/findings/), and what to do about each.
- [The code that nothing uses](/docs/dead-code/), and how to take it out.
- [What runs at launch](/docs/launch/), whose it is, and what your last change has added.
- [Give it to your agent](/docs/agents/), or [stop growth in CI](/docs/ci/).
