"""Draws docs/assets/banner.svg: the DataRanger wordmark above an animated patrol trail.

The trail is the one the patrol console draws: one marker per daily partition. A scanner walks it
left to right and each day settles into its outcome as the scanner passes. With animation off
(reduced-motion settings, or anywhere a still image is taken) the banner shows the finished patrol.

Text is converted to outlines so the banner looks the same everywhere. That needs the two typefaces
the console uses, both under the SIL Open Font License, and two libraries:

    pip install fonttools uharfbuzz
    python docs/assets/make_banner.py --display BarlowSemiCondensed-SemiBold.ttf --text SourceSans3-Regular.ttf
"""
import argparse
import math
from io import BytesIO
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

W, H = 1200, 300
BG, BG_GLOW, CONTOUR, GUIDE, DIM = "#0e1d18", "#16382c", "#16302a", "#1f3a31", "#2f5246"
INK, MUTED, GREEN, AMBER, SCAN = "#eef5f1", "#9fb9ae", "#5fb98a", "#e8b53a", "#dff5ea"
PAD = 64

CYCLE = 11.0            # seconds for one patrol
SWEEP = (0.05, 0.62)    # share of the cycle the scanner spends walking the trail
FADE = 0.93             # share of the cycle at which the trail resets


class Type:
    """One typeface, shaped with HarfBuzz so kerning matches the font's own."""

    def __init__(self, path):
        data = Path(path).read_bytes()
        self.tt = TTFont(BytesIO(data))
        buf = BytesIO()
        self.tt.flavor = None
        self.tt.save(buf)
        self.hb = hb.Font(hb.Face(buf.getvalue()))
        self.upm = self.tt["head"].unitsPerEm
        self.glyphs = self.tt.getGlyphSet()
        self.order = self.tt.getGlyphOrder()

    def outline(self, text, size, x=0.0, y=0.0, tracking=0.0):
        """Return (path data, advance width) for text set at size with its baseline at (x, y)."""
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb, buf, {"kern": True, "liga": False})
        k = size / self.upm
        pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        cx = 0.0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            t = TransformPen(pen, (k, 0, 0, -k, x + cx + pos.x_offset * k, y - pos.y_offset * k))
            self.glyphs[self.order[info.codepoint]].draw(t)
            cx += pos.x_advance * k + tracking
        return pen.getCommands(), cx - tracking


def trail_point(f):
    return PAD + f * (W - 2 * PAD), 240 + 7 * math.sin(f * math.pi * 3)


def pct(v):
    return f"{100 * v:.2f}%"


