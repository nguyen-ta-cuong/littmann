# Documentation for contributors

These pages are about how Littmann works inside. How to use it is on [littmann.dev/docs](https://littmann.dev/docs/), whose sources are in [`site/docs`](../site/docs).

| Read | When you want to |
| :--- | :--- |
| [Architecture](architecture.md) | understand how the packages fit together, follow an analysis from a file to a report, or find the place for a change |
| [Formats](formats.md) | read or change what the program prints and saves: reports, snapshots, errors, exit codes, limits |
| [Findings](findings.md) | understand or change a rule about size, what `high`, `medium` and `low` mean, and what may go to the Trash |
| [Dead code](dead-code.md) | understand or change how unused Swift and Objective-C is found and taken out |
| [Launches](launch.md) | understand or change what is found out about the start of an app: the recorder, what counts, order files |
| [The Mac app](mac-app.md) | change the window, the jobs behind it, what the app keeps on disk, or how it updates itself |
| [The App Store](app-store.md) | change its screen, `littmann store`, what agents get as tools, or how somebody signs in |
| [Testing](testing.md) | run the tests, the fuzzers and the referees, try a change on real projects, or measure speed |
| [Releasing](releasing.md) | bring out a version |

The website has [a page of its own](../site/README.md), and so has [the example](../examples/README.md). [CONTRIBUTING.md](../CONTRIBUTING.md) says how to set up and send a change.

The history of this repository begins with a single commit, because the work before it happened in a private one. Judge the code by what you can run yourself: the [tests](testing.md#run-the-tests), and the [referees](testing.md#referees), which compare what Littmann says with what Apple's compilers say.
