# Littmann, for coding agents

Littmann is a local size analyzer and dead code finder for iOS apps: the program `littmann` ([`apps/cli`](apps/cli)) and a Mac app ([`apps/mac`](apps/mac), with its window in [`apps/ui`](apps/ui)) on one engine ([`core`](core), [`host/macos`](host/macos)). It is one Blood workspace. [`workspace.blood`](workspace.blood) lists the packages and pins the toolchain.

## Read first

Read the page for the part you change before you change it. Each one says what has to stay true there, and why.

| You change | Read |
| :--- | :--- |
| any `.blood` file, a manifest, or a compiler error | the Blood skill, `~/.blood/default/share/skill/SKILL.md`. Blood is pre-alpha, and its syntax changes between releases |
| something, and you do not know where | [docs/architecture.md](docs/architecture.md) |
| what the program prints or saves | [docs/formats.md](docs/formats.md) |
| a rule about size, confidence, or what goes to the Trash | [docs/findings.md](docs/findings.md) |
| `core/dead`, or `core/engine/dead_code.blood` and what is around it | [docs/dead-code.md](docs/dead-code.md) |
| `core/launch`, `core/engine/launch.blood`, the recorder, or what `host/macos` does with a simulator | [docs/launch.md](docs/launch.md) |
| the window or the Mac app | [docs/mac-app.md](docs/mac-app.md) |
| the App Store: its screen, `littmann store`, `littmann mcp`, signing in | [docs/app-store.md](docs/app-store.md) |
| tests, or something whose test you do not know | [docs/testing.md](docs/testing.md) |
| the website or the user docs | [site/README.md](site/README.md) |

## Commands

```sh
blood pkg fetch                                # once on each Mac: the packages that package.lock pins
blood check                                    # types and ownership, seconds
blood test core/parsers -k plist               # tests of one package, by a word in their names
blood lint                                     # has to have no findings
blood build littmann.main -o build/littmann    # the program. The root has no package, so name the entry
apps/mac/bundle.sh                             # build/Littmann.app
build/littmann dead-code examples/ferry-ios    # try it on the example
```

Runs that share a store take turns. To run several at once, give each its own: `blood --db /tmp/lane1 test core/dead`. `BLOOD_THREADS=3` keeps one from taking the whole machine.

`blood guide` has the syntax, `blood guide std` the standard library, and `blood map` and `blood show` answer questions about this code quicker than a search.

## Rules

1. **Nothing in use may ever be `high`.** People delete what is `high`, with one click. When you are not sure, the answer is `medium` with a reason. Something unused that is only `medium` is no bug, so never trade safety for a longer list.
2. **A change to what is found needs proof on both sides:** a test for what it finds, a test for something similar that it leaves alone, and a try on public projects with the lists compared before and after.
3. **`core` reads only through the services that it declares.** It has no capabilities, and it also builds as WebAssembly. What touches macOS belongs in `host/macos`.
4. **Input is hostile,** snapshots and projects included. Check a length or an offset before you use it, add up numbers from a snapshot with `saturating_add`, and give every loop over input an end that says "nobody knows", never "certain". Run the fuzz tests of what you changed: `blood test core/parsers -k fuzz --fuzz 30s`.
5. **The same input gives the same bytes.** No time, no name of a machine, no order of threads: `BLOOD_THREADS=1` and `BLOOD_THREADS=12` print the same. The SDK of the Xcode that is there is a part of the input.
6. **`littmann` changes nothing in a project, and puts no file there but those that somebody asks for. Only `littmann store` goes online,** also as a tool of `littmann mcp`, to ask Apple alone, for what somebody has asked. The app changes a project only after a click, all of a finding or nothing of it, with a way back. It goes online for its own new version, after a yes, and to the App Store, once somebody has opened that screen. No code of ours opens a connection there: `curl` and `ipatool` do. Nobody but `ipatool` gets a password.
7. **What the program prints is a contract.** A new field, code, option or limit belongs in [docs/formats.md](docs/formats.md), `apps/cli/guide.blood` and [`site/docs`](site/docs) in the same change.
8. **`tests/harness` shares no code with the parsers,** so that a parser cannot agree with its own mistake.
9. **How Swift, Clang, Xcode or SwiftPM behave is no question of opinion.** Compile a small case and look. The referees in [`tests/judge`](tests/judge) do that for thousands of cases.
10. **Tests never touch the user's Mac.** They have a home folder and a Trash of their own, and an App Store that is made up ([`tests/store`](tests/store)). Never run the real `ipatool`: it has somebody's account. No test starts a simulator or `xcodebuild` either. Whoever tries a recording by hand makes a simulator for that and deletes it afterwards, as `tests/judge/simulator.py` does, since those that are there belong to other work. Never open the bundled app with somebody's real home folder: `open -n -g build/Littmann.app --env HOME=/tmp/somebody`.
11. **No real apps in tests, examples or issues.** The made-up ones are Nimbus and Ferry. Docs name a public project only as something to try a change on.

## Finish

A change is finished when `blood check`, `blood lint` and `blood test` pass, its tests and docs are part of it (for a new feature that is the website too, with its front page and first steps, and somebody else has checked the claims against the code), [CHANGELOG.md](CHANGELOG.md) says under `[Unreleased]` what people notice, and the referees that [docs/testing.md](docs/testing.md) lists for it agree. Look at a changed screen before you say that it is right: `bench.ui.main` draws every screen to a picture without opening a window.

Comments say why, in whole sentences. Commit messages say in one sentence what is different now for the people who use it. Never force a push, and never publish a version: [docs/releasing.md](docs/releasing.md) is for maintainers.
