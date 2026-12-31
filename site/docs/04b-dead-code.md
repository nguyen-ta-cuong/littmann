---
name: Dead code
title: Dead *code.*
about: Find the Swift and Objective-C code of an iOS project that nothing uses, look at it, and take it out without breaking the app.
lead: Old projects are full of code that nobody needs and nobody dares to delete. Littmann lists it, says how sure it is, and takes out what you choose.
---
## What it finds {#finds}

Classes, structs, enums, protocols, functions, methods, computed, static and global properties, storyboards and nibs, and source files that no target compiles. In Swift and in Objective-C, and across the two: a method in a `.m` file counts as used when Swift calls it by its Swift name.

Never listed is what an object stores, such as a `@property`, and neither are the cases of an enum, initializers, and the constants, enums and macros in a header of C. That one of these is not in the list does not mean that something uses it.

It reads the sources and builds nothing. So it takes a few seconds, and works on a project that does not build today. It takes everything into account that can use code without naming it in code: storyboards, property lists, data models, build settings, scripts, selectors in strings, and what iOS calls by itself. For that it reads the headers of iOS in your Xcode, and your pods and packages. The app finds by itself the packages that Xcode has fetched. The command has to be told where they are: `--packages ~/Library/Developer/Xcode/DerivedData/MyApp-…/SourcePackages/checkouts`. When your project is one folder of a larger repository, everything else in there counts as used, so what another app takes from yours stays.

## How sure is it? {#confidence}

| In the app | On the command line | What it means |
| :--- | :--- | :--- |
| certain | `high` | Nothing leads to it, no name can, and nothing in the project speaks for it. It can go. |
| check first | `medium` | Something could use it that Littmann cannot follow. It says what, and what to look for. |
| doubtful | `low` | Code builds a name that this one fits, such as `"LG\(name)Cell"`. Leave it, unless you know every name that comes out. |

**Classes and Objective-C are never certain,** however dead they look. Whoever says their name while the app runs finds them: a server that says which screen comes next, a file that an old version saved, a library. No search of your project sees that. So Littmann looks for everybody in the project who says the name, and when there is nobody, it tells you which name is left to look for elsewhere, and where your own documentation has it. What it does call certain is Swift that only Swift can say: structs, enums, protocols, functions, computed properties and private classes.

On the command line, `clear` after `medium` marks the entries for which nothing in the project speaks, and about which nobody had to answer anything. What is left to find out about them is outside: whether a server, a saved file or a library knows the name.

These make code uncertain as well, and Littmann says where they are:

- **Somebody asks for a name that only the running app knows**, as in `NSClassFromString(name)`. Littmann knows the name when it stands there as a text, or as a constant that looks like one: `kLegacyName`, or `Names.legacy` with its type in front. It never guesses what a variable holds: then it could be any class.
- **Something is missing:** pods that were not installed, packages, a submodule, a source that a script writes, a file that git-crypt has locked. Littmann even notices a source that nothing mentions, such as one that nobody has committed, because the code, in Swift or in Objective-C, says a name that nobody declares, or because nothing starts the app. It asks that of each target and each build, so a file that only your widget or only the Release build lacks shows as well. Fetch it and look again.
- **A macro can use it.** What `@Screen struct Home` writes is in no file. One of your own can use whatever its file sees, in your other modules too, and so can one in a test. A build has the answer, and for a macro in a test one with the tests (**Product → Build For → Testing**).
- **A protocol of iOS or of a library asks for something of that name**, such as `makeBody`. A type can get a protocol in more ways than anybody can list, and then iOS uses what it asks for without a word in your code.
- **Another file compiles because of it.** In Objective-C, `[cell showOrder:order]` needs some class in sight that declares `showOrder:`, even one that nobody uses.
- **Others can use it,** because it is in a package or a framework that is not only for this app.
- **A comment asks for it,** such as “needed for the debugger”, “do not remove” or “remove once iOS 17 is gone”. Right above several declarations with no empty line between them, it is about all of them, but each extension needs a comment of its own. A heading such as `// MARK: - Do not remove` is about everything up to the next heading of its level, a comment above an `#if` about everything up to the `#endif`, one above an extension about all that is in it, and one above everything else in a file about the whole file. Above a type that is in use, only “do not remove” and the like are about its members as well.
- **Only tests use it.** Then the tests have to go first. Until then it has no box in the app, and no patch takes it out.

## In the app {#app}

