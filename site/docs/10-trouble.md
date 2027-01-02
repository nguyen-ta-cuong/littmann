---
name: When something is off
title: Something *off?*
about: Answers for when Littmann finds nothing, shows no modules, or cannot open an app.
lead: Most of these come from a file that is missing, or from another build.
---
## The main executable is one block {#one-block}

There is no linker map of this build. Xcode writes one only when `LD_GENERATE_MAP_FILE` is `YES`, and writes the next one over it. [How to get one](/docs/#linkmap)

If you have a map and Littmann leaves it out, it is of another build. Archive again, and open that archive before you build anything else.

## “Not in the LinkMap” {#not-in-linkmap}

A linker map lists code and data. A binary also has a table of symbols, a signature, and empty room between its parts, which belong to no module. That is normal.

## Nothing is unused {#nothing-unused}

- Is the project folder added? Without it, nobody can say what is used.
- Does some file list the names of all images? A generated list that Littmann does not know makes everything look used.

## Something is called unused, and is not {#wrong}

- **Is all of your code there?** Littmann knows what is in the project folder, and the packages that the project takes from other repositories. When a part of the app is missing, a note names it. Click **Use all** below the project folder. When that is not there, check out what the note names. If you build the app from a workspace in another folder, drop that on the window.
- **Does something in `node_modules` use it?** Littmann leaves that folder out, and most others that git ignores. [What it leaves out](/docs/inputs/#left-out)
- **Does another app of the project use it?** Then the finding names that app, and says that you should not delete the file. When a note says that none of the apps in the project is the opened one, the findings are about all of them.
- **Is it “check first” or doubtful?** Then it could not see everything. A doubtful one says which file builds such names, and “check first” says what to look for: a lookup by a variable, a file with the name in it, or a library whose code is not on your disk. When that is a package, let Xcode fetch it, and refresh Littmann with <kbd>⌘R</kbd>, so that it searches that code as well. The first lookup, and the part of the app that is missing, are under **Notes** on the right.
- **Does the name come from a server?** Nobody who reads the project can know that.

If none of these is the reason, it is a mistake in Littmann. Please [report it](https://github.com/nguyen-ta-cuong/littmann/issues/new?template=wrongly-unused.yml), with a few made-up lines that show it.

## Code is called dead, and is not {#dead-code}

Is it “check first”? Then the text says what Littmann could not follow. Is it certain? Then nothing in the project folder uses it. Look for who does, and by what name. Of any name that you can think of, [the command](/docs/cli/#install) says whether the project has it, and who uses it:

```bash
littmann dead-code . --about LegacyBanner --format markdown
```

When a server, a web page or another app asks for it, no source says so. Write `// littmann:keep` above it. [What nobody can see](/docs/dead-code/#limits)

When something in the project does use it, and Littmann calls it certain, that is the kind of mistake we want to know about most. [Tell us on GitHub](https://github.com/nguyen-ta-cuong/littmann/issues/new?template=wrongly-unused.yml), with a few made-up lines that show it.

## An app cannot be opened {#cannot-open}

- An `.ipa` has to have exactly one app in it, in the folder `Payload`.
- An `.xcarchive` has to be of an app. Archives of frameworks have none.
- Littmann is made for iOS apps. A Mac app opens as well, but what it says about it means little.

## An app from the App Store {#store}

It opens, and its sizes are right. Apple has encrypted its code, so the download size runs high, and nobody can say which module something is from. It is made for no particular device, so it has the images for all of them, and is usually larger than what one iPhone gets. It runs in no simulator, so a [launch](/docs/launch/) can only be recorded by whoever has the project.

## The App Store does not answer {#app-store}

- **ipatool is missing or too old.** The button on the screen has Homebrew install or update it. In a terminal, `brew install ipatool` does both, also when the old one came from somewhere else. Without Homebrew, get it from [brew.sh](https://brew.sh/) first, and click **Look again**. Every version before 2.8.2 is too old, because it cannot accept new terms of the App Store.
- **You have signed in with `ipatool auth login`, and the app does not know.** Open the screen **App Store** again.
- **The sign-in fails.** Use the password of your Apple Account itself, not one for a single app. Apple sends the code to your other devices, or to your phone, and takes it three times at most. The first sign-in can take a few minutes, and `files.pythonhosted.org` has to be reachable for it, which the network of a company may not allow. ipatool [fetches a library](/docs/privacy/#network) from there.
- **“macOS did not let ipatool into the keychain.”** After an update of ipatool, macOS may ask whether it can still read what it has kept there. Choose **Always Allow**.
- **“The App Store has new terms that ipatool could not accept.”** Get any free app in the App Store itself, on your Mac or your iPhone, with the same Apple Account. Apple shows you its terms there. Once you have accepted them, click **Try again**, or run the command once more.
- **An app is not there.** It may be in the App Store of one country and not in that of your account. Downloads always come from that one. Apps for the Mac and the Apple TV are not listed.
- **Apple wants no more questions.** Wait a minute. Each name of an earlier version is one question.
- **“Another ipatool is still at work.”** There can only be one at a time, for the app, the command and every agent together. One of them is downloading something. Try again when that is done. An `ipatool` that you start yourself in a terminal does not wait for the others, so let a download finish first.

When something else is wrong, try the same in a terminal, such as `ipatool auth info`. What fails there as well is for [the people behind ipatool](https://github.com/majd/ipatool/issues).

## A launch cannot be recorded {#launch}

- **“… ended before it had launched”**, or before it was active. Some apps end at once when their build has no signature, because they have no app group and no keychain then. Let Xcode sign the build to run locally, which it does by itself, and do not turn signing off with `CODE_SIGNING_ALLOWED=NO`. The app **Console** has the crash report.
- **“what ran was another build of …”** Something has put another build of the app into that simulator while it was recorded: a click on **Run** in Xcode, or an agent that works on the same app in another folder. Record again in a simulator that nothing else uses.
- **“… was not active after 60 seconds …”** A question of iOS can lie over the app, such as the one about notifications. Start the simulator first, since one that runs already goes on after a recording. Then record, and answer what iOS asks. On a slow machine, `littmann record --wait 300` waits longer.
- **“… went off before the recording was done …”** Since Xcode 27, quitting Device Hub turns off every simulator, also one that it does not show. Leave it open until the recording is done, or choose **Quit and Keep Simulators Running** in its menu (<kbd>⌥⌘Q</kbd>). Closing its window does no harm.
- **Nothing has a name.** The recording needs the linker map of the very build that is started, and not that of your archive. `LD_GENERATE_MAP_FILE=YES` behind `xcodebuild` makes Xcode write one.
- **Binaries have no linker map.** Frameworks have [their own](/docs/launch/#linkmaps). What runs in one without is counted, and you need no new recording for it.
- **It is a Debug build.** Those run other code. Build for **Release**.
- **“… was built again while it was recorded …”** Xcode has put another build into its place meanwhile. Wait until Xcode is done, and record once more.
- **“the recorder cannot watch …”** The app copies its own code while it runs, as some SDKs do to change it. Nobody can record it here.
- **There is no build for the simulator,** because a library of the app has none. Then nobody can record it here.
- **The numbers differ from start to start.** An app that shows its welcome screens once, or asks a server what to show, does not do the same each time. Bring it to where people are when they start it, and record more launches.
- **You cannot see the simulator.** It runs without a window. **Show simulator** on the tab **Launch** opens one, before a recording or in the middle of it. There you can sign in, or answer what iOS asks. In a terminal, the message about an app that was not active has a command for the same. A simulator that was on before a recording stays on, and so does one that you have opened with **Show simulator**.

## A catalog is one block {#catalog}

Apple’s tool `assetutil` looks into asset catalogs, and it comes with Xcode. Install Xcode, start it once, choose it with `sudo xcode-select -s /Applications/Xcode.app`, and refresh with <kbd>⌘R</kbd>.

When the notes say that a catalog took too long, it is a very large one: `assetutil` gets 15 seconds for each.

## macOS does not want to open Littmann {#gatekeeper}

The app from this site is notarized by Apple, so macOS only asks once whether you want to open something from the internet. When it refuses, the copy is not from here. Do not open it, and take [the one from here](/{{DOWNLOAD}}). Only for a copy that you built yourself on another Mac, open **System Settings → Privacy & Security**, scroll down, and click **Open Anyway**.

## Nothing here helps {#report}

[Open an issue on GitHub](https://github.com/nguyen-ta-cuong/littmann/issues/new/choose), and say which version you have and what you did. Leave out names, code and files of an app that is not public. A security problem goes to the people behind Littmann [in private](https://github.com/nguyen-ta-cuong/littmann/security/advisories/new).
