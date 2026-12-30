---
name: Privacy
title: It stays *here.*
about: Nothing about your app leaves your Mac. There is no account and no analytics. What Littmann reads, what it keeps, and the one thing that goes online.
lead: What is in your app is nobody else’s business. It never leaves your Mac.
---
## What goes online {#network}

Your app, your project and what Littmann finds out about them stay on your Mac. There is no account and no analytics.

When you give the command to a coding agent, or to a job in CI, what it prints goes to whoever runs that: names, paths, sizes and single lines of your code.

One thing goes online, and only when you want it: the question whether there is a [new version](/docs/app/#updates) of Littmann.

- **When:** after you choose **Check for Updates** in the menu, and once a day if you said yes to that on the start screen, or again after an hour when there was no answer. Before that, the app never goes online.
- **Where:** it reads [one small file](/download/latest.json) on littmann.dev, and after a click on **Update** the disk image of that version. It asks no other server.
- **What we learn:** that somebody asked. Nothing in it says who you are, which Mac or which version you have, and there is no cookie. As any website does, Cloudflare sees the address that it comes from.
- **What gets in:** only what is signed by the maker of your copy and notarized by Apple. Everything else is deleted before it runs, whatever the website says.

The command never goes online at all. That is not a promise you have to believe. This looks for functions that open a connection among those that it wants from macOS, and finds none:

```bash
nm -u /Applications/Littmann.app/Contents/Helpers/littmann \
  | grep -iE "socket|connect|urlsession|getaddrinfo|nw_"
```

Two names in the whole list lead further: `_posix_spawnp` starts Apple’s `assetutil`, and `_dlsym` finds a function by its name. So here is a stronger test. macOS refuses every connection to the command and to all that it starts, and the report is the same:

```bash
sandbox-exec -p '(version 1)(allow default)(deny network*)' \
  littmann summary MyApp.ipa --format markdown
```

It also stays that way. Littmann is written in [Blood](https://blood-lang.org/), where a package lists what it may use of the system, and the compiler refuses everything else. This is the list of the app: files, the environment, other programs such as `assetutil`, and threads. The network would be `.Net`, and it is on no list.

```blood apps/mac/package.blood
    caps: [.Fs, .Env, .Process, .Scheduler]
```

What the compiler does not check is Objective-C, the language of macOS: the library of Blood that opens the window, and two small files of our own. One of these gives the app its menus, dropped files and dates. [The other one](https://github.com/nguyen-ta-cuong/littmann/blob/main/apps/mac/update.m) asks for new versions, and knows no address but that of this website. All sources are [public](https://github.com/nguyen-ta-cuong/littmann), so you can read both. To see every address that is written into the app:

```bash
strings /Applications/Littmann.app/Contents/MacOS/Littmann | grep "://"
```

The one line without an address is a message of the library that opens the window.

## What it reads {#reads}

The apps and folders that you open, the packages and files in other folders that your project refers to, and what Xcode leaves on your Mac: archives, and the build folders in `DerivedData`. When your project is one folder of a git repository, the code in the rest of that repository is read as well, because it may use yours. What iOS has by itself is read in the SDK of your Xcode. The command never writes to any of them. The app does only when you click [Move to Trash](/docs/app/#trash) or [Remove code](/docs/dead-code/#app).

## What it keeps {#keeps}

All of it is in `~/Library/Application Support/Littmann`:

| | |
| :--- | :--- |
| `recent.json` | Paths of the last 20 apps and archives that were open, what was given with them, and what you chose: new archives, linker maps, sidebars, new versions |
| `sizes.json` | The size of up to 1,000 builds, for the history |
| `builds/` | A snapshot of the last 50 builds, and of the last build of every release |

A snapshot has names, paths, sizes and findings. Your files are not in it, but it has the names of classes and methods that nothing uses, and can quote the line of code that is the reason for something, such as `"icon_\(id)"`. You can delete any of these files. Littmann then forgets what was in it, your choices included.

macOS keeps the last folder of the file dialog with the settings of the app, as it does for every app.

A new version of Littmann waits in a temporary folder of macOS until it takes the place of the old one, which is deleted then.

The command keeps nothing, unless you say `--save-snapshot` or `--patch`. For Apple’s `assetutil`, it copies each asset catalog into your temporary folder and deletes the copy right after. When somebody stops a run in the middle, the copy stays there until a run at least an hour later removes it. The scripts of the skill keep their builds and a copy of the repository, and [say where](/docs/agents/#dead-code).

## Notifications {#notifications}

They come from the app on your Mac, and say that an archive grew. No server is involved. Turn them off in the System Settings, or turn off new archives in the app.

## This website {#website}

It sets no cookies, and your browser is told to load nothing from others. Cloudflare serves it and sees the address you come from, as any host does. It also asks some browsers to tell it when the site could not be reached. Such a message has the address of the page and the error. The app on the front page runs in your browser, on data that came with the page. Your browser remembers whether you like it dark or light.
