# Third-party notices

What others have made and what is in the app, in the program `littmann` or on the website, with its license. The full texts are in [`licenses`](licenses). Every copy of the app has all of this in `Contents/Resources/Licenses.txt`, and the website at [littmann.dev/licenses.txt](https://littmann.dev/licenses.txt).

## Blood: MIT License

Everything here is compiled with [Blood](https://blood-lang.org/) 0.0.23. So its runtime and its standard library are part of both programs and of the WebAssembly on the website, and its window library `pkg/ui` and its reader of pictures `pkg/image` are part of the app, and of the live app on the website. `pkg/mcp` and `pkg/jsonrpc`, which talk to agents, are part of the program.

- Copyright (c) 2026 Anomaly
- [License](licenses/blood/LICENSE), and [the notices for what Blood has from others](licenses/blood/THIRD-PARTY-NOTICES.md)

## Unicode data: Unicode License V3

[`core/parsers/forms_table.blood`](core/parsers/forms_table.blood) says what each character with a mark on it is made of. It is derived from the Unicode Character Database 16.0.0.

- Copyright © 1991-2026 Unicode, Inc.
- [License](licenses/blood/UNICODE-LICENSE.txt)

## Fonts: SIL Open Font License 1.1

Only the website uses these. They are in [`site/page/fonts`](site/page/fonts), with [their license](site/page/fonts/OFL.txt).

- Archivo: Copyright 2020 The Archivo Project Authors (<https://github.com/Omnibus-Type/Archivo>)
- Besley: Copyright 2020 The Besley Project Authors (<https://github.com/indestructible-type/Besley>)
- Sometype Mono: Copyright 2018 The Sometype Mono Project Authors (<https://github.com/googlefonts/sometype-mono>)

## Names from Apple

The scan for dead code reads in the SDK of the installed Xcode what iOS declares. Some names are part of Littmann itself, such as those of modules in [`core/parsers/system.blood`](core/parsers/system.blood), and those of classes and protocols in [`core/dead/lists.blood`](core/dead/lists.blood). They are names alone, as the SDK has them, and no code.

[`core/dead/private_table.blood`](core/dead/private_table.blood) stands for the names of methods that classes of iOS have and that [`private_table.py`](core/dead/private_table.py), which writes it, did not find in the headers. It is a Bloom filter: asked about a name, it answers “maybe” or “no”, and no list of names can be read out of it. Littmann only asks it about the methods of the project that it scans.

## Programs that Littmann starts

For the App Store, Littmann starts [`ipatool`](https://github.com/majd/ipatool) (MIT License, by Majd Alfhaily and contributors) and `curl`, when they are on the Mac. Neither is a part of Littmann, nor in any copy of it. Homebrew installs the first, and macOS has the second.

## In this repository alone

The made-up `ipatool` in [`tests/store`](tests/store/ipatool) says word for word what the real one says, so that the tests can trust it. It has no code of it.

The [code of conduct](CODE_OF_CONDUCT.md) is the [Contributor Covenant](https://www.contributor-covenant.org/) 2.1, with a contact of our own.
