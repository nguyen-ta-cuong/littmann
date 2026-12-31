# The Mac app

This document is about Littmann for the Mac: the window in `apps/ui` and the process around it in `apps/mac`. Read it before you change what is on screen, what the app does by itself, what it keeps on disk, or how it changes a project. The screen App Store has [a page of its own](app-store.md). [architecture.md](architecture.md) explains an analysis, and the [user docs](https://littmann.dev/docs/app/) explain how to use the app.

## Two packages

`apps/ui` is the window: a state, a function that draws it, and a function that moves it on. What it wants done on the Mac it leaves as an `Order`, and `apps/mac` carries it out.

```mermaid
flowchart LR
    events[Clicks, keys and timers] -->|Msg| update
    update --> State
    State --> draw
    State -->|Order| Desk
    Desk -->|Errand| workers
    workers -->|News| Desk
    Desk -->|Msg| update
```

`State`, `Msg`, `Order` and `update` are in [apps/ui/state.blood](../apps/ui/state.blood). `draw` is in [apps/ui/draw.blood](../apps/ui/draw.blood), with the files `*_view.blood` for the screens, and only borrows the state. `Desk` in [apps/mac/window.blood](../apps/mac/window.blood) holds the state and carries out orders on the main thread. What can take long goes to `work` in [apps/mac/workers.blood](../apps/mac/workers.blood).

`update` and `draw` declare no service that they need, and [the manifest](../apps/ui/package.blood) lists no capability. So the compiler refuses a call in them that would open a file, start a process or go online. Tests can click through the window with nothing around it, and [site/demo](../site/demo/package.blood) shows it on a web page.

The main thread runs `turn` in `window.blood` over and over. `perform` carries out the orders, the window library handles events and draws, and `listen` takes in news, dropped files, menu items and a change of appearance. How a job ended goes into `State.answer`, and all other news becomes a `Msg`.

News can come late and in any order. An answer that can be overtaken carries a number or a path that says what it is about, and it is dropped when that is no longer current. Do the same when you add a question.

## The life of an analysis

[apps/ui/job.blood](../apps/ui/job.blood) decides everything about jobs. It is a machine without a clock, a thread or a window.

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Analyzing: Submit
    Analyzing --> Analyzing: Submit
    Analyzing --> Ready: Answer with a report
    Analyzing --> Failed: Answer with an error
    Analyzing --> Idle: Answer that it stopped
    Analyzing --> Cancelling: Cancel or Forget
    Cancelling --> Idle: Any answer
    Cancelling --> Analyzing: Submit
    Ready --> Analyzing: Submit
    Ready --> Idle: Forget
    Failed --> Analyzing: Submit
    Failed --> Idle: Dismiss or Forget
```

`Submit` starts a job with the next number and stops the one before. An answer counts only when it has the latest number. So a new file can be dropped at any time, and whatever the old worker still says changes nothing.

Cancelling is a state of its own, because the worker may still have files open. It answers only when all of them are closed and every copy of an asset catalog is deleted (`attend` in `workers.blood`). A report that was ready just in time is thrown away.

There is one machine for the app and one for the build that it is compared with. `Jobs` in the same file moves both on. A file that explains both builds starts both jobs again, so that the two differ in nothing but the build. When the app goes, the other job goes with it.

### What is proven

[job_tests.blood](../apps/ui/job_tests.blood) builds a model around the machine that the app runs. The package `verify` walks through every order in which files are given, jobs are cancelled, and workers open files, copy catalogs, fail, finish and answer. The model has three jobs: the latest, the one it replaced, and the one before. [backlog_tests.blood](../apps/ui/backlog_tests.blood) does the same for three archives that are analyzed without a click.

```sh
blood test apps/ui/job_tests.blood apps/ui/backlog_tests.blood
```

| Name in the tests | What always holds |
| :--- | :--- |
| `stale` | What is on screen is the answer to the latest request |
| `leak` | A worker whose answer has arrived holds no file and no copy |
| `orphan` | A worker that nobody waits for was told to stop |
| `silence` | The machine never waits for an answer that cannot come |
| `mixed` | Two builds on screen were analyzed with the same files beside them |
| `alone`, `unwanted`, `lost` | The other build is analyzed or shown exactly while somebody wants it and there is an app |
| `meddles`, `idle`, `lost`, `twice` | Every archive has its turn once, and never while somebody waits for an analysis |

The tests also prove that cancelling comes to an end as long as workers answer. They assert the number of states (1,096 for one machine, 117,352 for both, 4,231 for archives), so a change that makes a model see less fails. Each model also runs with one mistake planted at a time, and the test names the invariant that catches it.

When you change a machine, change its model too, and leave the invariants as they are. Real workers are tested in [mac_tests.blood](../apps/mac/mac_tests.blood), which stops them while `assetutil` is at work on a catalog, and counts files and descriptors. The real tool is done before a test can look, so `Waiting` puts one in its place that waits.

## What happens without a click

| What | When | What ends it |
| :--- | :--- | :--- |
| New archives are analyzed, and a snapshot of each is kept | While the app is open, and at the start for missed ones | "Turn off" on the start screen, or on the tab Changes below the builds to choose from |
| macOS shows a notification | An archive grew by more than 1 MB, and the app is not in front | The same switch |
| LinkMaps from Xcode are added | After "Use" for one build of that app | "×" beside the LinkMap |
| A newer version of Littmann is looked for | After "Yes" on the start screen, once a day, and an hour after a try without an answer | "Turn off" there |

Whoever waits for an analysis goes first. Nothing opens by itself: a project, a LinkMap or another build that was found is an offer on screen. When something fails that nobody asked for, the app says nothing.

Xcode writes the LinkMap of the next archive over the last one, and only a snapshot keeps the modules of the older build. [watch.blood](../host/macos/watch.blood) looks for new archives. One is complete when it has its `Info.plist` and the same build in it at two looks in a row. [backlog.blood](../apps/ui/backlog.blood) is the machine that gives each its turn. One that has to make room for somebody starts again later. At the start, `worth_keeping` picks the latest archive of each app that was missed. An older one is worth it only for an app whose LinkMaps are added, and while its own is still there.

A notification carries the paths of its archive and of the one before, so a click opens both side by side, also after the app was started again. A message in the window waits until the app is in front. Its notifications are taken away then.

A LinkMap counts only when it is of the very build on screen. `fit` in [links.blood](../core/engine/links.blood) compares the binary, the processor and the sizes of the sections, and ignores the name and the date of the file. One that was added without a click cannot make a job fail, since `report_with` then does the job without it.

## What it keeps on disk

Everything is in `~/Library/Application Support/Littmann`.

| File | What is in it | What it is for | How much stays |
| :--- | :--- | :--- | :--- |
| `recent.json`, by [memory.blood](../apps/mac/memory.blood) | Paths of what was open, files given with it, and choices made in the window | The next build of an app gets its project, its owners and its comparison again | The last 20 |
| `sizes.json`, by [ledger.blood](../apps/mac/ledger.blood) | Path, time, size, bundle id and version of archives and `.ipa` files | The history, also when the file is gone | 1,000 builds, the oldest go first |
| `store.json`, by [store.blood](../apps/mac/store.blood) | Whose App Store the user looks at, and what versions of apps are called | A name takes a question to Apple, and never changes | 5,000 names, the oldest go first |
| `store/*.ipa`, by the same | What was downloaded from the App Store. Each file is as old as its version | Opening it again, and the history | Everything, until the user deletes it |
| `builds/*.json`, by [shelf.blood](../apps/mac/shelf.blood) | A [snapshot](formats.md) of each build that was analyzed, without symbols | Comparing with a build that is gone, or whose LinkMap was overwritten | The latest 50, the last one of every release, and those that an app is compared with |

A file is written as a whole or not at all. Only the main thread writes `recent.json`, `sizes.json` and `store.json`. A change to `recent.json` reads it and writes it back with one new value, so two writers would undo each other.

A damaged file is like none. Text that is no JSON, a wrong type and an unknown `version` all read as an empty memory. A missing field gets its default, and an unknown one is ignored. So a new field needs a default, and a new `version` makes older copies of the app forget the file. Nothing depends on these files, and a disk that cannot be written to is no error.

Files in `builds` that are no snapshots are left alone.

One empty file is somewhere else, because the command needs it too: `~/Library/Caches/littmann-ipatool.lock` keeps two `ipatool` apart ([The App Store](app-store.md#one-question-at-a-time)).

## Changing a project

Two buttons take something out of a project. "Move to Trash" is for unused files and runs [sweep.blood](../apps/mac/sweep.blood). "Remove code" is for dead code and runs [bury.blood](../apps/mac/bury.blood). What may go is decided in `core`, as [findings.md](findings.md) and [dead-code.md](dead-code.md) explain.

Both read the project once more after the click, because somebody may have written the line that needs one of these files. What is less certain by then stays, and the window says why. `tidying` in `Desk` is a queue, so only one change runs at a time.

| | Move to Trash | Remove code |
| :--- | :--- | :--- |
| Goes as a whole or not at all | Each finding | All ticked code that is still as certain |
| Checked right before | Each path is a plain file or an image set, inside of the project when links are followed. The Xcode project still says what was read | The same for plain files, which still have the bytes that were read |
| Order | Files to the Trash, then the Xcode projects | Changed files, then whole files to the Trash |
| When a step fails | What was done before it is undone | The same |
| Comes back | Any finding, in any order | What went last |
| When somebody has changed one of the files since | Their change stays, and what was taken out before it cannot come back | Nothing comes back |

`put_back` can return one finding from the middle, because a `Rewrite` records the text before, the text after and which entries were cut. It takes the oldest text and cuts the entries of all other removals again. Once everything is back, the Xcode project has its old bytes. A finding stays in the Trash when something new is in the old place.

A file changes through a copy beside it and a rename, so its permissions stay (`write_bytes`). The way back is only in memory. It ends with the next analysis and with the app, and the files stay in the Trash.

Tests provide the service `Trash` as a folder (`Basket`) or as nothing (`NoTrash`), so that they never touch the real one.

## New versions

What goes online for this is in [update.m](../apps/mac/update.m). The [manifest](../apps/mac/package.blood) leaves out the capability `.Net`, so no Blood code in the app can open a connection. The app does so after a click on "Check for Updates…", once a day if somebody said yes to that (or again after an hour when there was no answer), and to fetch a version after a click on "Update". The request has no cookie, no version and no language of this Mac in it.

The answer is one small file, `latest.json`. Somebody could take over the website or its name, so this file only says which version to offer. The signature of the running app decides whether that version may replace it. The checks, in their order:

1. The disk image has the size and the SHA-256 that were announced. This shows that it is complete.
2. macOS confirms that the image is signed with a Developer ID of the same team as the running app, and notarized by Apple (`littmann_update_is_ours`). Only then is it opened.
3. The app inside passes the same check with everything nested in it, and has the bundle id of Littmann.
4. Its own `Info.plist` has the announced version, so an old version cannot return under a new number. It can start on this macOS.
5. Right before the swap, `take_over` checks the signature and the version again, and that it is later than the one in place.

`swap` exchanges both apps in one step, or with two renames where the disk cannot do that. When anything fails, the download is deleted and the app stays as it is.

An app that you build yourself has a signature without a team, unless you give it one, and Apple has not notarized it. So it never replaces itself, and says so. In tests, `NoUpdates` ends one in which the app goes online unasked, and `Shop` in [update_tests.blood](../apps/mac/update_tests.blood) is a website in a folder. Both replace the check of the signature, which only a signed build can try ([releasing.md](releasing.md)).

## The look

[look.blood](../apps/ui/look.blood) has the colors, once for dark and once for light. The window follows macOS while it runs.

| Color | Where | What it means |
| :--- | :--- | :--- |
| Blue, yellow, green (`hues`) | Map, by category | Code, asset catalogs, and extensions with the watch app |
| The same | Map, by owner | The three owners with the most bytes |
| Gray | Map | Everything else |
| Red blood cells (`cell`, `clot`) | Map, findings, left sidebar | This can go |
| Red and blue (`more`, `less`) | Changes, history | Grew, and shrank |
| Straw yellow (`plasma`) | Dots, "Update" | On offer |

Any two cells of the map can touch, and more than three hues do not stay apart for everybody. The legend names the rest. Outside of the map, red also marks the main button, the open tab, a running search and a window that is about to take a file. On the tab Code it marks what is certain, the lines of that, and what is ticked. Red blood cells have another meaning in three places: in the vessel on the start screen, in those where they flow while there is work, and in the tube that shows how much of a new version has arrived.

`blood test apps/ui/look_tests.blood` holds the colors to numbers. Every word has a contrast of at least 4.5 to 1 to whatever it can stand on. The hues, the gray and the red keep a minimum distance for normal sight and for three kinds of color blindness.

`lay_out` in [treemap.blood](../apps/ui/treemap.blood) places the parts of the map, for drawing and for the pointer alike, so the pointer finds what was drawn. The red blood cells of [cells.blood](../apps/ui/cells.blood) fill as much of the height of a part, from the bottom, as the findings could free of its bytes. [reclaim.blood](../core/engine/reclaim.blood) says in which part of the app the bytes of a finding are, and all red together is the number in the left sidebar. A new rule whose bytes are neither whole files nor images needs its place in `Spots.about`.

macOS draws its three buttons over the left end of the bar on top, and a drag on any part of the bar moves the window. `bar_parts` in [bar.blood](../apps/ui/bar.blood) works out what is where, and [bar_tests.blood](../apps/ui/bar_tests.blood) checks from narrow to wide windows that nothing overlaps. Whatever can be clicked there needs a `Part` of its own, because the app holds the window still while the pointer is on one.

Keep the words on a button to two or three that say what it does, without `…` at the end. A symbol in the bar tells its name and its keys when the pointer rests on it. A size is shown in full or not at all, because half a number is another number. Only blood moves by itself, and only while there is work and "Reduce motion" is off in macOS.

## Seeing a change without a window

`bench/ui` draws the window on a surface that is on no screen, with stand-ins for the three buttons of macOS.

```sh
blood build bench.ui.main -o build/ui
mkdir -p /tmp/shots
./build/ui shots /tmp/shots dark app 06
```

| Command | What it does |
| :--- | :--- |
| `ui shots FOLDER dark` | Draws every scene to a PNG. `light` draws the other mode |
| `ui shots FOLDER dark app 06` | Draws only the part `app`, and with `06` only scenes whose names begin like that. `ui` alone lists the parts |
| `ui shots FOLDER dark APP [BASE]` | Draws an app of yours, and with a second build also how the two differ |
| `ui sample FOLDER` | Writes Nimbus, the made-up app of these pictures, with its project, its LinkMaps, its owners and an older build. Open that to try the app |
| `ui film FOLDER dark` | Draws what moves, picture by picture |
| `ui frames`, `ui frames red` | Times the map, the lists and the sidebars, or only a map full of red cells |
| `ui compare` | Times putting two builds beside each other, and writing a snapshot |

`frames` exits with 1 when more than one frame in a hundred takes longer than a 60th of a second. Run it and `compare` while the Mac has nothing else to do.

A new screen gets a scene in [bench/ui/main.blood](../bench/ui/main.blood) and a test in [window_tests.blood](../apps/ui/window_tests.blood). Such a test finds words where they are drawn, and sends the events that macOS would send:

```blood
test "a finding is one click from the Finder" {
    provide { std.tasks.PoolTasks } {
        let t = with_report(1_240.0, 780.0, 3)?
        click(mut t, find_from(t, PANEL_X, "3 identical copies"))
        assert t.state.focus == Focus.Finding(1) && shows(t, "In the app")
        click(mut t, find_from(t, PANEL_X, "PlugIns/Share.appex/Lottie.json"))
        assert orders(mut t) == [Order.Reveal { path: "PlugIns/Share.appex/Lottie.json", root: .App }]
    }
}
```

`send` passes on any event, such as a key (`EV_KEY`) or a typed letter (`EV_TEXT`), and `pass` lets time go by. `mac_tests.blood` runs the whole app with real files and workers. It has a home folder of its own, and its window stays off the screen.

## The bundle

[bundle.sh](../apps/mac/bundle.sh) builds `build/Littmann.app`, or the same in the folder that it is given. In `Contents`, `MacOS/Littmann` is the app, `Helpers/littmann` the program for the terminal, and `Resources/skill` a copy of `skills/littmann` for agents. So an update of the app brings the same version of all three. `Resources/Licenses.txt` has the license of Littmann, and those of the work of others that is in there ([all.sh](../licenses/all.sh) writes it).

The version comes from `core/ir/values.blood`, and the oldest macOS from what the app was built for. The icon is compiled from `apps/mac/AppIcon.icon`, which needs Xcode 26 or later. The signature is ad hoc unless `SIGN_ID` names an identity.

The app takes its home folder from `HOME`. With another one, it starts without your archives and keeps its files there:

```sh
open -n build/Littmann.app --env HOME=/tmp/somebody
```

Only the Trash is still yours, because macOS decides where that is.
