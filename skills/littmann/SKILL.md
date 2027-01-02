---
name: littmann
description: Finds out what makes an iOS app big and what can safely go, with the local `littmann` command, and finds and removes dead code in Swift and Objective-C. Also says which code runs when an app starts, and how large apps are in the App Store. Use whenever the size of an iOS app is the question, also when nobody names a tool - the app or its download is too big, a new build grew, two builds are to be compared, unused or duplicate images, files or packages are to be cleaned out of an Xcode project, a pull request or CI job is to fail on growth or on new dead code, or somebody asks what is inside an .ipa, .xcarchive or .app, its Assets.car or its linker map. Use it as well when unused classes, methods or files are to be found or deleted, when a legacy project is to be cleaned up, or when somebody asks whether some code is still used, or what a change adds to the launch of an app.
license: Apache-2.0, see LICENSE
---

# Littmann

`littmann` measures a built iOS app and reads the project it was made from. It works offline, but for `store`, which asks the App Store. `record` starts the app in a simulator, and what that does online is up to the app. Every answer is one bounded document. Add `--format markdown` to what you read yourself, which is a third to a half shorter, and leave it out to compute with the JSON.

This page is enough for most tasks. `littmann agent-guide` prints the rest of the contract in about 1,000 lines: every field, filter, flag and exit code. With the name of a subcommand behind it (`littmann agent-guide diff`), it is less than half of that.

Two things have a page of their own:

- **Dead code:** [references/dead-code.md](references/dead-code.md). Read it before you take out any code, also a single method, and before you say that something is not used.
- **CI:** [references/ci.md](references/ci.md), with a ready job that fails a pull request when it adds dead code, one that takes dead code out and opens a pull request, and the commands for a gate that fails when the app grows.

