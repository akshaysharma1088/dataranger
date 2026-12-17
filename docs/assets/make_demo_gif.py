"""Rebuild the terminal part of docs/assets/demo.gif.

    python docs/assets/make_demo_gif.py            # uses the version in src/dataranger/__init__.py
    python docs/assets/make_demo_gif.py 0.9.0      # or name the version to show

The first nine frames (typing `pip install dataranger` and `dataranger demo`) are drawn here, so the
version in "Successfully installed" can follow each release. The last three frames are screenshots of
the report and are kept from the existing file. The summary line under `dataranger demo` is read from a
real run of the installed package, so the counts cannot drift from what the demo prints. Needs Pillow,
the DejaVu Sans Mono font and `dataranger` on the path.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
GIF = HERE / "demo.gif"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
W, H = 1000, 600
PAGE, CARD, EDGE = (238, 241, 238), (251, 252, 251), (224, 229, 225)
INK, SOFT, GREEN = (29, 43, 36), (93, 111, 101), (95, 150, 120)
DOTS = [(217, 184, 83), (123, 185, 152), (207, 216, 209)]
REPORT_FRAMES = 3  # kept from the existing file


def frame(lines, font):
    """One terminal frame. `lines` is a list of (kind, text); kind is 'cmd' or 'out'. The last cmd gets the cursor."""
    im = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([26, 30, W - 26, H - 26], radius=12, fill=EDGE)      # soft shadow
    d.rounded_rectangle([24, 26, W - 24, H - 30], radius=12, fill=CARD)
    for i, colour in enumerate(DOTS):
        d.ellipse([52 + i * 26, 52, 66 + i * 26, 66], fill=colour)
    y = 104
    last_cmd = max((i for i, (k, _) in enumerate(lines) if k == "cmd"), default=-1)
    for i, (kind, text) in enumerate(lines):
        if kind == "cmd":
            d.text((52, y), "$", font=font, fill=GREEN)
            d.text((52 + 2 * font.getlength("$"), y), text, font=font, fill=INK)
            if i == last_cmd:
                x = 52 + 2 * font.getlength("$") + font.getlength(text)
                d.rectangle([x + 2, y - 2, x + 16, y + 32], fill=INK)
        else:
            d.text((52, y), text, font=font, fill=SOFT)
        y += 50
    return im


def demo_summary():
    """The first line `dataranger demo` prints, wrapped to fit the terminal frame."""
    exe = shutil.which("dataranger")
    if not exe:
        sys.exit("dataranger is not on the path; run `pip install -e .` first")
    with tempfile.TemporaryDirectory() as tmp:
        out = subprocess.run([exe, "demo"], cwd=tmp, capture_output=True, text=True, check=True).stdout
    line = next(text for text in out.splitlines() if "incidents" in text)
    return [("out", part) for part in textwrap.wrap(line.strip(), 50)]


def main():
    version = sys.argv[1] if len(sys.argv) > 1 else re.search(
        r'__version__ = "([^"]+)"', (HERE.parents[1] / "src/dataranger/__init__.py").read_text()).group(1)
    font = ImageFont.truetype(FONT, 28)
    old = Image.open(GIF)
    keep, keep_ms = [], []
    for i in range(old.n_frames - REPORT_FRAMES, old.n_frames):
        old.seek(i)
        keep.append(old.convert("RGB").copy())
        keep_ms.append(old.info["duration"])
    installed = ("out", f"Successfully installed dataranger-{version}")
    install = ("cmd", "pip install dataranger")
    demo = ("cmd", "dataranger demo")
    steps = [
        ([("cmd", "")], 260),
        ([("cmd", "pip inst")], 260),
        ([("cmd", "pip install dat")], 260),
        ([install], 500),
        ([install, installed, ("cmd", "")], 700),
        ([install, installed, ("cmd", "datar")], 260),
        ([install, installed, ("cmd", "dataranger")], 260),
        ([install, installed, demo], 600),
        ([install, installed, demo, *demo_summary()], 2600),
    ]
    frames = [frame(lines, font) for lines, _ in steps] + keep
    durations = [ms for _, ms in steps] + keep_ms
    frames[0].save(GIF, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True)
    print(f"{GIF.name}: {len(frames)} frames, version {version}")


if __name__ == "__main__":
    main()
