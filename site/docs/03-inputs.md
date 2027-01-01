---
name: What to give it
title: What to *give it.*
about: The files that Littmann reads, what each of them adds, and which ones it finds by itself.
lead: An app is enough. Each file that you add answers one more question.
---
## The files {#files}

| File | What it adds |
| :--- | :--- |
| An app: `.xcarchive`, `.ipa` or `.app` | The size of everything, copies, and problems of the build |
| The project folder | What nothing uses, which files to change, and build settings |
| A workspace | Where packages of the project are, when it lies in a folder above several repositories |
| Linker maps | Modules and symbols |
| `Package.resolved` | Which Swift package a module comes from, for `littmann query --kind module` |
| An owners file | Who owns what, and how much of it could go |
| An earlier build | What changed |
| A recording of a launch, `.launch.json` | [What runs when the app starts](/docs/launch/). Littmann makes one with a click |
| An [order file](/docs/launch/#order-file) | Whether the linker has used it for this build |

An app that is out comes from the [App Store](/docs/app/#store), your own as well as others, and so does an earlier version of it.

## Found by itself {#found}

Littmann looks where Xcode leaves things: for archives, for the project that an app was built from, and for the linker maps of that very build. What it finds is an offer, and waits for a click. The next build of the same app gets its project, owners and `Package.resolved` again, and after one **Use** on a linker map, every later build gets its own by itself.

`Package.resolved` and an owners file are read from the project folder when they are in it.

A package that several of your apps share may have a repository of its own, beside that of the app. When the project refers to it, Littmann reads it along with the project, and the ones that it needs in turn. It opens nothing else that lies there.

## Several repositories {#workspace}

Some people keep a workspace in the folder above all of their repositories, and build the app from it:

```text
code/All.xcworkspace
code/MyApp            the app
code/DesignKit        a package that it uses
code/OtherApp
```

The project then often does not say where its packages are, and only the workspace does. When Littmann finds such an app, it offers the repository of the app, `MyApp`, and takes the workspace with it. Of the others it reads `DesignKit`, because the app uses that, and not `OtherApp`. A package that comes from a server is read here too when the workspace has a copy of it, since that is the one that Xcode builds.

To do the same by hand, drop the workspace on the window. On the command line, give both: `--project code/MyApp --workspace code/All.xcworkspace`.

## Linker maps {#linkmaps}

Every binary has its own: the app, each framework and each extension. Add as many as you have. One that is of another build is left out, and Littmann says so. [How to get one](/docs/#linkmap)

## Owners {#owners}

A `CODEOWNERS` file works as it is. The last rule that matches decides, and of several owners in a line the first one counts.

To say more, put a file named `.littmann-owners.json` in the project folder. It takes the place of `CODEOWNERS`. Each rule has an owner, and one of three things to match. Among rules of one kind, the last that matches decides. `bundle` and `path` go before `module`, wherever they stand.

```json .littmann-owners.json
{
  "rules": [
    { "path": "Features/Home", "owner": "@team-home" },
    { "module": "Media*", "owner": "@team-media" },
    { "bundle": "PlugIns/Widget.appex", "owner": "@team-widgets" }
  ]
}
```

| | |
| :--- | :--- |
| `path` | Files of the project |
| `module` | Modules, by name. Without a linker map, each binary is one: the app, a framework, an extension or a watch app |
| `bundle` | Files of the app |

What no rule matches belongs to `@unowned`. Every byte of the app is counted once. A module whose sources belong to several teams is `@unowned` as well, unless a rule names it. With its linker map, each team still gets the bytes of its own sources.

When the project has owners, a package in a repository of its own belongs to whom its own `CODEOWNERS` names. To decide that in the project, begin the path with `../`, as in `../DesignKit`.

## What it leaves out of a project {#left-out}

Folders with build products and other people’s code: `DerivedData`, `build`, `Carthage/Checkouts`, `Pods`, `node_modules`, every folder but `.github` whose name begins with a dot, and what `.gitignore` names. An Xcode project is read even when git ignores it. So is all that a target is made of, whatever its folder is called: a source that SwiftGen writes, or a folder of `Carthage/Checkouts` that you have dragged into Xcode. On the command line, `littmann summary --include-pods` brings `Pods` back, also when git ignores it.

What is left out can still use something of yours. For [dead code](/docs/dead-code/), and before an image or a file is called certain, Littmann looks into `Pods`, `Carthage/Checkouts`, `build` and folders with a dot in front for whoever asks for it, and into the packages that Xcode has checked out, which the command gets with [`--packages`](/docs/cli/#summary). In `build` and in folders with a dot, that is only code in Swift, C and Objective-C. In those of servers, hooks of git and tests of the screens, such as `.circleci`, `.husky` and `.maestro`, a file also counts by its name, and an image by its folder in the catalog. `DerivedData`, `node_modules` and what else git ignores stays out, but for what lies in one of those and what the project itself takes from there.
