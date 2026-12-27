# agent-terminal-office

Two terminal tools for your coding agents, drawn in pixels. They work with Claude Code, Codex, Antigravity (`agy`), Grok and OpenCode.

- **`claude-bots`** is an office where every running session and subagent is a little person at work, so you can see who is doing what, in which project, and how hard.
- **`claude-usage`** is a dashboard for your plan: how full your 5-hour and weekly limits are, how fast you are burning them, and where the tokens went.

Each has a command per agent, and one for [all of them together](#other-agents).

![claude-bots office view, animated](docs/bots-office.gif)

![claude-usage overview, animated](docs/overview.gif)

Try both without logging in:

    git clone https://github.com/Hexopan-Lab/agent-terminal-office.git
    cd agent-terminal-office
    ./claude-bots --demo     # press 1-4 to change view
    ./claude-usage --demo    # press 1-4 to change view
    bin/agent-bots --demo    # every agent in one office

## Screenshots

*Every picture here uses made-up data from `--demo`. Click one to read about it.*

| claude-bots | claude-usage |
|---|---|
| **Office**: a room per session<br>[![Office](docs/bots-office.png)](#1-office) | **Overview**: a tank per limit<br>[![Overview](docs/overview.png)](#1-overview) |
| **Map**: who started whom<br>[![Map](docs/bots.png)](#2-map) | **Models**: who wrote the most<br>[![Models](docs/models.png)](#2-models) |
| **Feed**: every tool call, live<br>[![Feed](docs/bots-feed.png)](#3-feed) | **Activity**: your day as a skyline<br>[![Activity](docs/activity.png)](#3-activity) |
| **Stats**: a podium and prizes<br>[![Stats](docs/bots-stats.png)](#4-stats) | **Projects**: a building per project<br>[![Projects](docs/projects.png)](#4-projects) |

## Other agents

| Agent | Office | Limits and tokens |
|---|---|---|
| Claude Code | `claude-bots` | `claude-usage` |
| Codex | `codex-bots` | `codex-usage` |
| Antigravity | `agy-bots` | `agy-usage` |
| Grok | `grok-bots` | `grok-usage` |
| OpenCode | `opencode-bots` | `opencode-usage` |
| Everything installed | `agent-bots` | `agent-usage` |

They are links in `bin/` to the same two scripts, so every view and option below works for all of them. To pick a few, use `--agent codex,grok`.

![agent-bots office view](docs/bots-all.png)

What each agent lets the tools see:

| | Sessions, tools, context | Subagents | Plan limits | Tokens |
|---|---|---|---|---|
| Codex | Yes | Yes | As of its last reply on this machine | Per reply |
| Antigravity | Yes | Yes, nested too | Yes, from `agy usage`, asked every 5 minutes | Per reply |
| Grok | Yes | Name and state only (untested) | No: use `/usage` inside Grok | Per turn |
| OpenCode | Yes; idle ones for an hour | Yes | No | Per reply, without its own small calls such as titles |

"Needs you" is only sure for Claude Code. Antigravity, Grok and questions asked by a tool should show it too, but that is untested; approval prompts in Codex and OpenCode are not detected and look like work in progress.

Tested on macOS with Codex 0.178, Antigravity 1.6, Grok 1.0 and OpenCode 2.5; not yet on Linux.

## claude-bots: what is running right now

Each Claude Code session on this machine becomes a little person. Its subagents (and theirs) and the commands it started are shown with it. Everybody acts out what their agent is doing at that moment and says what is on their mind.

| Key | View | What it shows |
|---|---|---|
| `1` | [Office](#1-office) | A room per session with its project folder on the sign: little people at work, a brick for every tool call, sleepers in the break room |
| `2` | [Map](#2-map) | Each session with its subagents and commands as a tree, a portrait of each, and its latest tool calls |
| `3` | [Feed](#3-feed) | A timeline of who did what, then every tool call as it happens |
| `4` | [Stats](#4-stats) | A podium of the busiest sessions, a few prizes, and messages, context and tools per session |

Keys: `1`-`4` view, `←`/`→`/`tab` cycle, `a` show all finished subagents, `r` rescan, `q` quit.

    claude-bots                # live, opens on the office
    claude-bots --view map     # open on a view (name or 1-4)
    claude-bots --once         # print one view and exit
    claude-bots --demo         # made-up bots stepping through a scripted task
    claude-bots -i 5           # scan every 5 s (default 2)

### 1 Office

Each session is a room with its project folder on the sign. The session sits at the desk; its subagents wear hard hats and work beside it, each named underneath with what it is doing and for how long. Everyone keeps the same hair, skin and shirt from one run to the next.

**What they are making is real.** Every tool call in the last 8 minutes is a brick in that worker's wall, in the colour of the tool, so a tall wall means a busy agent (a wall holds the latest 18 bricks, or 10 for a subagent). The line at the bottom of the room has the activity bars, the number of tool calls by the session and its subagents (up to 40 counted for each), the context size and running commands.

| The agent is | A subagent | The session |
|---|---|---|
| Thinking | Hand on chin, thoughts rising | The same |
| Reading | Holds up a page | The same |
| Searching | Paces with a magnifying glass | Types |
| Editing | Hammers at its wall | Types |
| Running a command | Runs about with a brick overhead | Types |
| On the web | Spins a globe | Types |
| Delegating | Shouts through a megaphone | The same |
| Waiting for you | | Jumps and waves, and the sign pulses amber |
| Finished | Cheers under confetti | |

Idle sessions sleep in the break room. Rooms of the same project sit together. In a short window the ceilings get lower, then the rooms that do not fit become lines below the others; subagents that do not fit are listed at the bottom of the room. It looks best in a terminal with 24-bit colour, at least 96 columns wide.

![Office view](docs/bots-office.png)

### 2 Map

![Map view, animated](docs/bots-map.gif)

The details behind the office. Each session has a portrait acting out what it is doing, with its model, how long it has been up, a bar chart of the last 8 minutes and the size of its context. Below its title are the current action and a trail of its latest tool calls, oldest fading out and repeats folded:

    ▤ Read ▸ ◎ Grep ▸ ✎ Edit ▸ ❯ Bash ×2 ▸ ⠹ thinking

Subagents hang under whoever started them, with the commands the session is running. A dot travels along the branch to each one that is working.

| Glyph | The agent is |
|---|---|
| `✦` `¶` | Thinking, or replying |
| `▤` `◎` | Reading a file, or searching |
| `✎` `❯` `◍` | Editing, running a command, on the web |
| `⇣` | Delegating to a subagent |
| `◆` | Calling any other tool |

Finished subagents are hidden after 10 minutes (`a` shows them). One that has not finished but has been silent for 30 minutes is marked stalled. In a short window everybody shrinks to one line, sleepers first. Sessions have round faces and subagents square ones:

![Map view in a short window](docs/bots-compact.png)

### 3 Feed

On top, a lane per worker for the last 8 minutes, with a block in the colour of the tool wherever it made a call. Below, every tool call from every session and subagent in time order, newest at the bottom.

![Feed view](docs/bots-feed.png)

### 4 Stats

Up to three of the busiest sessions on a podium, prizes such as biggest brain and sleepyhead, then messages in the last 8 minutes, context size and the mix of tools per session. Counts cover the recent end of each transcript (about the last 500 KB), not the whole session. The podium needs a window at least 84 columns wide and tall enough; otherwise you get the prizes as a list.

![Stats view](docs/bots-stats.png)

## claude-usage: your limits and where the tokens went

- **Pace and projection:** burn rate, when you would hit the limit, and where you land at reset.
- **Local breakdowns:** tokens per model, per project and per hour, from this machine's Claude Code logs.

| Key | View | What it shows |
|---|---|---|
| `1` | [Overview](#1-overview) | Every limit as a tank filling up, with its reset countdown, pace and burn rate; today's numbers, 24-hour activity, where the week went |
| `2` | [Models](#2-models) | Who wrote the most this week, and tokens per model for the session and week, with cache hit rates |
| `3` | [Activity](#3-activity) | The last 24 hours as a skyline, last 7 days by model, and an hour-of-day heatmap |
| `4` | [Projects](#4-projects) | A town with a building per project, and the projects and sessions that used the most this week |

Keys: `1`-`4` view, `←`/`→`/`tab` cycle, `r` refresh now, `q` quit. Sections that do not fit the window are hidden, so make it taller to see more.

    claude-usage                  # live view
    claude-usage --view models    # open on a view (name or 1-4)
    claude-usage --once           # print one view and exit
    claude-usage --once --all     # print all four views
    claude-usage --compact        # overview with only the limit bars
    claude-usage -i 120           # poll every 120 s (default 60, minimum 30)
    claude-usage --demo           # sample data, no login needed
    claude-usage --json           # raw API response

### 1 Overview

Every limit is a tank. The water is what you have used, and the dashed line is how much of the window's time has passed, so water below the line means you are under pace. It turns from blue to amber, orange and red as it fills, and the swimmer gets less relaxed about it. Under each tank are the exact numbers: used and left, time to the reset, pace, projection, burn rate and the trend since the window started.

![Overview](docs/overview.png)

With `--compact`, in a window too small for the tanks, or without colour, the limits are plain bars.

### 2 Models

The models of the week, each standing on what it wrote. Below, tokens per model for the week and the current 5-hour session, with input, cache writes and reads, and cache hit rate.

![Models view](docs/models.png)

### 3 Activity

Output tokens over the last 24 hours under the sky each hour had, the last 7 days split by model, and a heatmap of the hours you work.

![Activity view](docs/activity.png)

### 4 Projects

A building per project: taller for more output, with floors in the colours of the models that wrote it. Somebody waves outside if the project was active in the last 30 minutes. Below are the projects and the heaviest individual sessions in numbers.

![Projects view](docs/projects.png)

### Reading the limits

The dashed line across a tank (`┃` on a plain bar) marks how much of the window's time has passed.

| Line | Meaning |
|---|---|
| `▼ under pace` | Using your limit more slowly than time is passing |
| `● on pace` | Within 5 points of elapsed time |
| `▲ ahead of pace` | Using it faster than time is passing |
| `▲ full in ~…` | At the current burn rate you hit the limit before the reset |
| `~N% at reset` | Where the current burn rate leaves you when the window resets |
| `○ No session limit is being reported` | The API lists no 5-hour session right now |
| `↺ Window has reset` | The reset time has passed; fresh numbers are fetched within seconds |
| `↺ Reset early` | The limit dropped before its reset time; pace is measured from that moment |

The burn rate uses the last hour (session) or last 24 hours (weekly) once enough
readings exist, and the window average before that.

## Sponsor

If these tools are useful to you, you can [sponsor their development](https://github.com/sponsors/abedinia).

## Install

    git clone https://github.com/Hexopan-Lab/agent-terminal-office.git
    cd agent-terminal-office

To run every command from anywhere:

    mkdir -p ~/.local/bin
    ln -s "$PWD"/bin/* ~/.local/bin/

Link the files rather than copying them: both scripts need `vendors.py` next to them.

Requirements:

- Linux or macOS with Python 3.9+ and `rich` (`pip install rich`, or `sudo apt install python3-rich`).
- For `claude-usage`: Claude Code signed in with a Claude subscription (not needed for `--demo`).
- For the office commands: nothing else; they need no login. On macOS they use the built-in `lsof` to see which sessions are open.

## How it works and privacy

**claude-bots**

- It reads `~/.claude/sessions`, the session transcripts and the process table. It needs no login and sends nothing anywhere.
- These are undocumented Claude Code internals, so an update may break it.
- Titles, paths and command lines are shown as they are, so check the screen before sharing it.

**claude-usage**

- Limits come from the undocumented endpoint behind Claude Code's `/usage`; an update may break it.
- Your login (`~/.claude/.credentials.json`, or the Keychain on macOS) is read and sent only to `api.anthropic.com`. It is never written or printed.
- Token counts, charts and project names come from this machine's Claude Code logs only.
- Limit percentages are appended to `~/.cache/claude-usage/history.jsonl` for the burn rate, trend and early-reset detection. Nothing else is stored; delete the file any time.

**The other agents**

- Sessions and tokens are read from the files each agent keeps under `~/.codex`, `~/.gemini/antigravity-cli`, `~/.grok` and `~/.local/share/opencode`. These are undocumented too, so an update may break an agent; the others keep working.
- Their login files are never opened, and the office commands send nothing anywhere.
- `agy-usage` and `agent-usage` run `agy usage`, which asks Google for your quota with Antigravity's own login.

## Troubleshooting

- **Login token expired / rejected:** open Claude Code once.
- **Rate limited:** the tool backs off by itself; use a larger `-i`.
- **Needs `rich`:** install it for the Python that `python3` points to.

## Development

Rebuild the pictures with `python3 tools/screenshots.py`. It needs Google Chrome or Chromium, and ffmpeg for the animations; `--stills` skips the animations.

Unofficial project, not affiliated with Anthropic.
