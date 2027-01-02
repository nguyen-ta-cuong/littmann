# Testing

This document says how Littmann is tested, and what to run after a change. Everybody who changes code needs the first section and [the table at the end](#what-to-run-after-a-change). The sections in between explain the tests, the fuzzers and the referees, how to try a change on real projects, and how to measure its speed.

All commands run in the root of the repository, with Blood installed ([Contributing](../CONTRIBUTING.md#set-up)). Times are from an M3 Pro with three threads. Put `time` in front of a command to get your own.

## Run the tests

```sh
blood test core/parsers/zip_tests.blood    # one file
blood test core/parsers -k zip64           # one package, by a word in the names of its tests
blood test core/parsers                    # one package
blood test                                 # all packages
blood check                                # types and ownership of everything
blood lint                                 # has to end with 0 findings
```

The first two are enough while you work. They compile only what the tests reach, so a mistake elsewhere goes unnoticed until `blood check`. A word that fits no test ends with exit code 2.

Blood keeps what it compiled in a store for each checkout. From an empty store, a package takes 10 to 100 seconds, and `blood check` about 20. The store also keeps the results of tests, but only of those that use no [service](#services-in-a-test). The others run again every time, which is nearly all of `core/engine`, so a second run is only a little faster. `cached` in the last line counts the results that came from the store.

The stores are in `~/.cache/blood`, where one checkout can fill some gigabytes. `blood cache prune --max-gb 5` makes room.

Runs that share a store take turns. To test packages side by side, give each run its own:

```sh
blood --db /tmp/lane1 test core/engine &
blood --db /tmp/lane2 test core/parsers core/dead &
wait
```

Keep these stores for the next time. Each belongs to the checkout that made it. In another one, `blood` warns, and then tests the sources of the first.

`BLOOD_JOBS=3 BLOOD_THREADS=3` in front of a command leaves the rest of the machine to others. The first limits the compiler, and the second the threads of `blood`, of the tests and of Littmann. When `blood` says `cannot read safe package tree`, its cache has lost a package, and `blood pkg fetch --offline` brings it back.

## What is tested where

Tests lie beside the code: `zip_tests.blood` belongs to `zip.blood`.

| Package | What a test does | What stands in for the world |
| :--- | :--- | :--- |
| `core/ir`, `core/parsers`, `core/dead`, `core/launch` | Gives a function a few bytes or lines | Files in memory |
| `core/engine` | Analyzes an app, a project or both | Files in memory, and an `assetutil` with a fixed answer |
| `apps/cli` | Runs a command line, and reads both streams and the exit code | `TestHost`: a disk in memory, no environment, tools that print nothing |
| `host/macos` | Reads disks, asset catalogs and the folders of Xcode, and records launches | A disk in memory, a stand-in for `xcrun`, a clock that the test moves. The recorder itself watches small programs for the Mac |
| `apps/ui` | Clicks and types, and reads the words on screen | A window without a screen |
| `apps/mac` | Drops files on the app, stops jobs, moves files to the Trash, updates the app | Real files, workers, and windows that stay off the screen |

The tests of the Mac app give it a temporary home folder. The Trash is a folder as well (`Basket` in [sweep_tests.blood](../apps/mac/sweep_tests.blood)), or takes nothing (`NoTrash` in [mac_tests.blood](../apps/mac/mac_tests.blood)). `NoUpdates` ends a test in which the app goes online unasked, and `Shop` is a website in a folder ([update_tests.blood](../apps/mac/update_tests.blood)). The App Store is [made up as well](app-store.md#trying-it-without-an-account): `tests/store` has an `ipatool` and a `curl` that ask nobody. Scripts stand in for Xcode, its simulators and `open` ([launches_tests.blood](../apps/mac/launches_tests.blood)). So no test touches your files, your account or a simulator. These tests wait up to a minute for a worker, since a busy Mac can take that long. A test that has to do something in the middle of a job must not count on being fast enough: with `Waiting` in [mac_tests.blood](../apps/mac/mac_tests.blood), the job stays in its middle until the test is ready.

Dead code has the most tests, and [a table of its own](dead-code.md#tests). [skill_tests.blood](../apps/cli/skill_tests.blood) runs every call of `littmann` in the [skill for agents](../skills/littmann/SKILL.md), so that both agree. Only an agent can show whether agents understand it. Give a fresh one a plain request in the folder of another project, and ask it at the end what was unclear. One that starts in this repository knows Littmann from `AGENTS.md`. What the program can say about itself belongs in [guide.blood](../apps/cli/guide.blood). The skill says the rest: when to use it, where builds come from, what is safe to change, and how to prove it.

### Services in a test

`core` opens no file. It asks services for what it needs ([Architecture](architecture.md#why-the-core-is-pure)), and a test fills them in. The project in this test has two images, and its code names one of them:

```blood
test "an image that nothing names is unused" {
    provide { std.tasks.PoolTasks } {
        let files = harness.imageset("App/M.xcassets", "old", ["2x"], 1_000, 1)
        files.append_move(harness.imageset("App/M.xcassets", "logo", ["2x"], 1_000, 2))
        files.push(("App/a.swift", text("import SwiftUI\nlet x = Image(.logo)")))
        assert shown(scan(one_app(synced()), files)?, .UnusedXcasset) == "high 1000 old.imageset"
    }
}
```

`harness` makes the images ([Fixtures](#fixtures)), and `scan` hands all files to the engine as `ir.ProjectSource.Memory`. `scan`, `one_app`, `synced`, `text` and `shown` are helpers in [project_tests.blood](../core/engine/project_tests.blood), and all tests in `core/engine` share them.

An analysis runs on several threads, and a test provides these too. There are two kinds:

- `std.tasks.PoolTasks` has real threads. In `core` and `apps/ui`, it has to stand in the `test` itself, because their manifests give this right to tests alone (`test_caps`). The compiler refuses a helper that provides it, with `service_wiring`. Write `needs { std.tasks.Tasks }` on the helper instead.
- `std.tasks.Tasks.Deterministic` runs one task after the other, on Blood's virtual machine. Time can be virtual there (`std.tasks.SimClock`), so a tool that hangs for ten minutes costs a test nothing ([assetutil_tests.blood](../host/macos/assetutil_tests.blood)).

Tests that draw their input by chance (`mut t: std.Tape`) run on the virtual machine too. It gives each case 64 MB, and memory counts even after it was freed. A small project fits. The sample app does not, and the test ends with `VM byte cap spent`.

## Fixtures

[tests/harness](../tests/harness) writes the files that the tests read: archives, binaries, property lists, LinkMaps, Xcode projects, asset catalogs, the index of git, compiled modules of Swift. It writes them byte by byte, as the definition of each format says, such as `<mach-o/loader.h>`.

Apart from the standard library, it shares no code with the parsers. If both had the same wrong idea of a format, they would agree, and every test would pass. So never build a fixture with a parser. `blood map tests/harness --deps` has to list no package. The harness also writes what readers often get wrong, such as archives whose local headers differ from the directory.

When a tool of Apple decides what is right, ask the tool, and put its answer into the test. The cases in [variants_tests.blood](../core/parsers/variants_tests.blood) are from `xcodebuild -showBuildSettings`. That command does not say what holds for one processor or one variant, such as `[arch=arm64]` or `[variant=normal]`. For these, build a source with a `#warning` behind each flag. More tools with an answer:

- `*.SwiftFileList` in the derived data has the sources that Xcode takes.
- `swift package dump-package` and `swift package describe --type json` say how SwiftPM reads a manifest.
- `swiftc -typecheck -emit-objc-header-path FILE` writes what Objective-C sees of Swift. Without `-import-objc-header`, that is only what is `public`.

## Fuzzing

Everything that Littmann reads can come from a stranger. An overflow or an index out of range ends the program, so no input may lead to one. The fuzz targets are tests whose names begin with `fuzz:`. They damage small valid files, or put text together from the pieces that a grammar cares about. A reader has to come to an end, with an answer or with an error that explains itself.

```sh
blood test core/parsers -k fuzz              # 8 cases for each target, as in every normal run
blood test core/parsers -k fuzz --fuzz 30s   # searches for 30 seconds in each target
blood test core/parsers -k fuzz --seeds 5000:1000   # tries 1,000 other cases, since --fuzz begins with the same ones every time
blood test core/parsers -k fuzz --list       # the targets
```

| Package | What its targets damage |
| :--- | :--- |
| `core/parsers` | Archives, binaries, property lists, LinkMaps, symbol files, Xcode projects, package manifests, asset catalogs, lock files, the index of git, code in Swift and C, recordings of launches, what the recorder writes, order files, answers of the App Store |
| `core/engine` | Snapshots, scripts, whole projects from which dead code is taken out, and all that `launch` can be given |
| `core/dead` | Names and macros in code, comments that ask for something, compiled modules, the lines that a removal takes out |
| `core/launch` | LinkMaps and recordings that do not fit each other |
| `host/macos` | Lists of simulators, and the log of a build |
| `apps/ui` | Two builds with any names and numbers, put beside each other, pictures of apps, and all that can happen on the tab Launch, in any order |

The targets run one after the other. To finish sooner, run single files in stores of their own: [fuzz_tests.blood](../core/parsers/fuzz_tests.blood) is mostly about apps, and [fuzz_project_tests.blood](../core/parsers/fuzz_project_tests.blood) about projects.

A failure begins like this, here after a check of a length was taken out of [zip.blood](../core/parsers/zip.blood):

```text
parsers.fuzz.fuzz: damaged directory records never trap (depth 0, Direct) vm
  fail cases=1 seed=0: integer_overflow
  original: bt1_55_parsers.fuzz.fuzz: damaged directory records never trap_0_1_0_0_2_0_2
  rerun: blood test --replay 'bt1_55_parsers.fuzz.fuzz: damaged directory records never trap_0_1_0_0_2_0_2' --engine vm
  stack:
  parsers:parsers.zip.zip64_field
```

The stack begins with the function that failed, and the command after `rerun` repeats this one case. Its token only fits the test as it is now. So keep the failure as an ordinary test, with the smallest input that shows it and the error that it has to get. `directory records that lie are refused` in [zip_tests.blood](../core/parsers/zip_tests.blood) is a list of such cases.

Other tests with a tape check a law, such as "a diff turned round is the same diff with its signs turned". `--seeds 1000` gives them more cases.

## Model checking

In the app, files are dropped, jobs cancelled and builds compared in any order, while workers answer whenever they are done. [job_tests.blood](../apps/ui/job_tests.blood), [backlog_tests.blood](../apps/ui/backlog_tests.blood) and [recording_tests.blood](../apps/ui/recording_tests.blood) put the state machines of the app into a model with a user and workers. Blood's package `verify` visits every state that this model can reach, and checks the same rules in each. [The Mac app](mac-app.md#what-is-proven) lists them. After a change to [job.blood](../apps/ui/job.blood), [backlog.blood](../apps/ui/backlog.blood) or [recording.blood](../apps/ui/recording.blood), adapt the model and leave the rules as they are.

## Referees

What Swift, Clang and Xcode do is a fact that can be looked up. The scripts in [tests/judge](../tests/judge) make many cases, ask Apple's tools about each, and compare the answers with those of Littmann. A mistake is, for example, something in use that is called certain, or a name of iOS that is called missing. Then the exit code is 1. An answer that is only too careful is counted, and is no mistake. Compare that number with the one from before your change. For `swift_header.py` it is 188 of 1,446.

The scripts need Xcode and Python 3, and most of them the program, which they take from `build/littmann` or from `$LITTMANN`. The text at the top of each explains its options.

```sh
blood build littmann.main -o build/littmann
blood build judge.main -o build/judge          # for layout.py and order.py
python3 tests/judge/conditions.py ~/projects/wikipedia-ios
```

The table gives each run by its arguments. `FOLDER` is a clone of a public repository. Numbers are seeds, so the same ones make the same cases.

| Script | The question | The referee | Short run | Full run | After a change to |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [layout.py](../tests/judge/layout.py) | Are declarations and names of Swift where Apple's parser sees them, in any layout? | `swift-frontend -dump-parse` | `1 24 FOLDER`, 1 s | `1 700 FOLDER`, 10 s | `lexer.blood`, `outline_swift.blood`, `mentions.blood` |
| [conditions.py](../tests/judge/conditions.py) | Which branches of an `#if` does some build have? | Clang and `swiftc` | `FOLDER`, 5 s | `--words FOLDER...`, 4 min; with `--headers`, 10 min. Then once more with `--system macOS`, `watchOS`, `tvOS`, `visionOS` and `macCatalyst` | `conditions.blood`, `conditions_c.blood`, and with `--words` for `headers_made` in `modules.blood` and `headers_of_clang` in `foreign.blood` |
| [headers.py](../tests/judge/headers.py) | Which macros does a source get from headers and settings? | Clang, on projects made by chance | `1 4`, 10 s | `1 200`, 2 s for each project | `flags.blood`, `reach.blood`, `modules.blood` |
| [macros.py](../tests/judge/macros.py) | Which declarations can the code of a macro use? | `swiftc`, with real macros | | 1 min | `signs.blood` |
| [asked.py](../tests/judge/asked.py) | Is anything certain whose name a protocol of iOS asks for? | The interfaces that Xcode prints | `CoreLocation`, 30 s | 90 s, later 1 s | `who_asks` in `find.blood`, `names.blood` |
| [names.py](../tests/judge/names.py) | Is a name of iOS called missing in Swift? | The compiler's list of all names in a module | `StoreKit`, 30 s | 6 min | `strangers.blood`, `bare.blood`, `members.blood`, `sight.blood` |
| [names_objc.py](../tests/judge/names_objc.py) | The same in Objective-C | Clang's list of all names in a header | `UIKit/UIKit.h`, 5 s | 1 min | `strangers_objc.blood` |
| [closed.py](../tests/judge/closed.py) | Is something called missing in real sources that build by themselves? | `swiftc`, which first throws out what does not build | | `FOLDER...`, 1 to 2 min for each | The files of `names.py`, `uses.blood`, `duties.blood` |
| [swift_header.py](../tests/judge/swift_header.py) | Does Objective-C still build when dead Swift has left the header that Xcode writes? | `swiftc` and Clang | `--only chain`, 15 s | 10 to 15 min | `swift_header.blood` |
| [pictures.py](../tests/judge/pictures.py) | Is a picture or a file in use called unused, because Xcode makes another symbol or another name of it, in a folder too, or because a call that asks for it is not known? | `actool`, on names made by chance, and the headers of the SDK | `1`, 20 s | `1 --names 1200`, 30 s | `refs.blood`, `forms.blood`, `escapes.blood`, the names in `xcassets.blood` |
| [lookups.py](../tests/judge/lookups.py) | Is a picture or a file in use called unused, because code puts its name together, or writes it with escapes, in a way that the search does not see? | `swiftc`, Clang and JavaScriptCore, which run code that chance has written and say which name it comes to | `1 10`, 20 s | `1 500`, 12 min | `refs.blood`, `refs_elsewhere.blood`, `escapes.blood`, `can_build` in `project.blood` |
| [store.py](../tests/judge/store.py) | Does the made-up `ipatool` of the tests say what the real one says? | The commands of `ipatool` and its code for new terms, built from its sources with Go around a made-up store | | 25 s, and a minute more the first time | `tests/store`, `signin.m`, `WORDS` in `store.blood`, and when a new `ipatool` is out |
| [judge.py](../tests/judge/judge.py) | Does a project still build without its dead code? | `swiftc` and Clang, on projects made by chance | `swift 1 1 --size 12`, 10 s | `swift 1 120` and `objc 1 120`, 10 to 15 min each | `mark.blood`, `plan.blood`, `cut.blood`, `carry.blood`, `lent.blood` |
| [order.py](../tests/judge/order.py) | Does an order file do what Littmann forecasts, to the byte on each page? | The linker, on programs made by chance | `1 10`, 10 s | `1 200`, 1 s for each program | `core/launch`, `orderfile.blood`, and when a new Xcode is out |
| [recorder.py](../tests/judge/recorder.py) | Does the recorder see all that runs, in its order, and does the program do the same with it? | What Clang and `swiftc` count, on programs made by chance | `1 10`, 30 s | `1 200`, 9 min | `recorder.c` |
| [simulator.py](../tests/judge/simulator.py) | Does a recording say what somebody has added to an app, does the linker use the order file, and is nothing left behind? | Xcode and a real simulator, which it makes for itself and deletes, with the example app | | Some minutes | `record.blood`, `simulator.blood`, and when a new Xcode or iOS is out |

Without the name of a module or a header, `asked.py`, `names.py` and `names_objc.py` begin a full run. `names.py` counts some names apart that nobody can know (`KNOWN`), such as those that `Darwin` declares with a macro.

Two more ways to try a change to `strangers_objc.blood` have no script. Let `swiftc` write the header of some Swift, and say every name of it in a source of Objective-C: none may be called missing. And in a copy of a project with both languages, change the first letter of every name that begins with a small one to a capital: then each place where C can declare something is tried with a name that has to be declared.

When a referee finds a mistake, add the case to the tests as well. They run for every change, and the short runs of these scripts [once a week](#the-website-and-ci).

## Real projects

A test holds what somebody thought of. Real projects hold the rest. Try a change to a rule, to the search for names or to dead code on some of them before you send it.

### Choose them

[projects.txt](../tests/judge/projects.txt) lists the 45 public projects behind the numbers in this repository, each with its commit. [projects.sh](../tests/judge/projects.sh) fetches all of them or the ones that you name, without pictures, as they were when they were measured:

```sh
tests/judge/projects.sh ~/projects Kingfisher wikipedia-ios
```

For a change about pictures, `git sparse-checkout disable` in a clone fetches the rest. Keep the clones outside of this repository, and pick them by what the change is about:

| The change is about | Such as |
| :--- | :--- |
| Swift and Objective-C together | `wikipedia-ios`, `wire-ios`, `WordPress-iOS` |
| Several apps, and code that they share | `firefox-ios`, `ios-mac-app`, `stripe-ios` |
| Packages in the same repository | `apple-browsers`, `ios-mac-app`, `NetNewsWire` |
| Packages in another repository | `apple-browsers`, with an empty folder `.git` in `iOS` of a copy. At commit `21805d6`, `dead-code iOS` has 418 certain entries and no missing source |
| Old Objective-C | `SDWebImage`, `JSQMessagesViewController`, `MacPass` |
| Code that is missing | `Kingfisher`, `Alamofire`, `GitHawk`. They lack nothing right after the clone, so the report of `dead-code` has to stay `complete` |

A clone of an app lacks its packages. Of the 45 projects, 38 miss a library right after the clone. The scan does not ask for functions, values, members and labels there, since the library could have them, so a false alarm stays unseen. There are two ways around that:

- Fetch the packages with `xcodebuild -resolvePackageDependencies -clonedSourcePackagesDirPath FOLDER`, and give `--packages FOLDER/checkouts` to `dead-code`.
- Take the brake out in a copy of the sources. Let `lacks_libraries` in `members.blood` answer `false` and `targets_lacking` in `duties.blood` nothing, and build that. Read every name by hand that it calls missing. Each has to be from a library.

[Findings](findings.md#changing-the-code-behind-the-rules) has two shortcuts for projects with several apps or repositories.

### Compare before and after

Keep the program from before the change (`cp build/littmann build/before`), and build the new one. Save this as `build/compare.sh`, and run `bash build/compare.sh build/before build/littmann ~/projects`. It takes a few seconds for each project:

```bash
#!/bin/bash
# compare.sh OLD NEW FOLDER: where two builds of littmann differ about the projects in FOLDER
out=build/compare && mkdir -p $out
said() {
  "$1" summary --project "$2" --quiet --save-snapshot $out/one.json > $out/report.json && jq -r '
    (.findings[] | "\(.confidence) \(.rule) \(.source_paths[0]) \(.id)"),
    (.dead_code // empty | (.all[] | "\(.confidence) code \(.name) \(.places[0].path) \(.id)"),
      (.doubts[] | "doubt \(.kind) \(.text)"))' $out/one.json | LC_ALL=C sort
}
for project in "$3"/*/; do
  name=$(basename "$project")
  said "$1" "$project" > "$out/$name.old"
  said "$2" "$project" > "$out/$name.new"
  diff "$out/$name.old" "$out/$name.new" > "$out/$name.diff" || echo "$out/$name.diff"
done
```

A snapshot has all findings, all dead code and all doubts of a project in one file. Read these lines of each `.diff` by hand:

- **A new line with `high`.** Open the file, and look for whoever could use it. This is where the worst mistakes are.
- **A lost line with `high`.** Find the reason why it is not certain anymore.
- **A new `doubt missing_source`.** In a project that builds it is a false alarm, until you have found the source that is missing.

### Take it out and build it

```sh
repo=$PWD
cp -cR examples/ferry-ios /tmp/ferry && cd /tmp/ferry
LITTMANN=$repo/build/littmann $repo/skills/littmann/scripts/prove.py -- -scheme Ferry
```

[prove.py](../skills/littmann/scripts/prove.py) takes out what is certain, in a copy. It builds the app before and after, and asks the index of the compiler whether every name that stays still means the same ([Dead code](dead-code.md#proving-a-removal)). The `verdict` in its JSON is `builds` here, and `proven` for a project whose tests ran on a device that you named. An entry in `taken_back` with the confidence `high` is a mistake of Littmann.

For a project that you cannot build, take the certain code out of a copy with `--patch`, and let `xcrun swift-frontend -frontend -parse` read each Swift file that changed.

### Take sources away

A scan has to notice when a source is missing that something needs. Try it in a copy of a project whose report is `complete`, such as the one above:

```sh
find . -name '*.swift' | sort -R | head -20 | while read -r file; do
  mv "$file" /tmp/held
  $repo/build/littmann dead-code . --quiet | jq -r --arg file "$file" '(if .complete then "not missed: " else "missed: " end) + $file'
  mv /tmp/held "$file"
done
```

In the example, two sources are not missed, and nothing uses these two. In `GitHawk`, the scan notices 59 of 60 sources that chance picked, and the last is a page of a playground. A change must not make that worse. When the app needs one that is not missed, the scan has a gap. [Dead code](dead-code.md#code-that-is-not-here) names those that are known.

### What came of it

These numbers are from 2026-12-30, for the 45 projects in the list. Versions 0.2.0 to 0.2.2 call the same code certain in all of them. Versions 0.2.3 and 0.3.0 leave eight of these declarations alone, since a comment asks for them to stay, so 2,674 are certain.

| | |
| :--- | :--- |
| Files with code | 53,421, of which 51 were not understood. What these name counts as used |
| Dead declarations | 12,966, and 2,682 of them certain. All of these are Swift, and two of them classes, one `private` and one `fileprivate` |
| Taken out of copies | 19,212 lines in 1,156 files. Every patch applied, and Apple's parsers found no error that was not there before |
| Built without them | Wikipedia (111 declarations, 874 lines) and NetNewsWire for iPhone (76 declarations, 548 lines). Xcode archived both, and the index of the compiler had nothing left that refers to one of them |
| Made-up projects | 842 that chance wrote for `judge.py`, with more than 165,000 removals. What was left compiled each time |
| Sources taken away | 320 of these two apps, one at a time. The scan noticed 314 |

None of this proves that the next project has no mistake. That is why something in use that is called certain comes before every other report.

## The same bytes everywhere

A report depends on its input and on the installed Xcode, and on nothing else. The number of threads must not show in it:

```sh
for n in 1 3 12; do BLOOD_THREADS=$n build/littmann dead-code examples/ferry-ios --quiet | shasum; done
```

Every line has to be the same. After a change to code that runs on several threads, do this on a large project too, and compare the snapshots of `summary`. [Architecture](architecture.md#many-threads-the-same-bytes) says how the code keeps this promise. As WebAssembly, the engine has to print the same bytes as well, and [tests/wasm/run.sh](../tests/wasm/run.sh) compares both.

## Speed and memory

```sh
blood build littmann.main -o build/littmann
blood build bench.main -o build/bench
build/bench
```

[bench/main.blood](../bench/main.blood) writes its inputs first, 1 GB in all, into `littmann-bench` in the folder for temporary files, and takes the same ones the next time. `build/bench FOLDER/large.ipa` takes another folder. Keep that outside of the repository: one of the inputs is a project, and in `build` it would count as code around the example, which is not `complete` then. The program ends with exit code 1 when one of these targets is missed:

| What | Target |
| :--- | :--- |
| The list of files and sizes of an `.ipa` of 500 MB | Less than 30 ms |
| Reading a LinkMap of 200 MB | At least 400 MB/s |
| Saying what a launch of 4,000 functions reads of that code, and what of it is new | Less than 500 ms |
| Analyzing a project of 5,200 files, with its dead code | Less than 1.2 s |
| `summary` of that app with the LinkMap, and saving a snapshot | Less than 1.5 s |
| `summary` of an app with two files, which shows what every run costs | Less than 100 ms |
| The memory for all three together | Less than 650 MB |
| `query` in a snapshot of 20,000 files and 250,000 symbols | Less than 50 ms |

Measure with all cores, on a Mac that has nothing else to do. With three threads, the project takes about 1.5 s and misses its target. To judge a change, keep both programs from before it, and run the two pairs in turns: `build/bench-before build/before`, then `build/bench`.

`build/ui frames` does the same for the window: 99 of 100 frames have to be ready within 16.6 ms, on a map of 5,800 cells, in a list of 250,000 symbols and over the 20,000 pages of a launch. `build/ui shots` draws every screen to a picture. [The Mac app](mac-app.md#seeing-a-change-without-a-window) has the commands.

## The website and CI

[CI](../.github/workflows/ci.yml) runs `blood check`, `blood lint`, all tests, `tests/wasm/run.sh`, `tests/ci/jobs.py`, `tests/ci/stop.py` and `node site/build.mjs` for each pull request. `tests/ci/part.sh core/engine 1 4` prints the files of the first of four parts of a package, which also helps to split it into stores.

Once a week, [another workflow](../.github/workflows/weekly.yml) lets every fuzz target search for two minutes and try a thousand new cases, runs the referees for a short time with new seeds, and records the example app in a real simulator. When it finds something, its log has the command that shows it again.

`node site/build.mjs` builds the website and follows every link in the user docs. `node site/check.mjs` uses the result like a visitor, in Chrome and WebKit. [The page about the website](../site/README.md) says what both need.

[tests/ci/jobs.py](../tests/ci/jobs.py) tries the two workflows for GitHub that the skill has for other projects ([skills/littmann/assets](../skills/littmann/assets)). It makes a small app and seven pull requests, runs every step as it stands in the file, and compares exit codes, notes and summaries. The job that opens a pull request with a removal also gets patches as a hostile build could write them, and has to refuse each, with no other programs at hand than the few that it needs. Files that are no workflow have to get one line that says why. The job that records a launch stands only [in the user docs](../site/docs/04c-launch.md), and is tried with a made-up Xcode: however it ends, the summary has to say why. That takes 20 seconds, or 2 minutes with `--build`, which has Xcode build the app too. One of these builds leaves a hook and tools of its own behind, and none of them may see a token.

[tests/ci/stop.py](../tests/ci/stop.py) ends the program in the middle of a made-up download and of a made-up recording, as Control-C, `kill`, a terminal that closes and an impatient agent do. Nothing may go on without it, and nothing may stay on the disk ([The App Store](app-store.md#ending-early)). That takes a few seconds.

## What to run after a change

`blood check`, `blood lint` and the tests of the package come first, every time. Then:

| You changed | Run |
| :--- | :--- |
| A parser | `blood test core/parsers -k fuzz --fuzz 30s`, and its referee when [the table](#referees) names one |
| A rule, or the search for names | `blood test core/engine`, `pictures.py` and `lookups.py` for `refs.blood`, `refs_elsewhere.blood` and `escapes.blood`, then [real projects](#real-projects) |
| `core/dead` | `blood test core/engine`, `blood test core/dead -k fuzz --fuzz 30s`, the referee of the file, then real projects |
| `core/launch`, `core/engine/launch.blood`, `recorder.c` | [What the page about launches says](launch.md#after-a-change) |
| What a snapshot holds, `query`, `diff` | `blood test core/engine -k fuzz --fuzz 30s`, `blood test apps/cli` |
| Code on several threads, or the order of a list | [The same bytes](#the-same-bytes-everywhere) with 1 and 12 threads, and `tests/wasm/run.sh` |
| `job.blood`, `backlog.blood`, `recording.blood` | `blood test apps/ui/job_tests.blood apps/ui/backlog_tests.blood apps/ui/recording_tests.blood` |
| A screen or a color | `blood test apps/ui`, its picture, and `build/ui frames` when it draws many things |
| `apps/mac` | `blood test apps/mac`, with little else running |
| `tests/store`, or what reads `ipatool` | `python3 tests/judge/store.py`, `blood test {core/parsers,host/macos,apps/cli,apps/mac}/store_tests.blood` |
| What starts `ipatool` or a simulator, or `littmann mcp` | `tests/ci/stop.py`, `blood test apps/cli`, and for a simulator `tests/judge/simulator.py` |
| `prove.py`, a job, `--format github` | `tests/ci/jobs.py --build`, `actionlint -ignore 'unexpected key "cache-mode"' skills/littmann/assets/*.yml` |
| `apps/ui`, `site` | `node site/build.mjs`, then `node site/check.mjs` |
| A page such as this one | `python3 tests/ci/links.py` |
| Anything that has to be fast | `build/bench` before and after |

Before a release, a maintainer runs all of it: all tests, every fuzz target for 30 seconds, every referee in full, `tests/ci/jobs.py --build`, `build/bench`, `build/ui frames`, and the comparison with the last release on public projects.