To make an app smaller, go through **measure, decide, change, prove, report**. To explain a build that grew, measure both builds and go on at [Why a build grew](#why-a-build-grew). For what runs when the app starts, see [Launches](#launches). For apps of others, or for the version that people have now, see [The App Store](#the-app-store).

## Measure

Only a Release build for devices counts. Debug and simulator builds are far larger, and nobody downloads them.

**A project that you are going to change:** build it yourself, so that the build after the change can be made the same way. `scripts/measure.sh` in the folder of this skill archives the app with its linker maps and prints the report:

```bash
cd folder/of/the/xcode/project
/path/to/this/skill/scripts/measure.sh base -scheme MyApp
```

What follows the name goes to `xcodebuild`, so add `-workspace MyApp.xcworkspace` where there is one. The last line of the report names the snapshot, `base.json`. It lies outside of the repository, with the archive and the log. The first run is a clean build: for a large app, run it in the background. To measure an older version as well, check it out with `git worktree add` and run the script there: its snapshot lands in the same folder.

**A build that exists already:** give it to `littmann`, with the root of its project when you have that, and with a linker map only if it is of that very build.

```bash
littmann summary MyApp.ipa --project . --save-snapshot base.json --format markdown
```

Xcode keeps archives in `~/Library/Developer/Xcode/Archives/DATE/`. Of builds that nobody has anymore, the Littmann app may have kept a snapshot, named after app, version and build number, in `~/Library/Application Support/Littmann/builds/`. It stands in for the build in `query` and `diff`.

Three looks before you believe a report:

- **Warnings.** What could not be read has no findings, which is not the same as being fine.
- **The project was whole.** "Unused" means that no scanned file names it. `W_PROJECT_PARTIAL` says that code of the app was not found, and names the first part. `project.suggested_root_path` ("Scan instead") is the folder that has all of it: measure again with that one (`LITTMANN_PROJECT=/that/folder` in front of `measure.sh`). When there is none, the part is not checked out, or nothing says where it is. If the project is built from a workspace in a folder above it, that knows: add `--workspace /that/All.xcworkspace`, and leave `--project` the app's own repository. `measure.sh` does both when it gets `-workspace`. Otherwise look for the names yourself in the part before anything goes. Until then every owner is unproven too.
- **What belongs to others.** `project.also_scanned` lists packages in repositories of their own that were read along, and paths there begin with `../`. A change there is one for every app that uses them, and a commit in another repository. Leave it as a proposal unless you were asked to work there. `project.other_apps` lists the apps of the project that the one you measured is not. Only what yours is built from is in the report, but it shares files with them. What only they use is in `other_app_resource`, one finding for each of them. Never delete those files: they can move out of yours, and how is a question for the developer. With `W_PROJECT_APP_UNKNOWN` nobody could tell which app it is, and the findings are about all of them.

## Decide

Asked only what could go, report from here. Asked to make the app smaller, take the findings from the largest on, and go by their confidence (dead code has a table of its own, on its page):

| Confidence | What it takes |
| :--- | :--- |
| high | Change it. |
| medium | Something could not be seen. For an unused file that is a lookup by a variable. `W_PROJECT_DYNAMIC_REFS` says how many there are and names the first source file: search the code for the others (`UIImage(named:`, `Image(`, `forResource:`), and read what each can ask for. Or it is code that was not scanned (`W_PROJECT_PARTIAL`, see above), or the code of a library that is not here (`W_PROJECT_LIBRARIES_MISSING`): let Xcode fetch it, give the folder with `--packages`, and measure again. When that settles it, change it, and say what you checked. What lies in a shared package stays a proposal all the same (see above). |
| low | Code builds names that match. It stays, unless you can list every name that the code builds. |

Some things no scan can see. Leave them as a question to the developer: names that come from a server or a configuration file, pictures that would lose quality, a new framework to share files, a package to drop, a build setting that trades speed for size (`-Osize`).

The bytes of a small picture are an estimate. Xcode packs small ones into shared sheets, and each counts with its share by pixels (`sheet_bytes` in `--kind asset`). For many of them together that is close to what a build saves. A single one can be off by a factor of three, so do not promise its size: the next build has the answer.

## Change

Change what a file is generated from. A build setting in `project.pbxproj` often comes from an `.xcconfig`, from `project.yml` (XcodeGen) or from `Project.swift` (Tuist), and a fix in the generated file is gone after the next run. Set it at its source, and generate again.

A file that goes takes everything with it that names it: its entry in the project, its import, its license note.

## Prove

Measure again with the same arguments, and compare:

```bash
/path/to/this/skill/scripts/measure.sh head -scheme MyApp
cd /the/folder/that/both/reports/name
littmann diff base.json head.json --fail-on-new-findings high --format markdown
```

Without a build nobody knows the bytes, so say that. What can be shown is that nothing new looks unused: save a scan of the project alone (`--project` and no app) before and after the change, and compare those two.

You are done when the build succeeds, the project's tests pass, and the diff shows what you expected and no new finding. The diff is the only total: findings do not add up, because two of them can count the same bytes, and a build setting shows 0 bytes until it is built.

## Report

Say, in this order:

1. Installed size and download size, before and after. The download size of an archive is an estimate, and the App Store shows another one.
2. What you changed, and what each change brought.
3. What you checked for the findings of medium confidence.
4. What you left alone and why, each as a question that only the developer can answer.

The text of a finding counts 1 MB as 1,048,576 bytes, and the columns have exact bytes. Use one of the two throughout. A developer who wants to see it gets the same build as a map with `open -a Littmann MyApp.xcarchive`, or two builds side by side with both paths.

## Why a build grew

```bash
littmann diff old.json new.json --format markdown
```

Only what both sides have is compared, so give both the same companions when you measure them: project, linker maps, owners. A warning names what was left out.

1. **Account for the growth.** Go through the rows until they explain nearly all of the total. For a binary that grew, the modules say which code it is, and need the linker maps of both builds. For a catalog, the assets do.
2. **Find the cause.** `git log --oneline OLD..NEW -- PATH` leads to the change behind a file, a folder of sources or a package.
3. **Tell mistakes from features.** New duplicates and new findings are almost always mistakes, and worth fixing before a release. A new feature that costs what it costs is not.

## Launches

Which code runs before somebody can use the app, whose it is, and what a change has added. `littmann launch MyApp.ipa` alone says what runs before `main`. The rest needs a recording: a Release build for the simulator, with its linker map, that is started a few times.

```bash
xcodebuild build -scheme MyApp -configuration Release -destination 'generic/platform=iOS Simulator' \
  -derivedDataPath /tmp/launch LD_GENERATE_MAP_FILE=YES
map=$(find /tmp/launch -name MyApp-LinkMap-normal-arm64.txt)
littmann record /tmp/launch/Build/Products/Release-iphonesimulator/MyApp.app --linkmap "$map" \
  --simulator UDID --output /tmp/launch/new.launch.json
littmann launch /tmp/launch/Build/Products/Release-iphonesimulator/MyApp.app --linkmap "$map" \
  --recording /tmp/launch/new.launch.json --since /tmp/launch/old.launch.json --project . --format markdown
```

`find /tmp/launch -name '*LinkMap*arm64.txt'` lists the linker maps of all binaries: give that of each framework too, to both commands. `xcrun simctl list devices available` has the UDIDs.

- **To see what a change adds,** record the build before it and the one after it, in one simulator, and give the first one with `--since`. `since.files` has the sources that something new comes from, and whose each is. Read them, and say which of it could wait until the app is on screen. One with `whole_module` is all of a Swift package, and there `since.new_functions` says more. Two recordings of one build differ in a few functions as well, so look for a handful in the change before you blame it.
- **`@unowned` beside a module does not mean that nobody has it.** No rule is about it, or its sources are of several teams, as those of the main module often are. Who has to look at something new says `since.files`.
- **A linker map that is missing is no reason to record again.** What ran in that binary is counted in `unmapped`, and is new or not like all else. Only its modules, its pages and a budget need the map.
- **`record` installs the build in place of the app that is in that simulator,** and starts it. The data of the app stays. Ask before you use a simulator that somebody works with, or make one of your own: when another build of the app gets in there meanwhile, there is no recording.
- **Leave signing alone.** With `CODE_SIGNING_ALLOWED=NO`, some apps end at once (`E_LAUNCH_FAILED`).
- **What is recorded is the start that this simulator has.** When the app shows its welcome screens there, say so in your report.
- **A recording is about the version that it was made with.** With `W_RECORDING_OTHER_VERSION`, what is new in this one is not in the numbers. Record again before you say what runs.
- **An order file is worth little for most apps.** Write one (`--order-file`) only when somebody asks for it, or when 200 pages or more can go. `ORDER_FILE` in the target of the app takes it, and `--follows` says whether the next build has used it, with the linker maps of its frameworks too: the setting often reaches the app alone.
- Say how many functions and pages it is, and never how much quicker: nothing here has measured time.

## The App Store

How large an app is in the App Store takes one question and no account. When that is what somebody wants to know, for one app or for ten, download nothing:

```bash
littmann store search weather radar --limit 10 --format markdown
```

To look inside an app, or to compare a build with the version that people have now, download it. That takes `ipatool` and an Apple Account that is signed in, and `littmann store status` says what is missing.

```bash
mkdir -p /tmp/store
littmann store download com.example.nimbus --output /tmp/store/nimbus.ipa
littmann diff /tmp/store/nimbus.ipa MyApp.ipa --format markdown
```

- **Never sign in, and never ask for a password or a code.** Pass on what `next_step` says, and wait until the developer has done it.
- **Ask the developer before you add `--purchase`,** and say what comes with a yes: the app stays among the purchases of that account, and `ipatool` accepts new terms of the App Store for them, if there are any.
- Ask one thing after the other, not several at once. A download can be hundreds of megabytes. Delete it when you are done, and neither commit it nor pass it on: the address of the account is in it.
- Its code is encrypted (`W_FAIRPLAY_ENCRYPTED`). The sizes are right, but nobody can tell its modules, and it has the images for every device. So compare it with an `.ipa` or an archive, and never with `store_bytes`, which is the number in the App Store.
- `littmann store versions com.example.nimbus` lists earlier ones, and `--version-id` downloads one of them. A snapshot of each shows how an app has grown.
