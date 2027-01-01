---
name: Launch
title: What runs at *launch.*
about: See which code your iOS app runs before anybody can use it, whose it is and what of it is new, and make an order file for the linker.
lead: A large app runs more than a thousand functions before anybody can use it. Littmann records them in a simulator, says which module and which team they are from, and what your last change has added.
---
## What you see {#see}

- **Which code runs until the app is active,** by module and by [team](/docs/inputs/#owners). Also until it has launched (`didFinishLaunching` is over), and until some seconds later.
- **What of it is new** since the last version, with the source files that it is from.
- **What runs before `main`:** initializers, `+load` methods, and frameworks of your own that iOS has to load first.
- **How many pages of code that reads.** iOS reads code from the disk in pages of 16 KB, and an [order file](#order-file) can spare some of them.

There are no milliseconds. A Mac is no phone, and an app is slower while it is recorded. What runs is nearly the same every time, so you can compare two versions, and a job in CI does not fail because a machine was busy.

## Record a launch {#record}

Littmann starts your app in a simulator a few times and writes down which functions run, in their order. Nothing in your project has to change for that. It needs a **Release build for the simulator**, because a Debug build runs other code, and the [linker map](/docs/#linkmap) of that build, which says what each function is called.

**In the app:** open the archive or the `.ipa` that you ship, and go to the tab **Launch**.

1. When Xcode has a build of this version for the simulator, click **Record launch**. When it has none, or an earlier one, **Build and record** has Xcode make one. You see the command before anything starts. It builds in a folder of its own. The scripts of your project run as they always do, and Xcode may write what it writes in any build, such as a `Package.resolved`. When Littmann does not know the project, add its folder, or copy the command that it shows into a terminal.
2. The app starts three times and ends again. When the simulator runs already, that takes less than a minute. **Show simulator** shows it to you, and is red when iOS may be asking something there. **Stop** ends all of it, a build as well.
3. Littmann keeps the recording, so the next one says what is new. When you open another version, the tab says which one was recorded, and that what differs is not in it.

Your archive may have no linker map, or only that of the app itself, since Xcode writes none that nobody has asked for. Then the tab shows the code and the pages of the build that was recorded, which has all of its own, and says so. In one app that was compared, that build had 1% less code. With the linker maps of the archive, the pages are those that people download.

**In the terminal:**

```bash
# 1. A Release build for the simulator, with its linker map
xcodebuild build -scheme MyApp -configuration Release \
  -destination 'generic/platform=iOS Simulator' \
  -derivedDataPath sim LD_GENERATE_MAP_FILE=YES

# 2. Start it three times, and write down what runs
littmann record sim/Build/Products/Release-iphonesimulator/MyApp.app \
  --linkmap "$(find sim -name MyApp-LinkMap-normal-arm64.txt)" \
  --simulator 'iPhone 17' --output myapp.launch.json

# 3. What runs, whose it is, and how many pages of code that reads
littmann launch sim/Build/Products/Release-iphonesimulator/MyApp.app \
  --linkmap "$(find sim -name MyApp-LinkMap-normal-arm64.txt)" \
  --recording myapp.launch.json --project . --format markdown
```

An app with frameworks has [more than one linker map](#linkmaps). Give all of them in both steps. The third step also takes the archive that you ship, with its own linker maps.

With `--project`, the `CODEOWNERS` in there says whose each module is, as soon as the Xcode project is there as well: if a tool generates yours, run that first. A module whose sources belong to several teams is `@unowned`, but each file with [something new](#since) has its team.

When iOS asks something at the start, such as whether the app may send notifications, the app is not active before somebody has answered. Littmann says so after ten seconds. Answer it in the simulator, and the recording goes on. After a minute it gives up, or after `--wait` seconds, and says how to see the simulator. One that ran before runs on then, so there is time to answer. One that Littmann has started is shut down again.

**Record the start that people have.** Before you record, open the app in the simulator, go past the welcome screens, and sign in. When it is not in there yet, record once: then it is, and its data stays. For a second way to start, make a second recording and give it a name: `--called 'signed out'`.

The first start of an app that was never in the simulator does things that no later one does, so it does not count. With `--launches 1` it is the one that counts.

**Leave the app alone while it is recorded.** When Xcode or an agent puts another build of it into the same simulator meanwhile, there is no recording, and Littmann says why.

## Linker maps of frameworks {#linkmaps}

Each framework has a linker map of its own, and many projects make only that of the app.

- **For the recording,** give all of them. What runs in a framework without one is only counted, and never gets a name later.
- **For the build that you ship,** they may be missing. Littmann still says how many functions run in each framework, and which of them are new. Only their modules and their pages of code are not known then, and a [budget](#ci) needs these. That is no reason to record again.

This is how to get them:

- **Behind `xcodebuild`,** `LD_GENERATE_MAP_FILE=YES` reaches everything that Xcode links, Swift packages too.
- **In Xcode,** set **Write Link Map File** in the build settings of the project, and not in those of one target. Then all targets of the project have one, but no package.
- **A framework that came built** has none, and only its maker could make one.

And this gives all that a build has written. Xcode also writes one for each Swift package by itself, which fits no binary of the app. Littmann passes those over:

```bash
maps=()
while IFS= read -r map; do maps+=(--linkmap "$map"); done \
  < <(find sim -name '*-LinkMap-normal-arm64.txt')
littmann record sim/Build/Products/Release-iphonesimulator/MyApp.app \
  "${maps[@]}" --simulator 'iPhone 17' --output myapp.launch.json
```

Those of an archive that you have made in Xcode are in `~/Library/Developer/Xcode/DerivedData`, until the next archive takes their place.

## What is new {#since}

```bash
littmann launch MyApp.xcarchive --linkmap MyApp-LinkMap-normal-arm64.txt \
  --recording myapp.launch.json --since myapp-7.3.launch.json
```

The report says how many functions run now and did not run in the earlier recording, in which modules and files, and whose they are. A function that has moved to another file or into a framework is not new. The tab **Launch** compares with the recording of the version before by itself.

A file is nearly always one source file. Of a Swift package, Xcode makes a single object file, so everything new in there counts as one, and the names of the functions say the rest.

Make both recordings in the same kind of simulator. With another iOS, or on an iPad and then on an iPhone, an app runs other code, and Littmann warns you. Two recordings of one build can differ in a few functions as well, such as those of work in the background. So look for a handful of new ones in the change before you blame it.

An SDK, a `+load` or a singleton is added quickly, and nobody notices that it runs at every start from then on. Keep the `.launch.json` of each release, for example among the artifacts of its build.

## An order file {#order-file}

What runs at the start is spread over the whole app. In one that was tried, only 1.2 KB of each page that iOS read for it were needed. An order file tells the linker to put these functions side by side, so that there are fewer pages to read. What the app does stays the same.

**Do not expect too much of it.** On an iPhone 15 Pro, an app with 17 MB of code read 84 pages fewer until it had launched, and that was 5 of 54 milliseconds. With the code still in memory it was nothing, and until the app was active nobody could see a difference. An app that reads many more pages can win more. Littmann counts them for yours, and says it when there is little to win.

```bash
# Write it. It belongs into the project, beside the .xcodeproj
littmann launch MyApp.xcarchive --linkmap MyApp-LinkMap-normal-arm64.txt \
  --recording myapp.launch.json --order-file MyApp.order

# Has the linker used it in the next build?
littmann launch MyApp.xcarchive --linkmap MyApp-LinkMap-normal-arm64.txt \
  --recording myapp.launch.json --follows MyApp.order
```

In Xcode, set **Order File** (`ORDER_FILE`) to `$(SRCROOT)/MyApp.order` in the target of the app, for Release. Then look whether the next build has followed it. The linker never says when it has not:

- **A setting of the project does not reach a Swift package** that becomes a framework. `ORDER_FILE=…` behind `xcodebuild` reaches everything, with the whole path of the file.
- **Of a framework without a linker map, nobody knows it.** With the linker map of the app alone, the answer is about the app alone, and says so. Give [all of them](#linkmaps).
- **It gets old.** In one app, a quarter of the gain was gone after a month, and half of it after three. Record again for each release.

You can commit the file. Littmann knows its own order files and recordings, and does not take the names in them for a use of your code.

## In CI {#ci}

`--budget-pages 250` ends with exit code 1 when the launch reads more pages than that, and `--budget-before-main 100` when more functions run before `main`. Neither depends on how fast a machine is. A few functions can differ from one recording to the next, so leave a little room above what you have today.

This job for GitHub Actions records what a pull request runs at its start, and puts a page about that into the summary of the job. It takes the command from the repository, [as the job for sizes does](/docs/ci/#github):

```yaml .github/workflows/launch.yml
name: Launch
on: pull_request
permissions: { contents: read }
jobs:
  launch:
    runs-on: macos-26
    steps:
      - uses: actions/checkout@v7
        with: { lfs: true }
      - name: Build the app for the simulator
        run: |
          xcodebuild build -scheme MyApp -configuration Release \
            -destination 'generic/platform=iOS Simulator' \
            -derivedDataPath "$RUNNER_TEMP/sim" LD_GENERATE_MAP_FILE=YES
      - name: Record its launch
        run: |
          PATH=$GITHUB_WORKSPACE/tools/littmann:$PATH
          cd "$RUNNER_TEMP"
          # The app, and the linker maps of it and of each of its frameworks.
          app=(sim/Build/Products/Release-iphonesimulator/MyApp.app)
          while IFS= read -r map; do app+=(--linkmap "$map"); done \
            < <(find sim -name '*-LinkMap-normal-arm64.txt')
          # The page says what runs, or why nobody knows it.
          code=0
          littmann record "${app[@]}" --simulator 'iPhone 17' --wait 300 \
            --output head.launch.json --format markdown > launch.md &&
            littmann launch "${app[@]}" --recording head.launch.json \
              --project "$GITHUB_WORKSPACE" --budget-before-main 100 \
              --format markdown > launch.md || code=$?
          cat launch.md >> "$GITHUB_STEP_SUMMARY"
          exit $code
```

- **Recording takes about six minutes there.** Most of that is the first start of a simulator on a new machine, for which there are ten minutes. On your own Mac, all of it takes one.
- **Let Xcode sign the build,** which takes no certificate for a simulator. With `CODE_SIGNING_ALLOWED=NO`, as people build for sizes, some apps end at once.
- **Nobody can answer a question.** An app that asks for notifications right at its start never becomes active in a new simulator, and the job fails. Have yours leave that out when it gets an argument (`--launch-arg`) or a variable (`--env`) from the job.
- **Nobody is signed in.** The job records how the app starts for somebody who has just installed it. Compare that only with recordings from there.
- **Record each change anew.** A recording of last week knows nothing about code that is new today. To see [what is new](#since), let the job on your main branch keep its recording as an artifact, and give that with `--since`.
- **A budget needs the linker maps of nearly all that runs.** When more than 10% of it is in [frameworks without one](#linkmaps), the command ends with 2, because a budget that leaves out half of a launch is always kept.

## What it cannot see {#limits}

- **How long something takes.** One function can wait for a server for a second, and a thousand others take a millisecond. The template **App Launch** in Instruments has the time, on a phone.
- **What runs only on a phone.** The simulator runs a build of its own. In one app that was compared, 99.7% of the functions that ran had the same name in the build for iPhones. Littmann says how much of your recording is in the build that you look at.
- **Which functions run in closed frameworks.** They have no linker map, so Littmann only counts what ran in them, and says that it cannot tell what of it is new.
- **Apps that protect their own code.** Some compare a checksum of it and end. They cannot be recorded.
- **Apps without a build for the simulator,** because a closed library has none for it.
