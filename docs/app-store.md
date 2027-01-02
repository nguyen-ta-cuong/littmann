# The App Store

This document is about apps from the App Store: the screen in the window, `littmann store`, and what `littmann mcp` hands to agents. Read it before you change what is asked, who asks it, how somebody signs in, or where a download goes. How to use all of this is in the [user docs](https://littmann.dev/docs/app/#store).

## Who asks

No code of Littmann opens a connection to the App Store. Two other programs do, and only after somebody has asked for something:

| Program | What it is asked for | Account |
| :--- | :--- | :--- |
| `/usr/bin/curl`, which macOS has | Apple's public search: names, sizes, versions, prices, pictures | None |
| [`ipatool`](https://github.com/majd/ipatool), which Homebrew installs | Signing in, downloads, earlier versions, the apps of an account | The user's |

[host/macos/store.blood](../host/macos/store.blood) starts both (`StorePrograms`), and the command and the app share it. The manifests still leave out `.Net` ([Architecture](architecture.md#why-the-core-is-pure)).

`ipatool` is not part of Littmann, for three reasons. Apple does not document what it speaks and changes it now and then, and a new `ipatool` is there within days, without a new Littmann. It proves to Apple that it is a real App Store with parts of Apple's programs, which it fetches itself and which are not ours to give away. And whatever touches a password should be small, public and somebody's main concern.

Only Apple is asked. But `ipatool` runs these parts with a library, Unicorn, and fetches that the first time from `files.pythonhosted.org`, where the packages for Python are. That server sees the address of the Mac and nothing else. The [privacy page](https://littmann.dev/docs/privacy/#network) names it, so nothing here may say that Apple alone is reached.

It is looked for in the folders of `PATH` and then where Homebrew, MacPorts and Go put programs, since the Finder starts an app without the `PATH` of a shell. A folder in `LITTMANN_STORE_PROGRAMS` takes the place of all of these. The first one is taken that is no older than `LEAST_IPATOOL`. That is 2.8.2, the first version that accepts [new terms of the App Store](#new-terms). When there are any, the ones before it end with an error that says nothing about them.

## What is believed

Nothing. [core/parsers/store.blood](../core/parsers/store.blood) reads what both programs print, and its fuzz test damages that:

- What makes no sense is left out, and what no app can have (a number of 0, a size that is no number) is unknown.
- Names lose line breaks and whatever could color a terminal, and end after 200 bytes.
- Only addresses of Apple's servers are taken, and only with `https`.
- `ipatool` says in words why something failed. `WORDS` knows those that somebody can act on, such as `license is required`. A sentence can have several of them in it, and the first in that list counts: behind `failed to accept App Store terms` can stand that the session has expired, and then somebody has to sign in. All others are passed on as they are, without what stands behind a `?` in an address: the hardware address of the Mac is in there.
- What a download is, only its own `Info.plist` says, and not the App Store (`fetch_app`).

## One question at a time

Two `ipatool` at once would write over each other's cookies and account. The app, a command and the servers of several agents can all want one. So whoever starts it holds a file meanwhile, `~/Library/Caches/littmann-ipatool.lock` (`run_alone`). macOS lets go of that when they end, however they do. Who finds it taken looks again ten times a second, and says after a minute that another one is at work. The sheet for signing in holds the same file, and waits for it as long as somebody has the patience. An `ipatool` that somebody types into a terminal knows nothing of this.

Before that, everybody keeps their own questions in order:

- The app has a queue (`questions` in [window.blood](../apps/mac/window.blood)). The search goes past it, since `curl` minds nobody, and so does a look at the folder with the downloads.
- `littmann mcp` runs one tool after the other ([serve.blood](../apps/cli/serve.blood)).

Two questions wait for no file. Whose account it is only has to be read, and to sign out must not take as long as the download of an agent.

## Ending early

A worker races each question against a channel, as [any other job](architecture.md#stopping-in-the-middle). When somebody stops a download or closes the window, `ipatool` ends with everything it has started, and the folder in which the app was arriving is deleted. A download that still waits in the queue only leaves it.

`ipatool` is in a group of processes of its own, so that all of it can be ended. Control-C in a terminal does not reach it there, and neither does the signal with which an agent ends its server. So the command and the server listen for signals themselves while something is at work ([ending.blood](../apps/cli/ending.blood)). They end it, clean up, and then end by the same signal, so that a script sees that and stops as well. A terminal that closes sends one to the command, also when its streams go to files, and to the server of an agent in that terminal. Under `nohup`, a download goes on. [stop.py](../tests/ci/stop.py) tries all of that with the real program in some seconds:

```sh
python3 tests/ci/stop.py    # 21 tried, 0 failed. Twelve of these are about a recording of a launch
```

## Signing in

[signin.m](../apps/mac/signin.m) is a sheet of AppKit, because the window library has no field for a password. It starts `ipatool auth login` with a terminal of its own as its input, reads the questions that `ipatool` prints, and types the answers into that terminal. So:

- The password and the code are on no command line, in no file and in no log. Only this one file ever sees them. The rest of the app learns whose account it is, or what `ipatool` said when it did not work.
- No other program gets that terminal, not even one that the app starts while somebody types.
- `ipatool` keeps the password in the keychain, as it does for whoever uses it in a terminal. Littmann keeps nothing about the account, and no file of its own names it. The apps that it downloads do: `ipatool` writes the address of the account into the `iTunesMetadata.plist` of each.
- A text with a control character in it is refused, because the terminal would take it for a key.

The app opens the sheet after a click on "Sign in" or on something that needs an account, and never twice for one click. When the window is hidden at that moment, the sheet comes with it.

"Sign out" goes before everything else in the queue. It ends what `ipatool` does at that moment, which could sign in once more with what it still remembers. An app that ends right after the click waits until the account is forgotten.

`littmann store` and the tools for agents cannot sign in at all. They say what a person has to do (`next_step`), and never whose account it is.

## Getting an app

| Step | What happens |
| :--- | :--- |
| 1 | An empty folder is made on the same disk as the place of the app (`arrival_room`) |
| 2 | `ipatool` downloads into it, and says how many percent are here ([below](#how-far-a-download-is)) |
| 3 | The app in the file is opened. When that fails, the download has failed |
| 4 | One rename puts it in its place. Nobody ever finds half of an app, and no other file is replaced |

The app keeps downloads in `store` in [its own folder](mac-app.md#what-it-keeps-on-disk), where macOS asks nobody for permission. A file has the time at which its version came out, so the history of the app shows it in its place. The command puts it where `--output` says.

An account that does not have an app gets it only after a yes: "Get it free" in the window, `--purchase` on the command line, `purchase` in the tool. It is about the account that is signed in at that moment: when somebody else signs in, the window asks again. An agent could give that yes by itself. The guide, the tool and the skill tell it to ask first, and the user docs say that nothing else keeps it from it. What costs something does not come this way: the window offers it for no such app, `ipatool` refuses one that it knows by its bundle id, and Apple refuses the others. And when Apple does not give an app after a yes, the reason says so, and nobody is asked the same again (`fetch_app`).

### New terms

When the App Store has new terms, it shows them, and an account gets no other app before somebody has accepted them. `ipatool` accepts them by itself and shows them to nobody, while it gets an app for the account and at no other time. So the yes to an app is one to new terms of the App Store as well, and whoever gives it has to hear that first:

- The question in the window says it, and is never cut off: a name that leaves no room for the rest of it gives way to "this app" (`refusal` in [store_view.blood](../apps/ui/store_view.blood)).
- On the command line, the help of `--purchase` says it, and so does the error for an app that the account does not have.
- An agent reads it in the guide, in the tool and in the skill, which have it tell the person whom it asks.
- The user docs say how somebody can read the terms first.

All of them name the App Store, because whoever makes apps thinks of the developer program first when Apple has new terms.

When `ipatool` could not accept them, the reason says what helps (`NewTerms`): whoever gets any free app in the App Store itself sees them there, and can accept them for the same account.

### How far a download is

The window, a terminal and an agent all show the percent that `ipatool` counts. Only that knows how large the file is. The App Store shows another size, that of the app on one device, so Littmann never works with it here. That one is written as the App Store writes it, by 1,000 and to the nearest (`size_as_there`), or nobody would find the same number there.

`ipatool` draws them as a line, `downloading  25% |█████       | (22/89 MB, 88 MB/s)`, and draws that again a few times each second. It does so only without `--non-interactive`, so a download is the one question that is asked without it. What it says goes to the file `.said` beside the arriving app, and whoever wants to know reads the end of that (`Arrival` in [store.blood](../host/macos/store.blood), `percent_in` in the reader):

- Only the percent count. Versions differ in what a MB is: 85 and 89 MB are the same file for 2.7.0 and 2.8.3.
- When all is here, `ipatool` wipes the line and puts the license of the account into the app. That is 100, and the window says "Finishing".
- The number can fall, because after a break in the network `ipatool` may have to begin again.
- A line of another kind is no number. Then the window says how many MB are here, and nothing else changes.

The file gets its text through a pipe (`Stoppable` in [stoppable.blood](../host/macos/stoppable.blood)). After each line, `ipatool` has the system write its output to the disk for good, and with a file at its other end that would hold up the download.

## For agents

`littmann mcp` speaks the [Model Context Protocol](https://modelcontextprotocol.io/) on stdin and stdout. [tools.blood](../apps/cli/tools.blood) lists what it offers, and each tool is a command line of `littmann`: `line_of` turns the arguments into one, and `respond` answers it. So a tool can do nothing that the command cannot, and its answer is [the same document](formats.md).

- An option becomes `--name=value`, and what is no option stands behind `--`. So no text of an agent, and no name that it has read somewhere, becomes another option.
- `store purchases` is no tool. What somebody has ever bought is nobody's business but theirs, and the command is there for whoever wants it.
- A `ping` is answered while a tool runs, a cancelled tool stops with everything that it has started, and a long one says every five seconds that it goes on, or how many percent of a download are here.

To offer more, add an entry to `offers()`. [tools_tests.blood](../apps/cli/tools_tests.blood) checks that each argument belongs to an option that the command has, and has whole conversations with the server.

## Trying it without an account

[`tests/store`](../tests/store) has an `ipatool` and a `curl` for an App Store with three apps that do not exist. Everything can be tried with them, and nothing goes online:

```sh
mkdir -p /tmp/store && cp ../nimbus/Nimbus.ipa /tmp/store/app.ipa
export MADE_UP_STORE=/tmp/store LITTMANN_STORE_PROGRAMS=$PWD/tests/store
build/littmann store search nimbus --format markdown
```

The app takes the same two, with a home folder that is made up as well. The password is `right`, and the code is 123456:

```sh
open -n -g build/Littmann.app --env HOME=/tmp/somebody --env MADE_UP_STORE=/tmp/store --env LITTMANN_STORE_PROGRAMS=$PWD/tests/store
```

The first lines of [the made-up `ipatool`](../tests/store/ipatool) say which files in that folder make it slow, offline, locked or signed out, and with which one that App Store has new terms. An `apps.jsonl` there brings other apps, as [the one of the film](../site/film/shoot/store.jsonl) does. [`ui sample`](mac-app.md#seeing-a-change-without-a-window) writes `Nimbus.ipa`.

## When a new ipatool is out

All tests rest on that stand-in, so it has to say what the real one says. [store.py](../tests/judge/store.py) is the referee. It builds the real commands of a version around a made-up store, asks both the same questions, has both download and sign in, and compares every byte, also of the line that says how far a download is. What gets an app for an account is the code of `ipatool` down to what Apple answers ([made_up_purchase.go](../tests/judge/made_up_purchase.go)), because that accepts new terms as well:

```sh
python3 tests/judge/store.py v2.8.3    # 38 tried, 0 differ from ipatool v2.8.3
```

It takes [Go](https://go.dev/) and a minute the first time, and builds no version before 2.8.2, since none of them accepts terms. When something differs, correct the stand-in first, and then what reads it: `WORDS` and `percent_on` in the reader, the questions at the top of `signin.m`, or `LEAST_IPATOOL` when an older version no longer fits.

The referee does not see which servers a version reaches. Its sources say that, and the privacy page has to name every one that is not Apple's:

```sh
grep -rhoE "https://[A-Za-z0-9.-]+" build/ipatool-v2.8.3/{cmd,internal,pkg} --include="*.go" --exclude="*_test.go" | sort -u
```

No test and no referee knows what Apple answers. Before a release, somebody with an account has to sign in, download an app and list its versions once.
