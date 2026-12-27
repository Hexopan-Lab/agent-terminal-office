#!/usr/bin/env python3
"""Rebuild the pictures in docs/ from made-up data.

Needs Google Chrome or Chromium, and ffmpeg for the animation (--stills skips it).
"""

import importlib.machinery
import importlib.util
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from rich.console import Console

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT))                    # agent-office imports vendors.py
sys.dont_write_bytecode = True

loader = importlib.machinery.SourceFileLoader("agent_office", str(ROOT / "agent-office"))
office = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(office)

BROWSERS = ("google-chrome", "chromium", "chromium-browser",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Chromium.app/Contents/MacOS/Chromium")


def find_browser():
    for name in BROWSERS:
        path = shutil.which(name) or (name if os.path.isfile(name) else None)
        if path:
            return path
    raise SystemExit("Google Chrome or Chromium is needed to render the screenshots.")


def capture(target, picture, columns, scale=2):
    """Render a rich renderable to a PNG at target."""
    console = Console(record=True, width=columns, force_terminal=True,
                      color_system="truecolor", file=io.StringIO())
    console.print(picture)
    svg = console.export_svg(title="agent-office")
    width, height = (int(float(v) + 1) for v in
                     re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg).groups())
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "shot.svg"
        source.write_text(svg, encoding="utf-8")
        command = [find_browser(), "--headless", "--disable-gpu", "--hide-scrollbars",
                   f"--user-data-dir={tmp}/profile", f"--force-device-scale-factor={scale}",
                   "--default-background-color=00000000", "--virtual-time-budget=10000",
                   f"--window-size={width},{height}", f"--screenshot={target}", source.as_uri()]
        for last_try in (False, False, True):    # Chrome hangs now and then
            try:
                subprocess.run(command, check=True, capture_output=True, timeout=20)
                break
            except subprocess.TimeoutExpired:
                if last_try:
                    raise


def picture(name, t, columns=130, rows=46):
    """A dashboard as it looks in a window of this size."""
    sessions = office.demo(9 + int(t), ("claude", "codex", "opencode"))    # it moves on each second
    keys = " 1-9 dashboard · ←→ look closer · c crew: own · q quit"
    return office.render(sessions, t, columns, rows, footer=keys, view={"scroll": 0}, dashboard=name)


def lineup():
    """Everybody who can work here: one at the desk, one waiting, two helpers, one asleep."""
    rows = []
    for name in office.CREWS:
        scene = office.Scene(74, 12)
        office.backdrop(scene, 0, 74, 22, 24, office.ACCENT)
        scene.put(1, 0, name, f"bold {office.INK}")
        for index, (state, doing) in enumerate((("busy", "think"), ("waiting", None), ("idle", None))):
            office.person(scene, 3 + index * 14, 22, f"n{index}", state, doing, 0.6, lead=True, cast=name)
        for index, doing in enumerate(("search", "run")):
            office.person(scene, 45 + index * 15, 22, f"k{index}", "working", doing, 0.6, cast=name)
        rows.append(scene.rows())
    half = len(rows) // 2                        # two columns
    return office.Group(*(left + office.Text("  ") + right for top, low in zip(rows[:half], rows[half:])
                          for left, right in zip(top, low)))


def film(target, draw, columns, seconds=3.0, rate=10):
    """An animated GIF of what draw(t) returns."""
    if not shutil.which("ffmpeg"):
        print(f"ffmpeg not found: skipping {target.name}")
        return
    with tempfile.TemporaryDirectory() as tmp:
        for index in range(int(seconds * rate)):
            capture(Path(tmp) / f"{index:03d}.png", draw(index / rate), columns, scale=1)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(rate),
                        "-i", f"{tmp}/%03d.png", "-filter_complex",
                        "[0:v]scale=900:-1:flags=area,split[a][b];[a]palettegen=max_colors=96[p];"
                        "[b][p]paletteuse=dither=none:diff_mode=rectangle",
                        str(target)], check=True, timeout=120)


DOCS.mkdir(exist_ok=True)
for key, name in office.KEYS.items():
    capture(DOCS / f"{key}-{name}.png", picture(name, 1.35), 130, scale=1)
capture(DOCS / "crews.png", lineup(), 150, scale=1)
if "--stills" not in sys.argv:                   # slow: one browser launch per frame
    each, names = 1.5, list(office.DASHBOARDS)   # seconds on every dashboard
    film(DOCS / "dashboards.gif", lambda t: picture(names[int(t / each + 0.001)], t, 120, 40), 120,
         seconds=each * len(names), rate=8)
