"""Readers for the coding agents other than Claude Code: Codex, Antigravity, Grok, OpenCode.

agent-office calls sessions() for what is running now. Everything is read from the files
each agent keeps for itself, which are undocumented and may change with an update. Login
files are never opened and nothing leaves this machine.
"""

import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlparse

HOME = Path.home()
CODEX_DIR = Path(os.environ.get("CODEX_HOME") or HOME / ".codex")
AGY_DIR = HOME / ".gemini" / "antigravity-cli"
GROK_DIR = Path(os.environ.get("GROK_HOME") or HOME / ".grok")
OPENCODE_DIR = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local" / "share") / "opencode"

LABELS = {"claude": "Claude Code", "codex": "Codex", "agy": "Antigravity", "grok": "Grok",
          "opencode": "OpenCode"}
OTHERS = ("codex", "agy", "grok", "opencode")
TAIL, MOST = 512 * 1024, 16 * 1024 * 1024
STALE = 30 * 60          # an unfinished turn silent this long is not called working
OPENCODE_IDLE = 3600     # its server keeps every session, so only show the recent ones

TOOL_KINDS = {
    # Codex
    "exec": "run", "exec_command": "run", "write_stdin": "run", "shell": "run",
    "shell_command": "run", "local_shell": "run", "apply_patch": "edit", "view_image": "read",
    "web_search": "web", "spawn_agent": "agent", "wait_agent": "agent", "send_input": "agent",
    # Antigravity
    "run_command": "run", "manage_task": "run", "read_file": "read", "write_file": "edit",
    "edit_file": "edit", "search_web": "web", "read_url_content": "web", "list_dir": "search",
    "grep_search": "search", "find_by_name": "search", "invoke_subagent": "agent",
    "manage_subagents": "agent", "send_message": "agent",
    # Grok
    "run_terminal_command": "run", "search_replace": "edit", "web_fetch": "web",
    "search_tool": "search", "spawn_subagent": "agent",
    # OpenCode
    "bash": "run", "execute": "run", "read": "read", "grep": "search", "glob": "search",
    "list": "search", "edit": "edit", "write": "edit", "patch": "edit", "webfetch": "web",
    "websearch": "web", "subagent": "agent", "task": "agent",
}
SHORT = {"run_terminal_command": "terminal", "spawn_subagent": "subagent",
         "invoke_subagent": "subagent"}
# Tools that need a moment at most, or run a command that shows up as a process. Started
# but not finished with no process to show for it, they are waiting for permission.
PROMPT = ("run", "edit", "read", "search")
PATIENT = ("exec", "execute", "write_stdin", "manage_task", "search_tool")   # these may just take long
ASKING = ("ask_question", "question", "request_user_input", "ask_user_question")
DETAILS = ("description", "toolSummary", "cmd", "command", "CommandLine", "path", "Path",
           "file_path", "target_file", "pattern", "query", "Query", "url", "Url", "Role",
           "task_name", "ToolName")

# ── small helpers ───────────────────────────────────────────────────────────

def clean(value, limit=200):
    """One printable line: transcript text must not smuggle terminal escapes."""
    text = " ".join(str(value or "").split())
    return "".join(c for c in text if c.isprintable())[:limit]


def count(value):
    return value if isinstance(value, int) and value > 0 else 0


def seconds(value):
    """An ISO time as seconds since 1970, or None."""
    try:
        text = str(value).replace("Z", "+00:00")
        text = re.sub(r"\.(\d+)", lambda m: "." + m.group(1)[:6].ljust(6, "0"), text)
        when = datetime.fromisoformat(text)
    except ValueError:
        return None
    return (when if when.tzinfo else when.replace(tzinfo=timezone.utc)).timestamp()


def read_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def as_dict(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}


def json_lines(path, size=None):
    """The entries of a .jsonl file, or of its last size bytes."""
    with open(path, "rb") as handle:
        start = max(0, os.fstat(handle.fileno()).st_size - size) if size else 0
        handle.seek(start)
        lines = handle.read().split(b"\n")
    for line in lines[1 if start else 0:]:
        entry = as_dict(line.decode("utf-8", "replace"))
        if entry:
            yield entry


