---
name: Findings
title: What it *finds.*
about: The sixteen rules of Littmann, when each of them speaks up, how sure it is, and what to do.
lead: Sixteen rules. Some have a limit, so that small things stay out of the list. A build setting has no size until you build again, so it stands at the end of the list.
---
## How sure is it? {#confidence}

| In the app | On the command line | What it means |
| :--- | :--- | :--- |
| certain | `high` | It is true, as long as the project folder has all of your code, and doing what it says is safe. |
| check first | `medium` | True as far as the files show, but something could not be seen, or somebody has to judge the result. |
| doubtful | `low` | Something speaks against it, such as code that builds names like this one. Leave it, unless you know better. |

A program should act on its own only on `high`.

The size next to a finding is a careful [estimate](/docs/sizes/#reclaimable). Two findings can count the same bytes, so they do not add up. To know what a change brought, compare the builds before and after it.

## Shipped twice {#twice}

### `duplicate_bundle_files`

Files with the same content, in any part of the app, that waste 50 KB or more together. The translations of one file are one finding.

**Do:** delete one of two copies inside one part of the app. For copies in the app and an extension, ship one in a framework that both use, and load it from there.

### `duplicate_car_renditions`

One picture under different names, or in several asset catalogs, that wastes 50 KB or more. Nobody sees these in the Finder, because a catalog is a single file.

**Do:** keep one, and move what several parts of the app need into a framework that they share. It is certain when the catalogs or the files of the project show that the pictures are the same. Equal size and shape alone are a strong hint, and then it says “check first”.

### `duplicate_source_resource`

The same resource twice in the project, where both ship and waste 50 KB or more. When the app shows the same copies, only the rule for the app speaks up.

**Do:** delete one of them. It is doubtful when code builds the name of a copy.

### `multi_target_resource`

A resource or a catalog that is a member of several targets of one app, so that each of them gets a copy, with 50 KB or more wasted.

**Do:** move it into a framework that the targets share, or take it out of the targets that do not need it.

## Used by nobody {#unused}

Littmann knows the code in the project folder, and with it the packages, projects and files that the project takes from repositories beside its own. It reads those along, and a line below the project folder names them. Nothing in them is ever “certain”, because your other apps may use it too.

When the project has several apps, only what the opened one is built from counts, and a line below the project folder names the others. What is in this app, and only another one uses, is [a finding of its own](/docs/findings/#other_app_resource). When a part of another app is not on your disk, what it shares with this one is “check first”, because the missing part may use it.

When a part of the app is missing, things that are used look unused. Littmann notices a package, a project or a folder that is not there, a submodule that nobody has fetched, a file that Git LFS left out, and a source that the rest of the code needs. Then it says “check first” instead of “certain”, and a note names the part. When it lies elsewhere in the same repository, a line below the project folder names the folder that has it all, and **Use all** takes that one instead. When only a workspace knows where it is, [add that](/docs/inputs/#workspace).

The same goes for a library that the app uses and whose code is not on your disk, such as a package that nobody has checked out. Many SDKs read their settings from a file of your app, `branch.json` for example, and nothing in your project says so. The finding names the library then. The app finds the packages of a project that you have opened in Xcode by itself, and the command takes their folder with `--packages`.

It reads Swift, Objective-C, C and C++, other languages such as JavaScript and Kotlin, storyboards, property lists, build settings, scripts, and data that may name a file. A name counts as used when it is written out, also with escapes such as `"caf\u{e9}"` in code or `"Flags\/de"` in JSON, when a generated symbol such as `Image(.heroBg)`, `Asset.heroBg` or `ACImageNameIconsClose` stands for it, or when a storyboard has it. When only a sentence has it in quotes, `Open "Settings" to allow it.`, that can be the title of a button as well, and the image is “check first”. So it is when only a script, a test or a list goes through its folder in the catalog, `cp brand.png App/Assets.xcassets/Logo.imageset/logo.png`, since the script breaks without it. App icons, accent colors and launch images are never called unused.

When code looks something up by a variable, as in `UIImage(named: name)`, every unused file of that kind is “check first”. So it is when code hands on a function that does this, `names.compactMap(UIImage.init(named:))`, asks an object for the name, `Theme.current.icon`, or puts a path into the app together, `Bundle.main.bundlePath + "/" + name`. C++, Kotlin, C# and JavaScript have other names for that folder, and Littmann knows the usual ones. React Native asks for a picture with `<Image source={{uri: name}} />` and for a film with `<Video source={{uri: name}} />`. When something builds a name, such as `"icon_\(id)"` or `"Flags/\(code)"` in code, `<img src="icon_\(id).png">` in a page that code puts together, or `icon_$(BRAND)` in a setting, the files that match are doubtful.

Before Littmann calls something certain, it searches all other files that could use it for its name, up to 64 MB each: those of kinds that it does not know, your pods and packages, the rest of the repository, and frameworks that came without their code. When one has the name in it, the finding is “check first” and says which file that is, and when one puts such a name together, as in `cp icon_$(BRAND).png` of a `Makefile`, it is doubtful. It is “check first” as well when such a framework was written in Swift and asks for images or files, and the name has 15 letters or fewer (`é` counts as two, `日` as three), because Swift hides names that short in the machine code. Some things Littmann does not see, such as a longer name that such a framework puts together from short pieces, a file that a page in your code asks for by a name that comes in as a whole, `<img src="\(name)">`, and [what it leaves out](/docs/inputs/#left-out), for example `node_modules`.

### `unused_xcasset`

An image set or a data set that ships, and that nothing refers to.

**Do:** delete the set. In the app, [Move to Trash](/docs/app/#trash) does it.

### `unused_loose_resource`

A file in the app that nothing refers to: a picture or a PDF, a video (`.mp4`, `.mov`), a font (`.ttf`, `.otf`), a sound (`.wav`, `.mp3`), a file with JSON or Lottie, a model (`.mlmodel`) or a 3D scene (`.usdz`). Other kinds, such as `.caf`, `.m4a` or `.gif`, are never listed. Sounds are at most “check first”, because a push message can name them.

**Do:** delete it, or take it out of the target. When an Xcode project has the file by its name, that entry has to go as well, or the next build stops. The finding says which project that is, unless it is doubtful or a part of the app is missing: then look for the name in Xcode. [Move to Trash](/docs/app/#trash) in the app does both.

### `other_app_resource`

Images and files that are in this app, while only another app of the project uses them. There is one finding for each of those apps, however many files it needs, and one for what several of them need. It is always “check first”, because the files need a new place.

**Do:** move them to a catalog or a target that is not part of this app. Do not delete them, because the other app would miss them.

### `unused_spm_dependency`

A Swift package that a target asks for, and that nothing in the project imports. Plugins, macros, and what a package from a server brings along by itself are left out.

**Do:** remove the product from the target. It is certain when the source of the package is in the project folder and all of it is Swift, and “check first” when it comes from a server. It is doubtful when some of its code runs as the app starts, which a linker map shows, or, for a package from a server, when your code imports a module that no package explains: find out first what that code does, or where the module comes from.

## Heavier than it looks {#heavy}

### `uncompressed_car_renditions`

An image of 200 KB or more in a compiled catalog that is stored without loss. Lossy compression took between a fifth and nearly all of it off in the apps that we measured. It is always “check first”, because somebody has to look at the picture.

**Do:** set **Compression** to **Lossy** in the catalog, and look at the picture.

### `uncompressed_xcasset`

The same, seen in the project: PNG files of 150 KB or more without lossy compression. This one speaks up when there is no built app, and it is always “check first” too.

**Do:** the same.

### `redundant_1x_asset`

Images for screens with one pixel per point, beside sharper ones. No device that runs iOS 12 or later has such a screen.

**Do:** delete the `@1x` files.

### `swift_reflection_bloat`

Metadata about Swift types that takes more than 2 MB, or more than 5% of the code. SwiftUI and `Mirror` read it when the app runs, so this is always “check first”.

**Do:** try `SWIFT_REFLECTION_METADATA_LEVEL = none` in a module that uses neither, and test it well. A mistake shows only when the app runs.

## Built the wrong way {#build}

### `stray_simulator_slice`

Code for the simulator, or for Intel, in a build for devices.

**Do:** use the device slice of the framework, or strip the others in a build phase.

### `excessive_linkedit_ratio`

More than 10,000 local symbols in a binary, which is certain, or link data that is more than 18% of one of 1 MB or more, which is “check first”.

**Do:** set `STRIP_INSTALLED_PRODUCT` to `YES` and `STRIP_STYLE` to `non-global` for Release. When a binary is stripped already, export fewer symbols.

### `suboptimal_release_build_setting`

A setting that makes a Release build larger: `DEAD_CODE_STRIPPING = NO`, `STRIP_INSTALLED_PRODUCT = NO` or `SWIFT_OPTIMIZATION_LEVEL = -Onone`. Littmann works out the value the way Xcode does, through targets, projects and `.xcconfig` files. A value that it cannot work out is not reported.

It also mentions two settings with low severity. `ENABLE_BITCODE = YES` does nothing in Xcode 14 and later, so remove it. `SWIFT_OPTIMIZATION_LEVEL = -O` is no mistake: `-Osize` makes the code smaller and a little slower, and your team decides which it wants.

**Do:** change it where it is written, which may be an `.xcconfig` or a file that generates the project.

### `non_app_file_in_bundle_phase`

Notes, scripts and design files that end up in the app. Folders of Xcode 16 and later ship everything in them, so this happens easily.

**Do:** take the file out of the target.
