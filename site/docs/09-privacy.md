---
name: Privacy
title: It stays *here.*
about: What is in your app never leaves your Mac. There is no account at Littmann and no analytics. What it reads, what it keeps, and the two things that go online.
lead: What is in your app is nobody else’s business. It never leaves your Mac.
---
## What goes online {#network}

Your app, your project and what Littmann finds out about them stay on your Mac. Littmann has no accounts and no analytics. All that Apple can hear of your app is its bundle id, when you open the screen [App Store](/docs/app/#store) while the app is in the window.

When you give the command to a coding agent, or to a job in CI, what it prints goes to whoever runs that: names, paths, sizes and single lines of your code.

Two things go online, and each only when you want it.

**New versions.** The question whether there is a [new version](/docs/app/#updates) of Littmann:

- **When:** after you choose **Check for Updates** in the menu, and once a day if you said yes to that on the start screen, or again after an hour when there was no answer.
- **Where:** it reads [one small file](/download/latest.json) on littmann.dev, and after a click on **Update** the disk image of that version. It asks no other server.
- **What we learn:** that somebody asked. Nothing in it says who you are, which Mac or which version you have, and there is no cookie. As any website does, Cloudflare sees the address that it comes from.
- **What gets in:** only what is signed by the maker of your copy and notarized by Apple. Everything else is deleted before it runs, whatever the website says.

**The App Store.** What you ask it, on the screen [App Store](/docs/app/#store) or with [`littmann store`](/docs/cli/#store), and what your agent asks it for you:

- **When:** once you open that screen, and then when you search, download or list something. Until then, nothing is asked. When you open it with an app in the window, that app is looked up by its bundle id. An agent asks with the command, or with one of the [tools](/docs/agents/#mcp) that begin with `store_`.
- **Where:** only Apple is asked. The search needs no account, and Apple gets your words, the country, the name of the program and the address that you come from. The sizes and pictures on **Purchased** come from there as well, for which Apple gets the numbers of these apps. Everything else is asked by [ipatool](https://github.com/majd/ipatool), a program that you install yourself, with your Apple Account. It also tells Apple the hardware address of your Mac.
- **Programs** come from elsewhere. When you click **Install ipatool** or **Update ipatool**, Homebrew fetches it from where it keeps its programs. And the first time that ipatool needs it, such as with your first sign-in, it fetches a library from `files.pythonhosted.org`, where the packages for Python are. Both see the address that you come from, and neither hears whose Apple Account it is or what you look for.
- **Your password** goes from the field into ipatool, which signs in at Apple and keeps it in your keychain. It is on no command line, and in no file and no log of Littmann, which only shows whose account it is while the app is open. **Sign out** has ipatool forget it. No tool tells an agent your password, or whose account it is.
- **What we learn:** nothing. No part of this passes our website.
- **What comes back** is an `.ipa` for your Apple Account, and ipatool writes the address of that into it. Keep that in mind before you give the file to somebody, or let an agent look into it.

**Your own app, when its launch is recorded.** [Littmann starts it in a simulator](/docs/launch/#record), as Xcode does when you click **Run**, and it goes online as it always does. The recording has the names of its functions, and stays on your Mac. **Build and record** has Xcode build your project after a click: its scripts run, and packages that are missing are fetched, as in any build.

No other command than `store` goes online by itself, and `mcp` only when your agent uses that through it. Nothing in Littmann opens a connection to the App Store itself: macOS has `curl`, and that and ipatool do. That is not a promise you have to believe. This looks for functions that open a connection among those that the command wants from macOS, and finds none:

```bash
nm -u /Applications/Littmann.app/Contents/Helpers/littmann \
  | grep -iE "socket|connect|urlsession|getaddrinfo|nw_"
```

Two names in the whole list lead further: `_posix_spawnp` starts other programs, which are Apple’s `assetutil`, for `record` Apple’s compiler and `simctl`, for `store` those two, and a shell that answers small questions, such as whether `nohup` is at work, and `_dlsym` finds a function by its name. So here is a stronger test. macOS refuses every connection to the command and to all that it starts, and the report is the same:

```bash
sandbox-exec -p '(version 1)(allow default)(deny network*)' \
  littmann summary MyApp.ipa --format markdown
```

It also stays that way. Littmann is written in [Blood](https://blood-lang.org/), where a package lists what it may use of the system, and the compiler refuses everything else. This is the list of the app: files, the environment, other programs such as `assetutil` and `curl`, and threads. The network would be `.Net`, and it is on no list.

```blood apps/mac/package.blood
    caps: [.Fs, .Env, .Process, .Scheduler]
```

What the compiler does not check is Objective-C and C, the languages of macOS: the library of Blood that opens the window, and four files of our own. One of these gives the app its menus, dropped files and dates. [One](https://github.com/nguyen-ta-cuong/littmann/blob/main/apps/mac/update.m) asks for new versions, and knows no address but that of this website. And [one](https://github.com/nguyen-ta-cuong/littmann/blob/main/apps/mac/signin.m) is the sheet in which you sign in, and hands what you type to ipatool. The [fourth](https://github.com/nguyen-ta-cuong/littmann/blob/main/host/macos/recorder.c) is a part of your app while its launch is recorded in a simulator. It writes down in a file which functions run. All sources are [public](https://github.com/nguyen-ta-cuong/littmann), so you can read them. To see every address that is written into the app:

```bash
strings /Applications/Littmann.app/Contents/MacOS/Littmann | grep "://"
```

Beside this website, there are the App Store, and the pages of ipatool and Homebrew, which open in your browser when you click on them. `devices://` has Xcode show a simulator on your Mac. The rest leads nowhere: `http://`, `https://`, `ws://`, `wss://`, `ftp://`, `bundle-assets://` and `cdvfile://` are what Littmann looks for in your code and in the answers of the App Store, and one line is a message of the library that opens the window.

## What it reads {#reads}

The apps and folders that you open, the packages and files in other folders that your project refers to, and what Xcode leaves on your Mac: archives, and the build folders in `DerivedData`. When your project is one folder of a git repository, the code in the rest of that repository is read as well, because it may use yours. What iOS has by itself is read in the SDK of your Xcode. The command changes nothing in there, and writes a file only where you tell it to. The app changes something there only when you click [Move to Trash](/docs/app/#trash) or [Remove code](/docs/dead-code/#app), or save an [order file](/docs/launch/#order-file). For **Build and record**, Xcode builds your project, and may write there what it writes in [any build](/docs/launch/#record).

## What it keeps {#keeps}

All of it is in `~/Library/Application Support/Littmann`:

| | |
| :--- | :--- |
| `recent.json` | Paths of the last 20 apps and archives that were open, what was given with them, where you saved order files, and what you chose: new archives, linker maps, sidebars, a simulator, new versions |
| `sizes.json` | The size of up to 1,000 builds, for the history |
| `store.json` | Whose App Store you look at, and what earlier versions of apps are called. Nothing about your account |
| `store/` | The apps that you downloaded from the App Store, until you delete them |
| `builds/` | A snapshot of the last 50 builds, and of the last build of every release |
| `launches/` | The last 50 recordings of launches, and the last one of every release: the names of the functions that ran |

A snapshot has names, paths, sizes and findings. Your files are not in it, but it has the names of classes and methods that nothing uses, and can quote the line of code that is the reason for something, such as `"icon_\(id)"`. You can delete any of these files. Littmann then forgets what was in it, your choices included.

macOS keeps the last folder of the file dialog with the settings of the app, as it does for every app.

A new version of Littmann waits in a temporary folder of macOS until it takes the place of the old one, which is deleted then.

Only one `ipatool` may run at a time. The app and the command keep to that with an empty file, `~/Library/Caches/littmann-ipatool.lock`.

**Build and record** keeps what Xcode builds in `~/Library/Caches/Littmann/Builds`, so that the next time is quicker, and because the tab **Launch** can need it: when your archive has no linker maps, it shows the pages of that build. That can be some gigabytes for a large app. What nobody has used for 30 days goes when the app starts, and with the next build. You can delete all of it at any time.

The app has Apple’s `swift-demangle` make the names of new functions readable. For that moment, they are in a temporary file that only you can read.

The command keeps nothing else, unless you say `--save-snapshot`, `--patch`, `--order-file`, `record --output` or `store download`. While a launch is recorded, its files are in a temporary folder that only you can read, and they are gone at the end. For Apple’s `assetutil`, it copies each asset catalog into your temporary folder and deletes the copy right after. When somebody stops a run in the middle, the copy stays there until a run at least an hour later removes it. The scripts of the skill keep their builds and a copy of the repository, and [say where](/docs/agents/#dead-code).

## Notifications {#notifications}

They come from the app on your Mac, and say that an archive grew or that a download is done while you were in another app. No server is involved. Turn them off in the System Settings. Those about archives also end when you turn off new archives in the app.

## This website {#website}

It sets no cookies, and your browser is told to load nothing from others. Cloudflare serves it and sees the address you come from, as any host does. It also asks some browsers to tell it when the site could not be reached. Such a message has the address of the page and the error. The app on the front page runs in your browser, on data that came with the page. Your browser remembers whether you like it dark or light.
