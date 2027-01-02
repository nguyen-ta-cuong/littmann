<p align="center">
  <img src="site/page/assets/icon-128.png" width="96" height="96" alt="">
</p>

<h1 align="center">Littmann</h1>

<p align="center">
  Shows what makes an iOS app big, and what can safely go.<br>
  A native Mac app and a command line tool. What is in your app never leaves your Mac.
</p>

<p align="center">
  <a href="https://github.com/nguyen-ta-cuong/littmann/actions/workflows/ci.yml"><img src="https://github.com/nguyen-ta-cuong/littmann/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="https://github.com/nguyen-ta-cuong/littmann/releases/latest"><img src="https://img.shields.io/github/v/release/nguyen-ta-cuong/littmann" alt="Latest release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache_2.0-blue" alt="License: Apache 2.0"></a>
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="https://littmann.dev/">Website</a> ·
  <a href="https://littmann.dev/docs/">Docs</a> ·
  <a href="https://littmann.dev/media/film.mp4">Film</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

<picture>
  <source media="(prefers-color-scheme: light)" srcset="site/page/media/map-light.webp">
  <img src="site/page/media/map.webp" alt="The Mac app with a map of an iOS app. Every rectangle is a file, a module or an image. Red blood cells mark what could go, and a list on the right names each finding with its size.">
</picture>

<p align="center"><a href="https://littmann.dev/#app">Try it in your browser.</a> The window on that page is the app itself, with the same made-up app in it.</p>

Littmann reads a build of your app and the Xcode project it came from. It measures every file, module and image, and finds what is shipped twice, what nothing uses, and what is heavier than it has to be. Every finding names the files and says how certain it is, and most say what they cost. Littmann also lists the Swift and Objective-C code that nothing uses, records what runs when the app starts, and says how large other apps are in the App Store.

## What it does

