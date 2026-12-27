# agent-terminal-office

Watch all your coding agents work, in nine pixel-art dashboards in your terminal.

Every running Claude Code, Codex, Antigravity (`agy`), Grok or OpenCode session gets a worker, and its subagents work beside it. Leave `agent-office` open on a monitor and one look tells you who is working, how hard, and who is waiting for your answer.

![A tour of the nine dashboards](docs/dashboards.gif)

Try it without any agent running:

    git clone https://github.com/Hexopan-Lab/agent-terminal-office.git
    cd agent-terminal-office
    ./agent-office --demo

## Nine dashboards

Press `1` to `9` to switch. They all show the same sessions, live, and all of them list who needs you at the top.

| | | |
|---|---|---|
| [![office](docs/1-office.png)](docs/1-office.png)<br>**1 office**: a room each, with a desk and a wall of bricks | [![site](docs/2-site.png)](docs/2-site.png)<br>**2 site**: every tool call is a brick on the tower, and the crane swings faster when it is busy | [![factory](docs/3-factory.png)](docs/3-factory.png)<br>**3 factory**: tool calls are boxes on a belt that stops when the agent waits for you |
| [![space](docs/4-space.png)](docs/4-space.png)<br>**4 space**: a planet each, with its tool calls as moons | [![race](docs/5-race.png)](docs/5-race.png)<br>**5 race**: whoever made the most tool calls lately is ahead | [![garden](docs/6-garden.png)](docs/6-garden.png)<br>**6 garden**: every tool call is a flower that keeps growing |
| [![ice](docs/7-ice.png)](docs/7-ice.png)<br>**7 ice**: penguins pile up a fish for every tool call | [![control](docs/8-control.png)](docs/8-control.png)<br>**8 control**: a wall of monitors with charts and the latest steps | [![timeline](docs/9-timeline.png)](docs/9-timeline.png)<br>**9 timeline**: the last 8 minutes of every worker, and each tool call as it happens |

*Click a picture to see it full size. The pictures use made-up data from `--demo`.*

## What you see

- **Who needs you, and what for.** Whoever is waiting holds up a sign, and next to it is the command it wants to run, or the question and its options. The same is listed at the top, longest wait first: amber for a permission, blue for a question.
- **How busy everybody is.** A meter from *easy* to *on fire*, from the tool calls of the last two minutes. Busy workers sweat, and in the office the computer of the busiest ones burns.
- **What they are doing.** In most dashboards everybody acts out the tool in use, with the file or command below.
- **The details.** Press `→` to look closer at a session. The first press goes to whoever has waited longest.

## Ten crews

People, builders, robots, bots, screens, cats, dogs, pandas, penguins and frogs. Every dashboard has a crew that suits it, and the office and the timeline mix them all. Press `c` to put another crew in every dashboard, or start with one: `agent-office --crew cats`.

![The ten crews](docs/crews.png)

## Install

You need macOS or Linux, Python 3.9+ and `rich` (`pip install rich`, or `sudo apt install python3-rich`). Then, from the cloned folder:

    mkdir -p ~/.local/bin
    ln -s "$PWD/agent-office" ~/.local/bin/

Link it rather than copying it: it needs the files next to it.

If you use Claude Code, connect it too:

    agent-office --connect-claude       # --disconnect-claude takes it out again

Claude Code does not write down what it is asking until you have answered, so without this the board can only say that it is waiting. This adds a hook to Claude Code's `settings.json` (a copy of the old file is kept beside it) that notes the command or question for the office. It never answers for you. Sessions started afterwards use it.

## Use

    agent-office                        # every agent that is installed
    agent-office --agent codex,grok     # only these: claude, codex, agy, grok, opencode
    agent-office --dashboard race       # open another one first, by name or number
    agent-office --crew robots          # the same crew in every dashboard
    agent-office --once                 # print the dashboard once and exit
    agent-office --line                 # one line for a status bar
    agent-office --all                  # keep finished subagents in sight
    agent-office -i 5                   # look every 5 s (default 2)

