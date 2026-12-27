"""Lets agent-office show what Claude Code is asking you.

Claude Code keeps a command or question to itself until you have answered. It does run a
hook when it asks. "agent-office --connect-claude" adds this file as that hook; it notes the
request in ~/.cache/agent-office and prints nothing, so it never answers for you.
"""

import json
import os
import shlex
import sys
import time
from pathlib import Path

NOTES = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "agent-office" / "claude"
EVENT = "PermissionRequest"


def note_path(session):
    return NOTES / ("".join(c for c in str(session) if c.isalnum() or c == "-")[:80] + ".json")


def write_note(request):
    """Only what the board shows: file contents and the like stay out of it."""
    args = request.get("tool_input")
    args = args if isinstance(args, dict) else {}
    keep = ("command", "description", "file_path", "path", "url", "query", "pattern", "questions")
    note = {"at": time.time(), "tool": str(request.get("tool_name") or ""),
            "input": {key: args[key] for key in keep if key in args}}
    NOTES.mkdir(parents=True, exist_ok=True, mode=0o700)
    for old in NOTES.glob("*.json"):
        if old.stat().st_mtime < time.time() - 86400:
            old.unlink()
    path = note_path(request.get("session_id"))
    fresh = path.with_suffix(f".{os.getpid()}")
    with open(os.open(fresh, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as handle:
        json.dump(note, handle)
    os.replace(fresh, path)


def read_note(session, since):
    """The latest request of a session, unless it is older than its present wait."""
    try:
        note = json.loads(note_path(session).read_text(encoding="utf-8"))
        return note if note["at"] >= since - 3 else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def ours(group):
    return "claude_hook.py" in json.dumps(group)


def connected(settings):
    try:
        return "claude_hook.py" in settings.read_text(encoding="utf-8")
    except OSError:
        return False


def connect(settings, on=True):
    """Add the hook to Claude Code's settings, or take it out; everything else stays."""
    before = settings.read_text(encoding="utf-8") if settings.exists() else "{}"
    data = json.loads(before)
    hooks = data.setdefault("hooks", {})
    groups = [group for group in hooks.get(EVENT, []) if not ours(group)]
    if on:
        command = shlex.join([sys.executable or "python3", str(Path(__file__).resolve())])
        groups.append({"matcher": "*", "hooks": [{"type": "command", "command": command,
                                                  "timeout": 5}]})
    if groups:
        hooks[EVENT] = groups
    else:
        hooks.pop(EVENT, None)
    if not hooks:
        del data["hooks"]
    target = settings.resolve()                      # it may be a link into somebody's dotfiles
    target.parent.mkdir(parents=True, exist_ok=True)
    if settings.exists():
        backup = target.with_name(target.name + ".before-agent-office")
        backup.write_text(before, encoding="utf-8")
        backup.chmod(0o600)
    fresh = target.with_name(target.name + ".new")
    fresh.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    fresh.chmod(target.stat().st_mode & 0o777 if target.exists() else 0o600)
    os.replace(fresh, target)


if __name__ == "__main__":
    try:
        write_note(json.load(sys.stdin))
    except Exception:                                # never get in the way of Claude Code
        pass
