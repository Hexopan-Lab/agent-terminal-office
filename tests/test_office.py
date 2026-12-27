"""Run with: python3 -m unittest discover tests"""

import importlib.machinery
import importlib.util
import io
import json
import sys
import tempfile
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
vendors, hook = office.vendors, office.claude_hook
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


class Asking(unittest.TestCase):
    def test_a_command(self):
        ask = vendors.asked("Bash", {"command": "npm install", "description": "Get the packages"})
        self.assertEqual((ask["kind"], ask["what"], ask["why"]),
                         ("permission", "npm install", "Get the packages"))

    def test_a_question_with_options(self):
        ask = vendors.asked("question", {"questions": [
            {"question": "Tabs or spaces?", "options": [{"label": "Tabs"}, {"label": "Spaces"}]}]})
        self.assertEqual((ask["kind"], ask["what"], ask["options"]),
                         ("question", "Tabs or spaces?", ["Tabs", "Spaces"]))

    def test_claude(self):
        bash = vendors.asked("Bash", {"command": "ls"})
        ask = office.claude_ask({"waitingFor": "permission prompt"}, {"ask": bash})
        self.assertEqual((ask["kind"], ask["what"]), ("permission", "ls"))
        self.assertIsNone(office.claude_ask({}, {"ask": bash}))
        ask = office.claude_ask({"waitingFor": "input needed"}, {})
        self.assertEqual((ask["kind"], ask["what"]), ("question", ""))

    def test_codex_says_why(self):
        story = vendors.Story()
        vendors.codex_tell(story, {"type": "response_item", "timestamp": "2026-12-27T09:28:20Z", "payload": {
            "type": "custom_tool_call", "name": "exec",
            "input": 'tools.exec_command({cmd: "touch a", justification: "May I create it?"})'}})
        self.assertEqual((story.ask["what"], story.ask["why"]), ("touch a", "May I create it?"))

    def test_it_is_on_the_screen(self):
        for width in (60, 100, 160):
            text = draw(office.demo(7, EVERYBODY), width)
            self.assertIn("PERMISSION", text)
            self.assertIn("QUESTION", text)
        self.assertIn("npm install express-rate-limit", text)
        self.assertIn("2 Algolia", text)


