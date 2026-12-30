# Examples

## `ferry-ios`

The timetable of a ferry, a small app in SwiftUI with some Objective-C from before. It is made up, Xcode builds it, and it has what people find in apps that are some years old: a view that nobody shows anymore, a method that only the first design called, a banner in Objective-C, and methods that are called by a name.

Littmann also reads the files around a project, as far as its git repository goes. Around this one, these are the files of Littmann itself, and some of them say names from the example. So take a copy out of the repository first:

```sh
cp -R examples/ferry-ios /tmp/ferry-ios && cd /tmp/ferry-ios
littmann dead-code . --format markdown
```

Three declarations with 30 lines are certain. Four more with 37 lines come with something to check first: anybody can ask for a class by its name, and `Router.swift` calls a method whose name could come from a server.

See who uses something, or why nobody does:

```sh
littmann dead-code . --about Router.openLostProperty
```

Take out what is certain, and look at the result:

```sh
git init -q && git add -A
littmann dead-code . --patch /tmp/dead.patch
git apply /tmp/dead.patch
littmann dead-code . --verify /tmp/dead.patch.json --format markdown
git diff --stat
```

An image that nothing uses is in it as well:

```sh
littmann summary --project . --format markdown
```

The sizes of an app need a build. This one needs no team and no signature:

```sh
xcodebuild -scheme Ferry -destination generic/platform=iOS -archivePath /tmp/Ferry.xcarchive CODE_SIGNING_ALLOWED=NO archive
littmann summary /tmp/Ferry.xcarchive --project . --format markdown
```
