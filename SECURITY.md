# Security

## Report a problem

Please report it in private, with [Report a vulnerability](https://github.com/nguyen-ta-cuong/littmann/security/advisories/new) on GitHub. Only the maintainers can read that. Do not open an issue for it.

Say which version you have (`littmann --version`), what somebody could do with the problem, and how to see it. A small file or a few commands help more than a long text. Without an account on GitHub, write to security@littmann.dev.

You get an answer within a week. When it is a security problem, the fix and an advisory come out together, with credit to you if you like. When it is none, you learn why. Please keep the details to yourself until the fix is out, or for 90 days.

Fixes go into the newest version. Older versions get none, and the app offers the newest one by itself if its user allowed that.

## What counts

Littmann opens files that strangers may have made, takes files out of Xcode projects, and can replace itself with a newer version. So these are security problems:

- **Input.** An `.ipa`, an asset catalog, a linker map, a project, a source file, a snapshot, a recording of a launch or an order file that makes the program crash, read outside of its memory, run a command, or work without end. The program itself starts nothing but programs of macOS and Xcode (such as `assetutil`, `curl`, and for a recording the compiler and `simctl`), the app that is recorded, `ipatool` for the App Store, and Homebrew when somebody has it install that. A click on **Build and record** has Xcode build the project, which runs its build scripts. The scripts of the [skill](skills/littmann/scripts) also start `git` and `xcodebuild`, and `prove.py` builds the project that it is given, which runs that project's own build scripts. Its macros and plug-ins run as well, and Xcode asks about none of them, so `prove.py` is only for code that you trust.
- **Changes.** Anything that makes the app delete or change a file which its user did not choose, or a file outside of the project, or that leaves no way back.
- **Updates.** Anything that lets another program take the place of the app. It takes only what has the same signature as the copy that is running and is notarized by Apple.
- **The network.** Any connection of `littmann` but for `littmann store`, which is also what an agent uses through `littmann mcp`, any question to the App Store that nobody has asked, and any other connection of the app that its user did not allow. Also anything about a project or a build in such a question, but for the bundle id of the app in the window when its user opens the screen App Store. What an app does online while its launch is recorded is up to that app.
- **Accounts.** Anything that gives the password or the code of an Apple Account to anybody but `ipatool`, that leaves one of them in a file, a log or a list of processes, or that adds an app to an account or accepts new terms of the App Store for it without a yes. On the command line `--purchase` is that yes to both, and for an agent `purchase`: it is told to ask first, and only its user can see to it that it does. A mistake in [ipatool](https://github.com/majd/ipatool) itself belongs there.
- **Jobs.** Anything in the [jobs for GitHub](skills/littmann/assets) that lets a pull request, or a script of a build, reach a secret or write to the repository.

Something in use that Littmann calls unused is a serious bug, but not a security problem. Please [open an issue](https://github.com/nguyen-ta-cuong/littmann/issues/new?template=wrongly-unused.yml) for it.

## How it is protected

- The engine has no access to files or the network. It is written in Blood, whose compiler refuses a package every capability that its manifest does not list. [Architecture](docs/architecture.md) says more.
- Every parser has fuzz tests. CI runs eight cases of each for every change. Once a week, each one searches for two minutes, and tries a thousand cases that are new. [Testing](docs/testing.md#fuzzing) says how to run them for longer.
- Littmann opens no connection to the App Store itself. The password and the code of an Apple Account pass through one sheet of the app, which keeps neither. Beyond that, Littmann sees the address of the account and the apps that it has. [The App Store](docs/app-store.md) describes how somebody signs in, and what is believed of the answers.
- [The Mac app](docs/mac-app.md) describes what is checked before a new version is installed, and every step of taking files and code out of a project.
