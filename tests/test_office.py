"""Run with: python3 -m unittest discover tests"""

import importlib.machinery
import importlib.util
import io
import json
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from rich.console import Console

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("agent_office", str(ROOT / "agent-office"))
office = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(office)
vendors = office.vendors
EVERYBODY = tuple(vendors.LABELS)


def session(status, since=0, agents=(), **more):
    return {"vendor": "codex", "id": "a", "status": status, "since": since, "agents": list(agents),
            "cwd": "/code/shop", "name": "codex-a", "title": "Fix it", "action": "run: ls", **more}


def draw(sessions, width, height=None, **options):
    console = Console(width=width, file=io.StringIO(), color_system=None)
    console.print(office.render(sessions, 1.0, width, height, **options))
    return console.file.getvalue()


class HeldUp(unittest.TestCase):
    """Codex and OpenCode: a call with no process behind it is waiting for permission."""

    def held(self, age, running=(), **more):
        now = time.time()
        return office.held_up(session("busy", **{"pid": 1, "pending": now - age, **more}), running, now)

    def test_waiting(self):
        self.assertTrue(self.held(20))
        self.assertTrue(self.held(20, [("some-mcp-server", 900)]))      # older than the call
        self.assertTrue(self.held(20, [("(helper)", 1)]))               # on its way out

    def test_not_waiting(self):
        self.assertFalse(self.held(2))                                  # may still be starting
        self.assertFalse(self.held(20, [("sleep 25", 20)]))             # the command itself
        self.assertFalse(self.held(20, pid=None))                       # nothing to look at
        self.assertFalse(self.held(20, pending=None))

    def test_opencode_runs_commands_through_a_helper(self):
        table = {10: (1, 50, "/bin/opencode serve"), 11: (10, 40, "/x/opencode-pty daemon"),
                 12: (11, 9, "sleep 25")}
        found = office.commands(10, table, {10: [11], 11: [12]}, {10}, "opencode")
        self.assertEqual(found, [("sleep 25", 9)])


class CodexCalls(unittest.TestCase):
    def test_pending_until_the_output_arrives(self):
        story = vendors.Story()
        entry = {"type": "response_item", "timestamp": "2026-12-27T09:28:20.816Z", "payload": {
            "type": "custom_tool_call", "name": "exec",
            "input": 'await tools.exec_command({cmd: "touch hello.txt"})'}}
        vendors.codex_tell(story, entry)
        self.assertIsNotNone(story.pending)
        vendors.codex_tell(story, {**entry, "payload": {"type": "custom_tool_call_output"}})
        self.assertIsNone(story.pending)


class OpenCodeCalls(unittest.TestCase):
    def pending(self, state, ran=None):
        part = {"name": "write", "state": {"status": state}, "time": {"created": 1000, "ran": ran}}
        rows = [[("tool", 1000, json.dumps(part))], []]
        with mock.patch.object(vendors, "query", side_effect=rows):
            return vendors.opencode_story(Path("db"), "a", True).pending

    def test_only_a_running_call_can_wait(self):
        self.assertIsNone(self.pending("streaming"))            # a long file being written out
        self.assertEqual(self.pending("running", 9000), 9)
        self.assertIsNone(self.pending("completed", 9000))


class Alerts(unittest.TestCase):
    def test_needs_you_once(self):
        lookout = office.Lookout([session("busy")])
        self.assertEqual([n[0] for n in lookout.news([session("waiting")])], ["shop needs you"])
        self.assertEqual(lookout.news([session("waiting")]), [])

    def test_nothing_at_startup(self):
        lookout = office.Lookout([session("waiting")])
        self.assertEqual(lookout.news([session("waiting")]), [])

    def test_finished_only_after_long_work(self):
        lookout = office.Lookout([session("busy", since=5)])
        self.assertEqual(lookout.news([session("idle")]), [])
        lookout = office.Lookout([session("busy", since=300)])
        self.assertEqual([n[0] for n in lookout.news([session("idle")])], ["shop is finished"])
        self.assertEqual(lookout.news([session("idle")]), [])

    def test_not_finished_while_subagents_work(self):
        helper = {"state": "working", "children": []}
        lookout = office.Lookout([session("busy", since=300)])
        self.assertEqual(lookout.news([session("idle", agents=[helper])]), [])
        self.assertEqual(len(lookout.news([session("idle")])), 1)


class Drawing(unittest.TestCase):
    def test_every_size(self):
        everybody = office.demo(7, EVERYBODY)
        for width in (20, 36, 60, 96, 140, 200):
            for height in (None, 8, 24, 50):
                for chosen in (None, "web-shop-4a"):
                    lines = draw(everybody, width, height, chosen=chosen).splitlines()
                    if height and height >= 24:
                        self.assertLessEqual(len(lines), height, (width, height, chosen))

    def test_who_is_waiting_comes_first(self):
        self.assertIn("api-server  needs you", draw(office.demo(7, EVERYBODY), 120, 30).splitlines()[2])

    def test_walking_in_and_out(self):
        now = time.time()
        for tenth in range(0, 31, 5):
            helper = {"type": "helper", "name": "x", "model": "", "children": [], "action": "", "age": 1}
            come = {**helper, "state": "working", "silent": 0, "started": now - tenth / 10}
            gone = now - 120 + tenth / 10
            leave = {**helper, "state": "done", "silent": now - gone, "last": gone}
            shop = session("busy", agents=[come, leave], up=9, model="gpt", commands=[])
            self.assertIn("helper", draw([shop], 100))

    def test_empty(self):
        self.assertIn("Nobody is in", draw([], 100))

    def test_arrows_walk_through_everybody(self):
        everybody, chosen, seen = office.demo(7, EVERYBODY), None, set()
        for _ in everybody:
            chosen = office.step(everybody, 120, chosen, 1)
            seen.add(chosen)
        self.assertEqual(len(seen), len(everybody))


if __name__ == "__main__":
    unittest.main()