def query(path, sql, args=()):
    """Rows of a read-only query; none when the file is missing, busy or laid out differently."""
    if not path.is_file():
        return []
    try:
        link = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=1)
    except sqlite3.Error:
        return []
    try:
        return link.execute(sql, args).fetchall()
    except sqlite3.Error:
        return []
    finally:
        link.close()


_cache = {}


def cached(name, paths, make):
    """make(), again only once one of the files has changed."""
    marks = []
    for path in paths:
        try:
            stat = path.stat()
            marks.append((stat.st_mtime_ns, stat.st_size))
        except OSError:
            marks.append(None)
    if name not in _cache or _cache[name][0] != marks:
        _cache[name] = (marks, make())
    return _cache[name][1]


# ── what a transcript says ──────────────────────────────────────────────────

def asked(name, args, what="", why=""):
    """What a tool call wants from you, in words: a question with its options, or the command."""
    first = args.get("questions")
    first = first[0] if isinstance(first, list) and first and isinstance(first[0], dict) else args
    text = first.get("question")
    if isinstance(text, str):
        options = [option.get("label") if isinstance(option, dict) else option
                   for option in first.get("options") or [] if option]
        return {"kind": "question", "tool": name, "what": clean(text, 400), "why": "",
                "options": [clean(option, 60) for option in options][:6]}
    keys = ("command", "cmd", "CommandLine", "file_path", "filePath", "path", "target_file",
            "url", "query", "pattern", "description")
    what = what or next((args[key] for key in keys if args.get(key)), "")
    if isinstance(what, list):
        what = " ".join(map(str, what))
    why = why or args.get("justification") or args.get("description") or ""
    return {"kind": "permission", "tool": name, "what": clean(what, 400),
            "why": clean(why, 200) if why != what else "", "options": []}


class Story:
    """What an agent has been up to, gathered entry by entry from its transcript."""

    def __init__(self):
        self.title = self.model = self.action = self.cwd = ""
        self.phase = self.context = self.last = self.began = self.pending = self.ask = None
        self.done, self.asking = True, False
        self.events = []
        self.spawned = {}

    def beat(self, when):
        if when:
            self.last = when

    def turn(self, phase, done=False):
        if self.done and not done:
            self.began = self.last
        self.phase, self.done, self.asking, self.pending = phase, done, False, None

    def call(self, name, args, when, what=None, why=""):
        name = clean(name, 60) or "tool"
        kind = TOOL_KINDS.get(name, "tool")
        if what is None:
            what = next((args[key] for key in DETAILS if args.get(key)), "")
        if isinstance(what, list):
            what = " ".join(map(str, what))
        full, name = name, SHORT.get(name, name.rsplit("__", 1)[-1])[:16]
        self.ask = asked(name, args, what, why)
        self.turn(kind)
        self.asking = name in ASKING
        self.pending = when if kind in PROMPT and full not in PATIENT else None
        self.action = clean(f"{name}: {what}" if what else name)
        self.events.append((when or time.time(), name, clean(what, 120), kind))

    def node(self):
        return {"model": self.model, "action": self.action, "phase": self.phase,
                "events": self.events[-80:],
                "context": self.context,
                "pending": None if self.done else self.pending, "last": self.last}


def tail_story(path, tell, enough):
    """A Story from the end of a transcript, read further back until enough(entries)."""
    def make():
        size = TAIL
        try:
            while True:
                entries = list(json_lines(path, size))
                if size >= min(MOST, path.stat().st_size) or enough(entries):
                    break
                size *= 4
        except OSError:
            entries = []
        story = Story()
        for entry in entries:
            try:
                tell(story, entry)
            except (AttributeError, KeyError, TypeError, ValueError):
                continue                             # one odd entry must not hide the rest
        return story
    return cached(("story", path), [path], make)


# ── processes ───────────────────────────────────────────────────────────────

RUNNERS = ("node", "bun", "deno", "python", "python3")


def vendor_pids(name, table):
    """Processes that are this agent's command line, however it was started."""
    found = []
    for pid, (_, _, args) in table.items():
        words = [os.path.basename(word) for word in args.split(" ")[:2]]
        if words[:1] == [name] or (len(words) > 1 and words[0] in RUNNERS and words[1] == name):
            found.append(pid)
    return found


