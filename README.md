# agent-terminal-office

See all your coding agents at work, and get told when one needs you.

`agent-office` is a pixel-art office in your terminal. Every running Claude Code, Codex, Antigravity (`agy`), Grok or OpenCode session gets a room, and its subagents work there with it. When one of them is waiting for your permission, or finishes a long job, you get a desktop notification, so you can stop checking every terminal.

![The office, animated](docs/office.gif)

Try it without any agent running:

    git clone https://github.com/Hexopan-Lab/agent-terminal-office.git
    cd agent-terminal-office
    ./agent-office --demo

## What it does for you

- **Calls you.** You get a notification, with a sound on macOS, when an agent starts waiting for you, and one when it finishes after at least a minute of work. Whoever is waiting is also listed at the top, longest first.
- **Shows everybody at once.** Five kinds of agent, one screen: who is working, on what, in which project, who is asleep.
- **Lets you look closer.** Press `→` to pick a session and see its last tool calls, running commands and context size. The first press goes to whoever has waited longest.
- **Fits in a status bar.** `agent-office --line` prints, for example, `1 waiting for you: api-server · 5 working · 2 sleeping`.

![The office with every agent](docs/office.png)

*The pictures use made-up data from `--demo`.*

## Install

You need macOS or Linux, Python 3.9+ and `rich` (`pip install rich`, or `sudo apt install python3-rich`). Then, from the cloned folder:

    mkdir -p ~/.local/bin
    ln -s "$PWD/agent-office" ~/.local/bin/

Link it rather than copying it: it needs `vendors.py` next to it.

## Use

    agent-office                        # every agent that is installed
    agent-office --agent codex,grok     # only these: claude, codex, agy, grok, opencode
    agent-office --quiet                # start with alerts off
    agent-office --once                 # print the office once and exit
    agent-office --line                 # one line for a status bar
    agent-office --all                  # keep finished subagents in the room
    agent-office -i 5                   # look every 5 s (default 2)

| Key | Does |
|---|---|
| `←` `→` or `tab` | Look closer at a session; `esc` closes it |
| `n` | Alerts on or off |
| `a` | Show all finished subagents |
| `q` | Quit |

Alerts are sent only while the office is open. They use `osascript` on macOS and `notify-send` on Linux, or the terminal bell if there is neither.

## Reading the office

The session sits at the desk. Its subagents wear hard hats, walk in when they are started and go home two minutes after they finish. When agents of several makes share the office, each make has its own uniform.

**What they are making is real.** Every tool call in the last 8 minutes is a brick in that worker's wall, in the colour of the tool, so a tall wall means a busy agent.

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

Idle sessions sleep in the break room. In a small window the ceilings get lower, then rooms become single lines. It looks best with 24-bit colour and at least 96 columns.

## What it can tell about each agent

| | "Needs you" | Subagents |
|---|---|---|
| Claude Code | Yes, it says so itself | Yes, nested too |
| Codex | Yes, worked out after about 5 seconds | Yes |
| Antigravity | Meant to work, not yet tested | Yes, nested too |
| Grok | Yes, it says so itself | Name and state only, not yet tested |
| OpenCode | Yes, worked out after about 5 seconds | Yes |

Codex and OpenCode do not record that they are asking for permission. The office works it out: a command or edit was started, has not finished, and no process is running for it. A slow step that starts no process can therefore look like a question for a moment, and a question can be missed while another session on the same server is running a command.

OpenCode's idle sessions are shown for an hour. Tested on macOS with Codex 0.178, Antigravity 1.6, Grok 1.0 and OpenCode 2.5; not yet on Linux.

## Privacy

- Everything comes from local files and the process table. It needs no login, never opens the agents' login files, and sends nothing over the network.
- It reads `~/.claude`, `~/.codex`, `~/.gemini/antigravity-cli`, `~/.grok` and `~/.local/share/opencode`. These formats are undocumented, so an update may break one agent; the others keep working.
- Titles, paths and commands are shown as they are, in the office and in notifications. Check your screen before you share it.

## Development

    python3 -m unittest discover tests
    python3 tools/screenshots.py            # needs Chrome or Chromium, and ffmpeg for the GIF

`agent-office` draws the office and reads Claude Code; `vendors.py` reads the other agents.

If it is useful to you, you can [sponsor its development](https://github.com/sponsors/abedinia).

Unofficial project, not affiliated with Anthropic, OpenAI, Google, xAI or OpenCode.