def build(display, text):
    out, css = [], []

    # Ground: one soft light behind the name and a few contour lines, like a trail map.
    out.append(f'<rect width="{W}" height="{H}" rx="14" fill="{BG}"/>')
    out.append(f'<rect width="{W}" height="{H}" rx="14" fill="url(#glow)"/>')
    lines = []
    for i in range(7):
        y0 = 26 + i * 44
        d = f"M-40 {y0:.0f}"
        for s in range(1, 9):
            x = -40 + s * 160
            y = y0 + 16 * math.sin(s * 0.9 + i * 1.3) + 8 * math.sin(s * 2.1 + i)
            d += f" S{x - 80:.0f} {y + 10 * math.cos(s + i):.0f} {x:.0f} {y:.0f}"
        lines.append(f'<path d="{d}"/>')
    out.append(f'<g class="map" fill="none" stroke="{CONTOUR}" stroke-width="1.2" clip-path="url(#card)">{"".join(lines)}</g>')
    css.append("@keyframes drift{from{transform:translateX(0)}to{transform:translateX(-36px)}}")
    css.append(".map{animation:drift 26s ease-in-out infinite alternate}")

    # Name and line.
    d1, w1 = display.outline("Data", 96, PAD, 132, tracking=-0.6)
    d2, _ = display.outline("Ranger", 96, PAD + w1 - 0.6, 132, tracking=-0.6)
    out.append(f'<path d="{d1}" fill="{INK}"/><path d="{d2}" fill="{GREEN}"/>')
    d3, _ = text.outline("Patrols your data. Fixes what it can prove. Calls you for the rest.", 27, PAD + 2, 180)
    out.append(f'<path d="{d3}" fill="{MUTED}"/>')

    # Key to the three marks, top right.
    key = [("e", "Needs a person"), ("f", "Fixed and proven"), ("b", "Checked, left alone")]
    widths = [text.outline(label, 20)[1] for _, label in key]
    kx = W - PAD - max(widths)
    for row, (kind, label) in enumerate(key):
        ky = 70 + row * 32
        out.append(f'<g transform="translate({kx - 22:.1f} {ky - 7})">{mark(kind)}</g>')
        d, _ = text.outline(label, 20, kx, ky)
        out.append(f'<path d="{d}" fill="{MUTED}"/>')

    # The trail.
    marks = {2: "e", 6: "b", 10: "e", 12: "f", 13: "e", 15: "b", 17: "f", 19: "e", 21: "f", 22: "b", 24: "f",
             27: "f", 29: "b", 31: "e", 33: "f", 34: "f", 36: "b", 38: "f", 39: "f", 40: "f", 41: "f", 42: "f", 43: "f"}
    n = 44
    guide = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in (trail_point(i / 80) for i in range(81)))
    out.append(f'<path d="{guide}" fill="none" stroke="{GUIDE}" stroke-width="1.5"/>')
    a, b = SWEEP
    for i in range(n):
        f = i / (n - 1)
        x, y = trail_point(f)
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="{DIM}"/>')
        kind = marks.get(i)
        if not kind:
            continue
        t = a + f * (b - a)
        ring = f'<circle class="p p{i}" r="9" fill="none" stroke="{AMBER}" stroke-width="1.6"/>' if kind == "e" else ""
        out.append(f'<g transform="translate({x:.1f} {y:.1f})">{ring}<g class="m m{i}">{mark(kind)}</g></g>')
        css.append(f"@keyframes m{i}{{0%,{pct(t - 0.004)}{{opacity:0;transform:scale(.3)}}{pct(t + 0.012)}{{opacity:1;transform:scale(1.35)}}"
                   f"{pct(t + 0.035)},{pct(FADE)}{{opacity:1;transform:scale(1)}}100%{{opacity:0;transform:scale(1)}}}}")
        css.append(f".m{i}{{animation:m{i} {CYCLE}s linear infinite}}")
        if kind == "e":
            css.append(f"@keyframes p{i}{{0%,{pct(t)}{{opacity:0;transform:scale(.6)}}{pct(t + 0.01)}{{opacity:.75;transform:scale(.8)}}"
                       f"{pct(t + 0.10)}{{opacity:0;transform:scale(2.5)}}{pct(t + 0.14)}{{opacity:.55;transform:scale(.8)}}"
                       f"{pct(t + 0.24)},100%{{opacity:0;transform:scale(2.5)}}}}")
            css.append(f".p{i}{{animation:p{i} {CYCLE}s linear infinite}}")

    # The scanner: walks the trail once per cycle, then rests out of sight.
    steps = 24
    ys = [f"{pct(a + (b - a) * s / steps)}{{transform:translateY({trail_point(s / steps)[1]:.1f}px)}}" for s in range(steps + 1)]
    css.append(f"@keyframes sx{{0%,{pct(a)}{{transform:translateX({PAD}px)}}{pct(b)},100%{{transform:translateX({W - PAD}px)}}}}")
    css.append("@keyframes sy{" + "".join(ys) + "}")
    css.append(f"@keyframes so{{0%,{pct(a - 0.03)}{{opacity:0}}{pct(a)},{pct(b)}{{opacity:1}}{pct(b + 0.04)},100%{{opacity:0}}}}")
    css.append(f".sx{{animation:sx {CYCLE}s linear infinite}}.sy{{animation:sy {CYCLE}s linear infinite}}.so{{opacity:0;animation:so {CYCLE}s linear infinite}}")
    out.append(f'<g class="so"><g class="sx"><g class="sy">'
               f'<rect x="-1" y="-46" width="2" height="46" fill="url(#beam)"/>'
               f'<circle r="15" fill="{SCAN}" opacity=".14"/><circle r="5.2" fill="{SCAN}"/></g></g></g>')

    css.append(".m,.p{transform-origin:0 0}.p{opacity:0}")
    css.append("@media (prefers-reduced-motion:reduce){*{animation:none!important}.so{display:none}}")
    defs = (f'<defs><clipPath id="card"><rect width="{W}" height="{H}" rx="14"/></clipPath>'
            f'<radialGradient id="glow" cx="18%" cy="30%" r="62%"><stop offset="0" stop-color="{BG_GLOW}"/>'
            f'<stop offset="1" stop-color="{BG_GLOW}" stop-opacity="0"/></radialGradient>'
            f'<linearGradient id="beam" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{SCAN}" stop-opacity=".7"/>'
            f'<stop offset="1" stop-color="{SCAN}" stop-opacity="0"/></linearGradient></defs>')
    title = "<title>DataRanger: patrols your data, fixes what it can prove, and calls you for the rest.</title>"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
            f'aria-label="DataRanger">{title}<style>{"".join(css)}</style>{defs}{"".join(out)}</svg>\n')


def mark(kind):
    """The three marks the patrol console uses, centred on the origin."""
    if kind == "e":
        return f'<rect x="-6.5" y="-6.5" width="13" height="13" rx="1.5" fill="{AMBER}" transform="rotate(45)"/>'
    if kind == "f":
        return f'<rect x="-5.5" y="-5.5" width="11" height="11" rx="1.5" fill="{GREEN}"/>'
    return f'<rect x="-4.6" y="-4.6" width="9.2" height="9.2" rx="1.5" fill="{BG}" stroke="{GREEN}" stroke-width="2.2"/>'


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--display", required=True, help="Barlow Semi Condensed SemiBold font file")
    ap.add_argument("--text", required=True, help="Source Sans 3 Regular font file")
    ap.add_argument("--out", default=str(Path(__file__).with_name("banner.svg")))
    args = ap.parse_args()
    svg = build(Type(args.display), Type(args.text))
    Path(args.out).write_text(svg, encoding="utf-8")
    print(f"{args.out}: {len(svg) / 1024:.1f} KB")