def open_files(pids):
    """{path: pid} for the files these processes hold open, and {pid: working folder}."""
    files, folders = {}, {}
    if not pids:
        return files, folders
    if sys.platform.startswith("linux"):
        for pid in pids:
            try:
                folders[pid] = os.readlink(f"/proc/{pid}/cwd")
                for handle in os.listdir(f"/proc/{pid}/fd"):
                    try:
                        files[os.readlink(f"/proc/{pid}/fd/{handle}")] = pid
                    except OSError:
                        continue
            except OSError:
                continue
        return files, folders
    try:
        out = subprocess.run(["lsof", "-nP", "-a", "-p", ",".join(map(str, pids)), "-Ffn"],
                             capture_output=True, text=True, errors="replace", timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return files, folders
    pid = handle = None
    for line in out.splitlines():
        kind, value = line[:1], line[1:]
        if kind == "p":
            pid = int(value)
        elif kind == "f":
            handle = value
        elif kind == "n" and handle == "cwd":
            folders[pid] = value
        elif kind == "n":
            files[value] = pid
    return files, folders


# ── putting sessions together ───────────────────────────────────────────────

def make_agent(ident, kind, name, story, started, now, ended=False):
    last = story.last or started or now
    silent = max(0, now - last)
    done = ended or (story.done and story.last is not None)
    return {**story.node(), "id": ident, "type": clean(kind or "agent", 40), "name": clean(name),
            "state": "done" if done else "stalled" if silent > STALE else "working",
            "silent": silent, "started": started or last,
            "age": max(0, (last if done else now) - (started or last)), "children": []}


def make_session(vendor, ident, story, now, pid=None, title="", cwd="", started=None,
                 agents=(), waiting=False, up=None):
    working = any(a["state"] == "working" for a in walk(agents))
    last = story.last or started
    if waiting or story.asking:
        status = "waiting"
    elif story.done or (last and now - last > STALE and not working):
        status = "idle"
    else:
        status = "busy"
    node = story.node()
    if status == "idle" and working:                 # the turn ended, its subagents did not
        status, node["phase"] = "busy", "agent"
    if status == "waiting" and not node["action"]:
        node["action"] = "waiting for you"
    return {**node, "vendor": vendor, "name": f"{vendor}-{clean(ident)[-4:]}", "id": ident,
            "status": status, "since": max(0, now - ((story.began if status == "busy" else None) or last)) if last else None,
            "up": up if up is not None else now - started if started else None,
            "cwd": clean(cwd or story.cwd), "title": clean(title or story.title),
            "agents": list(agents), "pid": pid,
            "ask": {**(story.ask or asked("", {})),
                    "kind": "question" if story.asking else "permission"}}


def walk(agents):
    for agent in agents:
        yield agent
        yield from walk(agent["children"])


# ── Codex ───────────────────────────────────────────────────────────────────

CODEX_JS = re.compile(r"\btools\.(\w+)")
CODEX_WHAT = re.compile(r"\b(?:cmd|command|path|query|url)\s*:\s*(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')")
CODEX_WHY = re.compile(r"\bjustification\s*:\s*(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')")
CODEX_FILE = re.compile(r"\*\*\* (?:Add|Update|Delete) File: (.+)")


def codex_call(story, item, when):
    name = item.get("name") or item["type"].replace("_call", "")
    if item["type"] == "custom_tool_call":
        text = str(item.get("input") or "")
        found = CODEX_WHAT.search(text)
        what = found.group(1)[1:-1] if found else ""
        reason = CODEX_WHY.search(text)
        why = reason.group(1)[1:-1] if reason else ""
        patched = CODEX_FILE.search(text)
        if patched:
            what = patched.group(1)
        if name == "exec":                           # a script that calls the real tools
            for inner in CODEX_JS.findall(text) or [name]:
                story.call(inner, {}, when, what, why)
        else:
            story.call(name, {}, when, what, why)
        return
    args = as_dict(item.get("arguments")) or as_dict(item.get("action"))
    command = args.get("command")
    if isinstance(command, list) and len(command) > 2 and command[1] in ("-lc", "-c"):
        args["command"] = command[2]
    story.call(name, args, when)


def codex_tell(story, entry):
    when = seconds(entry.get("timestamp"))
    item = entry.get("payload") or {}
    kind = item.get("type")
    if entry.get("type") == "turn_context":
        story.model = clean(item.get("model"), 60) or story.model
        story.cwd = clean(item.get("cwd")) or story.cwd
    elif kind == "task_started":
        story.beat(when)
        story.turn("think")
    elif kind in ("task_complete", "turn_aborted"):
        story.beat(when)
        story.turn(None, done=True)
    elif kind == "token_count":
        usage = (item.get("info") or {}).get("last_token_usage") or {}
        story.context = count(usage.get("input_tokens")) or story.context
    elif entry.get("type") != "response_item":
        return
    elif kind == "reasoning":
        story.beat(when)
        story.phase = "think"
    elif kind == "message" and item.get("role") == "assistant":
        story.beat(when)
        story.phase = "write"
    elif kind in ("function_call", "custom_tool_call", "local_shell_call", "web_search_call"):
        story.beat(when)
        codex_call(story, item, when)
    elif str(kind).endswith("_output"):
        story.beat(when)
        story.phase, story.asking, story.pending = "think", False, None


def codex_story(path):
    return tail_story(path, codex_tell, lambda entries: any(
        e.get("type") == "turn_context" for e in entries))


def codex_head(path):
    """The first line of a rollout, which never changes: who it is and who started it."""
    if ("head", path) not in _cache:
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                head = as_dict(handle.readline()).get("payload") or {}
        except OSError:
            head = {}
        if not head:
            return {}
        _cache["head", path] = {key: head.get(key) for key in (
            "id", "parent_thread_id", "timestamp", "cwd", "agent_nickname", "agent_path", "source")}
    return _cache["head", path]


def codex_parent(head):
    source = head.get("source") if isinstance(head.get("source"), dict) else {}
    spawn = source.get("subagent") if isinstance(source.get("subagent"), dict) else {}
    spawn = spawn.get("thread_spawn") if isinstance(spawn.get("thread_spawn"), dict) else {}
    return head.get("parent_thread_id") or spawn.get("parent_thread_id")


def codex_rollouts(since):
    for path in (CODEX_DIR / "sessions").rglob("rollout-*.jsonl"):
        try:
            if path.stat().st_mtime >= since:
                yield path
        except OSError:
            continue


def codex_titles():
    states = sorted(CODEX_DIR.glob("state_*.sqlite"),
                    key=lambda p: int(re.sub(r"\D", "", p.stem) or 0))
    if not states:
        return {}
    path = states[-1]
    return cached("codex titles", [path, Path(f"{path}-wal")], lambda: {
        ident: title or first for ident, title, first in query(
            path, "select id, title, first_user_message from threads "
                  "order by updated_at desc limit 500")})


def codex_sessions(table, now):
    files, _ = open_files(vendor_pids("codex", table))
    live = {Path(name): pid for name, pid in files.items()
            if os.path.basename(name).startswith("rollout-") and name.endswith(".jsonl")}
    if not live:
        return []
    below = {}
    for path in {*codex_rollouts(now - 86400), *live}:
        head = codex_head(path)
        if codex_parent(head):
            below.setdefault(codex_parent(head), []).append((path, head))
    titles = codex_titles()

    def crew(ident, seen):
        agents = []
        for path, head in below.get(ident, []):
            if head["id"] in seen:
                continue
            name = str(head.get("agent_path") or "").rsplit("/", 1)[-1].replace("_", " ")
            agent = make_agent(head["id"], head.get("agent_nickname"), name, codex_story(path),
                               seconds(head.get("timestamp")), now)
            agent["children"] = crew(head["id"], seen | {head["id"]})
            agents.append(agent)
        return sorted(agents, key=lambda a: a["started"])

    found = []
    for path, pid in live.items():
        head = codex_head(path)
        if not head or codex_parent(head):
            continue
        found.append(make_session(
            "codex", head["id"], codex_story(path), now, pid, titles.get(head["id"], ""),
            head.get("cwd"), seconds(head.get("timestamp")), crew(head["id"], {head["id"]})))
    return found


# ── Antigravity ─────────────────────────────────────────────────────────────

def agy_args(call):
    """Tool arguments; in the short transcript each one is itself JSON."""
    args = {}
    for key, value in as_dict(call.get("args")).items():
        if isinstance(value, str) and value[:1] == '"':
            try:
                value = json.loads(value)
            except ValueError:
                value = value.strip('"')
        args[key] = value
    return args


def agy_tell(story, entry):
    when, kind = seconds(entry.get("created_at")), entry.get("type")
    story.beat(when)
    if kind == "USER_INPUT":
        story.turn("think")
        asked = re.search(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", str(entry.get("content")), re.S)
        if asked:
            story.title = clean(asked.group(1))
    elif kind == "PLANNER_RESPONSE":
        story.model = clean(entry.get("model"), 60) or story.model
        story.context = (count(entry.get("input_tokens")) + count(entry.get("cache_read_tokens"))
                         or story.context)
        calls = entry.get("tool_calls") or []
        for call in calls:
            story.call(call.get("name"), agy_args(call), when)
        if not calls:
            story.turn("write", done=True)
    elif kind == "ERROR_MESSAGE":
        story.turn(None, done=True)
    elif entry.get("status") != "RUNNING":           # a tool result or a message from outside
        story.turn("think")


def agy_log(ident):
    return AGY_DIR / "brain" / ident / ".system_generated" / "logs" / "transcript.jsonl"


def agy_story(ident):
    return tail_story(agy_log(ident), agy_tell, lambda entries: any(
        e.get("type") == "PLANNER_RESPONSE" for e in entries))


def agy_summaries():
    path = AGY_DIR / "conversation_summaries.db"

    def make():
        found = {}
        for ident, title, preview, places, parent, asks, when in query(
                path, "select conversation_id, title, preview, workspace_uris, "
                      "parent_conversation_id, has_waiting_steps, last_modified_time "
                      "from conversation_summaries"):
            try:
                place = unquote(urlparse(json.loads(places)[0]).path)
            except (ValueError, TypeError, IndexError):
                place = ""
            found[ident] = {"title": title or preview, "cwd": place, "parent": parent,
                            "asks": bool(asks), "when": seconds(when) or 0}
        return found
    return cached("agy summaries", [path, Path(f"{path}-wal")], make)


def agy_started(ident):
    if _cache.get(("agy start", ident)) is None:
        try:
            with open(agy_log(ident), encoding="utf-8", errors="replace") as handle:
                _cache["agy start", ident] = seconds(as_dict(handle.readline()).get("created_at"))
        except OSError:
            return None
    return _cache["agy start", ident]


def agy_children(ident):
    for path in (AGY_DIR / "brain" / ident / ".system_generated" / "subagents").glob("*.json"):
        yield path.stem, read_json(path)


def agy_sessions(table, now):
    files, folders = open_files(vendor_pids("agy", table))
    live = {}
    for name, pid in files.items():
        path = Path(name)
        if path.parent == AGY_DIR / "conversations" and path.suffix == ".db":
            live[path.stem] = pid
    if not live:
        return []
    known = agy_summaries()
    born = {child for ident in live for child, _ in agy_children(ident)}

    def crew(ident, seen):
        agents = []
        for child, about in agy_children(ident):
            if child in seen:
                continue
            who = as_dict(about.get("subagentDescriptor"))
            ended = child not in live or "ALIVE" not in str(about.get("state") or "ALIVE")
            agent = make_agent(child, who.get("typeName"), who.get("role"), agy_story(child),
                               agy_started(child), now, ended)
            agent["children"] = crew(child, seen | {child})
            agents.append(agent)
        return sorted(agents, key=lambda a: a["started"])

    found = []
    for ident, pid in live.items():
        about = known.get(ident) or {}
        if ident in born or about.get("parent") in live or not agy_log(ident).exists():
            continue
        story = agy_story(ident)
        asks = about.get("asks") and about["when"] >= (story.last or 0) - 2
        found.append(make_session("agy", ident, story, now, pid, about.get("title"),
                                  about.get("cwd") or folders.get(pid), agy_started(ident),
                                  crew(ident, {ident}), waiting=bool(asks)))
    return found


# ── Grok ────────────────────────────────────────────────────────────────────

def grok_tell(story, entry):
    params = entry.get("params") or {}
    update, meta = params.get("update") or {}, params.get("_meta") or {}
    when = count(meta.get("agentTimestampMs")) / 1000 or count(entry.get("timestamp")) or None
    kind = update.get("sessionUpdate")
    story.context = count(meta.get("totalTokens")) or story.context
    if kind == "user_message_chunk":
        story.beat(when)
        story.turn("think")
    elif kind == "agent_thought_chunk":
        story.beat(when)
        story.turn("think")
    elif kind == "agent_message_chunk":
        story.beat(when)
        story.turn("write")
    elif kind == "tool_call":
        story.beat(when)
        name, args = update.get("title"), as_dict(update.get("rawInput"))
        ident = update.get("toolCallId")
        if name == "use_tool":                       # an MCP tool, called through this one
            inner = as_dict(args.get("tool_input"))
            story.call(args.get("tool_name"), inner, when)
        else:
            story.call(name, args, when)
        if name == "spawn_subagent":
            story.spawned[ident] = {"type": args.get("subagent_type") or "subagent", "when": when,
                                    "name": args.get("description"), "ended": None}
    elif kind == "tool_call_update" and update.get("status") in ("completed", "failed"):
        story.beat(when)
        story.turn("think")
        if update.get("toolCallId") in story.spawned:
            story.spawned[update["toolCallId"]]["ended"] = when
    elif kind == "turn_completed":
        story.beat(when)
        story.turn(None, done=True)
        for child in story.spawned.values():
            child["ended"] = child["ended"] or when


def grok_asks(folder):
    """Whether the last permission it asked for is still unanswered."""
    path = folder / "events.jsonl"

    def make():
        asks = False
        try:
            for entry in json_lines(path, 64 * 1024):
                kind = entry.get("type")
                if kind == "permission_requested":
                    asks = True
                elif kind in ("permission_resolved", "turn_ended", "turn_started"):
                    asks = False
        except OSError:
            pass
        return asks
    return cached(("grok asks", folder), [path], make)


def grok_sessions(table, now):
    files, _ = open_files(vendor_pids("grok", table))
    root, found = GROK_DIR / "sessions", []
    for name, pid in files.items():
        path = Path(name)
        if path.name != "events.jsonl" or root not in path.parents:
            continue
        about = read_json(path.parent / "summary.json")
        if "subagent" in str(about.get("session_kind")):
            continue                                 # shown with the session that started it
        story = tail_story(path.parent / "updates.jsonl", grok_tell, lambda entries: any(
            (e.get("params") or {}).get("update", {}).get("sessionUpdate") == "user_message_chunk"
            for e in entries))
        agents = []
        for ident, child in story.spawned.items():   # its own log holds only the start and the end
            tale = Story()
            tale.last, tale.done = child["ended"] or now, bool(child["ended"])
            agents.append(make_agent(ident, child["type"], child["name"], tale, child["when"], now))
        info = as_dict(about.get("info"))
        session = make_session(
            "grok", info.get("id") or path.parent.name, story, now, pid,
            about.get("generated_title") or about.get("session_summary"),
            info.get("cwd") or unquote(path.parent.parent.name), seconds(about.get("created_at")),
            agents, waiting=grok_asks(path.parent))
        session["model"] = clean(about.get("current_model_id"), 60)
        found.append(session)
    return found


# ── OpenCode ────────────────────────────────────────────────────────────────

def opencode_files():
    path = OPENCODE_DIR / "opencode.db"
    return path, [path, Path(f"{path}-wal")]


def opencode_story(path, ident, busy):
    story = Story()
    rows = query(path, "select type, time_created, json_remove(data, '$.state.content', "
                       "'$.state.metadata', '$.state.input.content', '$.state.input.newString', "
                       "'$.state.input.oldString') from session_part where session_id = ? "
                       "order by time_created desc, ordinal desc limit 200", (ident,))
    for kind, when, data in reversed(rows):
        when, data = when / 1000, as_dict(data)
        story.beat(when)
        if kind == "tool":
            state = as_dict(data.get("state"))
            story.call(data.get("name"), as_dict(state.get("input")), when)
            if state.get("status") != "running":         # still being written, or over
                story.pending = None
            elif story.pending:
                story.pending = (count(as_dict(data.get("time")).get("ran")) or when * 1000) / 1000
            if state.get("status") in ("completed", "error"):
                story.turn("think")
                story.beat(count(as_dict(data.get("time")).get("completed")) / 1000)
        else:
            story.turn("write" if kind == "text" else "think")
    for (data,) in query(path, "select data from session_message where session_id = ? and "
                               "type = 'assistant' order by seq desc limit 3", (ident,)):
        data = as_dict(data)
        used = as_dict(data.get("tokens"))
        story.model = story.model or clean(as_dict(data.get("model")).get("id"), 60)
        story.context = story.context or count(used.get("input")) + count(
            as_dict(used.get("cache")).get("read")) or None
    story.done = not busy
    if not busy:
        story.phase, story.asking, story.pending = None, False, None
    return story


def opencode_sessions(table, now):
    pids = vendor_pids("opencode", table)
    path, paths = opencode_files()
    files, _ = open_files(pids)
    # Several servers may share the file; blame a session on one only when there is one.
    holders = {pid for name, pid in files.items() if name == str(path)}
    if not holders:
        return []
    since = min(table[pid][1] for pid in holders) if holders else 0

    def make():
        rows = query(path, "select id, parent_id, title, directory, agent, time_created, "
                           "time_updated, time_busy, time_idle from session_v2 "
                           "where max(time_updated, coalesce(time_busy, 0)) > ? "
                           "order by time_created", ((now - 86400) * 1000,))
        found = []
        for ident, parent, title, folder, agent, born, touched, began, ended in rows:
            busy = bool(began and (not ended or ended < began))
            found.append((ident, parent, title, folder, agent, born / 1000,
                          max(touched, ended or 0) / 1000, busy, opencode_story(path, ident, busy)))
        return found
    rows = cached("opencode", paths, make)

    def crew(ident):
        agents = []
        for child, parent, title, _, agent, born, _, _, story in rows:
            if parent == ident:
                node = make_agent(child, agent, title, story, born, now)
                node["children"] = crew(child)
                agents.append(node)
        return agents

    found = []
    for ident, parent, title, folder, _, born, touched, busy, story in rows:
        if parent or (not busy and now - touched > OPENCODE_IDLE):
            continue
        found.append(make_session("opencode", ident, story, now,
                                  next(iter(holders)) if len(holders) == 1 else None, title,
                                  folder, born, crew(ident), up=min(now - born, since)))
    return found


# ── what agent-office calls ─────────────────────────────────────────────────

def chosen(wanted="all"):
    """The agents to show, from names separated by commas; all means those installed."""
    names = [{"antigravity": "agy"}.get(name.strip(), name.strip())
             for name in wanted.lower().split(",")]
    if "all" in names:
        return ("claude", *filter(installed, OTHERS))
    unknown = [name for name in names if name not in LABELS]
    if unknown:
        raise ValueError(f"unknown agent {unknown[0]!r}: choose from {', '.join(LABELS)} or all")
    return tuple(dict.fromkeys(names))


SESSIONS = {"codex": codex_sessions, "agy": agy_sessions, "grok": grok_sessions,
            "opencode": opencode_sessions}
FOLDERS = {"codex": CODEX_DIR, "agy": AGY_DIR, "grok": GROK_DIR, "opencode": OPENCODE_DIR}
def installed(vendor):
    return FOLDERS[vendor].is_dir()


def sessions(who, table, now):
    """Running sessions of these agents, and what went wrong for those that failed.
    One agent changing its files must not take the others off the screen."""
    found, failed = [], []
    for vendor in who:
        try:
            found += SESSIONS[vendor](table, now)
        except Exception as error:
            failed.append(clean(f"{LABELS[vendor]}: {type(error).__name__}: {error}", 120))
    return found, failed