| Key | Does |
|---|---|
| `1` to `9` | Switch dashboard |
| Mouse wheel, `↑` `↓` | Scroll; `PgUp`, `PgDn` or `space` for half a screen, `g` and `G` for the top and the end |
| `←` `→` or `tab` | Look closer at a session and scroll to it; `esc` closes it |
| `c` | Next crew |
| `a` | Show all finished subagents |
| `q` | Quit |

`--line` prints, for example, `1 waiting for you: api-server · 5 working · 2 sleeping`.

## Reading the office

In the office, the session sits at the desk. Its subagents wear hard hats, walk in when they are started and go home two minutes after they finish. When agents of several makes share the office, each make has its own shirt or scarf colour.

**What they are making is real.** Every tool call in the last 8 minutes is a brick in that worker's wall, in the colour of the tool, so a tall wall means a busy agent. In the other dashboards it is a box, a moon, a flower or a fish in the same colour; they show as many of the latest ones as fit.

| The agent is | A subagent | The session |
|---|---|---|
| Thinking | Hand on chin, thoughts rising | The same |
| Reading | Holds up a page | The same |
| Searching | Paces with a magnifying glass | Types |
| Editing | Hammers at its wall | Types |
| Running a command | Runs about with a brick overhead | Types |
| On the web | Spins a globe | Types |
| Delegating | Shouts through a megaphone | The same |
| Waiting for you | | Jumps, waves and holds up a sign |
| Finished | Cheers under confetti | |

| Meter | Tool calls a minute |
|---|---|
| easy | under 1 |
| steady | 1 or more, or a command is running |
| busy | 2 or more |
| flat out | 4 or more |
| on fire | 8 or more |

It counts tool calls, so an agent that thinks for a long time looks calm.

Idle sessions sleep in the break room; most other dashboards list them at the end. What does not fit in the window is a scroll away, with who needs you always in sight at the top. In a window under 39 columns sessions become single lines. It looks best with 24-bit colour and at least 96 columns.

## What it can tell about each agent

| | "Needs you" | Subagents |
|---|---|---|
| Claude Code | Yes, it says so itself; what it asks needs `--connect-claude` | Yes, nested too |
| Codex | Yes, worked out after about 5 seconds | Yes |
| Antigravity | Meant to work, not yet tested | Yes, nested too |
| Grok | Yes, it says so itself | Name and state only, not yet tested |
| OpenCode | Yes, worked out after about 5 seconds | Yes |

Codex and OpenCode do not record that they are asking for permission. The office works it out: a command or edit was started, has not finished, and no process is running for it. A slow step that starts no process can therefore look like a question for a moment, and a question can be missed while another session on the same server is running a command.

OpenCode's idle sessions are shown for an hour. Tested on macOS with Codex 0.178, Antigravity 1.6, Grok 1.0 and OpenCode 2.5; not yet on Linux.

## Privacy

- Everything comes from local files and the process table. It needs no login, never opens the agents' login files, and sends nothing over the network.
- The only things it writes are for `--connect-claude`: the hook in Claude Code's settings, and what Claude Code last asked in each session, in `~/.cache/agent-office`, readable only by you and removed after a day by the next request.
- It reads `~/.claude`, `~/.codex`, `~/.gemini/antigravity-cli`, `~/.grok` and `~/.local/share/opencode`. These formats are undocumented, so an update may break one agent; the others keep working.
- Titles, paths and commands are shown as they are, on the walls of the office. Check your screen before you share it.

## Development

    python3 -m unittest discover tests
    python3 tools/screenshots.py            # needs Chrome or Chromium, and ffmpeg for the GIF

`agent-office` draws the dashboards and reads Claude Code; `vendors.py` reads the other agents; `claude_hook.py` is the hook.

If it is useful to you, you can [sponsor its development](https://github.com/sponsors/abedinia).

Unofficial project, not affiliated with Anthropic, OpenAI, Google, xAI or OpenCode.