class ClaudeHook(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        notes = mock.patch.object(hook, "NOTES", self.folder / "notes")
        notes.start()
        self.addCleanup(notes.stop)

    def test_the_request_reaches_the_board(self):
        hook.write_note({"session_id": "abc", "tool_name": "AskUserQuestion", "tool_input": {
            "questions": [{"question": "Tabs?", "options": [{"label": "Yes"}, {"label": "No"}]}]}})
        now = time.time()
        record = {"sessionId": "abc", "waitingFor": "input needed", "statusUpdatedAt": now * 1000}
        ask = office.claude_ask(record, {})
        self.assertEqual((ask["kind"], ask["what"], ask["options"]), ("question", "Tabs?", ["Yes", "No"]))
        later = {**record, "statusUpdatedAt": (now + 60) * 1000}       # another wait, no note yet
        self.assertEqual(office.claude_ask(later, {})["what"], "")

    def test_contents_are_not_noted(self):
        hook.write_note({"session_id": "../abc", "tool_name": "Write",
                         "tool_input": {"file_path": "a.txt", "content": "secret"}})
        files = list((self.folder / "notes").iterdir())
        self.assertEqual([path.name for path in files], ["abc.json"])
        self.assertNotIn("secret", files[0].read_text())
        self.assertEqual(files[0].stat().st_mode & 0o777, 0o600)

    def test_connect_and_disconnect_keep_the_rest(self):
        settings = self.folder / "settings.json"
        mine = {"model": "opus", "hooks": {
            "Stop": [{"hooks": []}],
            hook.EVENT: [{"matcher": "Bash", "hooks": [{"type": "command", "command": "say hi"}]}]}}
        settings.write_text(json.dumps(mine))
        hook.connect(settings)
        hook.connect(settings)                                          # twice adds it once
        data = json.loads(settings.read_text())
        self.assertEqual(len(data["hooks"][hook.EVENT]), 2)
        self.assertTrue(hook.connected(settings))
        hook.connect(settings, on=False)
        self.assertEqual(json.loads(settings.read_text()), mine)

    def test_a_broken_settings_file_is_left_alone(self):
        settings = self.folder / "settings.json"
        settings.write_text("{ not json")
        self.assertRaises(ValueError, hook.connect, settings)
        self.assertEqual(settings.read_text(), "{ not json")


class Effort(unittest.TestCase):
    def level(self, calls, status="busy", **more):
        events = [(time.time() - 100 * index / max(1, calls), "Read", "x", "read")
                  for index in range(calls)]
        return office.effort(session(status, events=events, **more))[0]

    def test_more_calls_more_effort(self):
        self.assertEqual([self.level(calls) for calls in (0, 2, 4, 8, 16)], [1, 2, 3, 4, 5])
        self.assertEqual(self.level(16, "idle"), 0)
        self.assertEqual(self.level(0, phase="run"), 2)


class Crews(unittest.TestCase):
    def test_drawings_have_the_right_size(self):
        self.assertEqual(len(office.CREWS), 10)
        for name, crew in office.CREWS.items():
            for part, tall, wide in (("lead", 13, (8, 10)), ("hand", 9, (6, 8))):
                self.assertEqual(len(crew[part]), tall, name)
                self.assertEqual(len({len(row) for row in crew[part]}), 1, name)
                self.assertIn(len(crew[part][0]), wide, name)
                colors = office.dress(name, "x")
                unknown = set("".join(crew[part] + crew.get("crest", ()))) - set(colors) - set(".l")
                self.assertEqual(unknown, set(), name)
            self.assertEqual(len(crew["face"]), 4, name)

    def test_a_mix_is_mixed_and_steady(self):
        some = [{"id": f"mix-{number}"} for number in range(10)]
        first = office.casting(some, "mix")
        self.assertEqual(len(set(first.values())), 10)
        self.assertEqual(office.casting(some[3:], "mix"), {s["id"]: first[s["id"]] for s in some[3:]})

    def test_every_crew_draws(self):
        for name in ["mix", *office.CREWS]:
            self.assertIn("web-shop", draw(office.demo(7, EVERYBODY), 120, crew=name))


class Drawing(unittest.TestCase):
    def test_every_size(self):
        everybody = office.demo(7, EVERYBODY)
        for width in (20, 36, 60, 96, 140, 200):
            for height in (None, 8, 24, 50):
                for chosen in (None, "web-shop-4a"):
                    lines = draw(everybody, width, height, chosen=chosen).splitlines()
                    if height:
                        self.assertLessEqual(len(lines), height, (width, height, chosen))

    def test_who_is_waiting_comes_first(self):
        line = draw(office.demo(7, EVERYBODY), 120, 30).splitlines()[3]
        self.assertIn("PERMISSION  api-server", line)

    def test_nine_dashboards(self):
        self.assertEqual("".join(office.KEYS), "123456789")
        everybody, seen = office.demo(7, EVERYBODY), set()
        for name in office.DASHBOARDS:
            for width in (10, 38, 39, 46, 100, 200):
                for height in (None, 4, 24, 60):
                    lines = draw(everybody, width, height, dashboard=name, footer=" keys").splitlines()
                    self.assertLessEqual(max(map(len, lines)), width, (name, width, height))
                    if height:
                        self.assertLessEqual(len(lines), height, (name, width, height))
            whole = draw(everybody, 120, dashboard=name)
            for s in everybody:                      # nobody is left out, nor what they ask
                self.assertIn(office.folder(s), whole.split("\n\n", 1)[1], name)
            self.assertIn("Which search should the docs use?", whole, name)
            self.assertIn("Nobody is in", draw([], 100, dashboard=name))
            seen.add(whole)
        self.assertEqual(len(seen), 9)

    def test_waiting_without_saying_what_for(self):
        shop = next(s for s in office.demo(7, ("claude",)) if s["id"] == "web-shop-4a")
        for ask in (None, office.vendors.asked("", {})):     # right after a busy minute
            for name in office.DASHBOARDS:
                body = draw([{**shop, "status": "waiting", "since": 5, "ask": ask}], 120,
                            dashboard=name).split("\n\n", 1)[1]
                self.assertRegex(body, "PERMISSION|needs you", name)
                self.assertNotIn("reading  ⤷", body, name)

    def test_scrolling_reaches_everything(self):
        everybody = office.demo(7, EVERYBODY)
        for name in office.DASHBOARDS:
            view, shown = {"scroll": 0}, ""
            draw(everybody, 100, 24, dashboard=name, view=view)
            self.assertGreater(view["most"], 0, name)
            for row in [*range(0, view["most"], 10), view["most"]]:
                view["scroll"] = row
                text = draw(everybody, 100, 24, dashboard=name, view=view)
                self.assertIn("PERMISSION  api-server", text)    # stays in sight at the top
                shown += text.split("\n\n", 1)[1]
            for s in everybody:
                self.assertIn(office.folder(s), shown, name)

    def test_choosing_scrolls_to_the_session(self):
        everybody = office.demo(7, EVERYBODY)
        for name in office.DASHBOARDS:
            for s in everybody:
                view = {"scroll": 0, "show": s["id"]}
                text = draw(everybody, 100, 40, dashboard=name, view=view)
                self.assertIn(office.folder(s), text.split("\n\n", 1)[1], name)

    def test_keys_that_come_together(self):
        self.assertEqual(office.KEY.findall("\x1b[A\x1bOB3\x1b[5~q\x1b"),
                         ["\x1b[A", "\x1bOB", "3", "\x1b[5~", "q", "\x1b"])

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
