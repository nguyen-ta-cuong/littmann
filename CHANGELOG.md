# Changelog

What changed for the people who use Littmann. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Before 1.0, a new minor version may change what the program prints, and says so here. [`docs/formats.md`](docs/formats.md) says what `schema_version` promises.

The [short version](https://littmann.dev/docs/news/) of this list is what the app shows before an update.

## [Unreleased]

## [0.3.1] - 2027-01-02

### Changed

- **Getting a free app also works when the App Store has new terms.** ipatool accepts them for you then, and the question before that now says so: in the window, in the help of `--purchase`, in the error for an app that your account does not have, and in what an agent reads before it asks you.
- **ipatool has to be 2.8.2 or later** for everything but the search, because no earlier one can accept new terms. Until now, 2.7.0 was enough. **Update ipatool** on the screen **App Store** brings the latest, and so does `brew install ipatool` in a terminal, wherever the old one is from. With an older one, `littmann store versions`, `download` and `purchases` end with 4 and `E_STORE_TOOL`, and `status` says so.

### Fixed

- **When the simulator goes off in the middle of a recording, Littmann says so.** Since Xcode 27, quitting Device Hub does that to every simulator, unless you choose **Quit and Keep Simulators Running** there. Littmann said that the build has no signature, or sent people to a crash report that was not there.
- When ipatool could not accept new terms, the app, `littmann store` and the tools for agents say so, and what helps: get any free app in the App Store itself, where Apple shows them, and try again. Until now they passed on a sentence such as `failed to purchase item with param 'STDQ': …`.
- When Apple does not give a free app to your account although you have said yes, the app, `littmann store` and the tools for agents say so. Until now they asked for the same yes again. The code of `store download --purchase` is `E_STORE_FAILED` then, and no longer `E_STORE_LICENSE`.
- **Update ipatool** says so when Homebrew has brought no later version, and what helps. Until now the same button came back without a word.
- When macOS asks whether ipatool may read your account, as it may after an update, and nobody answers, the app and `littmann store status` say so, the command with `E_STORE_SIGN_IN`. Until now they said that the App Store did not answer, which is `E_STORE_FAILED`.
- `littmann store` no longer says of an app that costs something that `--purchase` gets it for free.
- `littmann store status --format markdown` no longer says of an ipatool that is too old that it is not on this Mac, and that nobody is signed in. Its table has `none that can be used` and `-` there, also when there is no ipatool at all.
- On the tab **Launch**, the list says at once that a simulator runs which **Show simulator** has started. Until somebody came back to the window, it said that it shuts down after the recording, and it does not. After a recording that failed, the list no longer says of a simulator that went off that it runs.

## [0.3.0] - 2027-01-02

### Added

- **What runs when an app starts.** The new tab **Launch** (⌘7) says which code runs until somebody can use the app, by module and by team, what of it is new since the last version, and from which source files that is. It also has what runs before `main`, and how many pages of code iOS reads for all that. **Record launch** starts a build in the simulator a few times and writes down what runs. Nothing in the project changes for that. Where Xcode has no such build, **Build and record** has it make one, with the command in sight before it starts, and in a folder of its own. Your archive needs no linker map: without one, the tab shows the pages of the build that was recorded. **Show simulator** opens the simulator, for whoever has to sign in there or to answer what iOS asks.
- **`littmann record`** makes such a recording in the terminal, and **`littmann launch`** says what it means for the build that you ship: `--since` compares it with an earlier one, `--project` says whose the code is by your `CODEOWNERS`, and `--budget-pages` and `--budget-before-main` stop a job when a start gets larger. An archive without a single linker map still says how much runs in each of its frameworks and what of that is new. Agents have both as tools. `record` has the new exit code 5 with `E_LAUNCH_FAILED`.
- **Order files.** With **Save order file**, or `launch --order-file`, the linker puts the code of the start side by side, and iOS reads fewer pages. `--follows` says whether it did, since a linker never tells. Do not expect too much of it: 84 pages less were 5 milliseconds on an iPhone 15 Pro, and Littmann says it when there is little to win.
- **Apps from the App Store.** The new screen **App Store** (⇧⌘O) finds apps by name or link, and shows how large each is in the App Store, without an account. **Get and analyze** downloads one, says how many percent are here, and opens it. **Get and compare** puts the version that people have now beside the build that you have open. **List versions** gets earlier ones, for the tab **History**. Downloads go through [ipatool](https://github.com/majd/ipatool), which one click has Homebrew install, and with your Apple Account. The password goes to ipatool alone. An app is added to your account only after a yes.
- **`littmann store`** does the same in the terminal: `search`, `versions`, `download`, `purchases` and `status`. It has the new exit code 4 and five codes that begin with `E_STORE_`.
- **`littmann mcp`** gives agents everything as tools, over the Model Context Protocol: measuring, asking, comparing, dead code, launches and the App Store. `claude mcp add --scope user littmann -- littmann mcp` sets it up, and **Copy agent setup** in the app copies that line, with the path of the program in the app. No tool can sign in, or tells whose account it is.
- The app has a menu **File**, with **Open App…** and **App Store**.

### Changed

- **`littmann store` goes online,** to ask Apple, and so does `littmann mcp` when an agent uses that through it. Until now, no command did. All others still never do. [Privacy](https://littmann.dev/docs/privacy/#network) says who hears what, and how to check that.
- Whoever gives all LinkMaps that Xcode has written no longer gets a warning for each package. Xcode makes one object file of most packages, with a LinkMap of its own, which says nothing about the app.
- `--save-snapshot -` ends with 2, as `--patch -` does. It saved a file with the name `-`.

### Fixed

- **An image is no longer certain to be unused when a script, a test or a list goes through its folder in the catalog,** as in `cp "$BRAND/logo.png" App/Assets.xcassets/Logo.imageset/brand.png`. It was `high` unless something named the image as well, and the script broke after one click. Now it is `medium`, and the finding names the file. What fits a path that is open in some part, `App/Assets.xcassets/${BRAND}_logo.imageset` or `App/Assets.xcassets/Flags/$CODE.imageset`, is `low`.
- **What servers, hooks of git and tests of the screens have in folders with a dot in front counts as well,** such as `.circleci`, `.husky` and `.maestro`: a file by its name, and an image by its folder in the catalog.
- **Code in a source that a script writes again is no longer certain to be dead when the script begins in another folder.** `gen.py > "$ROOT/App/Keys.swift"`, `File.write("../App/Keys.swift", …)` of a `Fastfile` and `ios/App/Keys.swift` from the root of a repository did not count. A patch then took out what only this source used, and after the next run of the script the app no longer compiled.
- A script with a letter in it that is no UTF-8, such as the `é` of an old one, is read for dead code. Before, nothing that it writes, copies or compiles counted.
- A script with a name in it that never ends, `a.swifta.swift…`, no longer fills the memory.
- Of an app from the App Store, the tab **Symbols** no longer says to build it with a linker map, which only its developer can do. The tab **Binaries** says in full that its code is encrypted. That word was cut off.
- In Kotlin, C# and Dart, `"home@${scale}x.png"` makes an image `Icons/home` `medium`, and so does `String.format("home@%dx.png", scale)` of Java, as `"home@2x.png"` did.
- An app whose target is called otherwise than the app, such as `MyApp-iOS` for `MyApp`, has its owner. With a linker map, its own module and the bytes of it were `@unowned`, whatever the `CODEOWNERS` said. So was the executable of an app beside which the project makes another one of that name, as for the Mac, that belongs to another team.
- The app also finds the packages that Xcode has fetched for a project when a folder on the way to it has an accent in its name, such as `été`. Xcode can note such a name in another form of Unicode than the disk. Then the code of these packages was missing, and no image and no file was certain.
- Without `TMPDIR`, as in some jobs, copies of asset catalogs go into a folder in `/tmp`. Littmann no longer takes one there that belongs to somebody else, who could have read them.

## [0.2.3] - 2027-01-01

### Changed

- **esc** clears the search on the tabs **Symbols** and **Code** too.
- When there is a slip in `.littmann-dead-code.json` or in the list for `--decisions`, the message says near which line. A comma too many was hard to find in a long list.

### Fixed

- **A comment that asks for code to stay now counts for all of the code that it is about.** Before, some of that could be `high` all the same, and a patch or one click took it out:
  - Right above several declarations with no empty line between them, `// Do not remove` is about all of them. Each extension still needs a comment of its own.
  - A heading, `// MARK: - Do not remove` or `#pragma mark - Do not remove`, is about everything up to the next heading of its level, or the end of the type or of the branch of an `#if`. One that only says what stands there, such as `Used by the table view`, `Reminders` or `Save for later`, counts for the next declaration alone.
  - Above an `#if` or behind it on its line, a comment is about everything up to the `#endif`, and at an `#else` about that branch.
  - Above an extension, or behind the bracket that opens an extension or a type, it is about all that is in there, also in the types inside of it. Above a type that is in use, `Do not remove` and the like are about its members as well.
  - Above everything else in a file, it is about the whole file also in `/* */`, below an `#if` around all of it, and behind the mark that some editors put in front of a file. A word such as `permission` no longer makes it a license.
- **More comments ask for something:** `for backward compatibility` as well as `backwards compatibility`, `for compatibility`, `still needed`, `needed until`, `needed because`, `unused, but …`, `don't touch`, `never remove this`, `must not remove`, `do not rename, move or remove`, and what can go later, such as `Remove this once the kiosk is gone`, `Once the kiosk is gone, this can be removed`, `Can be removed after …` or `TODO: Remove in version 5`. `Don’t remove` counts with the apostrophe that many programs write, and so does `Do not remove any of these.` with nothing behind `these`.
- A source that no target compiles is no longer `clear` when it says at its top why it is there, or when a comment in it forbids to remove something. The comment is the reason then.
- A comment that asks for something behind a million slashes on one line no longer keeps the search for dead code busy for many seconds.
- **⌘⌫ moves a file to the Trash only on the map.** On the tabs **Binaries** and **Symbols**, it moved the file of the finding that was open on the map behind them, which nobody could see there.
- "Nothing changed its size" stays between the sidebars. In a window of 900 to 1,119 points, it lay over the left one, and in the smallest ones its beginning was cut off.
- **esc** on the tabs **Binaries**, **Symbols** and **Code** no longer leaves the folder that is open on the map behind them.
- **⌘Z** does what **Undo** in the message does, on every tab. On **Changes** and **History** it did nothing, and after code was removed it could bring back files instead.
- A project without an app stays on its code when somebody presses **⌘1** to **⌘5**. There are no tabs then, and the keys led to a screen that asks for an app and does not say the way back.
- A constant can get its value from a closure between brackets, `load({ Theme.logo = $0 })`. An image that `UIImage(named: Theme.logo)` asks for was certainly unused all the same.
- **`UIImage(named: String(name ?? ""))` can ask for any image.** So can whatever else code makes a text of within the call, `String(path.split(separator: "/").last ?? "")`, `.init(name ?? "none")` or `[NSString stringWithString:name ?: @""]`, and for files it is the same. All images or files were `high` beside such a line, and are `medium` at most.
- SceneKit takes the name of a picture where it takes a color, as in `material.diffuse.contents = name`. No image is certain beside such a line anymore, unless a word in it speaks of a color or of a picture that is there already.
- **A path that C, C++, Kotlin, C# or JavaScript puts together behind the folder of the app can end in any of its files, so no file is certain beside it.** Littmann knew only how Swift and Objective-C get that folder. In the other languages, files in use could be `high` and go to the Trash with one click. Now it knows `CFBundleCopyResourcesDirectoryURL` and its like, `SDL_GetBasePath()`, `NSBundle.mainBundle.resourcePath + "/" + name`, `Path.Combine(NSBundle.MainBundle.BundlePath, name)`, `RNFS.MainBundlePath + '/' + name`, and what react-native-blob-util, react-native-file-access, react-native-pdf, expo-file-system, Cordova and .NET MAUI have for it. A pattern such as `*.json` behind that folder can be any file as well.
- **A page, a script or data in a text of Swift, Objective-C or C++ counts on one line as on many.** A whole name in quotes there is in use, `"<img src='map.png?v=2'>"`. One of which a part comes in later makes the files that fit doubtful: `"show('map_\(harbor)')"`, `"{\"icon\": \"map_\(harbor)\"}"`, the same with `%@` in Objective-C, in pieces that a `+`, a stream of C++ or the next line of code puts together, and in a picture of Markdown, `"![Map](map_\(harbor))"`. In Kotlin, C# and JavaScript, `"{\"icon\": \"map_$harbor\"}"` does so too.
- **An image or a file is in use when its name is written with escapes.** `Image("caf\u{e9}")` in Swift, `@"caf\u00e9"` and `"caf\xc3\xa9"` in Objective-C, `Flags\/de` as the `JSONEncoder` of Foundation writes it, `caf\u00e9` as `json.dumps` of Python does, `caf&#233;` in a property list, a screen or a page, `\65e5` in a style sheet, and `my\ photo.png` in a script: each of them names one now, and so in the other languages that Littmann reads. When code puts such a name together, `"caf\u{e9}_\(n)"` or `"my%20photo_\(n).png"`, the images that fit are `low`. All of these were `high`, and could go to the Trash with one click.
- **An image in a folder of a catalog that provides a namespace is in use when Objective-C asks for it by its symbol,** `ACImageNameIconsClose` for `Icons/close`. When the catalog provides a namespace itself, the name with it counts as well.
- An image in such a folder, `Icons/home`, is `low` when only the folder comes in later, now also in Kotlin, C#, JavaScript, data and settings, as it was in Swift and Objective-C: `"$theme/home.png"`, `$(THEME)/home`. It is `medium` when `home` stands behind another folder somewhere in the project, or by itself in Kotlin, Java, C# or Dart, as in `Path.Combine(theme, "home")`, and the finding names the file. It was `high` in both cases.
- `"icon@{scale}x.png"` in C# and in data, and `icon@{2,3}x.png` in a shell, make `icon@2x.png` `low`, and `UIImage.animatedImageNamed("\(name)_run_", duration: 1)` does so with the numbered pictures that fit. In other languages than Swift and C, a name with a `=` in it, as Figma exports them, or with more than two blanks counts as well when a part of it comes in later.
- **A sprite in an atlas that provides a namespace is in use when code names it as Xcode does,** `Ships/ferry`. Littmann looked for `Ships.spriteatlas/ferry`. Beside an app, the finding says what the sprite takes there.
- **The sprites of an atlas are `low` when code puts the name of the atlas together,** `SKTextureAtlas(named: "Level_\(n)")`, and `medium` when a pod, a closed library or a file of a kind that Littmann does not know has that name. They were `high`.
- **A number in a name can get its width later:** `String(format: "frame_%0\(digits)d", i)`, `"frame_%0*d"` and `@"icon_%" PRIu32`. A format also has two percent signs for one, `"sale_%d%%"`. The images that fit were `high`, and are `low`.
- **A `Makefile`, a `Fastfile`, a `CMakeLists.txt`, code in a language such as F# or Rust and other files of kinds that Littmann does not know make what fits `low` when they have a name with a variable in it,** as in `cp icon_$(BRAND).png there`.
- Names count in more places: in a whole text within a text (`"{\"icon\": \"hero\"}"`, `"show('hero')"`), in pages without quotes within code (`<img src=hero>`, `url(hero)`), in property lists of the old form, in CDATA, in cases such as ``case `my photo` ``, as several words without quotes in scripts, YAML, `.xcfilelist` and the inputs of a build phase, in `${LOGO:-hero}` of a shell, and in `s/__LOGO__/hero/` of `sed`. A name in the scripts before and after an action of a shared scheme, or in a `.env` that git does not ignore, makes the finding `medium`. What a macro of C puts together, `@"icon" @#name`, and what a pattern of a shell with the ending of a file can mean, `cp icons/icon_*.png there`, is `low`. So is what fits `icon: icon_${id}.png` in a text over many lines of JavaScript, Kotlin, Java, C#, Dart or Python, whatever its first line says.
- An image that only a sentence has in quotes, `Open "Settings" to allow it.`, is `medium`, and the finding names the file. It was `high`.
- An image whose name has letters like `é` is `medium` when a closed library, a database or another file of a kind that Littmann does not know has that name in it, in whichever form of Unicode the disk has it, and `low` when a library puts it together.
- An image or a file with a name of 15 letters or fewer, where `é` counts as two and `日` as three, is `medium` at most beside more closed libraries in Swift: those that ask through SpriteKit, SceneKit, RealityKit, MetalKit, `Label` or `CFBundleCopyResourceURL`, also when it is a static library in the project.
- A path into the app to which something is added that is changed first, `Bundle.main.bundlePath + "/" + "Film.MP4".lowercased()`, can lead to any file, and so can a list of files by an ending that is put together. No file is certain beside them.
- A name in an address counts without what stands around it: `map.png?v=1.2`, `film.mp4#t=0.5`, `app:map.png`, `my%20map_${harbor}.png`, and `"app:map_\(harbor).png?v=2"`.
- `std::format("map_{}.png", harbor)` and other formats of C++ with braces make the files that fit doubtful, and so does a scale that comes in later, `badge@\(scale).png`.
- More calls count as lookups by a variable, so that nothing they can ask for is certain:
  - `{uri: name}` of React Native for films as well as for images, also as `{width: 24, uri}` or with a comment in front of it, `<Image src={name} />`, and what a script gives react-native-video, lottie-react-native and expo-image as `source`, and `useImage` of react-native-skia.
  - `LottieAnimationView(dotLottieName: name)` and `DotLottieAnimation(fileName: name)`. What Lottie finds by a name, as in `LottieAnimation.named(name)`, can also be a data set of a catalog.
  - `loadGif(asset: name)`, `SelectedMarker("Pier", image: name, …)` of iOS 27, `path(forAuxiliaryExecutable: name)`, `UIImage.FromFile(name)` of C#, and `SKTexture.textureWithImageNamed(name)` of Kotlin.
  - `CTFontManagerRegisterFontsWithAssetNames(names, …)`, `MDLTexture(cubeWithImagesNamed: names)` and `SKTextureAtlas.preloadTextureAtlasesNamed(names)`, also when the names in the list are written down.
  - In Kotlin, calls without the bundle in front of them, `with(NSBundle.mainBundle) { pathForResource(name, "json") }`, and functions that are handed on, `names.map(UIImage::imageNamed)`.
  - In Kotlin, C# and JavaScript, `imageNamed("$name.png")`, since iOS finds the image `map` of a catalog by the name `map.png`, and a name with a capital in a call, such as the property in `FromBundle(FileName)`, or a constant in capitals, `{uri: LOGO}`, unless the same file says once and for all which text that is.
- Files that `CFBundleCopyResourceURLsOfType` lists by their type are in use, and so are those that `pathsForResourcesOfType` lists in Kotlin and `PathsForResources` in C#, or they are to be checked when that code lies beside the project. With an empty extension, or with one that does not stand in the call, such a call can list every file, so none is certain beside it, in Swift and Objective-C as well.
- JavaScript, Kotlin and C# beside the folder of the project count more like code in it: `${name}.json` there makes every `.json` file `medium`, unless the same text says that it is the address of a server, `https://a.test/${name}.json`, or the code lies in `android`, `androidMain` or `src/test`, or is Kotlin in another folder that Gradle has for Android, for a server or for tests, such as `src/main` or `src/commonTest`. JavaScript and C# of a server count, since they look like those of an app. A lookup by a variable there also counts for what several apps of the project share.
- When only the extension of a name is known, the finding says in which file: "Check whether Files.kt asks for it".
- A file that was made to take for ever, such as a script full of brackets that nothing closes, takes seconds. When nobody can read it to its end in that time, nothing is certain beside it.
- `try_job.py` says in one line what is wrong when it cannot read a file, or when the file is no workflow or has a job that it cannot run. It ended with a traceback.
- When a storyboard has an AR view, a room capture view, a location button, a Look Around view or an old iAd banner, the last code that uses its framework is no longer certain. Without that code, the app could lose the framework and crash when it loads the storyboard.
- `dead-code --patch --format markdown` no longer shows a command for an empty patch, which git refuses with "No valid patches in input". It says why the patch is empty, and what to do next.
- Another worktree of the repository in a hidden folder such as `.worktrees` no longer counts as a part of the project. Names in its scripts kept dead code off the list, and with more than 50,000 files in there nothing was certain.
- The pages of `summary` and `diff` no longer say "Frees 0 bytes" about a build setting or something else whose size nobody knows yet. They say that only the next build can tell.
- An error in the terminal is always one line of plain text. A name from a file could break it in two, or color all that came after it.
- A property list that somebody made to keep programs busy no longer does, neither in an app nor in a project. An `Info.plist` of 1.6 MB, in which all keys are one long text, took half a minute to read.
- A workspace with thousands of groups in groups no longer fills the memory of the Mac. One of 720 KB took 800 MB, and one of twice the size four times as much.

## [0.2.2] - 2026-12-31

### Added

- The sources are public, under the [Apache License 2.0](LICENSE). The app, the website and the skill have that license in them.

### Fixed

- **The app no longer disappears when you quit, cancel or open something else while it looks through a project for dead code.** The program `littmann` could end the same way, without an answer, when a source got shorter while it was read.
- **A name with another text in its braces counts as a whole,** as in `"${ids["de"]}_flag"` of Kotlin and Dart, `$"{ids["de"]}_flag"` of C#, `` `${dark ? `night` : `day`}_logo` `` of JavaScript, and `f"{ids['de']}_flag"` of Python. What stood behind the braces was lost, and so was a change of the whole text, such as `.lowercase()`. An image or a file in use could be `high` that way, and go to the Trash with one click.
- `URL(fileReferenceLiteralResourceName: name)` asks for a file by a variable, so no file is certain beside it.
- A damaged project file or workspace, with a letter like `é` where `com.apple.product-type.` or a colon should be, no longer ends the program without an answer.
- The app quits within a second, also in the middle of an analysis. Before, it waited without a window until Apple's `assetutil` was done with a catalog, for up to 15 seconds, or until all of a very large project was looked through.
- An archive that Xcode has just made no longer stays without its size on the start screen when its analysis is quicker than the list, and **History** no longer says "Measuring 1 more" for ever when a comparison has found out that size.
- `try_job.py` no longer minds what your settings for git say about hooks, line ends, colors and diffs, and works when a git hook starts it.

## [0.2.1] - 2026-12-30

### Security

- **The job for GitHub that takes dead code out has two parts now, on two machines.** Before, a script that ran in the build, even one of a package, could leave a hook or a changed `PATH` behind and get hold of the token that can write to the repository. Now the machine that builds can only read, the repository as well as its caches. The other one runs nothing of the project, and opens no pull request with a patch that changes more than code and the Xcode project or puts in something new. If you copied `remove-dead-code.yml` before, [copy it again](https://littmann.dev/docs/ci/#remove).
- `prove.py` and `measure.sh` keep their copies and builds where only you can read them, also when `TMPDIR` is not set. Before, that was `/tmp`.

### Added

- `summary --packages PATH` searches checked out packages for the names of images and files, as `dead-code` does. `measure.sh` gives it those that its build has fetched.

### Changed

- **An image or a file is `medium` at most while the code of a library that the app uses is not here,** since that could ask for it by its name, as many SDKs do with their settings. The new warning `W_PROJECT_LIBRARIES_MISSING` names them. The app finds the packages that Xcode has checked out by itself, and **Copy agent query** says where they are. A library that only tests, tools or another app of the repository need does not count.
- So is one with a name of 15 letters or fewer, when a framework without its sources asks for images or files. Swift writes such short names into its instructions, where no search finds them.
- Libraries that a package gets from a server without their code are searched too, where Xcode keeps them: in `SourcePackages/artifacts`. When the server did not answer and nothing is there, they are missing. In `Pods`, `Carthage/Checkouts` and packages, so are JSON, property lists, screens and pages, and not only code.
- Names that are put together outside of Swift and Objective-C make what fits them doubtful as well: `splash_$(BRAND)` in a property list or a setting, `logo_$BRAND.png` in a script, `` `flag_${code}` `` in JavaScript, `"flag_$code"` in Kotlin. A variable there makes all images `medium`, as in `<Image source={{uri: name}} />` of React Native.
- Scripts in the app (`.sh`, `.py`, `.rb`) are `medium` when code opens files by a variable, since an app can run its own.
- In Markdown, a word with a name after an `@` stands in code, such as the owner `@design`. As plain text in a comment, GitHub sends a message to whoever has that name, and `@unowned`, `@main` and `@1x` are accounts there.
- `ENABLE_BITCODE = YES` has low severity, because Xcode 14 and later ignore it.
- `try_job.py` runs all jobs of a workflow, each in a clone of its own, with their outputs, artifacts and `permissions`. It also knows the `env` of a whole workflow, and the `working-directory` of a step.

### Fixed

- A run no longer lists the whole folder for temporary files. With 0.2.0, that could take longer than the analysis.
- **Images in a folder of a catalog that code asks for by a name in parts, as in `Image("Flags/\(code)")`, are `low`.** They were `high`, and could go to the Trash with one click. With an extension, as in `UIImage(named: "Icons/home.png")`, the image is in use.
- Files that code lists by an ending in capitals are in use: `paths(forResourcesOfType: "JPG", inDirectory: nil)`.
- More lookups count as lookups by a variable, so that no image is certain beside them:
  - only the extension or the scale of the name is written down: `"\(name).png"`
  - one of two answers is unknown: `on ? "sun_on" : "\(name)"`
  - the name is changed after it was built, `"Flag_\(code)".lowercased()`, or something comes behind a format, `String(format: "%@_icon", kind) + size`
  - it is made a text of, `.init(name)`, or is the key of a translation, `NSLocalizedString(name, comment: "")`
  - `self.init(name)` in an extension of `Image`, and a property list that takes the name from a setting which nothing in the project says
- A choice between two symbols, `Image(on ? .sun : .moon)`, is no lookup by a variable anymore.
- Names of images are found in more places: in Markdown, also on pages that the app shows and with `%20` for a space, in binary property lists, in intents, in extensions of `ImageResource`, in texts that C joins (`kBrand @"Logo"`), as the raw value of a struct, through the lists of SwiftGen (`Asset.allImages`), through another name for `Image`, and in more calls of MapKit, SceneKit, Lottie and SwiftUI.
- Symbols of names with accents, other alphabets or emoji are those that Xcode makes: `naïve` is `.naïve` in Swift and `ACImageNameNave` in Objective-C.
- `summary` takes the SDK of the Xcode that `DEVELOPER_DIR` names, as `dead-code` does. The command in `dead_code.drilldown_cmd` repeats its `--workspace` and `--packages`.
- An answer about code in `.littmann-dead-code.json` no longer makes an image certain that a missing source may use, and neither does a mistake in that file.
- Littmann notices when a local package in a folder with an `@` in its name is not there.
- A page or a script that the app ships asks for the files beside it: `img.src = name`, `<img src="{{name}}">`, `url(${name})`.
- When somebody starts the job that takes dead code out on a branch other than the default one, its pull request goes into that branch. Before, it went into the default one and brought along everything else from there.
- A pull request from a fork whose branch is called `littmann/dead-code` does not keep that job from its work anymore.
- Of several places that could build a name, a finding names the one that says most about it, and not the first.
- Stickers, icons for Apple Vision Pro, passes and compiled models are taken as a whole. Before, their parts could look unused.
- A file with thousands of brackets that never end no longer takes minutes.

## [0.2.0] - 2026-12-30

### Added

- **Dead code.** `littmann dead-code PROJECT` lists the Swift and Objective-C code that nothing uses, with how certain each entry is and what speaks against it. It needs no build and no index.
- `--patch` writes a patch for `git apply` that takes out what is certain, `--only` and `--also` pick others, and `--verify` says afterwards whether everything is gone, also from a built app with `--artifact`.
- `--about NAME` says whether something is used, and by whom. `--doubts` lists the places that ask for names while the app runs, and `--settle` and `--keep` answer for one run.
- `.littmann-dead-code.json` keeps such answers in the project, and what a team wants to keep. `// littmann:keep` above a declaration keeps that one.
- `--baseline` with `--fail-on-new` lets a CI job fail when a pull request adds code that nothing uses. `--format github` shows that at the lines.
- The app has a tab **Code** with every line of an entry before it goes, **Remove code**, and **Undo**. It also opens the folder of a project without a build.
- The skill for agents proves a removal in a copy of the project: it builds the app before and after, asks the compiler's index, and runs the tests. Two jobs for GitHub Actions are ready to copy.
- `littmann agent-guide COMMAND` prints only what one command needs.
- The app and the website have the licenses of the work of others that is in them.

### Changed

- **Images and files are certain less often, and rightly so.** They are `high` only when every name that the code asks for can be read and when no source, pod or submodule is missing. The machine code of frameworks, pods, and the rest of the repository are searched for their names as well. So are `build`, `Carthage/Checkouts`, and sources that a target takes although git ignores them. What else git ignores stays out.
- `summary` with `--project`, snapshots and `query` cover dead code.
- What makes a project look incomplete comes first among the warnings, and `diff` says everything that it did not compare, whatever `--top-n` is.

### Fixed

- `--save-snapshot` only replaces a snapshot. It also took any JSON that began with the version of a schema.
- `--include-pods` reads the pods of a repository whose `.gitignore` names them.
- Copies of asset catalogs that an interrupted run has left are removed by the first run that comes an hour or more later.
- **Move to Trash** leaves the last resource of a package target, whose code would not build without one.

## [0.1.4] - 2026-12-27

### Added

- **Move to Trash** for unused images and files, which also takes them out of the Xcode project, and **Undo** for each of them.
- The app looks for new versions of itself, once a day after a yes or from its menu, and installs them. It takes only what has the signature of the same maker and is notarized by Apple.

### Changed

- The command and the skill for agents are inside the app, so one update brings all three.

### Fixed

- Names with accents, frames of an animation, `@2x` names, raw values of enum cases, scenes and web pages no longer make a used file look unused.

## [0.1.3] - 2026-12-26

### Added

- Red blood cells on the map show how much of each part could go.
- `other_app_resource`: what only another app of the project uses is one finding for that app, and no longer one for each file.
- `source_paths_install_bytes`: a finding about several files says what each one takes, and lists the largest first.

### Changed

- Each small image counts with its share of the sheets that Xcode packs images into. `sheet_bytes` and `sheet_pixels` say how much of its size that is.
- Versions before this one cannot read snapshots with `other_app_resource`.

## [0.1.2] - 2026-12-26

### Changed

- Of several apps in one project, only the one that is opened counts. `project.other_apps` names the others.

## [0.1.1] - 2026-12-26

### Added

- `--workspace`, for a workspace that lies outside of the project folder. In the app, a workspace above several repositories leads to the repository of the app.

## 0.1.0 - 2026-12-26

The first version: the map of an app, the rules about size, the comparison of two builds, and the command for the terminal, for agents and for CI.

[Unreleased]: https://github.com/nguyen-ta-cuong/littmann/compare/v0.3.1...main
[0.3.1]: https://github.com/nguyen-ta-cuong/littmann/releases/tag/v0.3.1
[0.3.0]: https://github.com/nguyen-ta-cuong/littmann/releases/tag/v0.3.0
[0.2.3]: https://github.com/nguyen-ta-cuong/littmann/releases/tag/v0.2.3
[0.2.2]: https://github.com/nguyen-ta-cuong/littmann/releases/tag/v0.2.2
[0.2.1]: https://github.com/nguyen-ta-cuong/littmann/releases/tag/v0.2.1
[0.2.0]: https://littmann.dev/docs/news/#v0-2-0
[0.1.4]: https://littmann.dev/docs/news/#v0-1-4
[0.1.3]: https://littmann.dev/docs/news/#v0-1-3
[0.1.2]: https://littmann.dev/docs/news/#v0-1-2
[0.1.1]: https://littmann.dev/docs/news/#v0-1-1
