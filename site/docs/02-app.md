---
name: The app
title: The *app.*
about: The seven tabs of Littmann for Mac, apps from the App Store, its search, its sidebars and its keys.
lead: Seven tabs for one build. What is in it, what changed, how it got there, what the linker put in, which code nothing uses, and what runs at the start.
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

A build stays in the history when its archive is gone. For versions that you never had here, look in the [App Store](#store).

## Binaries and symbols {#binaries}

**Binaries** has a line for every slice of every binary: its size, its code, its link data, and how many local symbols it was shipped with.

**Symbols** lists every function and constant from the linker map, which can be a million. Sort them by size, name or module, and search in names, modules and object files.

## Code {#code}

**Code** lists the Swift and Objective-C code of the project that nothing uses, with the reason and the lines of each piece. It needs the [project folder](/docs/#project), and opens with that alone too: choose the folder like an app, or drop it on the window.

Nothing goes that you have not ticked, but for two things that go along with it: an Xcode preview that shows it, and a `static` function of C that nothing else uses. Littmann names them once they are gone. **Remove code** takes it out of the files. **Undo** in the message, and after that **Put back** above the list or <kbd>⌘Z</kbd>, brings it back, until you refresh, add a file or open something else. Build the app and run its tests before you commit. [How sure is it, and what to watch out for?](/docs/dead-code/)

## Launch {#launch}

**Launch** says what runs until somebody can use the app: how many functions, of which modules and teams, what of it is new since the version before, and what runs before `main`. For that it takes a recording.

- **Record launch** starts a build for the simulator three times and writes down what runs. When Xcode has none, or only one of an earlier version, **Build and record** has it make one, with the command in sight before you click.
- **Show simulator** opens the simulator that is chosen. Sign in there before you record, if people use the app signed in. A simulator that does not have it yet has it after the first recording. When iOS asks something while the app is recorded, that button is red: answer it there, and the recording goes on.
- **Launched**, **Active** and **End** above the pages say until when it counts.
- Each square is a page of code, the 16 KB that iOS reads at once. Red is read and could go with an [order file](/docs/launch/#order-file), blue stays, and gray is not read.
- **New** beside the pages lists the source files that something new comes from, the one with the most first. Click a file to see which of its functions are new, in the order in which they run. A file with **whole module** below its name is all of a Swift package, because Xcode makes one object file of it.
- **Save order file** writes the file for the linker, and says which setting takes it. With the next build, the tab says whether the linker has followed it. An archive without linker maps cannot show that, and the next build for the simulator does: **Record again**, and then **Build and record**.

**Your archive needs no linker maps for this.** When they are [missing](/docs/launch/#linkmaps), the tab shows the pages of the build for the simulator, which has all of its own, and says so. **Add LinkMap** beside that sentence takes those of the archive, and then the pages are those that people download. If some are still missing after that, the tab names them.

Littmann keeps the last 50 recordings and the last one of each version, and compares a new one with that of the version before. While the tab is open, the left sidebar has the recording that it shows, with **Show** for the Finder. Below that is the order file that you saved before this build was made. The × beside it has Littmann forget it, and the file itself stays. When you open another app in the middle of a recording, the recording stops, and a message says so. [How it works, and what it cannot see](/docs/launch/)

## The App Store {#store}

How large are other apps, and how large was yours a year ago? **App Store** on the start screen and in the menu **File** has the answer. Type a name, or paste a link from the App Store. Each app is listed with the size that the App Store shows, and that takes no account.

To look inside, click **Get and analyze**. Littmann downloads the app, and opens it like any other build. Meanwhile you see how many percent are here, also at the top of the window when you go on with something else. Then the app does not open by itself, and a message offers it when it is here.

The first time, two things are missing, and buttons in the same place get them:

1. **[ipatool](https://github.com/majd/ipatool)**, a free, open source program that talks to the App Store. One click has [Homebrew](https://brew.sh/) install it.
2. **Your Apple Account.** The password goes to ipatool, which signs in at Apple and keeps it in your keychain. Littmann never stores it. [Who gets to see what](/docs/privacy/#network)

What else is there:

- **Get and compare** puts the version that people have now beside the build that you have open, on the tab [Changes](#changes). It is there when both are the same app. **App Store** on that tab looks yours up.
- **List versions** shows what was in the App Store before, of any app that your account has. Get a few of them, and the tab [History](#history) shows how the app has grown.
- **Purchased** lists the apps that your account has.

Get as many as you like. They come one after the other. **Cancel** stops one, and so does quitting, and what was there of it is gone. When you are in another app, macOS tells you that a download is done.

An app that your account does not have is added to it only when you say yes, as with the button in the App Store, and only a free one. With that yes, ipatool also accepts new terms of the App Store for you, if there are any. To read them first, get any free app in the App Store itself, which shows them. What costs something has to be bought there first.

**Country** is the one whose App Store is searched. Downloads come from that of your account, so an app of another country may not come. What is downloaded stays on your Mac until you delete it. **Show in Finder** at the bottom leads to the files.

**Sign out** is at the top right, while nothing is being downloaded.

Apple encrypts the code of these apps. [What that means for their sizes](/docs/trouble/#store)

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
| <kbd>⌘1</kbd> to <kbd>⌘7</kbd> | Map, Changes, History, Binaries, Symbols, Code, Launch |
| <kbd>⌘O</kbd> | Open an app |
| <kbd>⇧⌘O</kbd> | Look in the App Store |
| <kbd>⌘R</kbd> | Analyze the same files again |
| <kbd>⌘F</kbd> | Find a file, a module or an image; on the tabs Symbols and Code, a symbol or a piece of code; in the App Store, an app |
| <kbd>esc</kbd> | Out of a folder, a search, a finding or the App Store; while an app is analyzed, stop that; on the tab Launch, stop a recording |
| <kbd>↑</kbd> <kbd>↓</kbd> | The next finding, change, build, piece of code, simulator or app in the App Store |
| <kbd>←</kbd> <kbd>→</kbd> | In the History, the build before or after; on the tab Launch, until when it counts |
| <kbd>⌘S</kbd> | On the tab Launch, save the order file |
| <kbd>space</kbd> | On the tab Code, tick what is on the right |
| <kbd>⌘⌫</kbd> | On the map, move what the finding is about to the Trash |
| <kbd>⌘Z</kbd> | Take that back; on the tab Code, put back the code that went last |
| <kbd>⌃⌘S</kbd> <kbd>⌃⌘I</kbd> | Hide or show the left and the right sidebar |
