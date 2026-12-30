<!-- site/publish.sh in the repository of Littmann writes this page and the cask. A change here would be gone with the next version. -->
# Homebrew tap for Littmann

[Littmann](https://littmann.dev/) is a native Mac app that shows what makes your iOS app big, and what can safely go.

```sh
brew install --cask nguyen-ta-cuong/tap/littmann
```

This installs `Littmann.app` and the command `littmann`, for Macs with Apple silicon and macOS 15 or later. With the full name, Homebrew asks you to trust this one cask, and nothing else in the tap.

`brew upgrade` brings new versions. The app can also look for them by itself, once a day, and only does so after you said yes.

Littmann is open source, under the Apache License 2.0. Its sources are in [nguyen-ta-cuong/littmann](https://github.com/nguyen-ta-cuong/littmann), and questions and reports belong there too.
