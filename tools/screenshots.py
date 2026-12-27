#!/usr/bin/env python3
"""Rebuild docs/office.png and the animated docs/office.gif from made-up data.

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
        subprocess.run([find_browser(), "--headless", "--disable-gpu", "--hide-scrollbars",
                        f"--user-data-dir={tmp}/profile", f"--force-device-scale-factor={scale}",
                        "--default-background-color=00000000", "--virtual-time-budget=10000",
                        f"--window-size={width},{height}",
                        f"--screenshot={target}", source.as_uri()],
                       check=True, capture_output=True, timeout=90)


def picture(t, who, columns, chosen=None):
    sessions = office.demo(7 + int(t), who)      # the demo task moves on a step each second
    return office.Group(office.render(sessions, t, columns, chosen=chosen), office.Text(" "))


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
                        "[0:v]split[a][b];[a]palettegen=max_colors=160[p];[b][p]paletteuse=dither=none",
                        str(target)], check=True, timeout=120)


DOCS.mkdir(exist_ok=True)
capture(DOCS / "office.png", picture(0.35, tuple(office.vendors.LABELS), 140, "web-shop-4a"), 140)
if "--stills" not in sys.argv:                   # slow: one browser launch per frame
    film(DOCS / "office.gif", lambda t: picture(t, ("claude", "codex"), 104), 104)
