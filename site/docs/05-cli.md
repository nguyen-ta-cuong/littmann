---
name: Command line
title: The *command.*
about: The program littmann for the terminal. Measure an app, ask about it, compare two builds, and what each option does.
lead: The same engine as the app, for the terminal, for scripts and for agents. It prints one document and nothing else.
---
## Install {#install}

With [Homebrew](/docs/#install) it is there already. Otherwise it is inside the app. Put a link to it where your shell looks for programs:

```bash
sudo mkdir -p /usr/local/bin
sudo ln -sf /Applications/Littmann.app/Contents/Helpers/littmann /usr/local/bin/littmann
littmann --version
```

With the link, a [new version](/docs/app/#updates) of the app is a new version of the command too. Only [`store`](#store) goes online, to the App Store, and [`mcp`](/docs/agents/#mcp) when your agent uses that through it. No other command ever does. [`record`](#record) starts your app in a simulator, and what the app does online is up to the app.

## Seven commands {#commands}

```bash
# Measure an app, and keep everything that was found out
littmann summary MyApp.xcarchive --project . --save-snapshot base.json

# Ask about what was kept
littmann query base.json --kind finding --limit 10

# Compare it with the next build
littmann diff base.json head.json

# List the code of a project that nothing uses
littmann dead-code .

# Start a build in the simulator, and write down what runs
littmann record MyApp.app --linkmap MyApp-LinkMap.txt --output myapp.launch.json

# What runs at the start of the build that you ship, and what of it is new?
littmann launch MyApp.xcarchive --linkmap MyApp-LinkMap.txt --recording myapp.launch.json --since old.launch.json

# How large are apps in the App Store?
littmann store search weather radar
```

Each prints JSON. Add `--format markdown` to read it yourself. Progress goes to stderr, and `--quiet` turns it off.

## `summary` {#summary}

Measures an app, a project, or both, which finds the most.

| Option | |
| :--- | :--- |
| `--project PATH` | The folder that holds all of the sources, such as the root of the repository. What the project takes from repositories beside it is read along, and listed in `project.also_scanned`. Of several apps in it, only the one that you measure counts, and `project.other_apps` lists the others |
| `--workspace PATH` | The `.xcworkspace` that the app is built from, when it lies outside of the project. [When that helps](/docs/inputs/#workspace) |
| `--packages PATH` | A folder with the packages that Xcode has checked out, `SourcePackages/checkouts`. Littmann searches their code for the names of your images and files. While the code of a library is missing, all of these are “check first” at most. Repeat it for more |
| `--linkmap PATH` | A linker map. Repeat it for frameworks and extensions |
| `--save-snapshot PATH` | Keep everything for `query` and `diff`. With a linker map there is a second file beside it, `PATH.symbols` |
| `--resolved PATH` | `Package.resolved`, when it is not in the project |
| `--owners PATH` | `CODEOWNERS` or `.littmann-owners.json`, when it is not in the project |
| `--top-n N` | Rows in each list. Without it, 10 |
| `--min-dup-bytes BYTES` | Leave out copies of files that are smaller. Without it, 1,024 |
| `--estimate-deflate` | Estimate the [download size](/docs/sizes/#download) of an archive or an `.app` |
| `--strict-assets` | End with 3 when Apple’s `assetutil` cannot read a catalog |
| `--include-pods` | Scan `Pods` as well, also when git ignores it |

As it is, the JSON stays below 16 KB, whatever the app. Findings and paths that do not fit are counted, and `query` has them. Of the warnings it has the first ten, those that matter most in front, and a larger `--top-n` shows the rest.

## `query` {#query}

Asks a snapshot, and answers in milliseconds. `--kind` says what for. Modules and symbols are there when the snapshot was made with a linker map.

| Kind | A row is |
| :--- | :--- |
| `file` | A file of the app, with its category, sizes and owner |
| `module` | What one module added to a binary |
| `symbol` | A function or a constant |
| `asset` | An image or other thing in a catalog |
| `duplicate` | A group of files with the same content |
| `macho` | A binary, with its slices and their sections |
| `owner` | What a team owns |
| `finding` | A finding, with all of its paths |
| `source_redundancy` | A finding that names files to change in the project |
| `build_setting` | A finding about a build setting |
| `dead_code` | A piece of code that nothing uses |

Cut the rows down with `--owner`, `--module`, `--category`, `--confidence`, `--path-prefix`, `--min-bytes` and `--search`. `--search` tells capitals from small letters. `--sort` puts the rows in order. A page has 25 of them, `--limit` takes up to 200, and `--cursor` gets the next page. `littmann agent-guide` says which kind takes which.

```bash
# What can be done without asking anybody?
littmann query base.json --kind source_redundancy --confidence high

# What is large in the widget?
littmann query base.json --kind file --path-prefix PlugIns/ --min-bytes 100000
```

## `diff` {#diff}

Compares two builds. Each side can be an app or a snapshot. Only what both sides have is compared, so measure them with the same options. Each list has the ten largest changes, and `--top-n N` shows more.

| Budget | Broken when |
| :--- | :--- |
| `--budget-install-delta BYTES` | The app grew by more. A negative number asks for a cut |
| `--budget-download-delta BYTES` | The download grew by more. Only an `.ipa` has a download size, so archives need snapshots for this, both saved with `--estimate-deflate` |
| `--budget-total-install BYTES` | The app is larger than this |
| `--fail-on-new-duplicate-bytes BYTES` | New copies waste this much. 0 allows none |
| `--fail-on-new-findings LEVEL` | There is a new finding of this confidence or a higher one |

A broken budget ends the program with 1, and the report says which one it was.

## `dead-code` {#dead-code}

Lists the Swift and Objective-C code of a project that nothing uses, the certain first. It reads the project and never writes to it. [What it means, and how sure it is](/docs/dead-code/)

| Option | |
| :--- | :--- |
| `--about NAME` | Say whether something is used, and by what, instead of the list |
| `--doubts` | List what makes code uncertain, instead of the list: what is missing, such as a library that nobody has fetched, and the places that ask for a name which only the running app knows, or put one together |
| `--patch PATH` | Write a patch that takes out everything certain that is listed, to a place outside of the project. The report has the command that applies it |
| `--only NAME` | Put this into the patch and nothing else. An id is fine too. Repeat it for more. When something else would have to go with it, it stays, and the report says what |
| `--also NAME` | Put this into the patch too, beside everything certain: a class that is not private, for example, which is [never certain](/docs/dead-code/#confidence). Repeat it for more |
| `--keep NAME` | This stays, with all that it uses and what it is in. Repeat it for more |
| `--verify PATH.json` | Look whether all that a patch took out is gone. Add `--artifact` with the built app or its `.xcarchive` to look in there as well. An app that was stripped does not name its functions, and `unseen_names` has all of which it says nothing |
| `--baseline FOLDER` | Another checkout of the project, beside it and not in its repository. The list and the patch are about what is new since then |
| `--fail-on-new LEVEL` | End with 1 when something of this confidence or a higher one is new. What only tests use does not count. `--owner`, `--path-prefix` and `--search` limit this too |
| `--settle DOUBT=NAMES` | What the place of a [doubt](/docs/dead-code/#doubts) can ask for, or `none` |
| `--take-settled` | Take out what waits for nothing but such answers too. What a server could name, such as a class, stays |
| `--take-agreed` | Take out what somebody has [agreed on](/docs/dead-code/#doubts) too |
| `--decisions PATH` | One list of answers and of what has to stay, instead of every [`.littmann-dead-code.json`](/docs/dead-code/#doubts) in the project and above it |
| `--packages PATH` | A folder with packages that Xcode has checked out, which are searched for names. Repeat it for more |
| `--workspace PATH` | As in `summary` |
| `--owners PATH` | As in `summary`, for `--owner` and the owner of each row |

`--confidence`, `--waits-for`, `--owner`, `--path-prefix` and `--search` cut the list down, and the patch takes what is certain of the rest. `--waits-for name` lists what only people can answer, and `--waits-for build` what a build can. Nothing in these lists is certain, so name with `--only` what should go. `--limit` and `--cursor` are as in `query`. With `--format github`, GitHub shows [a note at each line](/docs/ci/#dead-code).

Write a name as you have it: `LegacyBanner`, `App.LegacyBanner` from a crash, `-[LGStore oldTitle]` or `LGStore.oldTitle`, and for a file the end of its path. For `--only` and `--also` it has to be about one thing, and Littmann says which there are when it is not.

```bash
# Only one part of the app, as a patch
littmann dead-code . --path-prefix App/Checkout/ --patch ../checkout.patch
```

## `record` {#record}

Starts a build for the simulator a few times and writes down which of its functions run, in their order. As it is, that takes less than a minute when the simulator runs already. [What to know before](/docs/launch/#record)

| Option | |
| :--- | :--- |
| `--linkmap PATH` | The linker map of this very build. Without that of the app itself there is no recording, because nothing that runs would have a name. Repeat it for frameworks |
| `--output PATH` | Where the recording goes. It replaces nothing but an empty file or an earlier recording |
| `--simulator NAME` | Its name or its UDID. Without it, the one that runs. When several run, Littmann asks for a name and takes none of them |
| `--launches N` | How often the app starts, up to 20. Without it, 3. An app that is new in the simulator starts once more, and that start does not count. With 1, it is the one that counts |
| `--seconds N` | How long each start goes on once the app is active, up to 60. Without it, 5 |
| `--wait N` | How many seconds the app has until it is active, from 5 to 600. Without it, 60. A machine in CI can need more |
| `--called NAME` | What this way to start is called, such as `signed out`, in 60 bytes at most. Only recordings of one name are compared |
| `--env KEY=VALUE`, `--launch-arg ARG` | For the app. Repeat them for more |

**A token for the app** does not belong behind `--env` or `--launch-arg`. Everybody on a Mac can read the command lines of what runs there, and many jobs write theirs into a log. Put it into the environment of the command instead, with `SIMCTL_CHILD_` in front, which is how Apple hands variables to an app in a simulator: what is `SIMCTL_CHILD_TOKEN` there is `TOKEN` in the app. The recording and the report have nothing of all that.

The build has to be a Release build for the simulator, signed to run locally, as Xcode does by itself. A simulator that was off is off again at the end, and the app stays in it with its data. Control-C stops all of it.

## `launch` {#launch}

Says what runs when the app starts, whose it is, what of it is new, and how many pages of code iOS reads for that. It starts nothing. Without a recording it still counts what runs before `main`, from any `.ipa`.

| Option | |
| :--- | :--- |
| `--recording PATH` | What `record` has written. Repeat it for each way to start |
| `--linkmap PATH` | The linker maps of the build that you look at, [one for each framework](/docs/launch/#linkmaps) too. What runs in a binary without one is only counted |
| `--since PATH` | An earlier recording. The report says what runs now and did not run then |
| `--project PATH` | The folder of the project. Its `CODEOWNERS` or `.littmann-owners.json` says whose each module is, by the same rules as in `summary` |
| `--until launched`, `active` or `end` | Until when it counts. Without it, until the app is active |
| `--order-file PATH` | Write an [order file](/docs/launch/#order-file) for the linker. It replaces nothing but an empty file or one that Littmann has written |
| `--follows PATH` | Say whether the linker has used this order file for this build, for each binary |
| `--budget-pages N` | End with 1 when the start reads more pages of code than that |
| `--budget-before-main N` | End with 1 when more functions than that run before `main` |
| `--owners PATH` | Rules in place of those in the project. Without `--project` it has to be a `.littmann-owners.json` about [modules or files of the app](/docs/inputs/#owners), since the paths in a `CODEOWNERS` say nothing then |
| `--top-n N` | Rows in each list. Without it, 10 |

## `store` {#store}

Asks the App Store, and downloads an app that the other commands can measure.

| | |
| :--- | :--- |
| `store search WORDS` | Apps for iPhone and iPad with the size that the App Store shows, their version and their price. Words, a bundle id, a number or a link. It needs no account. `--country us` says whose App Store, which is that of your Mac’s region otherwise, and `--limit` how many, up to 200 |
| `store versions APP` | What was in the App Store before, the latest first, each with its `version_id`. The account has to have the app. They come five at a time: `--limit` takes up to 25, and `--cursor` goes on where the last answer ended |
| `store download APP --output PATH` | Downloads the app to a folder, or to an `.ipa` that is not there yet. `--version-id` takes an earlier version, and `--purchase` gets a free app for the account that does not have it. With that, ipatool also accepts new terms of the App Store for you, if there are any. A terminal shows how many percent are here |
| `store purchases` | The apps that the account has |
| `store status` | Whether ipatool is there and somebody is signed in, and what is missing. It does not ask Apple, who can still want a new sign-in |

`APP` is a bundle id, the number of the app, or a link to it. All but `search` and `status` need [ipatool](https://github.com/majd/ipatool) 2.8.2 or later (`brew install ipatool`) and an Apple Account that is signed in. Sign in [in the app](/docs/app/#store), or with `ipatool auth login` in a terminal. Littmann never asks for the password on the command line.

```bash
# The version that people have now, beside the next one
littmann store download com.example.nimbus --output store.ipa
littmann diff store.ipa MyApp.ipa --format markdown
```

The address of your Apple Account is in every `.ipa` that comes this way, so do not pass it on. To use another `ipatool` than the first one in your `PATH`, name its folder in `LITTMANN_STORE_PROGRAMS`.

## Exit codes {#exit}

| Code | |
| :--- | :--- |
| `0` | Done, and every budget was kept |
| `1` | A budget of `diff` or `launch` was broken, something new is dead with `--fail-on-new`, or `--verify` found something that should be gone |
| `2` | Something is wrong with the command line or a file, two states of a project cannot be compared, or a budget of `launch` cannot be judged |
| `3` | `--strict-assets`, and a catalog could not be read |
| `4` | `store` did not get what it was asked for. The code in the answer says why: `E_STORE_TOOL`, `E_STORE_SIGN_IN`, `E_STORE_LICENSE`, `E_STORE_NO_APP` or `E_STORE_FAILED` |
| `5` | `record` has no recording (`E_LAUNCH_FAILED`): the app did not start, ended too early, never became active or was built again meanwhile, somebody has put another build of it into the simulator, or the simulator went off or did not do its part. The message says what may be the reason |
| `70` | Littmann itself failed, or could not write a file |

On an error, stdout has one line of JSON with a code and a message, and stderr says the same in words. With `--format markdown`, stdout stays empty then, but for `dead-code`, `record` and `launch`: they say there what went wrong, since that is what the summary of a job shows. With `--format github` it is a note.

```json
{"schema_version":"1.0","tool_version":"{{VERSION}}","error":{"code":"E_FILE_NOT_FOUND","exit_code":2,"message":"artifact not found: Gone.ipa"}}
```

## Warnings {#warnings}

A warning means that something was left out, not that the run failed. These come up most:

| Code | |
| :--- | :--- |
| `W_LINKMAP_UNMATCHED` | A linker map was not used: it is of another build, of a binary that the app does not have, or of one that has a map already |
| `W_PROJECT_PARTIAL` | A part of the app was not found, or could not be read. The message names it. When Littmann can tell which folder has it all, that is in `project.suggested_root_path`. When nothing says where the part is, `--workspace` may. For `dead-code`, look at `complete` as well: it is `false` when a pod, a package or a source is not here, and `doubts` names each of them |
| `W_PROJECT_APP_UNKNOWN` | The project makes several apps, and none has the name or the id of this one. The findings are about all of them |
| `W_DECISION_GONE` | An answer to a doubt, or something to keep, is about code that is not there anymore, something uses again what somebody agreed may go, or several things have that name |
| `W_COMPANION_SKIPPED` | A file with owners, versions or decisions was found and could not be read. The message names it |
| `W_PROJECT_LIBRARIES_MISSING` | The code of a library that the app uses is not here, and it could ask for a file or an image by its name. So no unused image or file is certain. `--packages` takes the folder that has the packages |
| `W_PROJECT_DYNAMIC_REFS` | Code looks files up by variables. The message names the first place |
| `W_ASSETUTIL_FAILED` | A catalog could not be looked into. Its size is right, and its images are unknown |
| `W_BUILD_SETTING_UNRESOLVED` | A setting depends on something that only a build knows |
| `W_DIFF_CAPABILITY_MISMATCH` | Something was not compared, because one side or both do not have it, or measured it in another way. The message says what |
| `W_RECORDING_OTHER_BUILD` | Less than 90% of a recording is in this build, so it is time to record again. What runs in a binary without a linker map does not count here |
| `W_RECORDING_OTHER_VERSION` | A recording is of another version than the app. What is new in this one is not in it. `0.0` and `1.0 (1)`, which nobody has set, are no version |
| `W_RECORDING_OTHER_APP` | The recording of `--since` is of another app, by its bundle id, and has less than half in common with this one. Nearly all looks new then |
| `W_RECORDING_OTHER_SYSTEM` | The recording of `--since` was made with another iOS, by its first number, or only one of the two with an iPad. Something can be new for that reason alone |
| `W_RECORDING_UNEVEN` | The app did not do the same in all of its starts, so another recording could say something else, and something can be new by chance |
| `W_ORDER_NOT_FOLLOWED` | The linker has not used the order file for this binary. [The usual reasons](/docs/launch/#order-file) |
| `W_LINKMAP_MISSING` | Something runs in a binary of the app that has no linker map here, or had none when that was recorded. It is counted, and nobody knows its modules and pages. [How to get one for each](/docs/launch/#linkmaps) |
| `W_FAIRPLAY_ENCRYPTED` | The app is from the App Store. Its code is encrypted, and hardly compresses |

## Everything else {#guide}

`littmann agent-guide` prints the whole contract: every field of every document, with its meaning. `littmann agent-guide dead-code` prints what one subcommand needs of it. `littmann mcp` hands all of this to an agent [as tools](/docs/agents/#mcp). The same files give the same bytes, however many processors work on them. What is in an asset catalog comes from Apple’s `assetutil`, and what iOS can call from the SDK in your Xcode, so another Xcode may say something else about images and about dead code. When you have several, `DEVELOPER_DIR=/Applications/Xcode-beta.app littmann dead-code .` takes that one, as `xcodebuild` does.
