# Launches

This document explains how Littmann finds out what an app runs when it starts, what it makes of that, and what has to stay true there. Read it before you change anything in [`core/launch`](../core/launch), [`core/engine/launch.blood`](../core/engine/launch.blood), [`host/macos/recorder.c`](../host/macos/recorder.c) or what is around them. How to use `littmann record`, `littmann launch` and the tab **Launch** is in the [user docs](https://littmann.dev/docs/launch/) ([source](../site/docs/04c-launch.md)). [formats.md](formats.md) has the fields of the documents, and [mac-app.md](mac-app.md#the-life-of-a-recording) the tab.

## What it is for

A developer who wants to know why an app starts slowly has to know three things first: **which code runs before somebody can use the app, whose code that is, and what of it is new.** A recording says all of that. It holds names and no addresses, so it can be read beside any later build, and beside an earlier recording.

The second use is an order file. iOS reads code from the disk in pages of 16 KB, when something on a page runs for the first time. The linker puts functions where their source files are, so what runs at the start is spread over the whole app, and of each page that is read, about 1.2 KB is needed. An order file (`ORDER_FILE`) has the linker put these functions side by side.

**That second use is smaller than most people expect,** and nothing here may say otherwise. On an iPhone 15 Pro, an app with 17 MB of code read 84 pages fewer until it had launched. That was 5 of 54 milliseconds in a cold start, and nothing at all when the code was still in memory. Until the app was active, nobody could see a difference. So every page, sentence and button says first what runs, and then what an order file would spare. Fewer than [`ir.LITTLE_GAIN`](../core/ir/launch.blood) pages are called little.

## What has to stay true

1. **A launch that did not get there makes no recording.** An app that ends early or never becomes active gives a reason and no file. Some end at once when their build has no signature, because they have no app group and no keychain then. An order made from half a launch would look like any other.
2. **Nothing is measured in time.** The recorder makes the app slower, and a Mac is no phone. Functions, bytes and pages are counted. So the same input gives the same bytes, and a gate in CI does not fail because a machine had more to do.
3. **The pages are those of the build that is looked at.** The recording comes from a simulator, and the layout from the LinkMap of the build for iPhones. How much of the recording is in that build (`found_pct`) is a part of every answer, and below 90% no budget is kept or broken. What is new since then has no function in the recording that could be missing, so a recording of another version says that it is one (`is_other_version` in [`ir`](../core/ir/launch.blood)), even when all of it is there. A budget is held all the same: whoever ships a small repair need not record first. A `0.0`, and the `1.0 (1)` that Xcode gives every new project, are versions that nobody has set, as on somebody's own Mac when only a job in CI knows the numbers. They are never another one (`is_unset_version`).
4. **A LinkMap that is missing is no reason to record again.** Xcode writes one for each target that has the setting, so the frameworks of an app often have none. What ran in them is known from the recording, by name and by binary, and only their modules and pages are not. So it is told apart (`unmapped`) and speaks neither for nor against the recording. No budget is held when it is more than 10% of what ran: a number that leaves out half of a launch would keep every one.
5. **An app does the same with the recorder in it and without.** That holds for its output, its data and its crashes.
6. **`record` changes only the simulator that was named,** or the one that runs when it is the only one. It never guesses between several. Whatever happens, also when somebody stops it: the app does not run anymore, no temporary file is left, and a simulator that it has started is off again. One that ran before goes on, and so does one that somebody has had shown meanwhile. The app stays installed, with its data.
7. **`launch` starts nothing and never goes online.** It writes nothing but the order file that somebody asks for. What the app does online while it is recorded is up to the app.
8. **Only what Littmann has written is replaced:** an order file by its first line, a recording by its first members (`is_order`, `is_recording` in [`own.blood`](../core/parsers/own.blood)), or an empty file.
9. **An order file never changes what an app does.** It keeps nothing alive that the linker would leave out. Similar code is no longer side by side, so the app can compress a little worse: 0.2% in one that was tried.

## From an app to an answer

```mermaid
flowchart LR
    app["App for the simulator"] --> record["RecordJob<br/>host/macos/record.blood"]
    recorder["recorder.c"] --> record
    record -->|hits| names["engine.recording_of"]
    simmap["LinkMaps of that build"] --> names
    names --> recording["ir.Recording"]
    recording --> read["engine.read_launch"]
    earlier["An earlier recording"] --> read
    maps["LinkMaps of the build<br/>that is looked at"] --> read
    read --> scan["ir.LaunchScan"]
    scan --> report["LaunchReport<br/>littmann launch"]
    scan --> tab["Tab Launch"]
    scan --> order["Order file"]
```

| File | What it does |
| :--- | :--- |
| [`core/ir/launch.blood`](../core/ir/launch.blood) | All types, and what each number in them means |
| [`core/parsers/hits.blood`](../core/parsers/hits.blood) | Reads what the recorder has written |
| [`core/parsers/recording.blood`](../core/parsers/recording.blood) | Reads and checks a recording. What it is of stands in its first bytes |
| [`core/parsers/orderfile.blood`](../core/parsers/orderfile.blood) | Reads and writes an order file as the linker takes it |
| `starts` in [`core/parsers/macho.blood`](../core/parsers/macho.blood) | What the headers of a binary say about the time before `main` |
| [`core/launch/record.blood`](../core/launch/record.blood) | Gives what the recorder saw its names |
| [`core/launch/ask.blood`](../core/launch/ask.blood), [`match.blood`](../core/launch/match.blood) | What a recording needs, and which functions of another build these are |
| [`core/launch/code.blood`](../core/launch/code.blood), [`pages.blood`](../core/launch/pages.blood), [`scan.blood`](../core/launch/scan.blood) | The code of a binary, the pages that a launch reads of it, and what that comes to for each phase, binary and module. [`answer.blood`](../core/launch/answer.blood) puts all of it together |
| [`core/launch/order.blood`](../core/launch/order.blood), [`follow.blood`](../core/launch/follow.blood) | The order, where it would put everything, and whether the linker has followed one |
| [`core/launch/since.blood`](../core/launch/since.blood) | What is new since an earlier recording |
| [`core/engine/launch.blood`](../core/engine/launch.blood) | Brings the app, LinkMaps, owners and recordings together, and holds the budgets |
| [`host/macos/recorder.c`](../host/macos/recorder.c) | The recorder. `recorder_text.py` makes `recorder_text.blood` of it, so that it is a part of the program |
| [`host/macos/simulator.blood`](../host/macos/simulator.blood), [`record.blood`](../host/macos/record.blood) | `xcrun simctl`, the window of a simulator, and the steps of a recording |
| [`host/macos/build.blood`](../host/macos/build.blood), [`core/parsers/scheme.blood`](../core/parsers/scheme.blood) | A build for the simulator that Xcode makes after a click in the app |
| [`host/macos/names.blood`](../host/macos/names.blood) | Names of functions as people read them, for the window |
| [`apps/cli/record.blood`](../apps/cli/record.blood), [`launch.blood`](../apps/cli/launch.blood) | Both commands, and their pages in Markdown |
| [`apps/mac/launches.blood`](../apps/mac/launches.blood) | The same for the window, and the recordings that are kept |
| [`apps/ui/launch.blood`](../apps/ui/launch.blood), [`launch_view.blood`](../apps/ui/launch_view.blood), [`recording.blood`](../apps/ui/recording.blood) | What the tab says and offers, how it is drawn, and how far a recording is |

`core/launch` is asked in three steps, because a LinkMap has a million names and a recording a few thousand: `ask` takes the names that matter from the recordings, `Question.look` finds these in each LinkMap, and `Question.answer` does the rest.

## How it is counted

**What a launch needs.** A function counts for a recording when it ran in at least half of its launches: 2 of 3, 2 of 4, 1 of 1. Until a mark it counts when it had run by then in at least half of them. Its place is the mean of its places in the launches that had it.

**The marks.** `launched` is the moment when `didFinishLaunching` is over, `active` the one when people can use the app, and `end` some seconds later. "The first moment without work" would be a bad mark: it differed by 195 functions between launches of one app, and `active` by 2.

**Pages.** A function is on every page from its first byte to its last. The number of different pages is what a cold start reads. In 15 pairs of cold starts in the simulator, the kernel counted 193 page-ins fewer with an order file, and the forecast was 191. On the iPhone, it counted 84 fewer until the app had launched and 241 until it was active, and the forecast was 95 and 197.

**The same function in another build** is the one with its name in the binary with the same path. When several have the name, it is the one from the same object file. When one object file has several of them, as when Xcode makes one file of a whole Swift package, the size decides, and then `nth`: how many with this name, file and size lie in front of it. When a name is gone because the linker has folded the function into one with the same code, it is that one, since that is what runs.

**What nobody can look up.** `account_of` in [`answer.blood`](../core/launch/answer.blood) divides what a recording needs into three parts: what is in this build, what is gone from it, and what nobody can say (`Unmapped`). The last one is what ran in a binary that has no LinkMap here, or had none when it was recorded, and then its functions have no names either. A binary that this build does not have at all is no such case: what ran in it is gone. `found_pct` is about the first two parts alone, and 0 when there is nothing in them. In an archive without any LinkMap, they are only what is gone, such as a framework that came and went. So when they are a tenth of a recording or less, nobody is sent to record again (`is_worn`). With names it is known when each function ran, so what runs before `main` counts these too.

**The LinkMap of this very build.** An order file moves functions and leaves every size as it was: in 13 of 17 binaries of one app, the LinkMap from before fitted the build after by all sizes that are compared. So each function that the binary itself lists (`LC_FUNCTION_STARTS`, which `strip` leaves alone) has to have a line at that place. In more than 40 binaries that were compared, all of them had one, and with the LinkMap of the other build 93% to 98% had none.

**The order.** What every recording needs comes first, by its places in the first recording, and then the rest of each. A name that several functions have gets its object file in front. What a line cannot say is left out and counted, such as a name with a `#`, which Kotlin gives its functions. In a recording it is a name like any other.

**`pages_in_order`** is what a launch would read once the order file of this very scan was used. It is worked out from the lines and not from the functions that were found: a line moves every function that has this name, in every binary, together with those that were folded into others. An early version forgot that and forecast 38 pages for a build that then read 42.

**Whether the linker followed a file.** In a binary with `n` functions that the file names, at least 80 of 100 of them have to be among the first `n`. Some others always come along and take places in front, such as the table of a `switch`, and no LinkMap says which. Of a binary with fewer than 10 of them nobody can tell (`is_ignored`), so it is no reason for a warning, and neither the command nor the window says that the linker has left the file alone there. The setting often reaches the app and none of its frameworks, and whoever gives the LinkMap of the app alone would read that all is well. So `without_linkmap` counts the binaries that nobody can look into, and with names that are in none of the others, the answer is only about what the LinkMaps here show.

**What is new.** Two recordings of one way to start (`called`) are compared by names alone, since each is of a build of its own. With another first number of the iOS, or an iPad beside an iPhone, an app runs other code, and all of that looks new. So there is a warning (`is_other_system`), as long as both recordings say with what they were made. There is one as well for a recording of another app, which a job can easily take for the right one. But a beta has an id of its own and runs the same code, so that is only said when less than half of the earlier launch is still there. And one whose launches differ much (`same_pct`) is a reason for a warning on both sides. What ran without a name, in one of the two or in both, cannot be compared, and the answer says in which binaries that was (`not_compared`), so that nobody takes it for nothing new. Functions with one name are counted. One that has moved to another file or into a framework is not new, and neither is one of which only a number has changed that compilers and linkers give: `_OUTLINED_FUNCTION_12`, `_block_destroy_helper.72`, `_store.llvm.123`. Most new functions have names that nobody can read, so the answer counts them by module and by object file. That is nearly always one source file. But Xcode makes a single object file of a Swift package, `Images.o` of the package `Images`, so there it says nothing more than the module (`whole_module`).

The earlier recording is called by the version and the number of its build, as long as these tell it from the later one and from the app, and somebody has set them (`has_own_numbers`). Many jobs in CI count only the archives, and then two recordings say the same about themselves. So the command names the file, and the window the time at which it was made.

**Whose a module is** say the rules about modules, then whose its sources are, and then the rules about the binary that it is in. The first two are those of an analysis (`Attribution.module` in [`owners.blood`](../core/engine/owners.blood)), and a test holds the two against each other. The sources take the project: with `--project`, `ownership_of` finds its rules as `summary` does, reads what its targets are made of and nothing else, and reports only what keeps it from an answer: rules that cannot be read, and a folder in which no Xcode project says what a module is made of. A `CODEOWNERS` is only about paths, so without a project the command refuses one. The window hands over the project that somebody has added, and also asks the analysis of the build (`own_modules` in [`launch.blood`](../apps/ui/launch.blood)). Of a binary without a LinkMap, the rule about the file goes first, and then the one about the module that is called like it. A file that something new comes from belongs to whoever has its source (`object_owner`), since the main module of an app often has many owners.

A project often has an app for the Mac beside the one for a phone, and both make a module of one name. Only the sources of the app that was opened count then (`learn`).

## The recorder

`record.blood` compiles [`recorder.c`](../host/macos/recorder.c) with the Xcode of the user, and the simulator loads the library into the app before any code of the app runs (`SIMCTL_CHILD_DYLD_INSERT_LIBRARIES`). So nothing has to be changed in the project, and nothing of it is in what people build or ship.

It puts a breakpoint on the first instruction of every function that `LC_FUNCTION_STARTS` lists, 99,851 of them in 84 milliseconds. Whoever comes to one stops, a thread of the recorder notes the function, puts the instruction back, and lets the thread go on. So each function stops once.

Most of its lines keep rule 5. The comment at its beginning names each case, and the programs of [`recorder_tests.blood`](../host/macos/recorder_tests.blood), [`hard.c`](../tests/judge/hard.c) and [`recorder.py`](../tests/judge/recorder.py) do them all: tables among the functions, eight threads that come to the same functions at once, libraries that come late, a crash reporter that wants all breakpoints or traps in turn, hooks on the imports of the app, code that is mapped a second time, `fork`, and work in the background.

Two kinds of apps cannot be recorded: those that copy the first instructions of their own functions, and those that compare a checksum of their code. The recorder notices the first, and there is no recording then. The second notices the recorder. When it ends because of that, rule 1 holds.

**Before you change it:** the program must print the same with it and without, and `tests/judge/recorder.py` compares what it writes down with what the compiler counts.

## The simulator

| What | Why |
| :--- | :--- |
| When the app was never in the simulator, it starts once more than was asked for, and that first start does not count | It does things that no later one does. In one app, 487 functions had run when it was active for the first time, and 1,239 to 1,241 in the next six starts. With `--launches 1`, that one start counts, which is how to record a first start |
| The list of simulators is read a second time right before one is started | `simctl boot` of Xcode 27 answers with success for one that runs already. Without that, the recorder would turn off a simulator that somebody else has just started |
| The recorder writes down where the code of each binary begins and how long it is, and `recording_of` compares that with the LinkMaps | Somebody else can put another build of the app into this simulator between two launches: an agent that works in another folder, or a click on Run in Xcode. Its functions would get the names of this build, in a recording that looks like any other. So there is none then, and neither is there one when nothing that ran is in a binary of the app |
| The app has to be the same build before and after the launches (`build_id`) | Xcode can put another one into its place while it runs. The LinkMaps are of the one that ran then, and nothing would have a name |
| Nobody can interrupt `simctl launch` | An app that starts a moment after somebody gave up would go on for ever. When the simulator does not end it, the system does |
| A bundle id and a UDID have to be made of letters, digits, `.`, `-` and `_` | They become words of a command, where `all` and `booted` stand for simulators of other people |
| What the app gets from `--env` is in the environment of `xcrun`, and in no word of a command | Everybody on a Mac can read the words of a program that runs, and `/usr/bin/env` has them there for a moment. The whole environment has to be known for that (`RecordJob.around`), and only the main task may ask the system for it. The Mac app gives an app nothing but the paths of the recorder, and those go through `env` |
| The folder with the compiled recorder is in one that belongs to this user (`private_room`) | The app loads that library. Without `TMPDIR`, files of a moment go to `/tmp`, where somebody else can have made a folder of the same name before. An access control list lets everybody write into it while its bits say that nobody can. So its owner counts, and a folder of a stranger is not used |
| Every command has a limit, ten minutes for the start of a simulator | One that was erased took six minutes on a busy Mac |

A question of iOS that lies over the app, such as the one about notifications, keeps it from becoming active. People meet it with their first recording in a new simulator. So after ten seconds the recorder says that it waits (`RecordStep.Waiting`), while there is still time to answer: on the command line, to an agent, and in the tab. After 60 seconds it gives up, or after `--wait`, since a machine in CI can be slow. Then `RecordError.NotActive` says in which simulator that was, because `simctl boot` opens no window, and whoever has to answer something has to see it first (`show_simulator_command`).

### Which simulator

The command takes the one that is named, or the only one that runs. What it offers in a sentence and what the window lists has one order (`by_use`): those that run, then those of the kind that the app is for, then the newest iOS, then the name. An app is for the iPad when `UIDeviceFamily` in its `Info.plist` has nothing else than that. Xcode adds some iPads with each iOS, and by their names alone these would be the first.

People can call a simulator what they want, so its kind comes from its type (`deviceTypeIdentifier`), and so does the model that a recording keeps as `device`: `iPhone 17 Pro`. Another iOS or another kind of device runs other code, and whoever compares two recordings has to know that.

### Seeing it

`simctl boot` starts a simulator, and opens no window. `show_simulator` hands it to the app that the selected Xcode has for that, and `show_simulator_command` says the same as one line for a terminal:

| Xcode | App | What `open` is told |
| :--- | :--- | :--- |
| 27 and later | `Contents/Applications/DeviceHub.app` | The address `devices://device/open?id=UDID` |
| 26 and earlier | `Contents/Developer/Applications/Simulator.app` | `--args -CurrentDeviceUDID UDID` |

Apple has not written down that address. Other tools use it as well, and it is all that there is. The path of the app stands in front of it, because macOS may not know the address yet, or may give it to the app of another Xcode. The older app only listens to its arguments when it starts. When it runs already, it shows every simulator that is on. No test opens either of them.

In the window, **Show simulator** does it after a click, and leaves the simulator on. Whoever signs in there wants to find it like that for the recording, and a recording only turns off what it has turned on itself. Not even that goes off once somebody has it on screen: `show_simulator` leaves an empty file in the folder of every recording that is at work (`keep_on`), and the recording looks for it at its end. That also holds for a `littmann record` in a terminal, but not for somebody who runs the line from there, since nobody hears of that.

Device Hub of Xcode 27.3 shows a simulator that comes by its address in a small window of its own. Closing that leaves the simulator on, and a recording goes on. **Quitting Device Hub turns off every simulator,** also one that it has never shown, unless somebody chooses **Quit and Keep Simulators Running** in its menu (<kbd>⌥⌘Q</kbd>). An app ends with its simulator, and looks as if it had crashed. So whatever goes wrong once the simulator is ready, `reason_or_off` first asks whether it still is. One that is only starting by then has gone off as well, and somebody wants it back. After a recording that failed, the window asks for the list of simulators again.

## What the linker does with an order file

Tried with small programs and `ld-27200` of Xcode 27.3. [`orderfile_tests.blood`](../core/parsers/orderfile_tests.blood) has these cases, and `tests/judge/order.py` asks the real linker.

| In the file | What happens |
| :--- | :--- |
| A name that the binary has | The function moves to the front of its section, in the order of the file. All else keeps its order, but for names that begin with a small `l`, such as `l_…` and `ltmp0`: they come right behind |
| A text in quotes | It counts as the name of a function, quotes included. No function of an app is called like that, so Littmann passes over such a line |
| A name that it does not have | Nothing, and no word about it |
| A name that several object files have | All of them move, side by side |
| `Store.o:_same` | Only that one. For a file in a library it finds nothing |
| `libKit.a(Store.o):_same`, `Kit(Store.o):_same` | The one in the library, or in a static framework |
| `arm64:_main` | Only for that processor |
| A comment behind a name, CRLF, spaces | All fine |
| A name twice | The first place counts. With its object file in front it is the last one, which also wins over a line with the name alone |
| A function that nothing uses | Stays out of the app |

**Nearly every way to fail is silent.** Xcode stops when there is no file at the path, and that is all. The setting can be in Debug alone or in another target. And a setting of the project does not reach a Swift package that becomes a framework: `ORDER_FILE=…` behind `xcodebuild` does. That is why `--follows` exists.

An order file gets old, because functions come and go. In one app, 94% of its names were still there after a month and 82% after three, and 72% and 49% of the gain. One missing function costs nearly a whole page.

## Its own files in a project

An order file has the names of thousands of functions, and it lies in the project. To the scan for dead code, each of them would look used: in the [example](../examples/README.md), one such file left 1 of 3 certain entries. So [`own.blood`](../core/parsers/own.blood) knows order files of Littmann and recordings, wherever they lie and whatever they are called.

One that another tool has written counts as text, like any list. A version of this feature also looked for the file that `ORDER_FILE` names, whoever wrote it. That took 500 lines about who else could read such a file, for something that none of 45 public projects has, so it went again.

## Ways that were not taken

- **Building with counters** (`-sanitize-coverage`). It is exact, and it works on a phone. But the app has to be built in another way, closed libraries stay unseen, and what is measured is not what ships. It is the referee of the recorder.
- **`lldb`** needs three milliseconds for each function, and time limits in the app would run out. The recorder needs 7 microseconds.
- **Samples of Instruments** miss most functions, and `dtrace` needs an administrator.
- **Guessing from the code** without starting the app would name far too much.

## After a change

| You changed | Run |
| :--- | :--- |
| `core/launch`, `core/engine/launch.blood` | `blood test core/launch`, `blood test core/engine/launch_tests.blood`, and `python3 tests/judge/order.py 1 10` |
| `orderfile.blood` | The same, with `blood test core/parsers -k orderfile --fuzz 30s` |
| `recording.blood`, `hits.blood` | `blood test core/parsers -k "recording" --fuzz 30s`, `blood test core/parsers -k "hits" --fuzz 30s` |
| What the page of [the command](../apps/cli/launch.blood) says, or [the tab](../apps/ui/launch.blood) | The tests of that package, and `blood test apps/cli/launch_beside_tab_tests.blood`, which holds the two against each other for launches that chance makes |
| `recorder.c` | `python3 host/macos/recorder_text.py > host/macos/recorder_text.blood`, `blood test host/macos`, and `python3 tests/judge/recorder.py 1 200`, which takes about nine minutes |
| `simulator.blood`, `record.blood`, `build.blood` | `blood test host/macos`, and `python3 tests/ci/stop.py`. No test starts a simulator or Xcode, but `python3 tests/judge/simulator.py` goes the whole way with both, in a simulator that it makes and deletes. Only **Build and record** and **Show simulator** are left to try by hand, [as below](#by-hand) |

The numbers of a real app say more than any test: record a build of it, write the order file, link it once more with that, and compare `pages_in_order` from before with `pages` after.

### By hand

With the bundled app, a home folder of its own, and a simulator that you have made for this and started, so that it is the one that is chosen:

1. **Build and record** an app with a project. Real builds leave programs of Xcode behind that keep its output open, and the recording has to begin within seconds all the same.
2. **Show simulator** with Device Hub closed, and with it open. It comes to the front with this simulator, also when that was off or is just going off.
3. The same in the middle of a recording that has started the simulator itself. It stays on afterwards, and without the click it is off again.
4. An app that asks for notifications when it starts. The second launch waits, **Show simulator** is red, and after the answer the recording goes on by itself.
5. Quit Device Hub in the middle. The tab says that the simulator went off, and **Try again** starts it.

All of that was so with Xcode 27.3 on 2027-01-02.
