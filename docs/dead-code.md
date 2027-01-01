# Dead code

This document explains how Littmann decides that Swift and Objective-C code is unused, and how it takes that code out. Read it before you change anything in [`core/dead`](../core/dead) or in [`core/engine/dead_code.blood`](../core/engine/dead_code.blood). How to use the list is in the [user documentation](https://littmann.dev/docs/) ([source](../site/docs/04b-dead-code.md)). [formats.md](formats.md) has the fields of the report, [architecture.md](architecture.md) the packages around this one, and [findings.md](findings.md) the rules about files and images.

To try it, run `littmann dead-code examples/ferry-ios --format markdown` on the [example project](../examples/README.md).

## The promise

Every entry of the list has a confidence: `high`, `medium` or `low`. `high` means that no name leads to the declaration from code in use, that no name can lead to it while the app runs, and that nothing else in the project speaks for it. People remove such code without a second look. `littmann dead-code PROJECT --patch PATH` takes out all that is `high`, and anything else only when an option asks for it (`chosen` in [`apps/cli/dead_code.blood`](../apps/cli/dead_code.blood)).

Something in use that is `high` is the worst bug of this program. It breaks an app, often where no test looks. Something dead that is only `medium`, or not listed, is no bug.

Every change has to keep these rules:

- What is not understood counts as used. A source in which something does not add up keeps all that it declares and mentions (`odd` in [`core/parsers/outline.blood`](../core/parsers/outline.blood)).
- When a name can mean several declarations, all of them are in use.
- A weak sign is enough to doubt. A doubt may only go when every name is known that the place can ask for.
- No answer of a person makes anything `high`. `find` in [`core/dead/find.blood`](../core/dead/find.blood) searches once more without the answers, and what only they make certain stays `medium`.
- Each new way to be certain can be wrong. It has to earn its place on [real projects](#measure-a-change-on-real-projects).

## How it works without a compiler

Littmann reads the text of the project. It runs no compiler and needs no index. So it works on a project that does not build, and it sees the code of all configurations, where an index has that of one build.

### Files and their roles

`read_code` in [`core/dead/graph.blood`](../core/dead/graph.blood) gives each file a role:

| Role | Which files | What follows |
| :--- | :--- | :--- |
| `Open` | Sources that were understood | Each declaration can be an entry |
| `Closed` | Sources that a tool writes or runs, that lie in a submodule or outside of the scanned folder, or that were not understood | Everything in them is in use, with all that it mentions |
| `Test` | Sources of tests | What only they mention is `tests_only`, and stays |
| `Orphan` | Sources that no target compiles | The whole file is one entry |
| `Interface` | Storyboards and nibs | One that ships can be an entry |
| `Text` | Property lists, scripts, JSON, data models | Every name in them is in use |
| `Silent` | Pictures, documents, unknown kinds | Unknown kinds are searched at the end for the names of what looks dead (`look_closer`) |

When the project is a folder of its repository, the rest of that is read as well (`rest_of` in [`core/parsers/tree.blood`](../core/parsers/tree.blood)). So are sources that git ignores and a target takes, and other projects of the workspace. Nothing there is listed, and all that it mentions is in use.

Pods, packages and frameworks cannot know the app. Their words count only for what can be found by its name while the app runs, for what their protocols ask for, and for modules of the project that they import (`open_to_others` in [`core/dead/foreign.blood`](../core/dead/foreign.blood)).

### One graph for both languages

An outline has every declaration of a source, with its name, attributes, supertypes and place. A mention is a place that says one of these names ([`core/parsers/mentions.blood`](../core/parsers/mentions.blood)): in code, in a string, in an interface file, in a list or in a script. Comments in code do not count. In scripts, YAML and XML they do, since these are read word by word.

The declarations are the nodes of one graph, whatever their language is. A class of Objective-C is one node with its header and its categories, and a type of Swift is one with its extensions. A node leads to every declaration whose name stands in it. What an object stores, initializers and the cases of an enum have no node. They are as alive as the type around them, and never an entry.

A node knows the words that find it (`Node.asks`): all names that the declaration can have in either language.

### Marking

`mark_all` in [`core/dead/mark.blood`](../core/dead/mark.blood) begins with all that is said outside of declarations, and with the roots. A root is in use without a name in the project: `@main`, `+load`, an override of something in iOS, a method that iOS calls, an App Intent, or a declaration with an attribute that nobody here knows (`settle_roots` in `graph.blood`, `ask_around` in `find.blood`). Everything that a reached node mentions is reached as well. A member also needs its type to be in use. What is not reached is dead, and the outermost dead declaration is the entry.

Take an app that shows `Cart().total` and uses nothing else of this:

```swift
struct Cart {
    var total: Int { 0 }
    func legacyTotal() -> Int { Discount.none.apply(to: 3) }
}

struct Discount {
    static let none = Discount()
    func apply(to amount: Int) -> Int { amount }
}

struct Ping { func go() { Pong().go() } }
struct Pong { func go() { Ping().go() } }
```

The list has `Cart.legacyTotal()`, `Discount`, `Ping` and `Pong`, all of them `high`. `Ping` and `Pong` mention each other, and nothing outside leads to either, so the island is dead. `Discount` can only go together with `Cart.legacyTotal()`, which mentions it. `needs` says so.

Reachability goes by name. Two methods called `refresh` are in use together as soon as something in use says `refresh`, because only a type checker knows which one is meant. That hides some dead code and is the safe choice. One relation is worked out in full: what a type inherits from and conforms to (`find_heirs` in `graph.blood`, `settle_kin` in `find.blood`). Protocols and superclasses can call a member that nothing in the project names.

### The steps of a scan

`find_once` in `find.blood` does this in order:

1. `read_code` makes the graph. `listen_to_others` adds what libraries mention.
2. `mark` says what looks dead.
3. `ask_around` looks these names up in the SDK, makes roots of what iOS can call, and finds names that nobody declares.
4. `ask_by_constants`, `look_closer`, `ask_what_is_missing`, `unlinked` and `ask_what_starts` collect what else is open.
5. `take_answers` adds the answers to doubts from `.littmann-dead-code.json`.
6. `mark_all` marks again.
7. `judge` collects what speaks for each entry, and `spread_doubt` adds the doubts of what has to go with it.

Between the steps, `go_on` ends a scan that nobody wants anymore. When you add a long step, let it ask as well.

Many files are read a second time, and a file can be shorter by then, or nobody can read it anymore. So compare a place that is from the first time with the length of the text before you use it. [stopped_tests.blood](../core/engine/stopped_tests.blood) lets every read of a small project fail in turn, and cuts its files in half.

## Why something is not certain

```mermaid
flowchart TD
    unreached["No name leads to it from code in use"] --> fits{"Does code put a name together that can mean it?"}
    fits -- yes --> low["low"]
    fits -- no --> speaks{"Does anything else in the project speak for it?"}
    speaks -- yes --> doubtful["medium"]
    speaks -- no --> outside{"Can a name lead to it while the app runs? Is it static in C? Does no target compile its file?"}
    outside -- yes --> lookedup["medium, and clear"]
    outside -- no --> sure["high, and clear"]
```

Each question is asked about the entry, about what is in it, and about everything that has to go with it (`spread_doubt`).

### What a name can lead to

`goes_by_name` in `find.blood` says what can be found by its name while the app runs: all of Objective-C, all of C that is not `static`, classes and actors that are not `private`, all else in Swift that Objective-C sees (`@objc`), and interface files. A server, a push message, a saved file or a library can say such a name, and no search of the project sees that. Code can also hand a name on in more ways than a scan can follow.

So none of this is ever `high`. Neither is anything that has a class, an `@objc` protocol, a function of C or an interface file of this kind in it, or that has to go with one. Only a member does not count for the type around it, since nobody calls a member of a type that nobody can get hold of. So a `private` class with an `@objc` method can be `high` (`named_in_it`). In 45 public projects it costs 52 of 2,645 certain entries, and nearly every wrong one that was found before was of this kind. A better search for names only makes `check` better.

What is left for `high` is Swift that only Swift can say: structures, enums, protocols, functions, computed and static properties, type aliases, `private` classes, and their members.

### What else speaks for code

`judge_alone` in `find.blood` collects most of these reasons. The last column is the word in `waits_for`. Two more reasons have sections of their own: [code that is not here](#code-that-is-not-here) (`missing`), and code that [another file needs](#between-swift-and-objective-c) (`reading`).

| Reason | What stands behind it | Word |
| :--- | :--- | :--- |
| Something asks for a name that only the running app knows | `NSClassFromString(name)`, `valueForKey:`, `dlsym` ([`lookups.blood`](../core/parsers/lookups.blood)). Texts and constants are known ([`constants.blood`](../core/parsers/constants.blood)). A variable never is, since the whole program decides what it holds. | `doubts` |
| A name is put together | `"LG\(name)Cell"`, `Legacy ## name`, or a script or a template that writes code. [`made.blood`](../core/dead/made.blood) keeps a pattern, and what fits it is `low`. A name that a template declares is `medium`, since its next run can bring it back. | `doubts`, `reading` |
| A protocol asks for that name | A type can get a protocol of iOS or of a library in more ways than a scan can follow. So the name alone is enough (`who_asks`). `private` members are exempt. | `reading` |
| Its type is a kind of something that is not here | In `class Pane: KitPane` without Kit, `KitPane` can ask for any member that is not `private`. | `reading` |
| A macro of Swift can use it | What a macro writes is in no file. [`signs.blood`](../core/dead/signs.blood) works out what it can see and which names it can make. | `build`, or `missing` for a macro that is not here |
| Code outside of the project can use it | It is `public` in a package or framework that others get, or the repository is a submodule. | `reading` |
| iOS has the same name | A type in the SDK, or a method that no header declares ([`private.blood`](../core/dead/private.blood)). | `reading` |
| A comment or a file speaks for it | `Needed for the old server` above it ([which code a comment is about](#which-code-a-comment-is-about)), its name in a file of an unknown kind, or a link to it in the documentation. A name in a `README.md` counts only for what goes by its name. That is `medium` anyway, and is not `clear` then. | `reading` |
| A saved file can have one | It conforms to `NSCoding`, and a version of the app may have saved an object. | `name` |
| The linker has other code only because of it | A static library is linked file by file, and a category needs a named neighbor. | `reading` |
| Only a preview shows it, or only tests use it | Somebody may still work on it, and tests have to go first. | `later`, `tests` |

Rarer reasons, such as operators, series of numbers and plug-in bundles, are in `judge_alone` and `find_once`.

`clear` is true when nothing in the project speaks for an entry and nobody had to answer anything. When it is still `medium`, one question is left. `name`: does a server, a saved file or a library say its name? `build`: does its file compile without it? That is for what is `static` in C, since a macro can say its name in ways that this scan does not read. `later`: does somebody keep the file that no target compiles?

Two more words are `needs`, when only an entry that has to go along is uncertain, and `answers`, when a person has answered every doubt.

The word comes from the sentence: `waits_for` in `find.blood` compares the text of `check` with constants such as `SAVED_ONE`, `WORKED_ON`, `FETCH_IT` and `A_BUILD_SAYS`. A reason whose sentence has none of them waits for `reading`. So test both for a new reason.

### Which code a comment is about

`PLEAS` in `find.blood` has the phrases with which people ask for code to stay, and `BANS` those that forbid to take it out. `note_on` says which code such a comment is about:

| Where it stands | What it speaks for |
| :--- | :--- |
| In the lines of a declaration or above it, also with empty lines or an `#if` between the two | That one |
| Right above several that follow each other | All of them, up to an empty line, a comment of their own, or the end of the branch of an `#if` that the list begins in. Documentation is about the first one alone, and so is what says `this method` or names only that one. A name of one word counts when it is written as code, `close()`. Each extension needs a comment of its own |
| In a heading, `// MARK:`, `#pragma mark` or one that somebody has drawn, or right above or below one | All up to the next heading of its level or a higher one, or to the end of the type or the branch around it. Right above a declaration, a comment is about that, also below a heading. One that stands alone there, with empty lines around it, counts only when it is a ban |
| Above an `#if`, or behind it on its line | All up to the `#endif`. At an `#else`, all in that branch |
| Above an extension, or behind the bracket that opens an extension or a type | All that is in it |
| Anywhere in a type or outside of all, with `these`, `below` or `following` in it, but not in documentation in `/** */` | All below it there. With `the texts above are needed by the server` or `do not remove the texts above`, all above it, but not with `on iOS 17 and above` or `see the note above` |
| Above everything else in a file | The whole file. An `#if` can come first when it is around all of the file and has no other branch. Below that, and below a header in `/* */` whose lines have no star in front, a heading, documentation and what stands right above some code are about that code. In `/* */`, most files say what they are: `RemindersView.swift`, `Used by the list`, `Manages the keys required by the kiosk`. What `PLEAS` has counts there only when it is about the file, `This header is needed by the kiosk`, or begins its sentence, `Needed by the kiosk` (`speaks_for`). Compatibility counts wherever a line has it, here and in a heading: `Legacy macros for backwards compatibility`. In a license in `/* */`, only a ban counts, and none about its notice or header. In lines with `//`, that goes only for those with a word of law in them, so `// This notice may not be removed` counts |

The more a comment is about, the less it says about each of them (`asks`):

- `Used by the table view` above an extension or in a heading only says what stands there. The same goes for headings such as `Reminders`, `Debugger` and `Save for later` (`TELLING`), unless they say why something is there: `For the debugger`. So it is when a phrase stands in the middle, `Constants required by the picker`, and not behind a name, `Tickets (needed by the kiosk)`. Such a heading counts for the next declaration alone, and for none in an extension that it stands above.
- What is said above a type in use, or above everything that stands below, `these texts`, reaches the members of a type only when it forbids to take out code: `Do not remove`, `Do not remove or rename cases`, and not `Do not remove the view yourself` or `Default rows should not be removed`. A comment that stands alone below a heading, or in the middle of a file that no target compiles, counts only then as well.
- `The banner should be removed when it is old` can be about a banner or about the code for it. Right above a declaration it counts. Anywhere else, only a `TODO`, `this` alone or a word for code says enough: `this can be removed when …`, `these functions can be deleted when …`, and not `these rows can be deleted when …` (`is_about_code`).
- `These` has to be what the comment asks for. `Remove these once the kiosk is gone` is about all below it, and `Remove this once nobody needs these` about the next declaration (`is_about_them`). What `PLEAS` has counts in lines with `//` wherever `these` stands.
- For a list and in a heading, a phrase counts only in whole words. `Required for the kiosk` asks for something, and `Required formats` does not (`has_phrase`).
- A mark for a tool, such as `littmann:keep`, is about the next declaration, and above the imports about the whole file.

A comment only takes certainty away: which lines a removal cuts out does not depend on it.

A phrase has to ask for something. `Can be removed when the kiosk is gone` does, and so does `Once the kiosk is gone, this can be removed`. `The banner is removed when somebody taps it` says what the code does (`can_go_later`), and `Users can't delete these rows` is about users (`forbids`). `Themes that cannot be deleted` counts right above a declaration, above an extension and at the top of a file, as it always did, and not in a heading or for a list. Before you add one, look at how the comments of real projects use it: `not to be removed` looks like a ban, and nearly always stands in the license of OpenSSL.

### What keeps code

`// littmann:keep` or `// periphery:ignore` above a declaration makes it a root. So do SwiftLint's `unused_declaration` when it is disabled there, and a name under `keep` in `.littmann-dead-code.json` (`kept_in` and `wanted_ones` in `graph.blood`). All that it uses stays with it.

A source that a tool writes is in use as a whole, since the next run can write something else (`closed_by` in `graph.blood`). Its first lines, its name or a script say so. Nobody knows where a script begins, or what each of its variables is, so of a path that it writes, only the end has to be that of the source: `../App/Keys.swift`, `$ROOT/App/Keys.swift` and `ios/App/Keys.swift` all mean `App/Keys.swift`, and `$OUT/Keys.swift` does when no other source is called like that (`written_from_elsewhere`). When a path that begins elsewhere only reads or changes the source, as in `sed -i … ../App/Keys.swift`, the script needs no more than the file, and a patch leaves that there with nothing in it (`why_it_stays`). Whether a command writes is a guess from its words (`WRITES`), so `swiftlint lint --output r.txt ../App/Keys.swift` counts as one that does. With its path from the root of the project, a script keeps all of a source, whatever it does.

## Code that is not here

A scan can only find a use that it can read. When a source is missing, everything that only this source uses looks dead.

So a missing source is a doubt (`missing_source`) that holds back a whole target. Nobody knows what the source says, and it can say every name that it sees: everything in its targets, and whatever is `public` or `package` in the modules that these are built on. A lost name can also be declared in a module that its file imports, so those modules are held back too. In all of these, only what is private to one file stays certain (`can_see` in `find.blood`).

A missing library (`missing_library`) holds back less. It does not know the app, so it can only ask for what has a name at run time, and for members that its own types and protocols ask for.

Images and files depend on this scan too: `heed_lost_code` takes the `high` from all of them when it misses something ([Is the folder the whole project?](findings.md#is-the-folder-the-whole-project)). So a change to these signs also changes what can go to the Trash.

| Sign that a source is missing | Example | Where |
| :--- | :--- | :--- |
| The project names it | A listed file, the folder of a target, a bridging header, a submodule that nobody has fetched | `missing_sources` in [`core/engine/absent.blood`](../core/engine/absent.blood) |
| It is here, and nobody can read it | Encrypted by git-crypt, or a pointer of Git LFS | `locked_by` in `graph.blood` |
| A script or a build phase writes it | `> App/Routes.swift`, in a folder that a target takes whole | `yet_to_be_written` in `absent.blood`, [`core/engine/scripts.blood`](../core/engine/scripts.blood) |
| Git ignores it, and the project speaks of it | A line in `.gitignore`, and the name in a script, a template or a `README.md` | `ignored_and_gone` in `absent.blood` |
| The code says a name that nobody declares | `Routes()`, `track("home")`, `Order(legacy: 3)`, `UIColor.brand`, `[LGVault open]` | [`strangers.blood`](../core/dead/strangers.blood), [`bare.blood`](../core/dead/bare.blood), [`members.blood`](../core/dead/members.blood), [`strangers_objc.blood`](../core/dead/strangers_objc.blood) |
| A type lacks what it owes to a protocol | `struct Shop: Tracking` without a `track` | [`duties.blood`](../core/dead/duties.blood) |
| Only a header is here | An `@interface` without its `@implementation` | [`unlinked.blood`](../core/dead/unlinked.blood) |
| Nothing starts the app | No `@main` and no function `main` | [`starts.blood`](../core/dead/starts.blood) |

A line in a `.gitignore` proves nothing by itself, since such lines often outlive what they are about. A lost name needs no other sign: a project that builds declares every name that its code says.

What counts as declared is what the source can see ([`sight.blood`](../core/dead/sight.blood)): its own target, the modules that it imports, and what those hand on. A `Banner` of the Mac app is no declaration for the iOS app. [`builds.blood`](../core/dead/builds.blood) asks this for each target and each build by itself.

A false alarm takes away all certain entries of a target. So in doubt a name counts as declared, and a place where something can be declared counts as a declaration ([`uses.blood`](../core/dead/uses.blood), `names_in_c` in `strangers_objc.blood`). So `complete: true` only says that nothing is known to be missing. Four gaps are known:

- A lost source that only adds members goes unnoticed when another type has members with these names.
- So does one that only an interface file or a test names.
- As soon as the code imports a library that is not here, nobody asks for functions, values, labels and members of iOS types, since the library could have them (`lacks_libraries` in [`members.blood`](../core/dead/members.blood), `targets_lacking` in [`duties.blood`](../core/dead/duties.blood)).
- A member that only some builds declare counts as declared for all of them. A question about that was measured and left out: in 45 public projects, only 99 of 22,235 members behind conditions are split over files.

Nothing is `high` without an Xcode project or a package that says what the app is made of, or when a part of the project could not be read (`dead_input` in `core/engine/dead_code.blood`).

## Conditions and builds

Code behind an `#if` raises two questions. Does it use something? Every branch counts, also one that no build has. Does it need a declaration that is not here? That depends on the build.

`setups_of` in [`flags.blood`](../core/dead/flags.blood) works out every build that has the file: each configuration of each target, for a device and for the simulator, for each system that the target is built for, and for each processor and SDK version that a setting tells apart. A branch needs its declarations as soon as one of these builds has it.

Each build is looked at by itself. A scan of the Release build alone would not notice the loss of a class that only Debug needs. A scan of all builds as one would report code as lost that stands behind two flags which are never set together.

A condition holds, fails, or is unknown ([`conditions.blood`](../core/parsers/conditions.blood)). Only a branch that fails in every build is left out. In C, a macro can stand for a number that is not known exactly, so [`conditions_c.blood`](../core/parsers/conditions_c.blood) calculates with a lowest and a highest value. Which macros a source has depends on the headers that it gets ([`reach.blood`](../core/dead/reach.blood)).

Build settings are read the way Xcode reads them, with `$(inherited)`, conditions such as `[sdk=iphoneos*]`, and variables inside of names ([`variants.blood`](../core/parsers/variants.blood)). A value that only a build knows becomes `UNKNOWN`. It never counts as empty, which would mean that a flag is not set. A flag can also come from a CI job, a `Fastfile` or a script that passes on what it is given (`hear_of_flags` in `flags.blood`, [`handed.blood`](../core/dead/handed.blood)), and can be set or not.

## Between Swift and Objective-C

A declaration has other names in the other language. Swift shortens the names of Objective-C by rules that depend on types. [`names.blood`](../core/dead/names.blood) gives all names that can come of this, and each counts. In the other direction, `objc_names` in `graph.blood` turns `show(user:)` into `showWithUser`. Names that the code gives itself count too: `@objc(LGBanner)`, `NS_SWIFT_NAME`, and the notes of a framework.

A declaration can be needed although nothing uses it, because another file compiles only with it:

- `[cell showOrder:order]` on an `id` needs some declaration of `showOrder:` in sight. When the only one is in a dead class, [`lent.blood`](../core/dead/lent.blood) holds that class back.
- Swift can have a short name for a method only because of another declaration beside it (`named_by_others` in `lent.blood`).
- Xcode writes a header for the Swift code of a target, `Shop-Swift.h`. One Swift class with a superclass from Objective-C makes it import the whole bridging header, and every source that imports `Shop-Swift.h` gets all of that. [`swift_header.blood`](../core/dead/swift_header.blood) works out which lines the header would lose. It is enough that a source of Objective-C imports the header.

Such an entry is not `removable`: no patch takes it out.

## Taking code out

Nothing goes that nobody asked for. Each entry lists the dead code that would not compile without it (`needs`). `Found.plan` in [`plan.blood`](../core/dead/plan.blood) leaves an entry alone when one of these was not named, and `left_out` says which. Two things go unasked, and `along` reports them: a `static` function or variable of C that only removed code used, because compilers warn about an unused one, and a preview of what goes.

Each file that changes has one edit:

- **Lines.** [`cut.blood`](../core/dead/cut.blood) removes whole lines, with the comments above that are about the declaration. When something else is on one of these lines, the entry stays.
- **Extensions.** An empty extension or category goes too, unless it gives the type a protocol (`collapse`).
- **Imports.** The `#import` of a header that goes is replaced with what that header brought along and the file gets from nowhere else ([`carry.blood`](../core/dead/carry.blood)).
- **Files.** A file goes when nothing is left in it and nobody can notice (`files_that_go`). The last Swift source of a target stays, empty, and so does the only source that imports a framework. `emptied` lists these files.
- **The Xcode project.** It loses its references to files that go ([`pbxproj_cut.blood`](../core/parsers/pbxproj_cut.blood)). When only Xcode should change it, the file stays without its content (`bury_these` in `core/engine/dead_code.blood`).

Each file is checked twice. Before the cut, `edit_of` reads it again and compares it with what the scan saw, since somebody may have typed in between. After the cut, all words that should stay have to be there in the same order (`is_rest`), and every other declaration has to have the same text, name, parent and attributes (`declares_rest`). A file that fails stays as it is, with every entry in it, and with every entry that can only go together with one of those.

[`patch.blood`](../core/dead/patch.blood) writes the edits for `git apply`, and `PATH.json` beside the patch has the names, lines and hashes for a later check. `littmann` changes no source itself. The Mac app does so on a click ([`apps/mac/bury.blood`](../apps/mac/bury.blood)). It scans the project again, takes an entry only when that is still dead and as certain as before, and changes all files or none. [mac-app.md](mac-app.md) has the way back.

## Proving a removal

Two tools check a removal, since a scan of text is no proof.

`littmann dead-code PROJECT --verify PATH.json` compares the hash of every file, and looks for the removed names in the project ([`verify.blood`](../core/dead/verify.blood)). With `--artifact`, it also reads the symbols of a built `.app` or `.xcarchive`, each name together with the type and the module around it. A name that is still there is a leftover, and the check fails. A name about which the app says nothing is in `unseen_names`, which is no failure: the symbols were stripped, or iOS has the same name. Whatever the scan cannot tell about belongs there, because `prove.py` stops at each leftover.

[`prove.py`](../skills/littmann/scripts/prove.py) works in a copy of the repository, and builds the app before and after the patch. An error or a new warning puts back the entry that caused it, and the rest is built again. The script also asks the index that the compiler writes ([`witness.c`](../skills/littmann/scripts/witness.c)): whether anything that stays refers to what goes, and whether every name that stays still means the same declaration. Then it compares the built apps, and runs the tests when you name a device. It changes the project itself only with `--apply`.

No build shows what is found by its name while the app runs, so such code is never `high`.

## Files of `core/dead`

| File | What it does |
| :--- | :--- |
| [`find.blood`](../core/dead/find.blood) | The scan from beginning to end, verdicts, `waits_for`, doubts |
| [`graph.blood`](../core/dead/graph.blood) | Roles of files, nodes, roots, and who says what |
| [`mark.blood`](../core/dead/mark.blood) | What is in use, and which dead code refers to which |
| [`about.blood`](../core/dead/about.blood) | Answers for `--about` and `--baseline` |
| [`said.blood`](../core/dead/said.blood) | What somebody means who gives a name |
| [`names.blood`](../core/dead/names.blood) | Names of Objective-C in Swift, and names behind a key |
| [`made.blood`](../core/dead/made.blood) | Names that settings, macros and scripts put together |
| [`fits.blood`](../core/dead/fits.blood) | Which of many patterns with `*` a name can be |
| [`signs.blood`](../core/dead/signs.blood) | Macros of Swift |
| [`foreign.blood`](../core/dead/foreign.blood) | Pods, packages and frameworks, here or missing |
| [`system.blood`](../core/dead/system.blood) | Looks names up in the SDK |
| [`lists.blood`](../core/dead/lists.blood) | Types of iOS whose heirs nobody looks for |
| [`private.blood`](../core/dead/private.blood) | Methods that iOS has and no header declares |
| [`private_table.blood`](../core/dead/private_table.blood), [`private_table.py`](../core/dead/private_table.py) | Their table, and the script that writes it |
| [`around.blood`](../core/dead/around.blood) | Scripts that compile sources, static libraries |
| [`lent.blood`](../core/dead/lent.blood) | Calls that compile only because of dead code |
| [`swift_header.blood`](../core/dead/swift_header.blood) | Lines of `*-Swift.h` that dead code brings |
| [`strangers.blood`](../core/dead/strangers.blood) | Types that nobody declares, doubts about lost names |
| [`bare.blood`](../core/dead/bare.blood) | Functions and values that nobody declares |
| [`members.blood`](../core/dead/members.blood) | Members, labels and operators that nobody declares |
| [`duties.blood`](../core/dead/duties.blood) | What a type owes to its protocols |
| [`strangers_objc.blood`](../core/dead/strangers_objc.blood) | What Objective-C takes from Swift and nobody declares |
| [`uses.blood`](../core/dead/uses.blood) | Which members, functions and values a Swift source says |
| [`sight.blood`](../core/dead/sight.blood) | What a Swift source can see |
| [`builds.blood`](../core/dead/builds.blood) | Whether each target and each build has a declaration |
| [`unlinked.blood`](../core/dead/unlinked.blood) | Code of which only the header is here |
| [`starts.blood`](../core/dead/starts.blood) | Programs that nothing starts, classes in property lists |
| [`flags.blood`](../core/dead/flags.blood) | Flags and macros of each build |
| [`handed.blood`](../core/dead/handed.blood) | Flags that a script passes on without naming them |
| [`reach.blood`](../core/dead/reach.blood) | Which headers a source in C gets |
| [`modules.blood`](../core/dead/modules.blood) | Names of modules, headers that something writes |
| [`plan.blood`](../core/dead/plan.blood) | All edits of a removal |
| [`cut.blood`](../core/dead/cut.blood) | Which lines go, and the checks of what is left |
| [`carry.blood`](../core/dead/carry.blood) | What a header brings to whoever imports it |
| [`patch.blood`](../core/dead/patch.blood) | Edits as a patch for `git apply` |
| [`verify.blood`](../core/dead/verify.blood) | Whether removed code is gone |
| [`package.blood`](../core/dead/package.blood) | The manifest: `dead` depends on `ir` and `parsers` |

`core/engine/dead_code.blood` gathers what the scan has to know, reads the decisions of people, and edits Xcode projects.

## Changing it safely

### Tests

A test has code in use that looks unused, and beside it something dead. A change needs both: the first guards the promise, and the second shows that the scan still finds something.

```blood
assert dead_swift("func live() {}\nfunc ping() { pong() }\nfunc pong() { ping() }\n")? == "clear ping(); clear pong()"
```

`dead_swift` in [`dead_code_tests.blood`](../core/engine/dead_code_tests.blood) puts the code beside an app that calls `live()`, and lists what is dead, with `clear` for every entry that nothing in the project speaks for. The SDK of these tests is small (`small_sdk`). When neither the test nor this SDK declares a name, a source is missing, and only `private` code can still be `clear`.

A source of Objective-C is only asked for all that it takes from Swift when it has `#import "A-Swift.h"`. Without that line, only classes that it sends a message to count, and a test that nothing is missed proves nothing.

| Tests | What belongs there |
| :--- | :--- |
| [`dead_code_traps_tests.blood`](../core/engine/dead_code_traps_tests.blood) | Something in use that looks unused |
| [`dead_code_names_tests.blood`](../core/engine/dead_code_names_tests.blood) | What may be `high`, and names in the other language |
| [`dead_code_kinds_tests.blood`](../core/engine/dead_code_kinds_tests.blood), [`dead_code_family_tests.blood`](../core/engine/dead_code_family_tests.blood) | How types hang together |
| [`dead_code_keys_tests.blood`](../core/engine/dead_code_keys_tests.blood) | Lookups by a name or a key, and answers to doubts |
| [`dead_code_swift_tests.blood`](../core/engine/dead_code_swift_tests.blood), [`dead_code_objc_tests.blood`](../core/engine/dead_code_objc_tests.blood) | Uses that say another name than the declared one, macros |
| [`dead_code_scope_tests.blood`](../core/engine/dead_code_scope_tests.blood), [`dead_code_seen_tests.blood`](../core/engine/dead_code_seen_tests.blood) | What a name can mean, conditions, what a source can see |
| [`dead_code_absent_tests.blood`](../core/engine/dead_code_absent_tests.blood), [`dead_code_beside_tests.blood`](../core/engine/dead_code_beside_tests.blood) | What is not here, and what lies around the project |
| [`dead_code_along_tests.blood`](../core/engine/dead_code_along_tests.blood) | What goes along, and what stays |
| [`dead_code_fuzz_tests.blood`](../core/engine/dead_code_fuzz_tests.blood), [`fuzz_tests.blood`](../core/dead/fuzz_tests.blood) | Projects and sources put together by chance ([fuzzing](testing.md)) |
| [`cut_tests.blood`](../core/dead/cut_tests.blood), [`verify_tests.blood`](../core/dead/verify_tests.blood) | Lines and comments that go, symbols of a built app |
| [`strangers_tests.blood`](../core/dead/strangers_tests.blood), [`strangers_objc_tests.blood`](../core/dead/strangers_objc_tests.blood) | Which names a source takes, and which it declares |
| [`many_tests.blood`](../core/dead/many_tests.blood) | Files with thousands of the same thing |
| [`signs_tests.blood`](../core/dead/signs_tests.blood), [`handed_tests.blood`](../core/dead/handed_tests.blood), [`fits_tests.blood`](../core/dead/fits_tests.blood), [`private_tests.blood`](../core/dead/private_tests.blood) | The file of the same name |

`blood test core/dead` runs the tests of this package, and `blood test core/engine/dead_code_tests.blood` one file of the others.

### Referees

The judges in [`tests/judge`](../tests/judge) are scripts that ask Apple's compilers and compare the answers with those of Littmann. [testing.md](testing.md) says how to run them.

| After a change to | Run |
| :--- | :--- |
| How Swift is split into words and declarations | [`layout.py`](../tests/judge/layout.py) |
| Conditions | [`conditions.py`](../tests/judge/conditions.py) |
| Macros and flags in C, and which headers a source gets | [`headers.py`](../tests/judge/headers.py) |
| How build settings are read | [`variants_tests.blood`](../core/parsers/variants_tests.blood), whose cases are from `xcodebuild -showBuildSettings`, but for `[arch=…]` and `[variant=…]`, which it ignores |
| Macros of Swift | [`macros.py`](../tests/judge/macros.py) |
| Names that a protocol asks for | [`asked.py`](../tests/judge/asked.py) |
| What counts as declared in Swift | [`names.py`](../tests/judge/names.py), [`closed.py`](../tests/judge/closed.py) |
| What counts as declared in Objective-C | [`names_objc.py`](../tests/judge/names_objc.py) |
| The generated header | [`swift_header.py`](../tests/judge/swift_header.py) |
| `needs`, the plan and the cuts | [`judge.py`](../tests/judge/judge.py) |
| What a built app still has ([`verify.blood`](../core/dead/verify.blood)) | No script. Build a public app with Xcode before a patch and after it, in Debug and in Release, and run `--verify PATH.json --artifact` on each. What `nm` finds in the first has to be in `leftovers` or `unseen_names`, and the second may have no leftover |

### Measure a change on real projects

Before you keep a change, run the program without it and with it on public projects that are `complete`, and compare the lists.

- Read every new `high` entry by hand, and look for whoever could use it.
- Find the reason for every entry that has lost its `high`.
- A `complete` project has to stay so. A new question there is a false alarm until you have found the missing source.
- When a new analysis frees few entries, leave it out. The gain is small, and the risk stays.

### Limits against hostile input

Anybody may have written the code that is read. A search over all types, names or builds needs an end, and the answer there has to be "unknown". Measure a limit on the largest real projects before you set it.

| Constant | What it limits | What happens there |
| :--- | :--- | :--- |
| `MANY_ALONG` in `find.blood` | 1,000 entries that have to go together | `medium`, and not `removable` |
| `MANY_NAMESAKES` in `mark.blood` | 1,000 dead declarations with one name that dead code says | `medium`, and not `removable` |
| `MANY_KINDS` in `find.blood` | 1,000 types above a type | Such a type can be asked for anything |
| `MOST_NAMES` in `names.blood` | 1,000 names of one method in Swift | The method stays in use |
| `MOST_WAYS` in `flags.blood` | 64 different builds of one file | Every flag is open |
| `MOST_ASKED`, `MOST_READ_AGAIN` in `builds.blood` | The work on names and builds | A doubt holds back every target |
| `MAX_SOURCE_BYTES` in `graph.blood` | 256 MB for one source | Nothing is `high` |
| `MAX_ASIDE`, `MAX_ASIDE_FOLDERS` in `core/engine/absent.blood` | 20,000 sources and 50,000 folders in one that the walk leaves out | Nothing is `high`, and a doubt names the folder |
| `MAX_HIDDEN` in `core/engine/dead_code.blood` | 50,000 files in a hidden folder with scripts, such as `.ci` | The same |

Three limits do not follow this rule. In a hidden folder with more than 2,000 files, and in an ignored `build` with more than 200, only files that somebody runs are read, since the others are what a tool left there (`MANY_HIDDEN` and `MANY_BUILD_SCRIPTS` in `core/engine/dead_code.blood`). The report still says `complete`. `MAX_STEPS` in `lent.blood` ends the search for calls that need dead code. What it misses shows as a compiler error after the removal.

Read a file once for all that is asked about it, as `know` in `constants.blood` does.
