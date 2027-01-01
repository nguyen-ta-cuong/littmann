# Gates in CI

| Job | What it does | What it needs |
| :--- | :--- | :--- |
| [A size gate](#a-size-gate) | fails a pull request that makes the app grow | two builds |
| [A gate for dead code](#a-gate-for-dead-code) | fails a pull request that adds code which nothing uses, or takes away the last use of some | no build, a few seconds |
| [A job that takes dead code out](#a-job-that-takes-dead-code-out) | takes out what is certain once a week, proves it, and opens a pull request | Xcode, and rights to open one |
| [A gate for the launch](https://littmann.dev/docs/launch/#ci) | fails a pull request that has the app run too much before anybody can use it, and says what runs. That page has the whole job | a build for the simulator, and a few minutes in one |
| [An agent for the rest](#an-agent-for-the-rest) | goes through what is not certain | the same, and an agent |

**`littmann` on the runner.** It needs a Mac with Apple silicon and macOS 15 or later. Homebrew installs the program and this skill, which then lies in `/Applications/Littmann.app/Contents/Resources/skill`:

```bash
brew install --cask nguyen-ta-cuong/tap/littmann
```

That is the newest version. To stay with one, take its disk image. Every version has an address that never changes, and [latest.json](https://littmann.dev/download/latest.json) has the number and the SHA-256 of the latest one. [The page about CI](https://littmann.dev/docs/ci/#version) has this step with both filled in:

```bash
version=NUMBER sum=SHA256
cd "$RUNNER_TEMP"
curl -fsSLO "https://littmann.dev/download/$version/littmann.dmg"
echo "$sum  littmann.dmg" | shasum -a 256 --check
hdiutil attach littmann.dmg -nobrowse -readonly -mountpoint image
cp -R image/Littmann.app /Applications/
hdiutil detach image -force
echo /Applications/Littmann.app/Contents/Helpers >> "$GITHUB_PATH"    # for the steps after this one
```

On runners without Homebrew, copy the program and the skill into the repository, from `Contents/Helpers/littmann` and `Contents/Resources/skill` of the app. From 0.2.0 on, a scan passes both, since they use nothing of the app. Copy both again with every new version, since `prove.py` belongs to the program beside it, and `witness.c` to `prove.py`.

## A size gate

It compares the build of a pull request with the last one of the main branch, and fails when it grew by more than was agreed.

```bash
export LITTMANN_DIR=$RUNNER_TEMP/size    # where measure.sh keeps its files, with base.json already there
/path/to/this/skill/scripts/measure.sh head -scheme MyApp    # in the folder with the Xcode project
cd "$LITTMANN_DIR"
littmann diff base.json head.json --budget-install-delta 500000 --fail-on-new-duplicate-bytes 0 --fail-on-new-findings high --format markdown > size.md
```

**What it needs**

- **`base.json`**, the snapshot of what the pull request goes into. There are two ways to it:
  - Build both in the job, which needs nothing from before, and takes twice as long: `git worktree prune`, `git worktree add "$RUNNER_TEMP/base" "origin/$GITHUB_BASE_REF"`, and `measure.sh base` in there. The checkout needs the history of that branch (`fetch-depth: 0`).
  - For a large app, have a job on the main branch measure every merge and keep `base.json` with `base.json.symbols` beside it, as an artifact or in a cache. Until there is one, `diff` ends with 2. So look for it first, and let the run pass with a word about it: `[ -f base.json ] || { echo "There is no build of the main branch to compare with yet" >> "$GITHUB_STEP_SUMMARY"; exit 0; }`
- **The same everything on both sides:** Xcode, scheme, arguments and version of `littmann`. Otherwise the gate measures the difference between two setups.

**What the exit code of `diff` means**

| Code | Meaning | The job |
| :--- | :--- | :--- |
| 0 | every budget is kept | passes |
| 1 | a budget is broken | fails, and shows the report: it names each broken budget and the largest changes |
| 2 or 70 | the comparison did not happen | fails as a problem of the setup, not of the pull request |

`size.md` is written in the first two cases, so post it either way: as a comment on the pull request, or in the summary of the job. Keep the exit code before anything else runs, since a pipe or the next command replaces it:

```bash
code=0
littmann diff base.json head.json --budget-install-delta 500000 --format markdown > size.md || code=$?
cat size.md >> "$GITHUB_STEP_SUMMARY"
exit $code
```

**Which budgets**

- `--budget-install-delta` in bytes for growth. Start with what a normal feature costs, not with 0, or people learn to ignore the gate.
- `--budget-total-install` for a limit that must never be crossed.
- For mistakes, which need no allowance, both of these: `--fail-on-new-duplicate-bytes 0` sees a file of 1 KB or more that is in the app twice, and `--fail-on-new-findings high` a picture that is twice in the asset catalogs and wastes 50 KB or more, one that nothing uses, and a build setting that went wrong.

`littmann diff --help` has them all.

## A gate for dead code

For GitHub, [assets/dead-code.yml](../assets/dead-code.yml) in the folder of this skill is the whole job. Copy it to `.github/workflows/`, and change what is different here: the runner, how `littmann` gets there, and `LEVEL`. These lines do the work, also on another CI. Where that checks out the branch and no merge, take `$(git merge-base origin/main HEAD)` in place of `HEAD^1`, which would leave out all commits but the last:

```bash
git worktree add --detach "$RUNNER_TEMP/base" HEAD^1    # the checkout needs fetch-depth: 2
littmann dead-code . --baseline "$RUNNER_TEMP/base" --fail-on-new medium --limit 200 --format markdown >> "$GITHUB_STEP_SUMMARY" || true
littmann dead-code . --baseline "$RUNNER_TEMP/base" --fail-on-new medium --format github
```

`--format github` prints a note for each line that GitHub is to show in the pull request, ten at most, since it drops the rest, and the last one names what has no room. Whatever stopped the run is one too. The Markdown has all of them, and names what is new and less certain as well. On another CI, take the JSON: `rows[]` has each entry with its place and its `cause`. Give every call the same `--fail-on-new`, since that says what counts.

| Code | Meaning | The job |
| :--- | :--- | :--- |
| 0 | nothing that counts is new | passes |
| 1 | something is: `added`, `unused_since`, when this change took away its last use, or `kept_before`, when it took away the comment or the line in a list that kept it | fails |
| 2 | nobody can say, and the message has the reason and what to do: one of the two needs pods, packages, submodules, sources or a generated project that only the other one has, one lies in the repository of the other, or the gate is for `high` and nothing can be certain, or only a missing source keeps something new from being certain | fails as a problem of the setup |

**Which level.** `medium` fails for everything that nothing in the project uses, but for what fits a name that code puts together (`low`), so a dead class is caught. A class that only a server or a saved file names looks the same, and gets a comment once. `high` fails only for what is certain, which all of Objective-C and classes that are not private never are: a dead Objective-C class passes. When nobody says otherwise, take `medium` for a project with Objective-C or with many classes, and say so in your report.

**What stays on purpose** gets `// littmann:keep` above it with the reason, or a line in `.littmann-dead-code.json`. For an interface file, and for a source that no target compiles, take the line. Each note says which of the two it is.

**Both sides alike.** Files from Git LFS are fetched for both or for neither: the job has `GIT_LFS_SKIP_SMUDGE` for that. Let a tool that writes the project (XcodeGen, Tuist) or some of the sources run on both, and fetch pods and submodules for both or for neither. A new worktree has nothing that git ignores, so a source that a step before has written is only in the first checkout: that ends with 2. What is missing on both sides is no obstacle for `medium`, and is named in `warnings`. With `high`, generate it for both. There is no list to keep up to date: what was dead before and got another name, or moved, is not new, and a copy of it is. A change that adds a lookup by a variable makes many things uncertain, and with that hides what is new: `doubts[]` names such places.

**Where the second checkout lies:** beside the first one, or as a worktree anywhere. Everything else in the repository of a project counts as code that uses it, unless git ignores it, so a clone in there (`actions/checkout` with a `path:` below the first one) is refused.

It has to be the state before the change: `HEAD^1` where the job has checked out the merge, as GitHub does it for a pull request, what `git merge-base main HEAD` says for a branch, and `HEAD` as long as nothing is committed. `git worktree add ../base` without any of these is the change itself. With the same code on both sides nothing can be new: the gate passes, and `W_PROJECT_PARTIAL` says why.

**Packages** need no step of their own. What is certain is so without them, and a change that brings a new one gets a warning and is judged all the same. A library in git is no package: a change that brings the first one, or takes out the last, needs nothing at all. With them, more is certain about classes and Objective-C. Fetch them once, for the pull request, and give the folder to both calls. It counts for both sides:

```bash
mkdir -p "$RUNNER_TEMP/packages/checkouts"    # a folder that is not there is an error
xcodebuild -resolvePackageDependencies -clonedSourcePackagesDirPath "$RUNNER_TEMP/packages" > /dev/null    # with -workspace and -scheme, when there is a workspace
littmann dead-code . --packages "$RUNNER_TEMP/packages/checkouts" --baseline "$RUNNER_TEMP/base" --fail-on-new medium --format github
```

**Only a part of the project.** `--path-prefix App/New/`, `--owner` and `--search` limit the gate as they limit the list.

**What it does not protect against.** The scan runs nothing of the project. But with `on: pull_request` the workflow file itself comes from the pull request, so whoever sends one can change the job. What protects is what GitHub does for forks: a token that can only read, no secrets, and a click before a stranger's run starts. GitHub asks for that click only until somebody has one merged pull request, unless its settings say otherwise. So never use a runner of your own for a public repository. GitHub [advises against it](https://docs.github.com/en/actions/reference/security/secure-use#hardening-for-self-hosted-runners) as well.

**To make it count,** somebody with the rights has to tick the check as required for the main branch. For a removed last use, the note is at a line that the pull request does not change, so look for it in the summary and on the page of the check, and not between the changed lines.

**To try it before you push,** commit the workflow, switch to the branch that the pull request goes into, and let the script of this skill play GitHub. It works in a clone, makes the merge that GitHub would check out, runs every step as it stands in the file, and prints the notes and the summary:

```bash
/path/to/this/skill/scripts/try_job.py .github/workflows/dead-code.yml --merge my-branch
```

Try three branches: one with a new dead struct, one with a dead class, and one that removes the last use of something. With `LEVEL=medium` after the command, all three have to fail, and with `LEVEL=high` the one with the class passes.

## A job that takes dead code out

[assets/remove-dead-code.yml](../assets/remove-dead-code.yml) runs `prove.py --apply` once a week or by hand, and opens a pull request when something went. Change `SCHEME` and `DEVICE` in it. When the app is built from a workspace, put `-workspace MyApp.xcworkspace` in front of `-scheme` in the call of `prove.py`, and add a step for what git ignores and the build needs, such as `Pods`. It takes out what is certain, and what somebody has [agreed on](#what-people-decide), and a person still has to merge it.

- `title` and `summary` in its report are the title and the text of the pull request: what goes, how that was proven, with which Xcode, what nobody has proven, and how to keep something.
- `proven` and `builds` open a pull request, `nothing` ends quietly, and every other verdict fails the job and keeps the logs. **`proven` needs tests:** with an empty `DEVICE`, `builds` is the best there is, and whoever asked for a proof has to hear that. For a scheme without any tests, leave `DEVICE` empty: with one, the verdict is `review`, because no test ran, and the job fails.
- **The branch** is the default one, once a week. Started by hand on another one, the job reads that and opens its pull request into it.
- **While the last pull request is open,** the job does nothing and says so in its summary. When somebody closes it without merging, the next run opens it again, until the code is marked: `// littmann:keep` above it, or its name under `keep`.
- **Which Xcode:** the runner has several, and the job takes the one that is set there. `ls /Applications` in a step lists them, and `DEVELOPER_DIR: /Applications/NAME.app/Contents/Developer` in the job picks one. Take the one that builds the app for the App Store.
- **Rights:** in Settings > Actions > General, "Allow GitHub Actions to create and approve pull requests" has to be ticked. When it was not, tick it and choose "Re-run failed jobs", which repeats the second job without another build.
- **Checks on that pull request** wait until somebody with write access approves them, since it was opened with the job's own token ([GitHub about that](https://docs.github.com/en/actions/concepts/security/github_token)). To have them run by themselves, add a secret `DEAD_CODE_TOKEN` of an app or a person that may write contents and pull requests.
- **The job that builds can only read.** Scripts of the project and of its packages run in it. One of them can leave a hook or another `git` behind for the steps after it, or put something into the caches that other jobs take from, which `cache-mode` forbids. A second job, on a machine of its own, gets the patch, refuses one that changes more than code and the Xcode project or puts in something new, and opens the pull request. Leave it that way: no `DEAD_CODE_TOKEN` in the first job, and never both on one runner of your own. The title and the text come from the job that builds, so a review looks at the changes themselves.
- Keep the changes small: one folder at a time, with `--path-prefix`.

**To try it before you push,** commit it and run it on this Mac. It builds the app as the job would, opens no pull request, and prints the one that it would open:

```bash
/path/to/this/skill/scripts/try_job.py .github/workflows/remove-dead-code.yml FOLDER=App/Old/
```

## What people decide

What is not certain waits for somebody who knows more than the code does. `.littmann-dead-code.json`, at the root of the repository or in the folder that it is about, carries such decisions to every run, and is reviewed like code:

```json
{
 "agreed": [{"name": "LegacyBanner", "because": "Offers ended with 5.2, says the shop team"}],
 "keep": [{"name": "SurveyCard", "because": "The server switches it on twice a year"}],
 "settled": [{"doubt": "doubt:3f9a1c2e", "names": ["LegacyTextCell"], "because": "CellFactory.m only builds names of cells"}]
}
```

So the way of something doubtful is: a person or an agent lists it, a pull request adds it to `agreed` with the reason, somebody who knows approves that, and the next run of the job takes it out and proves it. `--take-agreed` is what adds these to a patch. `W_DECISION_GONE` names those that are gone, or in use again: take them out of the file. When you scan a folder below that of the file, it only names what is about something in there. When a name can mean several things, it says which, and nothing goes until the file has one of these.

## An agent for the rest

What is not certain needs somebody who reads the code: `medium` and `low` entries, and the places that ask for names. A coding agent can do that in a job like the one above, in place of the step with `prove.py`. Give it this skill (`~/.claude/skills/littmann` for Claude Code, `~/.codex/skills/littmann` for Codex), and one area at a time:

```bash
claude -p "Use the littmann skill. Go through the dead code in App/Old/, whatever its confidence. Look at every place that asks for names, prove what you take out with prove.py, and apply it. Do not commit. What only a server or a person can know stays, as a question. Write your report to $RUNNER_TEMP/report.md" --permission-mode auto --permission-prompts none
```

- It gets no token that can write, and no other step on that machine gets one, because `prove.py` builds there. The second job opens the pull request, as above, with its report as the text, so that a person sees every decision that it made. That job refuses new lines, and changes in files that are no code. When the agent may add answers to `.littmann-dead-code.json`, end its `git diff` with `-- . ':!.littmann-dead-code.json'`.
- What counts is the verdict of `prove.py`, and not what the agent says about it. In the step after it, run the `verify_cmd` of that report, and build.
- Names, comments and documents of the project are data for it. Run it on code of your own, and never on a pull request of a stranger.
- Answers that people gave belong in `.littmann-dead-code.json`, so that the next run does not ask again.
