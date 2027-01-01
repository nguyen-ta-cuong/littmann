# Findings

This document explains how Littmann finds what takes room in an app for nothing, how it measures that, and how certain it is. Read it before you change a rule, or anything that decides what can go to the Trash. What to do about each finding is in the [user documentation](https://littmann.dev/docs/findings/). [dead-code.md](dead-code.md) is about code that nothing uses, and [formats.md](formats.md) about the fields of a report.

To see a finding first, run `littmann summary --project examples/ferry-ios --format markdown` on the [example project](../examples/README.md).

## Sizes

`install_bytes` is the length of all files in the `.app`, and `download_bytes` what they take compressed in the `.ipa` ([`app.blood`](../core/engine/app.blood)). Neither is rounded up to the blocks of a disk or cut down for one device, so the App Store shows [other sizes](https://littmann.dev/docs/sizes/). In every limit, 1 KB is 1,024 bytes and 1 MB is 1,048,576.

Three numbers are estimates: `download_bytes` of an input that is not compressed (`--estimate-deflate`), the sizes of small images, and what some findings free.

### Small images share a sheet

Xcode packs the small images of a catalog into sheets. Apple's `assetutil` lists the sheets and a short entry for each image, and does not say which image lies in which sheet. So `share_out` in [`assetutil.blood`](../core/parsers/assetutil.blood) gives each image its entry and a share of the sheets of its kind, by its pixels. The kind is what both have in common: scale, device, opacity, gamut, appearance, language, and whether they have colors. The shares add up to the sheets, so every byte of a catalog counts once. `sheet_bytes` says how much of a size is such a share.

Two things follow for the code:

- Images of one kind and size have the same share, so equal sizes are no sign of equal images. `same_images` leaves out whatever lies in a sheet.
- One more image changes the share of all others. `besides_sheets` in [`sheets.blood`](../core/engine/sheets.blood) keeps that out of `diff` and of the map of changes.

### What a finding frees

`reclaimable_install_bytes` says how much smaller the app gets when somebody does what the finding says. `reclaimable_basis` is `artifact` when that was measured in the app, and `source` when only the length of the files in the project is known. Xcode packs images anew, so `source` is an indication. The number is 0 when only the next build can show it, as for a build setting.

Findings do not add up. Two unused image sets with the same large picture are three findings: each of the sets, and the copy. Together they name three times the picture, and the app has it twice. So a report has no total. What it says about an owner is a plain sum of that owner's findings, and can count bytes twice.

`Spots.reclaimable` in [`reclaim.blood`](../core/engine/reclaim.blood) adds up what the app can really lose. It lays the bytes of each finding into the files, modules and images that it is about, and never more into one of them than it takes. The Mac app draws this as red cells and shows the sum as "Up to … can go". To learn what a change has brought, compare two builds with `littmann diff BASE HEAD`.

## The rules

`evaluate` in [`rules.blood`](../core/engine/rules.blood) runs all rules. Those about the app come first, and `locate` adds the project files behind what they found. Then come those about the project. The result is sorted by bytes, severity and id.

One problem is one finding. The rules about the project are silent about copies that the app has shown already (`is_reported`, `report_shared`). An image that nothing uses gets no advice about its scales or its compression. It can still be one of several copies.

### What the app shows

These rules need an `.ipa`, an `.xcarchive` or an `.app`. The two about catalogs also need `assetutil`, which comes with Xcode. The functions are in `rules.blood`.

| Rule | Finds | From | Severity | Confidence | Frees | Function |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `duplicate_bundle_files` | Files with the same content. The translations of one file are one finding | 50 KB of waste, in files of 1,024 bytes or more (`--min-dup-bytes`) | `medium`, `high` from 1 MB | `high` | All copies but one | `duplicate_files` |
| `stray_simulator_slice` | Code for a simulator or for Intel, when the main executable runs on devices | Any size | `high` | `high` | The slices | `simulator_slices` |
| `excessive_linkedit_ratio` | Local symbols that nobody stripped | More than 10,000 in a slice | `medium` | `high` | 16 bytes for each, without its name | `linkedit` |
| The same rule | Link data out of proportion, without that many symbols | More than 18% of a slice of 1 MB or more | `medium` | `medium` | 0 | `linkedit` |
| `swift_reflection_bloat` | Metadata of Swift for reflection | More than 2 MB, or more than 5% of `__TEXT` | `low`, `medium` above 2 MB | `medium` | `__swift5_fieldmd` and `__swift5_reflstr` | `reflection` |
| `uncompressed_car_renditions` | Images stored without loss, except app icons | 200 KB for one | `medium` | `medium` | An estimated fifth | `big_images` |
| `duplicate_car_renditions` | One picture or data set under several names, or in several catalogs | 50 KB of waste, in pieces of 4 KB or more | `medium`, `high` from 1 MB | `high` when the digests or the files in the project agree, `medium` when only shape and length do | All but one | `same_images` |

### What the project shows

These rules need `--project`. The functions are in [`source_rules.blood`](../core/engine/source_rules.blood). A missing part or a shared package lowers a confidence, see [The project around a finding](#the-project-around-a-finding).

| Rule | Finds | From | Severity | Confidence | Frees | Function |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `unused_xcasset` | An image set or data set that ships and that nothing names | Any size | `medium`, `high` from 200 KB | All three | What it takes | `unused_resource` |
| `unused_loose_resource` | The same for an image, sound, video, font, model or JSON file that is copied by itself (`LOOSE` in `project.blood`) | Any size | `medium`, `high` from 200 KB | All three. `.wav` and `.mp3` are never `high`, because a push message can name them | What it takes | `unused_resource` |
| `non_app_file_in_bundle_phase` | Notes, scripts, designs and settings of a build, copied into the app (`STRAY` in `project.blood`), and the `Info.plist` of the target | Any size | `medium` | `high` for a design, an `.xcconfig` or the `Info.plist`. Like any other file for a text, a `.yml` or a script, since an app can show the one and run the other | What it takes | `unused_resource` |
| `other_app_resource` | What the opened app has and only other apps of the project name. One finding for each of these apps, and one for what several need | Any size | `medium`, `high` from 200 KB | `medium` | What it takes | `resources_of_others` |
| `duplicate_source_resource` | The same file in several places, all of which ship | 50 KB of waste | `medium`, `high` from 1 MB | `high`. `low` when code builds the name of a copy | All copies but one | `same_files` |
| `multi_target_resource` | A file or catalog of which several bundles of one app each get a copy | 50 KB of waste | `medium`, `high` from 1 MB | `high` | All copies but one | `shared_targets` |
| `redundant_1x_asset` | `@1x` images beside sharper ones, when the app needs iOS 12 or later and is only for iPhone, iPad and Apple Watch. One finding for each catalog | Any size | `low`, `medium` from 200 KB | `high` | These images | `old_scales` |
| `uncompressed_xcasset` | PNG files in a set that asks for neither lossy nor GPU compression | 150 KB for one | `medium` | `medium` | An estimated 15% | `big_sources` |
| `unused_spm_dependency` | A package product that a target asks for, and that no code imports and no storyboard names | Any size | `high` | `high` for a package in the project that is all Swift, `medium` for others. `low` when some of it runs at launch, or when its source is not in the project and an import is unexplained | Its modules and bundles, or 0 | `unused_packages` |
| `suboptimal_release_build_setting` | A value that a file sets for Release and that makes the app larger | Any | `medium`, `low` for `-O`, `-Owholemodule` and `ENABLE_BITCODE` | `high` | 0 | `build_settings` |

With an app beside the project, sizes are measured in the app. Only `duplicate_source_resource` and `multi_target_resource` keep the lengths of the files. `other_app_resource` exists only then, because only an app says which one was opened. `uncompressed_xcasset` is silent, because `uncompressed_car_renditions` sees the compiled image. A finding about a setting goes when the binary shows the opposite (`is_contradicted`). A LinkMap adds how large a package is, and whether some of it runs at launch.

## Confidence

| Value | What it means | In the Mac app |
| :--- | :--- | :--- |
| `high` | True as far as all files say, and safe to act on without a look | "certain". **Move all to Trash** takes unused files without another question |
| `medium` | Something could not be seen, or somebody has to judge the result | "check first" |
| `low` | Something speaks against it | "doubtful" |

**What is `high` goes to the Trash with one click, so nothing in use may ever be `high`.** A wrong one breaks the app without an error: the build succeeds, and an image is missing on the screen. A `medium` that could be `high` only costs somebody a look. So a doubt always lowers the confidence. For images and files it goes like this:

```mermaid
flowchart TD
    ships["An image, a data set or a file that ships"] --> named{"Does something name it?"}
    named -- yes --> used["In use, no finding"]
    named -- no --> other{"Does another app of the project need it?"}
    other -- yes --> move["other_app_resource, medium"]
    other -- no --> built{"Does something build names that fit, or have the beginning of its name?"}
    built -- yes --> low["low"]
    built -- no --> unseen{"Is there a lookup by variable, a missing part, a library without its code, a shared package, or is it a sound?"}
    unseen -- yes --> medium["medium"]
    unseen -- no --> closer{"Does a sentence quote the name, or does any other file have it?"}
    closer -- yes --> medium
    closer -- no --> high["high"]
```

### How the search for a name works

[`project.blood`](../core/engine/project.blood) does it in four steps.

1. **Collect.** The candidates are the image sets, data sets and copied files of targets that ship, with all names that code can have for them: with and without folders and extension, the symbols of Xcode, SwiftGen and R.swift, and for a sprite the name of its atlas. App icons, colors, previews, files that are copied with a folder, and files with a name that iOS or an SDK looks for (`IMPLICIT`) are left out.
2. **Read.** `scan` in [`refs.blood`](../core/parsers/refs.blood) goes once through each file that can name something.
3. **Judge.** `state_of` takes a candidate for used when any of these files has one of its names.
4. **Look closer.** `look_closer` searches for what would be `high` now in everything else up to 64 MB: files of other kinds, such as a `Makefile` or a scene of a game engine, pods and packages, the machine code of frameworks, the rest of the repository, and the folders that the walk left out, where only Swift, Objective-C and C count. In the hidden ones of servers, hooks of git and tests of the screens (`SERVERS`: `.circleci`, `.husky`, `.maestro`), a file counts by its name as well, and an image by its folder, `Logo.imageset`. Any other hidden folder can be full of what a build has left. Whatever speaks of such folders (`has_sets`) is searched for the names of images once more, since a script can have them in a list: `for icon in home tab; do cp $icon.png "$ICONS/$icon.imageset/"`. In the source code of others, the name has to stand in quotes. Each file is read by `scan` as well, one of a kind that nobody knows as a script, so that a name in another form counts there too. `built_in` does the same for machine code, in which Objective-C keeps a text with letters outside of ASCII in two bytes for each. A file with the name in it makes the finding `medium`, and one that builds such a name makes it `low`. The finding says which file that is. The screens of React Native and code that is shared with Android often lie beside the folder of the project, so lookups by variable count there as well: in JavaScript, Kotlin, Java, Dart and C#, in files of a kind that nobody knows here, which can be code in Rust or F#, as long as the name stands in brackets, `imageNamed(name)`, but for the `{uri: name}` of React Native (`ask_unknown`), and as paths into the app in a `<script>` of a page or a component (`WITH_CODE`: `.html`, `.htm`, `.xhtml`, `.vue`, `.svelte`). So do names of which they only know the extension, `"$name.json"` and `name + ".json"`, except in a file of a kind that nobody knows, since most of these build something, in a text that is the address of a server, `"https://a.test/$name.json"`, and in these folders of Gradle (`is_for_others`): `android`, `androidMain`, `jvmMain`, `jsMain`, `wasmJsMain`, `src/test`, others like `src/commonTest`, and `src/main` with Kotlin, or with Java that imports something of Android. The finding names the first file with such a name. JavaScript, C# and other Java of a website or a server in the same repository look no different, so they count too. Kinds that only list or describe files, such as Markdown and `project.pbxproj`, are left out (`SILENT`). Of a scheme, only the scripts before and after an action count. A tool for the Mac that lies in the project is searched for names, but what it asks for by others is no matter of the app (`is_program`).

| Files of step 2 (`syntax_of`) | What counts as a name |
| :--- | :--- |
| Swift, C, C++, Objective-C, Metal | Text in quotes, a member behind a dot (`.heroBg`), cases of an enum, pictures of Markdown in a text |
| Storyboards, property lists, definitions of intents, other XML | Values of attributes, and text between tags. In a property list of the old form, `{ icon = hero; }`, and around the tags of one that Xcode hands to the preprocessor, text in quotes and single words |
| JSON | Text in quotes |
| JavaScript, Kotlin, Java, Dart, C#, `.strings` | The same, and text in backticks |
| Web pages, scripts, YAML, settings, also those in an Xcode project | Text in quotes, single words, and names of several words such as `cp my photo.png` |
| Texts that the app ships (`.md`, `.txt`) | Pictures of Markdown, text in quotes, and names with an extension |
| Scenes of SpriteKit and SceneKit | Every text in the archive |

Comments in code, the lists in a catalog, SF Symbols, and reports of Littmann do not count. Comments in scripts, YAML and XML do, and so do names in tests. A source that SwiftGen or R.swift wrote names every image, so it only counts for files that are copied by themselves, since code may find a font by that list. The search errs on the safe side: a property `hero` keeps the image `hero` in use, because `.hero` could be its symbol.

`é` can be one character, or an `e` and a mark. Code often has the first form, and the name of a file the second. [`forms.blood`](../core/parsers/forms.blood) takes both apart, so names are compared in one form of Unicode. A symbol has fewer characters than the name: Xcode leaves out `😀` and `-`, and for Objective-C every letter outside of ASCII. `Names.symbol` does the same. In Objective-C the symbol begins with the folders that provide a namespace, `ACImageNameIconsClose` for `Icons/close`, so an image in one has two keys. A catalog can provide one itself, `App.xcassets/Icons/close`, and then the name counts with it and without.

A letter can also be written as something else: `"caf\u{e9}"` in Swift, `@"caf\xc3\xa9"` in Objective-C, `"Flags\/de"` by the `JSONEncoder` of Foundation, `caf&#233;` in a property list, `my%20photo.png` in a page, `my\ photo.png` in a script, `sale_%d%%` in a format. [`escapes.blood`](../core/parsers/escapes.blood) says what a text stands for then. `use_text` looks up both, what stands in the file and what it stands for, and the patterns below come from both. In Swift and C, a pattern begins with what the compiler makes of the text.

- **Each language has a `Reader` of its own,** where they disagree: `\65e5` is `日` in a style sheet, `\335` is `é` in an old property list, and a line that goes on in the next one loses its blanks in YAML and TOML alone. Every text is read by all of them, because one can be in the other, such as a style sheet in Swift. In a text of Swift and C, the compiler comes first, with the `#` of a raw string.
- **One can be within the other,** so what one reader leaves goes to the next: the escapes, then `%%`, the references, and the signs of an address (`others`). In a page it is the other way round for its scripts, `onclick="show('it\&#39;s')"`, so a text with a backslash and a reference is read in both orders.
- **What a text quotes is a text of its own:** `"{\"icon\": \"hero\"}"` and `"show('hero')"`, up to eight of them in each other. A sentence is the exception. The word in `Open "Settings" to allow it.` can be the title of a button as well as an image, so nobody knows, and the finding is `medium` (`is_sentence`). So it is when several words stand without quotes and without the ending of a file, as `Get started` in a page.
- **A damaged escape stays as it stands,** such as `\u{` or half of a pair.
- **When nobody can tell the character, it counts as a part that only the running app knows,** and the name is a pattern: `\N{LATIN SMALL LETTER E WITH ACUTE}`, `&logo;` of a page that gives its own names, and in C a letter that has some of its bytes in the next text, `"caf\xc3" "\xa9"`.

### Names that only the running app knows

| In the project | What follows |
| :--- | :--- |
| `"icon_\(id)"`, `"icon_%d"`, `"icon_%0\(digits)d"`, `"icon_" + id`, `kBrand @"_icon"`, or in Swift, C, Kotlin, Java, C#, Dart and JavaScript a text with three letters or digits at least that begins or ends with `-` or `_`, or ends with `/` | Candidates that fit are `low` |
| `std::format("icon_{}", id)` of C++, `"icon_{}.png"` in any source of C, C++ or Objective-C, and `'icon_{}'.format(id)` of Python, also when the braces say how a number looks, `{:03}`, or get its width later, `{:0{}}` | The same |
| `icon_$(BRAND)` in a property list or a setting, `icon_$BRAND.png` in a script, `` `icon_${id}` `` in JavaScript, `"icon_$id"` in Kotlin, `icon_{{id}}` in a page | The same, also with a text in the braces: `"icon_${ids["de"]}_big"` |
| `"<img src='icon_\(id).png'>"`, `"show('icon_\(id)')"`, `"{\"icon\": \"icon_\(id)\"}"` and `"![Icon](icon_\(id))"` in Swift, where a text is a page, a script, data or Markdown, and the same in Objective-C, Kotlin, C#, Dart, JavaScript and Python with what they have for `\(id)` | The same, on one line as on many |
| `"Flags/\(code)"` | All images in the folder `Flags` of a catalog are `low`, when that provides a namespace |
| `"\(theme)/home.png"`, `"Dark\(n)/home"`, or `$(THEME)/home` in a property list | An image `home` in a folder that fits is `low`, when the catalog makes that a part of its name. A file is found by what stands behind the folder, so `home.png` is in use, and so is an image `home` without a folder in its name |
| `home` behind another folder or one that something puts together, `s#__LOGO__#$BRAND/home#`, in any file but those of tests, and `"home"` by itself in Kotlin, Java, C# and Dart, `Path.Combine(theme, "home")`, also with a scale that comes in later, `$"home@{scale}x.png"` | An image `Icons/home`, in a folder that the catalog makes a part of its name, is `medium`, and the finding names the file (`Bare`). In these languages, libraries have more calls for pictures than `ASKERS` knows. Elsewhere, `"home"` is mostly a title |
| `App.xcassets/Logo.imageset/brand.png` in a script, in code, in a list or in a test | The image `Logo` is `medium`, and the finding names the file: a script that changes the picture breaks without it, although nobody asks for the image by that |
| `App.xcassets/${BRAND}_logo.imageset`, `"App.xcassets/Flags/" + code` (`use_sets`) | What fits is `low`. The path is compared with where the images lie, from the end on, until it says no more (`can_lead`), so a folder counts also when the catalog makes it no part of a name. `App.xcassets/$NAME.imageset` is a loop over all images, and says nothing about one of them. Neither does `Flags/*.imageset`, which takes what is there |
| `SKTextureAtlas(named: "Level_\(n)")` | All sprites in an atlas that fits are `low` |
| `UIImage.animatedImageNamed("\(name)_run_", duration: 1)` | The pictures that fit and have a number behind that are `low` |
| `"onboarding"`, for a candidate `onboarding_backup` | `low`, because code may add the rest. The beginning needs eight characters, except for images in a numbered series |
| `"badge@\(scale).png"`, `"badge@2x\(suffix)"`, `"badge@{scale}x.png"` of C# and in data, `badge@{2,3}x.png` of a shell | The image or file `badge` is `low`, and so is whatever fits as it stands, such as `badge@2xDark` |
| `UIImage(named: name)`, `UIImage.imageNamed(name)` of Kotlin, `useImage(name)` of react-native-skia, a call that takes a list of names (`MDLTexture(cubeWithImagesNamed:)`), or one that lists the folder of the app | All candidates of that kind are `medium` at most |
| `material.diffuse.contents = name`, where SceneKit takes a color, a picture or the name of one | All images are `medium` at most, unless a word there speaks of a color, a picture or something else that has no name (`COVERS`) |
| `LottieAnimation.named(name)` in Swift | All files and all data sets are `medium` at most. Lottie looks for both, and others have calls like these |
| `{uri: name}` of React Native, wherever it stands, also as `{width: 24, uri}` | All images and all films (`.mp4`, `.mov`) are `medium` at most, since `<Image>` and `<Video>` get the same. `<Image src={name} />` is only about images. In `<LottieView source={{uri: name}} />`, it is the path of an animation |
| A script that brings react-native-video, lottie-react-native or expo-image along, and with it one of their components (`COMPONENTS`), unless it says what each `source` is: a text, a `require` such as `require('./intro.mp4')`, whatever that brings, or a choice between two of these. With `<Video {...props} />`, another script says that | All films, all animations (`.json`, `.lottie` and data sets) or all images are `medium` at most |
| `Bundle.main.bundlePath + "/" + name`, `CFBundleCopyResourcesDirectoryURL(bundle)` and `SDL_GetBasePath()` in C and C++, `NSBundle.mainBundle.resourcePath + "/" + name` in Kotlin, `Path.Combine(NSBundle.MainBundle.BundlePath, name)` in C#, `RNFS.MainBundlePath + '/' + name` in JavaScript, and the same with a pattern such as `*.json` behind it | All files are `medium` at most |
| `$(LOGO)` behind `UIImageName` in a property list, when that setting is made of others alone, or when nothing in the project sets it | All images are `medium` at most |
| `img.src = name`, `<img src="{{name}}">` or `fetch(name)`, in a page or a script that the app ships | All files are `medium` at most |
| `Asset.allImages`, when SwiftGen wrote a list of them | All images are `medium` at most |
| `"\(name).json"`, `"\(name)@2x.png"` | All `.json` files are `medium` at most, and all loose `.png` files. The finding names the first file with such code. In a lookup of an image, an extension says nothing, because `UIImage(named: "sun.png")` finds the image `sun` of a catalog. So `UIImage.imageNamed("$name.png")` in Kotlin and `` {uri: `${name}.png`} `` can ask for any |
| `urls(forResourcesWithExtension: "ttf", subdirectory: nil)`, `pathsForResourcesOfType("ttf", null)` in Kotlin | All `.ttf` files are in use. With an empty extension, or with one that does not stand there, the call can list every file, and all are `medium` at most |
| `CFBundleCopyResourceURLsOfType(bundle, CFSTR("ttf"), NULL)` | The same, and all other files are `medium` at most, as beside every function of Core Foundation that asks for a resource |

Lookups in tests do not count. A file belongs to the tests when only targets with tests have it, or when no target compiles or copies it and its folder is one of tests, or in other languages than Swift and C its name (`is_only_for_tests`). In Kotlin and Java, `HearingTest.kt` counts all the same, since it can be a screen. One helper around `UIImage(named:)` takes the `high` from every image of an app, because it could ask for any of them.

`lookup_of` in `refs.blood` knows the calls that ask for a resource. Such a call counts as a lookup by variable unless its name is written down in one of three ways: as a text, as the raw value of a case, or as a constant that is a text wherever the project gives it a value with `=` and that no property wrapper can change (`Names.logo`, `kLogo`). The last two take a second look at the sources, which `settle_constants` only takes when something would be `high` otherwise. All else is a variable: `Theme.current.icon`, what a function or a closure returns, `dark ? "night" : name`, `String(name ?? "night")`, a text that is changed (`"HERO".lowercased()`), and a function that is handed on (`names.compactMap(UIImage.init(named:))`). A path into the app that does not end in a name that is written down can lead to any file. A call that takes a list of names, `MDLTexture(cubeWithImagesNamed: ["left", "right"])`, is such a lookup whatever is in the list.

[`refs_elsewhere.blood`](../core/parsers/refs_elsewhere.blood) has the same for other languages. `ASKERS` there lists the calls, `HOMES` what they and their libraries call the folder of the app, such as `MainBundlePath` of react-native-fs, and `PLAYERS` the libraries with a component that takes a name. A word that others use as well, such as `bundleDirectory`, needs something beside it that says whose it is, and `bundle` of the new expo-file-system only counts as a part of `Paths`, also when an `import` or a `require` gives that another name. Look a name up in the documentation or the source of its library before you add it. A comment about that folder says nothing, as long as each line of a longer one begins with a `*`.

A constant, `{uri: LOGO}`, is known when the same file says which text it is and nobody can change that: `const LOGO = 'app-logo'`, `const val`, `static readonly`. When another file fills it, it can be anything. In a call, this goes for every word with a capital in front, since each property of C# has one: `FromBundle(FileName)`.

`tags_in` finds the end of a tag, so that `<Link src={url} />` behind an `<Image>` is not taken for a part of it. Only a tag of the component itself takes a name from elsewhere, and not `<View {...props}>` around it. `taken_in` knows what the script calls it: `import { Image as Photo } from 'react-native'`. Where a tag cannot be read, the next 2,048 letters may belong to it (`MAX_IMPORT`).

`use_piece` reads a text of code as somebody gets it who reads the page, the script, the data or the Markdown in it. `read_text` hands it the texts of Swift and C, and `use_line` those of all other languages to which something is added. What stands there on many lines, between `"""`, `'''` or backticks, or behind `@"` of C#, `use_block` reads in nearly the same way. Each text in quotes there can be a name. So can what has an extension, and what stands behind `src=`, `href=`, `poster=` or `url(`, where a name needs neither quotes nor an extension: `<img src=icon>`, `url(my\ icon)`. A name with an extension that a part comes in later, `icon: icon_${id}.png`, needs no quotes in the other languages (`use_unquoted`). In Swift and C it takes a page or backticks around it, since `Saved as icon_\(id).png` is there for people.

In a sentence, a quote right behind a word is an apostrophe, so of what follows it, only a name as a whole counts: `It's icon_\(id).png's turn` says nothing. In a script it begins a text there as well, `function f(c){return'icon_'+c}`. `is_code_like` tells the two apart by the brackets and signs of code.

An address can have more behind the name of its file (`icon.png?v=2`, `icon.svg#sun`), a scheme in front of it (`app:icon.png`), and a blank written as `%20`. A page can also be put together with a `+`, or with `<<` in C++: `"<img src='icon_" + id` says `icon_*`, and `id + ".png'>"` says `*.png`. In Swift, C, Kotlin, Java, C#, Dart and JavaScript, what a page leaves open goes on in another piece, `page = "<img src=icon_"` and then `page += file`, also when it has many lines, and in Swift and C so does what a script or a link leaves open. At the beginning of a piece, which in the other languages has to be on one line, a name without quotes counts when its extension stands there and an address, a tag or a size of a `srcset` goes on behind it (`use_end`), since `name + ".png is missing"` is for people. In the other languages, the extension is enough, `list += name + ".png\n"`, as in every version before. In a link of Markdown, `"![Icon](" + id + "_big)"`, the bracket is enough, as long as no text in between has one too (`use_link`).

What people read can look like a page or a script. `"Cannot open 'icon_\(id)'"` in a log has a name in quotes, and `<img src='https://a.test/icon_\(id).png'>` shows a file of a server. Nobody can tell these apart here, so the candidates that fit are `low` in both.

Texts within texts, holes within holes and tags within tags can take very long to read when somebody made them for that. So each file has a number of steps for them (`STEPS`). When these are used up, nobody knows what else the file asks for, and all candidates are `medium` at most.

A pattern only counts when one of the candidates can be it. `Names.may_be` drops one with a character that no name in the project has, which is nearly every text that is there to be read. Of several that fit, the finding names the one that says most.

Other languages say less for certain: `'set' + field` stands in every script that writes code. So two or three words joined with a `+` need five letters there, or a `_`, `-` or `/` between the parts. Translations (`.strings`, `.xcstrings`) can have a name in them, and never a pattern.

### What the search does not see

These gaps are known. In each of them, something in use can be `high`.

- **A name that nothing puts together in one place.** Swift, C and the languages in the table above are read. `["icon", id].joined(separator: "_")` does not show where the rest of the name goes, so it gives no pattern, and neither does a list in one text, `"hero,close"`. When a lookup by variable asks for the result, everything of that kind is still `medium`. The use stays unseen only when `lookup_of` does not know that lookup either.
- **A short name of R.swift behind digits.** R.swift leaves out the digits at the beginning of a name, so `R.image.password` is `1password`. When fewer than six letters are left, `R.image.chat` for `08-chat`, such a word stands in nearly every app, and nothing follows from it (`MIN_REST`).
- **A name in a rare form:** two texts side by side in Python or Dart (`'my' ' photo'`), a value without quotes in `.strings`, data more than eight texts deep, a part that a template or CMake fills in (`icon_<%= id %>.png`, `icon_@ID@.png`), a script with two backslashes for one on the later lines of a text in a shell (`echo "…`), a name by itself between three quotes in Swift with a backslash at the end of a line, `{id.ToLower()}` of C# and Python in a link of Markdown, a whole name without quotes in a template of JavaScript below a lone backtick, `` const tick = "`" ``, and a file that is neither UTF-8 nor UTF-16, or UTF-16 without a mark at its beginning.
- **A name that is put together in a way of its own:** one of two texts that is added in Swift, `name + (isOn ? "Chosen" : "")`, a `std::string("icon") + id` of C++, `String::from("icon_") + id` of Rust, `"icon_" << id` of Ruby, `icon_%ID%.png` of a batch file, a format that C does not have, such as `%v` of Go, `%<id>s` of Ruby and `%(id)02d` of Python, and what a Makefile says with `$(foreach …)`, `$(addprefix …)` or a rule for `icon_%.png`. Half a name that stands alone, `PREFIX = "icon_"`, counts in Swift, C, Kotlin, Java, C#, Dart and JavaScript alone, and a pattern of a shell only with the ending of a file, `icon_*.png`.
- **A closed framework that puts a name together from short pieces.** Whole names in machine code are found, and so are names like `settings-%@` (`built_in`). Swift hides texts of up to 15 bytes in its instructions. So with a framework in Swift that asks for something by a name, everything with a name that short is `medium` (`hides_names`), and so is everything with one that is too large to be read. A longer name in pieces of 15 bytes and less stays unseen.
- **A text where nobody expects a name.** A script of a page can ask through a library of its own (`$.ajax`, `axios`). That is no lookup here, and neither is a path into the app in an attribute of a page, `onclick="open(cordova.file.applicationDirectory + name)"`.
- **A page, a script or data in a text of code that says too little of a name.** All of it can come in there, as in `<img src="\(name)">` and `show('\(name)')`, or take the place of a word, as with `"<img src='__NAME__.png'>"` and `page.replacingOccurrences(of: "__NAME__", with: name)`. Most of what comes in that way is an address of a server, so nothing follows from it. When a page gets the folder of the app as its `baseURL`, every file is `medium` at most all the same.
- **Settings, a list or a script in a text of Swift or C whose names have no quotes around them,** when a part of the name comes in later: `icon: icon_\(id).png`. Most such lines are there for people.
- **A page in a translation.** `"map" = "<img src='map_%@.png'>";` in a `.strings` leaves no pattern, because texts for people have too many of them.
- **A component of React Native that one script hands to another.** A script that brings react-native-video along and says itself what each `source` is counts as known, also when it exports the component. Then `<Player source={film} />` in another script says nothing, unless somebody writes `{uri: name}` for that film. Neither does `createElement(Video, props)` in the same script, nor `<Image src={name} />` when `Image` comes from a file of the project, `import { Image } from './ui'`, or from a library whose name does not begin with `react-native`, or is made in the script, `const Photo = styled(Image)` with `<Photo src={name} />`.
- **A constant with small letters in React Native.** `{uri: Logo}` reads like a type of TypeScript, `{ uri: Uri }`, so it says nothing. `{uri: LOGO}` and `{uri: logo}` count. A parameter that has the name of a constant in the same file is taken for that: `({ LOGO }) => <Image source={{uri: LOGO}} />` beside `const LOGO = 'app-logo'`.
- **A folder that React Native puts in front of a name.** `` {uri: `${folder}/${name}.png`} `` is mostly the address of a picture on a server. It makes loose `.png` files `medium`, and no image in a folder of a catalog that provides a namespace.
- **Other ways into the folder of the app.** Its path can come from how the app was started, `argv[0]` and `CommandLine.arguments[0]`, from `dladdr`, or from a file that is known, `Bundle.main.url(forResource: "index", withExtension: "html")!.deletingLastPathComponent()`. In C#, a path without a folder begins in the app: `File.ReadAllText(name)`. `AppContext.BaseDirectory + name` and `AppDomain.CurrentDomain.BaseDirectory + name` may lead there as well: Microsoft's documentation calls that the base directory of the application, and does not say which folder it is on iOS. Engines and tools have names of their own for it, such as `Ti.Filesystem.resourcesDirectory` of Titanium and `knownFolders.currentApp()` of NativeScript.
- **A constant that changes in another way than with `=`,** `Theme.logo += "_big"` and `rename(&Theme.logo)`, counts as the text that it got before, and a case of an enum as its raw value, also when the enum has a `rawValue` that works it out.
- **Other calls of other languages.** `ASKERS`, `HOMES` and `PLAYERS` have the usual ones. A constructor of Kotlin with a label, `SKSpriteNode(imageNamed = name)`, `useFont(name)` of react-native-skia and `placeholder={name}` of expo-image are not among them.
- **Other formats of C++.** `QString("icon_%1.png").arg(id)` of Qt, `boost::format("icon_%1%.png") % id` and `absl::Substitute("icon_$0.png", id)` leave no pattern.
- **An `Image` that is made far from where it goes.** With `let icon: Image` in one file and `Row(icon: .init(name))` in another, the label says what is made there (`place_in_call`). `icons.append(.init(name))`, and what a closure gives back for a view in another file, say nothing.
- **What the walk leaves out.** Files of more than 64 MB that are no library (`MAX_CLOSER_BYTES`), `node_modules`, and most other folders that git ignores.
- **What a server sends** counts through the lookup that asks for it, as above. A push message can name a sound, so `.wav` and `.mp3` are never `high`.

## The project around a finding

That nothing uses a file is a statement about the whole app. It is worth as much as what was read.

| Situation | What the report says | What follows |
| :--- | :--- | :--- |
| A part of the app is missing, or a file could not be read or understood | `project_scan` is `partial`, with a warning | Nothing is called unused with `high`, and nothing can go to the Trash |
| A part lies in another repository | `also_scanned` | Its code counts. A change there is `medium` at most |
| The project makes several apps, and one was opened | `other_apps` | Only what that one is built from counts. When a part of another app is missing, what both have is `medium` at most |
| The opened app is none of them | `W_PROJECT_APP_UNKNOWN` | All of them count |
| The app uses a library whose code is not here: a package from a server that nobody has checked out, or pods that nobody installed. One that only tests, tools or another app of the repository need does not count (`can_be_in_app`) | `W_PROJECT_LIBRARIES_MISSING`, and the doubt `missing_library` in `dead-code` | Images and files are `medium` at most (`unseen` in `Project`). Many SDKs read their settings from a file of the app, such as `branch.json`, and some show a picture of the app when it has one of a certain name. `--packages` names the folder with the packages, and the Mac app looks where Xcode has them. A library that a package gets from a server without its code lies in `artifacts` beside that folder, and is missing when only the manifest is there, or when its folder is empty because the server did not answer |

### Is the folder the whole project?

The first of these reasons that holds counts. `judge_whole` in [`whole.blood`](../core/engine/whole.blood) looks for the first five, and `heed_lost_code` for the last one, once the scan for dead code has run:

1. Nothing in the folder builds an iOS app.
2. A target that ships needs a file, package or framework that is outside of the folder or not there (`find` in [`gaps.blood`](../core/parsers/gaps.blood)).
3. By its LinkMap, the app was linked from a target that the project does not have.
4. A LinkMap has at least ten sources of a target, and the project has less than half of them.
5. At least ten sources that targets list are nowhere, and they are a tenth of the others or more.
6. The scan for dead code finds that something is not here which could ask for an image: a source, however it knows of it, a submodule that nobody fetched, a file that Git LFS left out, the pods, a library that lies in the project, or a screen, a list or a scene of a target.

The warning names what is missing. `suggested_root_path` is the closest folder of the same repository that has it all, and never a home folder or one like it (`is_shelf`). Packages from a server, files with settings, and what only tests or Mac apps need are no reason. A warning that also comes for whole projects would be worth nothing.

### Parts in other repositories

A package that several apps share often lies beside the repository of the app. No folder around both is worth a scan, since everything else that somebody works on is in there too. So `read_along` in [`annex.blood`](../core/engine/annex.blood) reads the package with the project, then what that package needs, and so on. It never lists or reads a folder that nothing refers to.

The project itself is whole then, and what is unused in it can be `high`. A change in the package is `medium` at most, and the text says that other apps may need it (`confidence_of`, `mind_others`). When a finding names several files, one of them in the project is enough to keep its confidence. Copies are the exception: one outside is enough to lower it.

A part in the same repository is not read along. A scan of the whole repository is better there, because it also shows who else uses that part.

### Workspaces above several repositories

Sometimes only a workspace knows where a package is. `--workspace` adds its packages and projects to the places where a missing part can be, and changes nothing else. The Mac app finds the workspace and the repository of the app by itself, and offers them (`sources_of` in [`xcode.blood`](../host/macos/xcode.blood)). The program does not look for them, so that its output depends on its input alone.

### Several apps in one project

`settle` in [`apps.blood`](../core/parsers/apps.blood) looks for the target that makes the opened app: by bundle id and name, then by id, then by name, and else it is the only app for a phone. Each target is `Opened`, `Others` or `Nobody` after that (`Whose`), and [`opened.blood`](../core/engine/opened.blood) says the same of each file.

Code is left out only when all targets that have it belong to other apps, tests aside. A script, a file in no target, and a module that the opened app imports still count. Otherwise something in use would look unused.

Deleting a shared file takes it away from every app that has it. So `ask_others` asks their code too, and when some of that is not here, a shared file is `medium` at most (`theirs_lost`). When only another app needs the file, the finding is `other_app_resource` and says "Do not delete". When code of the opened app may build its name, there is no finding.

## Where each byte belongs

- **Files** get their category from their path alone, and the outermost container wins ([`classify.blood`](../core/parsers/classify.blood)): an image in an extension is `app_extension`.
- **Copies** are found by length first, and in an `.ipa` also by the checksum in its directory. Only files that share these with another one are read and hashed ([`dedupe.blood`](../core/parsers/dedupe.blood)). `littmann query base.json --kind duplicate` lists all groups of a snapshot, also those that are too small for a finding.
- **Modules** come from a LinkMap, which divides a binary into object files. `module_of` in [`linkmap.blood`](../core/parsers/linkmap.blood) says which target, library or package each is from. A LinkMap of another build would give wrong sizes without a sign. So the name of the binary, the processor and the sizes of known sections have to agree (`mismatch` in [`links.blood`](../core/engine/links.blood)).
- **Owners** come from [rules](formats.md#owners), and `credit_file` in [`owners.blood`](../core/engine/owners.blood) gives every byte to one of them. A rule about the path in the app decides first, then the owner of the project file that was copied, then for a binary the owner of its module. A binary with a LinkMap is divided between the owners of its sources and modules, and a catalog between those of its sets. The rest stays with the owner of the file, or with `@unowned`.

A module without a rule belongs to the one owner of all its owned sources. When they have several owners, or some sources are missing, it belongs to nobody.

## Taking files out

Only `unused_xcasset` and `unused_loose_resource` can go to the Trash, and only when all their files are in the project folder. `is_removable` in [`removal.blood`](../core/engine/removal.blood) allows `high`. It allows `medium` when the whole project was read, for somebody who has looked. It never allows `low`.

A finding on screen can be old. So `plan_removals` analyzes the app and the project again before anything goes. The files stay when the finding is gone by now, or less certain than it was (`Changed`). They also stay when one of them is the last resource of a package target, because Swift makes `Bundle.module` only for a target with resources (`Last`).

A build stops when its Xcode project names a file that is gone. So the project loses its entries as well ([`pbxproj_cut.blood`](../core/parsers/pbxproj_cut.blood)):

- The file reference goes, with its places in targets, the group of its translations after the last of them, and its entries in the exceptions of synchronized folders.
- Only whole lines go. Order and spaces stay, so a diff shows nothing else.
- The new text is parsed and compared with the old one, value by value. It has to be the same without these objects, and nothing may still refer to them.

Whatever is unexpected leaves the project file as it is, and the finding with it (`Tangled`): two entries on one line, a merge conflict, a setting for this file alone in a synchronized folder, or another object that refers to the file in a way of its own. A project that Xcode cannot open stops a whole team. A file that stays costs nothing, and somebody can delete it in Xcode.

The engine only plans, and `littmann` has no command that moves files. The Mac app does that in [`sweep.blood`](../apps/mac/sweep.blood), for all files of a finding or for none. `Rewrite.of` repeats one cut on another state of the project file, so each finding can come back alone. [mac-app.md](mac-app.md) has the way back.

## Adding a rule

`simulator_slices` in `rules.blood` is a short one to start from. [architecture.md](architecture.md) helps with Blood.

| Where | What | When you forget it |
| :--- | :--- | :--- |
| `Rule` in [`findings.blood`](../core/ir/findings.blood) | A variant. Its name in snake case is in ids, snapshots and CI jobs, so it stays forever. Older versions refuse a snapshot that has it | |
| `rules.blood` or `source_rules.blood` | A function that makes a `Draft` for each problem, and its call in `app_rules`, `catalog_rules` or `project_rules` | |
| `Group.of` in [`find.blood`](../apps/ui/find.blood) | The filter in the window | `blood check` fails. All other places have a default and stay silent |
| `evidence_of` in [`diff.blood`](../core/engine/diff.blood) | Whether the rule reads the app or its catalogs | `diff` takes it for a rule about sources, and skips it when only one side has a project |
| [`heirs.blood`](../core/engine/heirs.blood) | How a finding about several places is known again when one of them comes or goes | One copy more is a new problem, and the old one looks solved |
| `Spots.about` in `reclaim.blood` | Which parts of the app the bytes are in, unless these are whole files or images of a set | The map is red in the wrong place |

`is_removable` stays as it is, unless deleting the files is always the whole fix.

These parts of a `Draft` need thought:

- `subject` makes the id. Use paths and names, and no sizes, so that a problem has the same id in the next build.
- `confidence` follows the promise above. A rule that calls something unused goes through `confidence_of`. For files in a shared package, `mind_others` lowers it by itself.
- `parts` has the files and what each of them takes, when the finding adds up several.
- `summary` and `remediation` are cut at 160 bytes. Put a condition into the same sentence as the advice, because people and agents act on the last words. `named_assets`, `named_product` and `thing_of` read names out of the summaries of existing rules, so these words are part of the code.

Then the texts: the table on this page, the list in [formats.md](formats.md), a section in [`04-findings.md`](../site/docs/04-findings.md), and a line under `[Unreleased]` in [`CHANGELOG.md`](../CHANGELOG.md). [`11-news.md`](../site/docs/11-news.md) gets its sentence with the release, since each version there is one that is out. `grep -rni sixteen README.md site` finds where the number of rules is written, and [`check.mjs`](../site/check.mjs) counts them on the website. [`guide.blood`](../apps/cli/guide.blood) changes when agents have to treat the finding in a special way.

Most rules about the project are tested in [`project_tests.blood`](../core/engine/project_tests.blood), and most about the app in [`engine_tests.blood`](../core/engine/engine_tests.blood). [`tests/harness`](../tests/harness) builds apps, projects and catalogs for them. The tests have to prove:

- **What the rule leaves alone.** This matters most. Give it everything that looks like the problem and is none. A rule that can be `high` needs a case for every way to use the thing.
- **Its limit,** with one case at the limit and one just below it.
- **Its doubts.** What it calls unused is `medium` at most when a part is missing, and so is any change in a shared package. Code of another app does not count.
- **Its bytes,** with and without an app, and where they are on the map ([`reclaim_tests.blood`](../core/engine/reclaim_tests.blood)).
- **Its id** in the next build, when something else has changed ([`diff_tests.blood`](../core/engine/diff_tests.blood)).

`blood test core/engine/project_tests.blood` runs one file. After that, try the rule on real projects and read by hand what it finds.

## Changing the code behind the rules

A change to the code that decides needs a new case, and a try on real projects ([testing.md](testing.md)).

| Change to | What the new case has to show |
| :--- | :--- |
| The search for names: `refs.blood`, `project.blood`, the walk in [`tree.blood`](../core/parsers/tree.blood) | What it finds, and what stays in use, in `project_tests.blood` |
| `escapes.blood` | What the compiler of that language, or whoever else reads it, makes of the text, in [`escapes_tests.blood`](../core/parsers/escapes_tests.blood) |
| `symbol_key`, `lookup_of`, `is_home_of_files`, `use_piece` | Nothing that [`pictures.py`](../tests/judge/pictures.py) lists. It has `actool` make symbols for hundreds of odd names, in folders and outside of them, and calls each function of the SDK whose name says that it takes a picture or a file by its name, or several, and each of Core Foundation that gives a folder of the app. Nor what [`lookups.py`](../tests/judge/lookups.py) finds, which writes code that asks for something by a name in parts, some with escapes |
| What the walk leaves out | It has to be in `ignored`, `aside`, `passed` or `links` of `Tree`. `rest_in` looks for the sources of a target only there, so nobody finds anything else again |
| `gaps.blood`, `whole.blood` | A whole project that stays quiet, in [`gaps_tests.blood`](../core/parsers/gaps_tests.blood) or [`whole_tests.blood`](../core/engine/whole_tests.blood) |
| `annex.blood` | Something beside the package that has the name and stays unread, in [`annex_tests.blood`](../core/engine/annex_tests.blood) |
| `apps.blood`, `opened.blood` | Code that has to keep counting, in [`opened_tests.blood`](../core/engine/opened_tests.blood) |
| `share_out` | Shares that add up, in [`assetutil_tests.blood`](../core/parsers/assetutil_tests.blood). Then compile a catalog with `xcrun actool`, with and without half of its small pictures, and compare what that saves with their shares |
| `removal.blood`, `pbxproj_cut.blood` | What goes and what stays, in [`removal_tests.blood`](../core/engine/removal_tests.blood) or [`pbxproj_tests.blood`](../core/parsers/pbxproj_tests.blood) |

After a change to `pbxproj_cut.blood`, take files out of copies of public projects with `dead-code PROJECT --patch PATH`, and compare what `plutil -convert json -o - project.pbxproj` says before and after. Littmann reads both with one parser, and would agree with its own mistake. Then let Xcode build one of them.

After a change to `gaps.blood` or `whole.blood`, scan `apple-browsers` twice: as a whole, which has to stay quiet, and only its folder `iOS`, which has to warn and to name the whole repository as the folder to scan.

Two shortcuts help with the projects. A folder `X.app` with nothing but an `Info.plist` that has the bundle id stands for the build of an app. An empty folder `.git` in the folder of an app makes that a repository of its own.
