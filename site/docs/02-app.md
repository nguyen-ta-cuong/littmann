---
name: The app
title: The *app.*
about: The six tabs of Littmann for Mac, its search, its sidebars and its keys.
lead: Six tabs for one build. What is in it, what changed, how it got there, what the linker put in, and which code nothing uses.
---
## Map {#map}

The map shows everything in the app, as large as it is. A binary is divided into modules when there is a linker map, and an asset catalog into its images.

- With an [owners file](/docs/inputs/#owners), **Category** and **Owner** on the left color the map by kind, or by the team that owns a part. The three teams that own the most have a color each, and all others are gray.
- Click a line below them to bring out one category or one owner.
- **Installed** and **Download** at the top switch between the two [sizes](/docs/sizes/). Only an `.ipa` has a download size.
- **In this folder** on the right lists what the map shows, as a table.

## Findings {#findings}

The list on the right has the largest finding first. Cut it down to copies, unused files, images or build problems with the words above it. Click a finding, and its red cells light up on the map while everything else steps back. A ring instead of a cell is a finding without a size, or one about something that is in the project and **not in this build**. It does not count in “can go”.

Below it stand what to do and where. When a finding adds up several files, the largest is first, and each one has its size. A click on a path leads to the file in the Finder. **Copy agent query** copies a command that measures the app and prints this finding, with all of its paths. [How sure is a finding?](/docs/findings/#confidence)

## To the Trash {#trash}

A finding about an image or a file that nothing uses has the button **Move to Trash**. Littmann reads the project once more, and what still holds goes to the Trash of your Mac. When the Xcode project has the file by its name, those lines go too, as if you had deleted it in Xcode.

- Where Littmann is certain, that is the red button. Under **Unused** above the list, **Move all to Trash** takes all of the certain ones at once.
- Where it says **check first**, look for what the text describes, or give it to your agent. The button is there for when you know, but not while a part of the project is missing, which a note says, and not for a file in a repository beside the project.
- Where it is in doubt, there is no such button.

The build on screen still has the file, but it no longer counts in “can go”, and the left sidebar says how much smaller the next build is.

**Undo** beside the message and <kbd>⌘Z</kbd> bring back what went together, and **Put back** on a finding brings back that one alone. The Xcode project gets its lines about the files back as well. When you have changed that project since, the files stay in the Trash, and Littmann says so. Once you have refreshed, added a file or opened something else, there is no way back from here. The files are still in the Trash, and Git has the rest.

## Changes {#changes}

Compare the app with another build of it. The tab lists the latest ones that this Mac knows and the last of each other release, and **Choose a build** takes any other. Two builds that you drop on the window together are compared right away.

What stayed the same is not on this map. The area of a part is what it gained or lost: red for more, blue for less. The list beside it can be cut down to what is new, grew, shrank or was removed.

Findings are compared as well. You see which are new, which got worse and which are fixed. With a snapshot from another version of Littmann they are not, because that has other rules, and a note says so. What you select here is selected on the map too.

## History {#history}

One step for each build, from the size of the one before to its own. Point at a step to see the build, and click it for three ways on:

- **See changes** opens it beside the build before it.
- **Compare** puts it beside the app on screen.
- **Open** opens it, and a comparison that is on stays on.

A build stays in the history when its archive is gone.

## Binaries and symbols {#binaries}

**Binaries** has a line for every slice of every binary: its size, its code, its link data, and how many local symbols it was shipped with.

**Symbols** lists every function and constant from the linker map, which can be a million. Sort them by size, name or module, and search in names, modules and object files.

## Code {#code}

**Code** lists the Swift and Objective-C code of the project that nothing uses, with the reason and the lines of each piece. It needs the [project folder](/docs/#project), and opens with that alone too: choose the folder like an app, or drop it on the window.

Nothing goes that you have not ticked, but for two things that go along with it: an Xcode preview that shows it, and a `static` function of C that nothing else uses. Littmann names them once they are gone. **Remove code** takes it out of the files. **Undo** in the message, and after that **Put back** above the list or <kbd>⌘Z</kbd>, brings it back, until you refresh, add a file or open something else. Build the app and run its tests before you commit. [How sure is it, and what to watch out for?](/docs/dead-code/)

## New archives {#archives}

While Littmann is open, it analyzes every archive that Xcode makes, and at the start the latest one of each app that it missed. It keeps a snapshot of each. Once you have said **Use** to a [linker map](/docs/#linkmap) of an app, its new archives are analyzed with theirs, so they can be compared by module after Xcode has written the next one over it.

When an archive grew by more than 1 MB and you are in another app, macOS tells you. It asks for your permission the first time. A click on the notification opens the archive beside the one before it.

It looks in the folder where Xcode puts archives by default. **Turn off** below the archives on the start screen, which is there when Littmann starts, ends all of that. With an app open, the same switch is on the tab **Changes**, below the builds to choose from.

## New versions {#updates}

Littmann can replace itself with its newest version. On the start screen it asks whether to look for one once a day, and it does not until you say yes. **Check for Updates** in the menu **Littmann** looks right away.

When there is one, **Update** is at the top of the window. A click on it says what is new, and **Update** below that brings it while you go on working. **Restart** starts it with the app that you have open. When you quit instead, the next start is the new version.

Only a version that is signed by the maker of yours and notarized by Apple gets that far. [What goes online for it](/docs/privacy/#network)

Some copies cannot replace themselves, and say why: one that still runs from the disk image, one in a folder that you may not change, and one that you built yourself.

## Keys {#keys}

| | |
| :--- | :--- |
| <kbd>⌘1</kbd> to <kbd>⌘6</kbd> | Map, Changes, History, Binaries, Symbols, Code |
| <kbd>⌘O</kbd> | Open an app |
| <kbd>⌘R</kbd> | Analyze the same files again |
| <kbd>⌘F</kbd> | Find a file, a module or an image; on the tabs Symbols and Code, a symbol or a piece of code |
| <kbd>esc</kbd> | Out of a folder, a search on the map or a finding; while an app is analyzed, stop that |
| <kbd>↑</kbd> <kbd>↓</kbd> | The next finding, change, build or piece of code |
| <kbd>←</kbd> <kbd>→</kbd> | In the History, the build before or after |
| <kbd>space</kbd> | On the tab Code, tick what is on the right |
| <kbd>⌘⌫</kbd> | On the map, move what the finding is about to the Trash |
| <kbd>⌘Z</kbd> | Take that back; on the tab Code, put back the code that went last |
| <kbd>⌃⌘S</kbd> <kbd>⌃⌘I</kbd> | Hide or show the left and the right sidebar |
