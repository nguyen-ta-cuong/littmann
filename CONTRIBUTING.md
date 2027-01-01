# Contributing to Littmann

Thank you for your interest. This page says what helps most, how to set up, and what a change has to keep true. Everybody here follows the [code of conduct](CODE_OF_CONDUCT.md).

## What helps most

1. **Something in use that Littmann calls certain.** People delete what is `high`, so this is the worst bug the project can have. Please [report it](https://github.com/nguyen-ta-cuong/littmann/issues/new?template=wrongly-unused.yml) with the few lines of code that use it.
2. **A wrong size, a file that cannot be read, a crash.** Please [report it](https://github.com/nguyen-ta-cuong/littmann/issues/new?template=bug.yml) with the smallest input that shows it.
3. **Unclear docs.** The [user docs](https://littmann.dev/docs/) are made from [`site/docs`](site/docs), and the docs for contributors are in [`docs`](docs/README.md).
4. **Code.** Issues with the label `good first issue` need little knowledge of the rest.

Never attach an app, a project or a snapshot of your employer. A snapshot has names of files, classes and methods. A made-up example of ten lines is better in any case.

Questions are welcome too, about how to use Littmann and about its code. [Ask them](https://github.com/nguyen-ta-cuong/littmann/issues/new?template=question.yml) as an issue.

## Before you write code

Small fixes need no announcement. Please open an issue first for anything that changes

- a field, a code or a limit in what the program prints, since scripts depend on it,
- an option, a rule, or a word in the window,
- what counts as certain.

## Set up

You need a Mac with Apple silicon, macOS 15 or later, and Xcode 16.3 or later, which the window library of Blood needs. The app bundle needs Xcode 26 or later for its icon.

```sh
curl -fsSL https://blood-lang.org/install.sh | sh -s -- --version 0.0.23
export PATH="$HOME/.blood/bin:$PATH"

git clone https://github.com/nguyen-ta-cuong/littmann.git
cd littmann
blood pkg fetch                                # once on each Mac: the packages that package.lock pins
blood check
blood build littmann.main -o build/littmann
build/littmann dead-code examples/ferry-ios --format markdown
```

Many pages here call the program `littmann`. `export PATH="$PWD/build:$PATH"` makes that the one you built, also when Homebrew has installed another.

Blood is young, and its syntax changes between releases, so use the version in [`workspace.blood`](workspace.blood). `blood guide` explains the language, and `blood guide std` the standard library. [Architecture](docs/architecture.md) shows the constructs that surprise people who come from Swift or Rust, and a table of where to change what. Blood has [highlighting](https://github.com/anomalyco/blood/tree/v0.0.23/editors) for VS Code, Zed, Neovim and Sublime Text.

## Make a change

1. Write the test first. It shows what goes wrong today. For a rule that calls something unused, it also needs a case of something similar that is in use and has to stay alone.
2. Make the change. Run the tests of its package, for example `blood test core/dead -k macro`. Blood has no formatter yet, so follow the file around you. Lines may be long, and a comment says why, in whole sentences.
3. Run what [Testing](docs/testing.md) lists for the part you changed. Some parts have a referee: a script that asks Apple's compilers whether Littmann is right.
4. Change the docs in the same pull request: [`docs/formats.md`](docs/formats.md) for anything that the program prints, [`site/docs`](site/docs) for anything that users see, `apps/cli/guide.blood` for anything that agents rely on, and a line under `[Unreleased]` in [`CHANGELOG.md`](CHANGELOG.md) for anything that people notice.
5. Finish with these three:

```sh
blood check
blood lint
blood test
```

`blood test` runs everything, which takes some minutes, and a second run is only a little faster. [Testing](docs/testing.md#run-the-tests) says how to run the packages side by side.

## What has to stay true

- **Nothing in use is ever `high`.** When you are not sure, the answer is `medium` with a reason. Something dead that is only `medium` is no bug.
- **`core` stays pure.** It reads only through the services that it declares, so the same engine runs in the app, in tests and as WebAssembly.
- **All input is hostile.** Check every length and offset before you use it, and give every loop over input an end. Add numbers from a snapshot with `saturating_add`.
- **The same input gives the same bytes**, with any number of threads, and on any Mac with the same Xcode. For dead code, the SDK in there is a part of the input.
- **`littmann` never changes a project, and puts no file there but those that you ask for. Only `littmann store` goes online,** also as a tool of `littmann mcp`. The app changes a project only after a click, with a way back for every step. It goes online for its own new version and for the App Store, and for each only when somebody wants that. [The App Store](docs/app-store.md) says who asks what there.
- **No new dependencies** without a good reason. There are none today but Blood itself.

## Pull requests

- One change for each pull request, with a title that says what is different for the people who use it.
- Say how you know that it works: the tests, and for a rule also the public projects that you tried it on, with what was found before and after.
- CI has to be green. Until your first pull request is merged, it waits after each push for a maintainer to start it. A maintainer runs the long referees before a release.
- Coding agents are welcome, and [AGENTS.md](AGENTS.md) is written for them. You answer for what you send, so read it before you do.

## License of your contribution

Littmann is under the [Apache License 2.0](LICENSE). By sending a contribution you agree that it is under the same license, as section 5 of the license says. There is no other agreement to sign.
