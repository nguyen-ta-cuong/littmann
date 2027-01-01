# Architecture

This document explains how Littmann is put together: its packages, the way from a path to a report, the types in between, and where a change belongs. It is for developers who open the repository for the first time. How to use Littmann is in the [user docs](https://littmann.dev/docs/), and how to set up in [Contributing](../CONTRIBUTING.md#set-up).

## One engine, two programs

The command `littmann` and the Mac app are two hosts of one engine. Both describe their inputs as a `Job` ([job.blood](../host/macos/job.blood)), and the job runs the engine. So a size in the window and the same size in JSON come from the same code.

```mermaid
flowchart TB
    cli["littmann<br/>apps/cli"] --> host["host.macos<br/>host/macos"]
    mac["viewer.mac<br/>apps/mac"] --> host
    mac --> ui["viewer<br/>apps/ui"]
    demo["site.demo<br/>site/demo"] --> ui
    host --> engine["engine<br/>core/engine"]
    ui --> engine
    wasm["wasm<br/>tests/wasm"] --> engine
    engine --> dead["dead<br/>core/dead"]
    engine --> launch["launch<br/>core/launch"]
    launch --> parsers
    dead --> parsers["parsers<br/>core/parsers"]
    parsers --> ir["ir<br/>core/ir"]
```

An arrow leads from a package to one that it uses. Arrows that follow from others are left out.

| Package | What it does |
| :--- | :--- |
| `ir` | The data model, and the services through which bytes come in |
| `parsers` | A reader for each format, of apps and of projects |
| `dead` | Finds the code that nothing uses, and takes it out of the text of files |
| `launch` | Says what an app runs when it starts, which pages of code that reads, and in which order a linker should put it |
| `engine` | Runs an analysis, judges it by rules, answers queries, compares two builds, and says how one starts |
| `host.macos` | Files on disk, Apple's `assetutil`, what Xcode keeps in its folders and builds for a recording, simulators, and the programs that ask the App Store |
| `littmann` | Options, output and exit codes, and the same as tools for agents (`littmann mcp`) |
| `viewer` | The window: its state, its messages, and how it is drawn |
| `viewer.mac` | What the window orders: workers, dialogs, the Trash, recordings, updates |

[workspace.blood](../workspace.blood) lists these packages and those for tests, benches and the website. The manifest of each, `package.blood`, names the packages that it may use. The compiler does not enforce this inside a workspace: a call from `ir` into `parsers` passes `blood check`. When a change refers to another package for the first time, run `blood map core/ir --deps`, which prints what a package really uses.

`viewer` opens no file and starts no thread. It leaves an `Order`, and `viewer.mac` carries it out, so tests can click through the window with nothing around it ([The Mac app](mac-app.md#two-packages)). [`tests/harness`](../tests/harness) writes the files that tests read, and uses no other package. If it shared code with `parsers`, a test could repeat a parser's mistake and pass.

## Why the core is pure

The five packages in `core` open no file, start no program, and read no clock and no environment. So the same parsers run over a file on disk, over bytes that a test made up, and as WebAssembly. Whatever comes from outside comes through a service, an interface that the caller fills in with a layer:

| Service | Layers in the programs | Layers in tests |
| :--- | :--- | :--- |
| `ir.ArtifactSource`: the app | `DiskFile` for an `.ipa`, `DiskFolder` for a folder ([disk.blood](../host/macos/disk.blood)) | `Memory`, `Absent` ([source.blood](../core/ir/source.blood)) |
| `ir.ProjectSource`: the project | `DiskProject` ([project.blood](../host/macos/project.blood)) | `Memory`, `Absent` |
| `parsers.assetutil.AssetCatalogTool`: what is in an asset catalog | `XcrunAssetUtil` ([assetutil.blood](../host/macos/assetutil.blood)) | `Absent`, or one with a fixed answer |
| `std.tasks.Tasks`, from the standard library: threads | `PoolTasks` | `PoolTasks`, `Tasks.Deterministic` |

`Absent` stands for an input that nobody gave, in the programs too. As WebAssembly, the engine gets the layers of the tests, and `PoolTasks` has one thread there.

The signature of `engine.run` lists everything that an analysis can reach:

```blood
pub fn run(request: Request, options: Options) -> Run needs { ir.ArtifactSource, ir.ProjectSource, parsers.assetutil.AssetCatalogTool, std.tasks.Tasks } fails { Error }
```

The compiler keeps this list complete in two ways:

- **`needs`.** A function that uses a service has to name it there, and so does each of its callers, up to one that provides a layer. If `engine.open` calls `std.sys.Fs.exists`, `blood check` refuses that with `service_wiring`.
- **`caps`.** Only a package that declares a capability can provide a layer of the machine. The manifests in `core` say `caps: []`, so `provide { std.sys.SystemFs }` is refused there as well.

A signature in `core` that asks for `std.sys.Fs` would still compile, until a program without a file system calls it. So read the `needs` of a change. [tests/wasm](../tests/wasm/main.blood) is such a program. It runs the engine as a WebAssembly module that imports two functions, `fd_write` and `proc_exit`. [Building](#building) has the command.

The manifests of `littmann` and `viewer.mac` leave out `.Net`, so no Blood code in them can open a connection. `caps` says nothing about other languages: the app looks for its own updates in Objective-C ([update.m](../apps/mac/update.m)). And it says nothing about other programs: `curl` and `ipatool` ask the App Store when somebody wants that ([The App Store](app-store.md)).

## From a path to a report

This happens for `littmann summary App.ipa --project . --linkmap App-LinkMap.txt`:

1. **Job.** `respond` in [run.blood](../apps/cli/run.blood) parses the options and makes a `Job` of them: paths, as they were typed. The Mac app makes the same from the files that it was given.
2. **Request.** `Job.request` reads the files that explain the app: LinkMaps, owners, `Package.resolved`. It also finds the root of the git repository around the project, and the SDKs of Xcode. A wrong path is refused here, before the analysis begins.
3. **Layers.** `Job.run` provides the layers for these paths and calls `engine.run`.
4. **Reading.** `work_out` in [analyze.blood](../core/engine/analyze.blood) reads the LinkMaps, the app and the project side by side. App and project both wait for `open`, which reads the list of files and the `Info.plist`. The project needs these to know which of its apps was opened.
5. **Connecting.** One thread connects LinkMaps with binaries, and files of the app with their sources. Then `judge_whole` in [whole.blood](../core/engine/whole.blood) decides whether the folder holds the whole project.
6. **Dead code.** `scan_for_dead` in [dead_code.blood](../core/engine/dead_code.blood) looks for code in the project that nothing uses ([Dead code](dead-code.md)). It waits for step 5, because less is certain when a part of the project is elsewhere. It comes before the rules, because it also notices when a source is missing, and a missing source may ask for an image.
7. **Judging.** `evaluate` in [rules.blood](../core/engine/rules.blood) runs the rules and ranks what they find ([Findings](findings.md)). Then `attribute` in [owners.blood](../core/engine/owners.blood) gives every byte and every finding an owner.
8. **Output.** The result is one `ir.Analysis`. `--save-snapshot` writes all of it. [summarize.blood](../core/engine/summarize.blood) cuts a page from it, and [render.blood](../apps/cli/render.blood) prints that as JSON or Markdown.

```mermaid
flowchart LR
    maps["LinkMaps"] --> connect
    open["List of files,<br/>Info.plist"] --> app
    open --> project
    subgraph app["App"]
        headers["Headers of binaries"]
        copies["Hashes of copies"]
        catalogs["Compiled catalogs"]
    end
    subgraph project["Project"]
        walk["Walk"] --> targets["Targets, settings"]
        walk --> sets["Image sets"]
        targets --> names["Names in every file"]
        sets --> names
    end
    app --> connect["Connect,<br/>one thread"]
    project --> connect
    connect --> code["Dead code"]
    code --> judge["Judge,<br/>one thread"]
    judge --> analysis["ir.Analysis"]
```

The other commands take shorter ways. `query` answers from a snapshot alone. `diff` compares two analyses, each from a snapshot or from an app that it analyzes first. `dead-code` reads the project as in step 4, without an app. `launch` reads the headers of the app, its LinkMaps and recordings, and of a project only what its targets are made of and who owns that. `record` starts a build in a simulator to make one of these ([Launches](launch.md#from-an-app-to-an-answer)). `store` runs no engine at all, but for opening what it has downloaded.

### Many threads, the same bytes

`scope` and `fork` start the branches in the diagram. Inside a branch, `std.tasks.par_map_dynamic` hands the files to all threads. CI jobs and agents compare what comes out, so the number of threads must not show in it:

- A worker returns what it found and changes nothing that others see. `par_map_dynamic` gives the results back in the order of its items, and one thread puts them together.
- What is ranked is sorted by something that cannot tie, such as bytes, then severity, then id (`Finding.cmp_rank` in [findings.blood](../core/ir/findings.blood)). `Map` and `Set` keep the order of insertion until something is removed.
- No document has a time or the name of a temporary file in it. How long a run took goes to stderr.

These commands check it, and `diff` has to stay silent:

```sh
mkdir -p build/one build/three
BLOOD_THREADS=1 build/littmann summary --project examples/ferry-ios --save-snapshot build/one/a.json > /dev/null
BLOOD_THREADS=3 build/littmann summary --project examples/ferry-ios --save-snapshot build/three/a.json > /dev/null
diff -r build/one build/three
```

The installed Xcode counts as input. Its `assetutil` says what is in a catalog, and its SDKs say what iOS can call, so another Xcode can give another answer.

### Stopping in the middle

The app runs a job in a `race` with a channel that closes when nobody wants the result anymore (`attend` in [workers.blood](../apps/mac/workers.blood)). Whichever ends first cancels the other. The layers for the disk ask before each read whether their task was cancelled (`go_on` in [disk.blood](../host/macos/disk.blood)), and fail if so. In the app, `assetutil` ends with its task as well (`Stoppable` in [stoppable.blood](../host/macos/stoppable.blood)), since the standard library would wait until it is done. A failure like that passes up through the engine as any other does, and `defer` closes files and removes copies on the way. The search for dead code has all of the code in memory and would go on for many seconds, so it asks as well, between its steps (`go_on` in [find.blood](../core/dead/find.blood)). That is all that the core does about it. [The Mac app](mac-app.md#the-life-of-an-analysis) explains the states of a job.

The command stops with its process, and no `defer` runs when a signal ends that. Only `store`, `record` and `mcp` clean up first, because `ipatool` or an app in the simulator would go on without them ([The App Store](app-store.md#ending-early)). A snapshot takes its place only when it is complete, so an interrupted run leaves the old one ([snapshot.blood](../apps/cli/snapshot.blood)). Copies of asset catalogs stay in `dev.littmann.catalogs` in the temporary folder, until a run that comes an hour later or more removes them (`make_room` in [assetutil.blood](../host/macos/assetutil.blood)).

## The central types

[`core/ir`](../core/ir) has the types that results are made of. Most derive `std.Json`, and the order of their fields is the order in the documents.

| Type | What it is |
| :--- | :--- |
| `Analysis` | All that one run found: files, binaries, modules, assets, owners, findings, warnings, dead code |
| `Snapshot` | An `Analysis` on disk, with the versions of the schema and of the tool. Symbols lie in a second file |
| `AnalysisReport`, `QueryReport`, `DiffReport`, `DeadCodeReport` | What the commands print: a page. Most lists that are cut have a total beside them. Warnings and owners have none |
| `Recording`, `LaunchScan` | What ran in a few launches of a build, and what that says about this build or another one. `LaunchReport` is a page of it |
| `Finding` | One thing worth fixing: its `Rule`, `Severity`, `Confidence` and bytes, and paths in the app and in the project. `FindingRow` is the same with fewer paths |
| `Kind`, `Filter`, `SortKey` | What `query` can ask |
| `Capability` | How far a parser got: all, a part, nothing to read, no input, or no tool |
| `DeadCode`, `CodeDoubt` | A declaration that nothing uses, and a place that makes declarations uncertain |

`Analysis` is the hub. The engine makes one from a `Request`, and `summarize`, `answer` and `compare` all work from one. So whatever these reports are to say has to be in there first. Only `launch` works without one, from a `LaunchScan`. Three things follow:

- A new field is in every snapshot from then on. It has to be an `Option` or have a default, or older snapshots can no longer be read ([Formats](formats.md#snapshots-of-other-versions)).
- The id of a finding is a hash of its rule and of what it is about (`finding_id`). It has no size in it, so `diff` recognizes a problem in the next build.
- `Kind.filters` and `Kind.sort_keys` say what fits together, for the options, for the engine and for `littmann agent-guide`.

What the engine knows while it works (`App`, `Project`, `Facts`) is private to [`core/engine`](../core/engine).

## Input is untrusted

An `.ipa`, a project and a snapshot can each come from a stranger. An index out of range and an overflow are traps in Blood: they end the process with exit code 101. No error of Littmann has that code, so a trap is a bug, whatever the input was. Parsers follow these rules:

- **Check a number before you use it,** and subtract from what is known: `if header_at > room || compressed_bytes > room - header_at { fail bad(path, .Offset) }` ([zip.blood](../core/parsers/zip.blood)). The sum of the two could overflow.
- **Compare a count with the bytes that are there** before you make room for so many items.
- **Add up with `std.u64.saturating_add`,** also what comes from a snapshot.
- **Give every loop an end:** a depth, or a number of steps or items.
- **Say what is wrong, and where.** A reader that can refuse a file has an `Error` with a `message()`. The scan of a project notes the path and the reason, and goes on.
- **Follow no link** in an app, nor in the walk over a project. The few steps that do follow one have a limit.
- **Treat names as data.** `plain` in [render.blood](../apps/cli/render.blood) and `shell_word` in [summarize.blood](../core/engine/summarize.blood) keep a file name from breaking out of a table or a command.

[Formats](formats.md#limits) lists the limits. An app with too many files or bytes is refused, because its totals would be wrong. A binary or a catalog past its own limit costs only its details, with a warning. A project past its limit is read up to there and called partial. Then no file in it is called unused with high confidence, since the rest may need it.

`blood test core/parsers -k fuzz` damages small valid files and runs the parsers over them ([Testing](testing.md)). One gap is known: `Map` and `Set` hash without a seed, so names that are made to collide can slow an analysis down (`blood show --docs std.Map`).

## Errors and warnings

An error ends the run, and a warning is part of its result. Each package wraps the error of the one below and adds what only it knows. This is the way of an `.ipa` that was cut short:

| Where | What it is there |
| :--- | :--- |
| `parsers`, [zip.blood](../core/parsers/zip.blood) | `Error.NoDirectory` |
| `engine`, `open_bundle` in [app.blood](../core/engine/app.blood) | `Error.Archive { error }` |
| `host.macos`, `stopped` in [job.blood](../host/macos/job.blood) | `JobError.Stopped { name, kind, error }`, with the name of the file |
| `littmann`, `job_failure` in [run.blood](../apps/cli/run.blood) | `Failure { code, message }` with `E_ZIP_CORRUPT`, which is exit code 2 |
| `viewer.mac`, `report_on` in [workers.blood](../apps/mac/workers.blood) | `End.Failed { error }`, a sentence that the window shows on a card |

[errors.blood](../apps/cli/errors.blood) is the only place with error codes and exit codes. The command prints an error as JSON on stdout and as one line on stderr ([Formats](formats.md#errors)).

A warning is an `ir.Warning`: a sentence, and a code that begins with `W_` ([findings.blood](../core/ir/findings.blood)). `summary` lists the warnings. `query` repeats those that can explain missing rows (`caveats` in [query.blood](../core/engine/query.blood)). `diff` leaves out what one side did not look into, and says so. The window has them under "Notes".

Who chose a file decides whether it can stop a run. One that somebody named has to be right, so a broken file after `--owners` is an error. One that the scan found costs only what it would have said: a broken `.littmann-owners.json` in the project is `W_COMPANION_SKIPPED`. The one exception is a broken `.littmann-dead-code.json`. Without it, code that a team keeps would look certain, so `dead-code` stops.

## Where to change what

| To change | Look in | Read | Tests |
| :--- | :--- | :--- | :--- |
| A rule about the app | `Rule` in [findings.blood](../core/ir/findings.blood), [rules.blood](../core/engine/rules.blood) | [Adding a rule](findings.md#adding-a-rule) | [engine_tests](../core/engine/engine_tests.blood), [reclaim_tests](../core/engine/reclaim_tests.blood) |
| A rule about the project | The same, with [source_rules.blood](../core/engine/source_rules.blood) | [Adding a rule](findings.md#adding-a-rule) | [project_tests](../core/engine/project_tests.blood), [reclaim_tests](../core/engine/reclaim_tests.blood) |
| How certain a finding is | `confidence_of` in [source_rules.blood](../core/engine/source_rules.blood), [whole.blood](../core/engine/whole.blood) | [Confidence](findings.md#confidence) | [project_tests](../core/engine/project_tests.blood), [whole_tests](../core/engine/whole_tests.blood) |
| What counts as a use of an image or a file | [refs.blood](../core/parsers/refs.blood), [refs_elsewhere.blood](../core/parsers/refs_elsewhere.blood) for other languages, [escapes.blood](../core/parsers/escapes.blood) for how a name can be written, `state_of` and `look_closer` in [project.blood](../core/engine/project.blood) | [How the search works](findings.md#how-the-search-for-a-name-works) | [refs_tests](../core/parsers/refs_tests.blood), [escapes_tests](../core/parsers/escapes_tests.blood), [project_tests](../core/engine/project_tests.blood) |
| Which files of a project are read | [tree.blood](../core/parsers/tree.blood), [annex.blood](../core/engine/annex.blood) | [The project around a finding](findings.md#the-project-around-a-finding) | [tree_tests](../core/parsers/tree_tests.blood), [annex_tests](../core/engine/annex_tests.blood) |
| What can go to the Trash | [removal.blood](../core/engine/removal.blood), [pbxproj_cut.blood](../core/parsers/pbxproj_cut.blood), [sweep.blood](../apps/mac/sweep.blood) | [Taking files out](findings.md#taking-files-out) | [pbxproj_tests](../core/parsers/pbxproj_tests.blood), [removal_tests](../core/engine/removal_tests.blood), [sweep_tests](../apps/mac/sweep_tests.blood) |
| A field in a report | [report.blood](../core/ir/report.blood), [summarize.blood](../core/engine/summarize.blood), [render.blood](../apps/cli/render.blood) | [Adding a member](formats.md#adding-a-member) | [summary_tests](../apps/cli/summary_tests.blood), [run_tests](../apps/cli/run_tests.blood) |
| A field in a snapshot | A struct in [`core/ir`](../core/ir) | [Snapshots](formats.md#snapshots) | [snapshot_tests](../core/engine/snapshot_tests.blood), `one_of_each` in [fuzz_tests](../core/engine/fuzz_tests.blood) |
| An option | [args.blood](../apps/cli/args.blood), the file of its command, `Options` in [analyze.blood](../core/engine/analyze.blood) | [Command line](https://littmann.dev/docs/cli/) | [args_tests](../apps/cli/args_tests.blood), [run_tests](../apps/cli/run_tests.blood) |
| What `query` can ask | [query.blood in `ir`](../core/ir/query.blood), [query.blood in `engine`](../core/engine/query.blood) | [`query`](formats.md#query) | [query_tests](../core/engine/query_tests.blood) |
| What `diff` compares, or a budget | [diff.blood in `ir`](../core/ir/diff.blood), [diff.blood in `engine`](../core/engine/diff.blood) | [`diff`](formats.md#diff) | [diff_tests](../core/engine/diff_tests.blood) |
| An error code or an exit code | [errors.blood](../apps/cli/errors.blood), `code_of` in [run.blood](../apps/cli/run.blood) | [Errors](formats.md#errors) | [run_tests](../apps/cli/run_tests.blood) |
| A warning | Its code in [findings.blood](../core/ir/findings.blood), `caveats` in [query.blood](../core/engine/query.blood), and `by_weight` in [summarize.blood](../core/engine/summarize.blood) for the ones that come first | [Warnings](formats.md#warnings) | Those of the code that gives it |
| A file format to read | A file in [`core/parsers`](../core/parsers), a builder in [`tests/harness`](../tests/harness) | [Testing](testing.md) | Its own, [fuzz_tests](../core/parsers/fuzz_tests.blood) |
| A file that people give beside the app | `Job` in [job.blood](../host/macos/job.blood), `Request` in [analyze.blood](../core/engine/analyze.blood), [args.blood](../apps/cli/args.blood), `InputKind` in [inputs.blood](../apps/ui/inputs.blood) | [Files that people write](formats.md#files-that-people-write) | [run_tests](../apps/cli/run_tests.blood), [window_tests](../apps/ui/window_tests.blood) |
| A reason to doubt dead code | `DoubtKind` and `WaitsFor` in [dead.blood](../core/ir/dead.blood), [find.blood](../core/dead/find.blood) | [Why something is not certain](dead-code.md#why-something-is-not-certain) | [Listed there](dead-code.md#tests) |
| What a patch takes out | [plan.blood](../core/dead/plan.blood), [cut.blood](../core/dead/cut.blood) | [Taking code out](dead-code.md#taking-code-out) | [cut_tests](../core/dead/cut_tests.blood), [dead_code_along_tests](../core/engine/dead_code_along_tests.blood) |
| What the start of an app comes to | [`core/launch`](../core/launch), [launch.blood in `engine`](../core/engine/launch.blood), [launch.blood in `ir`](../core/ir/launch.blood) | [Launches](launch.md#how-it-is-counted) | [launch_tests](../core/engine/launch_tests.blood), and those in [`core/launch`](../core/launch) |
| What is recorded in a simulator, and built for that | [recorder.c](../host/macos/recorder.c), [record.blood](../host/macos/record.blood), [simulator.blood](../host/macos/simulator.blood), [build.blood](../host/macos/build.blood) | [The recorder](launch.md#the-recorder), [the simulator](launch.md#the-simulator) | [record_tests](../host/macos/record_tests.blood), [recorder_tests](../host/macos/recorder_tests.blood), [build_tests](../host/macos/build_tests.blood) |
| A color | [look.blood](../apps/ui/look.blood) | [The look](mac-app.md#the-look) | [look_tests](../apps/ui/look_tests.blood) |
| A screen or a button | `Msg` and `update` in [state.blood](../apps/ui/state.blood), [draw.blood](../apps/ui/draw.blood), a scene in [bench/ui](../bench/ui/main.blood) | [Seeing a change](mac-app.md#seeing-a-change-without-a-window) | [window_tests](../apps/ui/window_tests.blood) |
| What the App Store is asked, or a tool for agents | [store.blood](../core/parsers/store.blood) reads, [store.blood](../host/macos/store.blood) asks, [tools.blood](../apps/cli/tools.blood) offers | [The App Store](app-store.md) | [store_tests](../host/macos/store_tests.blood), [store_tests](../apps/mac/store_tests.blood), [tools_tests](../apps/cli/tools_tests.blood) |
| What the app does outside its window | `Order` in [state.blood](../apps/ui/state.blood), `perform` in [window.blood](../apps/mac/window.blood), `Errand` in [workers.blood](../apps/mac/workers.blood) | [Two packages](mac-app.md#two-packages) | [mac_tests](../apps/mac/mac_tests.blood) |

Whatever users see also belongs in the [user docs](../site/docs), and options and fields belong in [guide.blood](../apps/cli/guide.blood). Tests compare that text with what the commands print.

## Reading Blood

Blood is compiled and has no garbage collector. Each value has one owner, and the compiler checks who may read or change it, without lifetimes in the source. Six things look unusual at first:

1. **Names are paths.** There are no imports. A file begins with `namespace parsers.zip`, and other files write the whole path: `parsers.zip.read_directory(limits.archive)?`. The files in `core/engine` share the namespace `engine`, so they see each other's `priv` functions.
2. **Access is written at the call.** A parameter is borrowed for reading. `mut` and `move` stand in the signature and again at the call: `admit(mut members, mut total, move m, limits)?`. A `let` can always be changed.
3. **Services take the place of parameters.** `needs` names what a function reaches for, and `provide` fills it in for a block: `provide { DiskFile(root), XcrunAssetUtil(scratch, ASSETUTIL_SECONDS) } { engine.run(request, options)? }`.
4. **Failures are in the signature.** `fails { Error, ir.SourceError }` lists them, `?` passes them on, and `catch` takes them apart. `??` replaces a failure with a value: `let found = std.sys.Fs.exists(path) ?? false`. That drops the reason, so read it as a decision.
5. **Some values have to be used up.** A `linear` value such as `std.os.Fd` must be consumed on every path, or `blood check` refuses the function. So an open file is followed by `defer std.sys.close_quiet(move fd)`.
6. **Arithmetic and indexes are checked,** in release builds too. Where input decides, the code says what is to happen: `std.u64.saturating_add(total, m.install_bytes)`, `lines.get_cloned(0) ?? ""`.

`blood guide language`, `blood guide ownership` and `blood guide effects` explain this offline. `blood show --docs NAME` explains a definition, also one of the standard library, and `blood show --callers engine.run` lists who calls it.

## Building

[Contributing](../CONTRIBUTING.md) has the everyday commands. This is what they work with:

- **Compiler.** `toolchain` in [workspace.blood](../workspace.blood) pins its version, because the syntax changes between releases. `blood guide packages` says what happens when another one is installed.
- **Dependencies.** All are packages of Blood itself: `xml` reads property lists, `ui` draws the window, `verify` checks models in tests, `mcp` talks to agents, and `image` reads the pictures of apps. [package.lock](../package.lock) pins each one, and what it needs, by a hash of its content.
- **Stores.** `blood` keeps what it has worked out in a store. Test runs that share one wait for each other. To run several at once, give each its own: `blood --db /tmp/lane1 test core/ir`.
- **The app.** [bundle.sh](../apps/mac/bundle.sh) builds `build/Littmann.app`, with the command and the skill for agents in it. The icon takes Xcode 26 or later. The signature is good for this Mac alone unless `SIGN_ID` names an identity ([Releasing](releasing.md)).
- **Entries.** The root is no package, so a build names its program: `blood build littmann.main -o build/littmann`.

| Entry | Program |
| :--- | :--- |
| `littmann.main` | The command |
| `viewer.mac.main` | The Mac app without its bundle |
| `bench.main` | Measures speed and memory ([Testing](testing.md)) |
| `bench.ui.main` | Draws every screen to a picture, times frames, and writes a made-up app to try things on |
| `judge.main`, `wasm.main` | For [tests/judge](../tests/judge) and [tests/wasm](../tests/wasm) |

[tests/wasm/run.sh](../tests/wasm/run.sh) builds the engine as WebAssembly and for the Mac, and has both analyze the same made-up builds. What they print has to be the same bytes, and the module may ask its host for nothing but `fd_write` and `proc_exit`. It needs `wasm-ld` (`brew install lld`) and Node.

The website has two more modules, which [its own build](../site/README.md) makes.
