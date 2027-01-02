---
name: Agents
title: Your *agent.*
about: Let Claude Code, Codex or another coding agent make your iOS app smaller, take out its dead code, and prove that it did.
lead: Littmann finds out what can go. An agent can do the rest, and prove it.
---
## Set it up {#install}

You need the [command](/docs/cli/#install) and the skill, which tells an agent when to reach for it and how to go about it. The skill is inside the app, and a link to it stays as new as the app:

```bash
mkdir -p ~/.agents/skills
ln -sfn /Applications/Littmann.app/Contents/Resources/skill ~/.agents/skills/littmann

# Claude Code
mkdir -p ~/.claude/skills && ln -sfn ~/.agents/skills/littmann ~/.claude/skills/littmann

# Codex
mkdir -p ~/.codex/skills && ln -sfn ~/.agents/skills/littmann ~/.codex/skills/littmann
```

If you copied the skill out of the disk image of an older version, delete the folder `~/.agents/skills/littmann` first.

Start the agent again. It uses the skill whenever the size of an iOS app is the question, code that nothing uses, or what runs when an app starts.

## As tools {#mcp}

An agent can have Littmann as tools as well, over the [Model Context Protocol](https://modelcontextprotocol.io/). Each tool is one of the commands and says itself what it is for, so an agent without a terminal can measure apps too:

```bash
# Claude Code
claude mcp add --scope user littmann -- littmann mcp

# Codex
codex mcp add littmann -- littmann mcp
```

Other clients take this in the file with their servers:

```json
{ "mcpServers": { "littmann": { "command": "littmann", "args": ["mcp"] } } }
```

When the client does not find the program, write where it is: `/Applications/Littmann.app/Contents/Helpers/littmann`. **Copy agent setup** at the bottom of the screen [App Store](/docs/app/#store) copies the line for Claude Code with that in it.

The server is started by your agent and ends with it. It runs on your Mac, and what it reads goes to that agent, and so to whoever runs it. It writes no file but those that a tool is asked for: a snapshot, a patch, a recording, an order file, a download. The tool `record` starts your app in a simulator, and that takes a minute or more. When your agent gives up before that, give its tools more time: in Codex with `tool_timeout_sec` for this server in `~/.codex/config.toml`, and in Claude Code with the variable `MCP_TOOL_TIMEOUT`, in milliseconds. The skill is worth having beside it, because it says in which order things are done and how to prove a change.

## What to ask {#ask}

Open the agent in the folder of your Xcode project, and say what you want:

- “Make this app smaller. Change only what littmann is certain of, and prove it with a diff.”
- “Why is this build so much larger than the last release?”
- “What could go from this app? Change nothing.”
- “Fail our pull requests when the app grows by more than 500 KB.”
- “Take out the dead code in App/Checkout, and prove that the app still builds and passes its tests.”
- “Is LegacyBanner still used?”
- “What does this branch add to the launch of the app, and which of it could wait?”
- “How large are the five weather apps at the top of the App Store, and what makes the largest one so large?”
- “Compare this build with the version that is in the App Store.”

## How it works {#loop}

1. **Measure.** It archives the app with its linker maps and measures it, or takes a build that you have.
2. **Decide.** It takes the findings from the largest on. What is certain it changes. What is “check first” it looks into, and it leaves the rest as a question to you.
3. **Change.** It changes a setting where it is written, and not in a file that is generated.
4. **Prove.** It builds and measures again, and compares both with `littmann diff`. That is the only number that counts, because findings do not add up.
5. **Report.** What the app weighed before and after, what each change brought, and what is left for you to decide.

## Dead code {#dead-code}

The skill has a way of its own for [code that nothing uses](/docs/dead-code/): fetch what is missing, list, decide, prove, apply, report. The proof is a script, so it goes the same way every time, whichever agent runs it:

- `prove.py` works in a copy of the repository. The scripts, macros and plug-ins of the project run in its builds, and Xcode asks about none of them, so it is only for code that you trust. It builds every scheme that the agent names before and after, so have it name all that you ship. It compares the built apps, asks the index of the compiler who refers to what went and whether all that stays means the same, and runs the tests where you name a device. The copy and the builds stay in `$TMPDIR/littmann/NAME/proof`, or in `$LITTMANN_DIR/proof`, so that you can look into them and a second run is faster. Delete that folder when you need the room.
- With `--since main`, it proves what somebody has changed by hand since this branch has left `main`, in the same way. That is for code which is not certain, and which goes together with the lines that ask for it.
- It ends with one word. `proven` says that the app builds, differs in nothing but what went, and passes as many tests as before. `builds` is the same without tests, and `nothing` means that there was nothing to take out. With `review`, somebody has to look. `broken_before` means that the project did not build to begin with, `setup` that an argument is wrong or something is missing, `stopped` that somebody ended it, and `failed` that the script itself made a mistake.
- `report.json` has the patch, the command that applies it, what stays and why. The same is there for people, ready as the text of a pull request.
- What the agent decides by itself never counts as certain: the answer to a doubt, or a class that nothing in the project names. It has to say so in its report to you, and will ask whether a server or anything else knows classes of your app by name. You save time when you say that at once.

Each entry says in one word what it waits for: a look at a place in the code, a build without it, or an answer that only you can give. So the agent does what it can, and asks you the rest at once.

## The App Store {#store}

An agent can look up how large apps are in the App Store, and download one to measure it. Two things only you can do:

- **Sign in.** When nobody is signed in, it says so, and you [sign in in the app](/docs/app/#store). It gets no password, and no tool tells it whose account it is.
- **Buy an app.**

A free app that your account does not have yet it can get for you, with `purchase` in the tool or `--purchase` in the command. It is told to ask you first, because the app stays among your purchases, and because ipatool accepts new terms of the App Store for you then, if there are any. Nothing keeps it from forgetting that, so let your agent ask before it calls `store_download`, as Claude Code does unless you have allowed it.

The address of your Apple Account is in every app that comes this way. An agent that looks into the file can read it.

What you have bought before is no tool. The command `littmann store purchases` lists it, for when you want the agent to know.

## In CI {#ci}

The [jobs for CI](/docs/ci/#dead-code) need no agent: one keeps new dead code out, and one takes out what is certain. What is left needs somebody who reads the code, and that can be an agent in a job of its own. This is for Claude Code:

```bash
claude -p "Use the littmann skill. Go through the dead code in App/Old/, whatever its confidence. \
  Look at every place that asks for names, prove what you take out with prove.py, and apply it. Do not commit. \
  What only a server or a person can know stays, as a question. Write your report to report.md" \
  --permission-mode auto --permission-prompts none
```

Give that job no token that can write, and only code of your own. [A second job](/docs/ci/#remove), on a machine of its own, opens the pull request, with the report as its text, so that you see every decision.

## From the app {#copy}

Click a finding in the app, then **Copy agent query**. Paste that into your agent. It is a command that measures the app again, with the packages that Xcode has fetched for it, keeps a snapshot in the current folder, and prints this one finding with every path and what to do. On the tab **Code**, the same button copies a command that says whether anything uses this entry, and what.

## Any other agent {#others}

Everything that an agent has to know is in one command:

```bash
littmann agent-guide
```

It prints the workflow, every option and every field in about 1,000 lines, or what one subcommand needs in less than half of that: `littmann agent-guide dead-code`. The answers are bounded: as it is, a summary has at most 16 KB, about 4,000 tokens, and lists have pages. These docs are one text file as well, [llms.txt](/llms.txt).