Open an app with its [project](/docs/#project), or only the project folder, and go to the tab **Code**. What is certain comes first. Click an entry to see why it is dead, and all of its lines.

1. Tick what should go. The box above the list ticks everything certain. Under **Check first** you go one by one: read what there is to look for, look, and tick it. Whatever refers to an entry and is dead too is ticked with it.
2. Click **Remove code**. Littmann reads the project once more, takes the lines out, and moves files with nothing left in them to the Trash. The Xcode project loses its entries for these files. A file that something else looks for stays, with nothing in it. An Xcode preview goes with what it shows, and Littmann says so when it also showed something else.
3. Build the app and run its tests before you commit.

**Undo**, **Put back** and <kbd>⌘Z</kbd> bring it back, step by step, as long as you have not refreshed or opened something else. After that, files that went as a whole are still in the Trash, and only Git has the lines that were cut out of the others. So commit your own work before you remove code.

When somebody has changed one of these files since, all of that step stays out, also in the other files, and Littmann says so.

## With an agent or in the terminal {#command}

```bash
# What is dead?
littmann dead-code . --format markdown

# Is this one used, and by what?
littmann dead-code . --about LegacyBanner

# A patch that takes out what is certain, and says what has to stay and why. The project itself is not touched
littmann dead-code . --patch ../dead.patch

# Which places make the rest uncertain?
littmann dead-code . --doubts --format markdown
```

The report has the command that applies the patch, and names each file that declares nothing anymore and why it stays. A patch has to be written outside of the project. You can keep it in the repository later, like reports and your decisions: Littmann knows them again and never takes them for a use of what they name. [All options](/docs/cli/#dead-code)

An agent with the [skill](/docs/agents/) can do more. `prove.py` takes the code out of a copy of your repository and builds the app from nothing, before and after. It asks the index of the compiler whether anything refers to what went, and whether everything that stays still means the same: when the best of two functions with one name is gone, a call goes to the other one, and the app builds. It also compares the two apps, and runs your tests when you name a simulator:

```bash
~/.agents/skills/littmann/scripts/prove.py -- -scheme MyApp \
  -destination 'platform=iOS Simulator,name=iPhone 17'
```

What the compiler speaks for stays in, and the report says why. When a test fails, the verdict is `review`: the report names the test, and the patch still takes everything out. Run it again with `--keep` and the name of what the test needs.

## Doubts {#doubts}

A place that asks for a name that only the running app knows, or puts one together, is a doubt. One of them can make hundreds of classes uncertain. When you know what it asks for, say so once, and everything else is free of it:

```json .littmann-dead-code.json
{
  "settled": [
    { "doubt": "doubt:3f9a1c2e", "names": ["Legacy*Cell"], "because": "CellFactory.m only builds names of cells" }
  ],
  "keep": [
    { "name": "LegacyBridge", "because": "called by the web page" }
  ],
  "agreed": [
    { "name": "LegacyBanner", "because": "the server has not sent it since 5.2, says the shop team" }
  ]
}
```

The file lies at the root of the repository or in any folder of the project, and is reviewed like code. When it cannot be read, nothing is listed at all, so that nothing goes which somebody wanted to keep. When there is a slip in it, the command says near which line. An answer is yours, and not something that Littmann knows. So what it frees stays “check first”, says that somebody has answered, and goes only when you ask for it: with a tick in the app, by its name with `--also`, or all of it with `--take-settled`. That last one leaves alone what a server could name, such as a class, because your answer is about a place in the code. It belongs to that place wherever its line moves in the file. When the line changes, or the file gets another name, Littmann asks again.

Under `agreed` stands what may go although only people can know that, such as a class that no server names anymore. It stays “check first” as well, with your reason beside it, and `--take-agreed` takes it out. So a team can decide in a pull request, and [a job](/docs/ci/#remove) does the rest. When something uses it again, nothing goes, and Littmann says so. Write a name as you have it, such as `LGStore.oldTitle`, `LGStore.legacy()` for `+legacyStore`, or `App/OldView.xib`. When several things have it, Littmann says which, and nothing goes until the name is about one of them.

To keep a single thing, write `// littmann:keep` above it, or after it on the same line. What it is in stays as well. Above the imports, the comment is about the whole file, and in a file that no target compiles it keeps the file wherever it stands. A project that has used Periphery keeps its `// periphery:ignore`, and the files that its `.periphery.yml` leaves out.

## What nobody can see {#limits}

- **A green build is not a proof.** A class that is only found by its name can go, everything compiles, and the app crashes when it looks for it. That is why Littmann never calls a class certain unless it is private, and why you should run the tests and use the app before a release.
- **A name decides,** and not a type. Littmann cannot tell which of several things with one name is meant. So a `render()` that nobody calls is not listed while another `render()` is called, and a method of Objective-C counts as used as soon as iOS, a script or a workflow has its name. `--about` says who it is.
- **Code that is mentioned and never runs** looks used: the old side of a flag that is always on, a screen behind a button that nobody can reach, or one in a storyboard that nothing leads to anymore. Only the app in the hands of people could tell.
- **What a server asks for** is in no source. Keep such code with a comment or in the file above.
- **A source that nobody has committed** mostly shows, because the code says a name that nobody declares. One that only adds something to types of others, under names that are in use elsewhere too or that another build has, or that only says what kind of thing a type is, does not show. So look at a project that builds.

If something was certain and is needed all the same, that is a mistake in Littmann. Put it back, and keep it with a comment. Please [report it](https://github.com/nguyen-ta-cuong/littmann/issues/new?template=wrongly-unused.yml), with a few made-up lines that show it.

## In CI {#ci}

A job can fail a pull request that adds code which nothing uses, or takes away the last use of some. It builds nothing and takes seconds. Another one takes out what is certain once a week, proves it, and opens a pull request. [Both are ready to copy](/docs/ci/#dead-code)