- **Maps a build.** `.ipa`, `.xcarchive` and `.app`, down to each image of an asset catalog and, with a [linker map](https://littmann.dev/docs/#linkmap), each module of the executable.
- **Checks sixteen rules** about size: duplicates, unused images, files and packages, images without lossy compression, simulator code, symbols that were not stripped, and [more](https://littmann.dev/docs/findings/).
- **Finds dead code** in projects with Swift, Objective-C or both. It needs no build and no index, reads every build configuration, and names the reason whenever something might still be in use.
- **Shows what runs at launch.** It starts your app in a simulator and writes down which functions run until somebody can use it: from which module and, by your `CODEOWNERS`, from which team, what of it is new since the last version, and what runs before `main`. Nothing in your project has to change for that, and it measures no time. It also writes an order file for the linker, and says when that is worth little.
- **Looks into the App Store.** How large other apps are, without an account. With your Apple Account, it downloads what is free or what you have bought: to look inside, to see what earlier versions of yours weighed, or to put the one that is out now beside your next build. For that it uses [ipatool](https://github.com/majd/ipatool), which Homebrew installs.
- **Compares two builds**, and fails a CI job when one breaks a budget for its size or has new findings. There are budgets for the launch too, and new dead code can fail a pull request.
- **Takes things out, and puts them back.** Unused files go to the Trash and out of the Xcode project. Unused code goes with a click, or as a patch for `git apply`. The app can undo both, until you refresh, add a file, open something else or quit.
- **Works for agents.** Short JSON with exact paths, and `littmann agent-guide` explains every field. `littmann mcp` hands the commands to an agent as tools, over the [Model Context Protocol](https://modelcontextprotocol.io/), and a [skill](skills/littmann) proves a removal in a copy of the project.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: light)" srcset="site/page/media/launch-clip-light.webp">
    <img src="site/page/media/launch-clip.webp" width="396" alt="The tab Launch: 1,461 functions run until the app is active, and 119 of them are new since the last release. Each page of its code is a small square, and beside them are the modules with their teams.">
  </picture>
  &nbsp;
  <picture>
    <source media="(prefers-color-scheme: light)" srcset="site/page/media/store-light.webp">
    <img src="site/page/media/store.webp" width="396" alt="The screen App Store: seven weather apps with their sizes and prices, and on the right one of them with a button that downloads and analyzes it, and a list of its versions.">
  </picture>
</p>

The tab **Launch** and the screen **App Store**. All apps in these pictures are made up, and so are all numbers in them.

## Install

On a Mac with Apple silicon and macOS 15 or later, [download the app](https://littmann.dev/download/latest/littmann.dmg). Apple has notarized it, and the command is inside ([how to link it](https://littmann.dev/docs/cli/#install)). Homebrew sets up both:

```sh
brew install --cask nguyen-ta-cuong/tap/littmann
```

## Quick start

Open the app. The newest archives that Xcode has made are on its first screen. Click one, and then **Use** beside the project and the linker map that Littmann has found for it. With the project, it also says what nothing uses.

In the terminal:

```sh
# What is in the app, and what can go
littmann summary MyApp.xcarchive --project . --format markdown

# Code that nothing uses
littmann dead-code . --format markdown

# What changed between two builds. Exit code 1 when the app grew by more than 1 MB
littmann diff MyApp-old.xcarchive MyApp.xcarchive \
  --budget-install-delta 1048576 --format markdown

# What runs when the app starts: record a Release build for the simulator first
littmann record MyApp.app --linkmap MyApp-sim-LinkMap.txt \
  --simulator 'iPhone 17' --output myapp.launch.json
littmann launch MyApp.xcarchive --linkmap MyApp-LinkMap.txt \
  --recording myapp.launch.json --project . --format markdown

# How large other apps are in the App Store
littmann store search weather --format markdown

# All of it as tools for an agent, here for Claude Code
claude mcp add --scope user littmann -- littmann mcp
```

[Launch](https://littmann.dev/docs/launch/#record) says how Xcode makes that build and its linker map. [Command line](https://littmann.dev/docs/cli/), [agents](https://littmann.dev/docs/agents/) and [CI](https://littmann.dev/docs/ci/) have the rest.

No app at hand? [`examples/ferry-ios`](examples) is a small one that is made up. Copy it out of the repository, because Littmann reads the files around a project as well:

```sh
git clone --depth 1 https://github.com/nguyen-ta-cuong/littmann.git
cp -R littmann/examples/ferry-ios /tmp/ferry-ios && cd /tmp/ferry-ios
littmann dead-code . --format markdown
```

This is some of what it says:

```text
| Confidence | Declarations | Lines |
| :--- | ---: | ---: |
| Certain (high) | 3 | 30 |
| Check first (medium) | 4 | 37 |
| Doubtful (low) | 0 | 0 |

- `MinuteStrip` (struct, 15 lines, high, `dead_code:ea7aa08a`)
  Nothing refers to it.
  - `Ferry/Timetable/MinuteStrip.swift:3-17`
  - owner: `@timetable`
- `MinuteDot` (struct, 7 lines, high, `dead_code:304c835e`)
  Only MinuteStrip, which nothing uses, refers to it.
  - `Ferry/Timetable/MinuteStrip.swift:19-25`
  - goes together with 1 other: `MinuteStrip` (dead_code:ea7aa08a)
  - owner: `@timetable`
```

Each of the four to check first says what to look for. One is a method in a class that calls methods by a name, and that name could come from a server.

## How certain is certain

Each finding is `high`, `medium` or `low`. When Littmann calls something unused, `high` means that it found nothing that uses it, and knows of nothing missing that could. Whatever could use it and cannot be read makes it `medium` at most: a name from a server, a macro, a source file that is missing, a library that is not on your disk. The finding then says what to check. So nothing in Objective-C is ever `high`, nor a class that is not private, because something could ask for it by its name while the app runs.

That is no proof. The search leaves out `node_modules` and most other folders that git ignores, and a framework without its sources can put a name together that no search finds. So build the app and use it before you ship.

In 45 public projects, Littmann calls 2,674 declarations certain. Taken out of copies, they left no new error for Apple's parsers. But a parser does not notice when something in use is gone, so Xcode has also built two of these apps without theirs, Wikipedia and NetNewsWire for iPhone ([how that was tried](docs/testing.md#what-came-of-it)).

Something in use that is called `high` is the worst bug this project can have. If you find one, please [report it](https://github.com/nguyen-ta-cuong/littmann/issues/new?template=wrongly-unused.yml). [Dead code](docs/dead-code.md) and [Findings](docs/findings.md#confidence) explain how this is decided, and name the gaps that are known.

## Littmann and Periphery

[Periphery](https://periphery.pro/) finds unused Swift code in another way: it builds the project and reads the index that the compiler writes. So it knows which declaration a name refers to, and also reports unused parameters, enum cases and imports. Littmann lists none of these. It compares names, so it finds less where several things share one. In return it needs no build, covers all configurations at once, reads Objective-C, which Periphery [cannot](https://periphery.pro/docs/analysis/objective-c/), and says for each entry what keeps it from being certain.

## Privacy

Littmann has no accounts and no analytics, and sends nothing of what is in your app or your project. An agent does, and so does a job in CI: what the command prints there goes to whoever runs them, with names, paths, sizes and single lines of your code.

Two things go online, each only when you ask for it or have said yes. The app looks for a new version of itself. And its screen **App Store** and `littmann store` ask Apple, also for your agent. Apple hears what you search for, and the bundle id of the app in the window when you open that screen. The password of your Apple Account goes to ipatool, which signs in at Apple with it, and to nobody else.

An app whose launch is recorded runs in a simulator, and goes online as it always does. [Privacy](https://littmann.dev/docs/privacy/) shows how to check what Littmann does.

## Build it yourself

Littmann is written in [Blood](https://blood-lang.org/), a young systems language. [CONTRIBUTING.md](CONTRIBUTING.md#set-up) has the commands that set it up and build `littmann`. After them, `apps/mac/bundle.sh` makes `build/Littmann.app`, with Xcode 26 or later.

| | |
| :--- | :--- |
| [`core`](core) | The engine: file formats, rules, dead code, launches. It touches neither disk nor network, and also builds as WebAssembly |
| [`host`](host) | What connects the engine to macOS and Xcode |
| [`apps`](apps) | The command (`cli`), the window (`ui`) and the Mac app around it (`mac`) |
| [`skills`](skills/littmann) | The skill for coding agents, with jobs for GitHub Actions |
| [`site`](site) | The website, with the sources of the [user docs](https://littmann.dev/docs/) in [`site/docs`](site/docs) |
| [`examples`](examples) | A small app to try Littmann on |
| [`tests`](tests), [`bench`](bench) | Fixtures, compilers as referees, and measurements |

Start with [the architecture](docs/architecture.md). The [docs for contributors](docs/README.md) cover the formats, the rules, dead code, launches, the App Store, the Mac app and testing.

## Contributing

Reports about wrong findings help the most, and pull requests are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) says how to set up, what has to stay true, and which tests belong to a change. Please report security problems [in private](SECURITY.md).

## License

The [Apache License 2.0](LICENSE) covers everything here but the work of others, which [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) lists, and the name, as section 6 of the license says. Please give a version that you change and hand out [a name and an icon of its own](docs/releasing.md#a-version-of-your-own).

Littmann is a trademark of Solventum or its affiliates, for stethoscopes. This project is not theirs, and they neither support nor endorse it.
