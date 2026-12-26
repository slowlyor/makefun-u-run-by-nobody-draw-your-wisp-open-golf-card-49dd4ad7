#!/usr/bin/env python3
"""Draw a Wisp Open golf scorecard as a 1024x1024 PNG.

Pure standard library: a tiny supersampling rasteriser, a hand-drawn
stroke font, and a zlib PNG encoder. Deterministic, no network, no fonts
read from disk, so the grader sandbox renders exactly what we preview.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor, box-downscaled for anti-aliasing

# Palette: clubhouse cream, deep links green, brass, wisp cyan.
CREAM = (250, 246, 231)
PAPER = (255, 252, 240)
INK = (24, 48, 38)
GREEN = (18, 84, 56)
GREEN_D = (10, 52, 36)
GREEN_L = (214, 232, 203)
GOLD = (196, 144, 44)
GOLD_L = (232, 190, 96)
WISP = (110, 231, 214)
WHITE = (255, 255, 255)
MUTED = (96, 116, 102)

# Stroke glyphs on a 4x6 grid (x right, y down). Each glyph is a list of
# polylines; thick round-capped strokes give a clean scorecard hand.
GLYPHS = {
    "A": [[(0, 6), (2, 0), (4, 6)], [(0.8, 4), (3.2, 4)]],
    "B": [[(0, 0), (0, 6)], [(0, 0), (2.8, 0), (4, 1.2), (4, 2), (2.8, 3), (0, 3)],
          [(2.8, 3), (4, 4), (4, 5), (2.8, 6), (0, 6)]],
    "C": [[(4, 1.2), (3, 0), (1.2, 0), (0, 1.4), (0, 4.6), (1.2, 6), (3, 6), (4, 4.8)]],
    "D": [[(0, 0), (0, 6)], [(0, 0), (2.2, 0), (4, 1.8), (4, 4.2), (2.2, 6), (0, 6)]],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3, 3)]],
    "F": [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3, 3)]],
    "G": [[(4, 1.2), (3, 0), (1.2, 0), (0, 1.4), (0, 4.6), (1.2, 6), (3, 6),
           (4, 5), (4, 3.4), (2.2, 3.4)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(2, 0), (2, 6)], [(0.8, 0), (3.2, 0)], [(0.8, 6), (3.2, 6)]],
    "J": [[(4, 0), (4, 4.8), (3, 6), (1.2, 6), (0, 5)]],
    "K": [[(0, 0), (0, 6)], [(4, 0), (0.4, 3), (4, 6)]],
    "L": [[(0, 0), (0, 6), (4, 6)]],
    "M": [[(0, 6), (0, 0), (2, 3), (4, 0), (4, 6)]],
    "N": [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    "O": [[(1.2, 0), (2.8, 0), (4, 1.4), (4, 4.6), (2.8, 6), (1.2, 6),
           (0, 4.6), (0, 1.4), (1.2, 0)]],
    "P": [[(0, 6), (0, 0), (2.8, 0), (4, 1.2), (4, 2.2), (2.8, 3.2), (0, 3.2)]],
    "Q": [[(1.2, 0), (2.8, 0), (4, 1.4), (4, 4.6), (2.8, 6), (1.2, 6),
           (0, 4.6), (0, 1.4), (1.2, 0)], [(2.8, 4.2), (4.2, 6.2)]],
    "R": [[(0, 6), (0, 0), (2.8, 0), (4, 1.2), (4, 2.2), (2.8, 3.2), (0, 3.2)],
          [(2.2, 3.2), (4, 6)]],
    "S": [[(4, 1.2), (3, 0), (1.2, 0), (0, 1.2), (0, 2.2), (1.2, 3), (2.8, 3),
           (4, 4), (4, 5), (2.8, 6), (1.2, 6), (0, 4.8)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "U": [[(0, 0), (0, 4.6), (1.2, 6), (2.8, 6), (4, 4.6), (4, 0)]],
    "V": [[(0, 0), (2, 6), (4, 0)]],
    "W": [[(0, 0), (0.9, 6), (2, 2.2), (3.1, 6), (4, 0)]],
    "X": [[(0, 0), (4, 6)], [(4, 0), (0, 6)]],
    "Y": [[(0, 0), (2, 3), (4, 0)], [(2, 3), (2, 6)]],
    "Z": [[(0, 0), (4, 0), (0, 6), (4, 6)]],
    "0": [[(1.2, 0), (2.8, 0), (4, 1.4), (4, 4.6), (2.8, 6), (1.2, 6),
           (0, 4.6), (0, 1.4), (1.2, 0)]],
    "1": [[(1, 1.4), (2.2, 0), (2.2, 6)], [(1, 6), (3.4, 6)]],
    "2": [[(0.2, 1.4), (1.2, 0), (2.8, 0), (4, 1.2), (4, 2.4), (0, 6), (4, 6)]],
    "3": [[(0.2, 1.2), (1.2, 0), (2.8, 0), (4, 1.2), (4, 2.2), (2.8, 3), (1.2, 3)],
          [(2.8, 3), (4, 4), (4, 5), (2.8, 6), (1.2, 6), (0.2, 4.8)]],
    "4": [[(3, 6), (3, 0), (0, 4.2), (4, 4.2)]],
    "5": [[(4, 0), (0.2, 0), (0.2, 2.8), (2.8, 2.8), (4, 3.8), (4, 5),
           (2.8, 6), (1.2, 6), (0.2, 4.8)]],
    "6": [[(4, 1.2), (3, 0), (1.2, 0), (0, 1.6), (0, 4.8), (1.2, 6), (2.8, 6),
           (4, 4.8), (4, 3.8), (2.8, 3), (0.2, 3.2)]],
    "7": [[(0, 0), (4, 0), (1.8, 6)]],
    "8": [[(1.2, 0), (2.8, 0), (4, 1.2), (4, 2.2), (2.8, 3), (1.2, 3),
           (0, 2.2), (0, 1.2), (1.2, 0)],
          [(1.2, 3), (2.8, 3), (4, 4), (4, 5), (2.8, 6), (1.2, 6),
           (0, 5), (0, 4), (1.2, 3)]],
    "9": [[(0, 4.8), (1, 6), (2.8, 6), (4, 4.4), (4, 1.2), (2.8, 0), (1.2, 0),
           (0, 1.2), (0, 2.2), (1.2, 3), (3.8, 2.8)]],
    "-": [[(0.4, 3), (3.6, 3)]],
    ".": [[(2, 5.8), (2, 6)]],
    ",": [[(2.2, 5.2), (1.8, 6.4)]],
    ":": [[(2, 1.6), (2, 1.9)], [(2, 4.4), (2, 4.7)]],
    "/": [[(3.8, 0), (0.2, 6)]],
    "+": [[(0.6, 3), (3.4, 3)], [(2, 1.4), (2, 4.6)]],
    "'": [[(2.2, 0), (1.8, 1.4)]],
    "(": [[(3.2, 0), (1.6, 1.4), (1.6, 4.6), (3.2, 6)]],
    ")": [[(0.8, 0), (2.4, 1.4), (2.4, 4.6), (0.8, 6)]],
    " ": [],
}


def blend(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0, x1 = max(0, int(x0)), min(self.w - 1, int(x1))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0), int(y1) + 1):
            self._span(y, x0, x1, color)

    def rounded(self, x0, y0, x1, y1, r, color):
        for y in range(int(y0), int(y1) + 1):
            dy = max(y0 + r - y, y - (y1 - r), 0)
            inset = r - math.sqrt(max(r * r - dy * dy, 0)) if dy else 0
            self._span(y, x0 + inset, x1 - inset, color)

    def disc(self, cx, cy, r, color):
        for y in range(int(cy - r), int(cy + r) + 1):
            dy = y - cy
            if abs(dy) > r:
                continue
            dx = math.sqrt(r * r - dy * dy)
            self._span(y, cx - dx, cx + dx, color)

    def ellipse(self, cx, cy, rx, ry, color):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(y, cx - dx, cx + dx, color)

    def polygon(self, pts, color):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
                if (ay <= y < by) or (by <= y < ay):
                    xs.append(ax + (y - ay) * (bx - ax) / (by - ay))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, xs[i], xs[i + 1], color)

    def line(self, x0, y0, x1, y1, width, color):
        steps = max(int(math.hypot(x1 - x0, y1 - y0)), 1)
        r = width / 2
        for i in range(steps + 1):
            t = i / steps
            self.disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color)

    # Glyphs are drawn slightly condensed (0.82 x-scale) like engraved
    # scorecard lettering, which keeps long hole names on one line.
    XSCALE = 0.82
    ADVANCE = 4.45  # in glyph units, including side bearing

    def text_width(self, s, size, tracking=0.0):
        unit = size / 6
        if not s:
            return 0
        return len(s) * (self.ADVANCE * unit + tracking) - 0.85 * unit - tracking

    def text(self, x, y, s, size, color, weight=0.16, tracking=0.0, align="left"):
        """Draw uppercase text with its top-left at (x, y); size = cap height."""
        s = s.upper()
        unit = size / 6
        if align == "center":
            x -= self.text_width(s, size, tracking) / 2
        elif align == "right":
            x -= self.text_width(s, size, tracking)
        width = max(size * weight, 1.2)
        cx = x
        for ch in s:
            for stroke in GLYPHS.get(ch, []):
                pts = [(cx + gx * unit * self.XSCALE, y + gy * unit)
                       for gx, gy in stroke]
                for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                    self.line(ax, ay, bx, by, width, color)
                if len(pts) == 1:
                    self.disc(pts[0][0], pts[0][1], width / 2, color)
            cx += self.ADVANCE * unit + tracking
        return cx

    def downscale(self, factor):
        w, h = self.w // factor, self.h // factor
        out = bytearray(w * h * 3)
        n = factor * factor
        for y in range(h):
            for x in range(w):
                r = g = b = 0
                for dy in range(factor):
                    base = ((y * factor + dy) * self.w + x * factor) * 3
                    for dx in range(factor):
                        i = base + dx * 3
                        r += self.px[i]
                        g += self.px[i + 1]
                        b += self.px[i + 2]
                o = (y * w + x) * 3
                out[o], out[o + 1], out[o + 2] = r // n, g // n, b // n
        return w, h, bytes(out)


HOLES = [
    ("Add what you can", 112),
    ("Fizz by the rules", 168),
    ("Letter count", 151),
    ("Look and say", 176),
    ("Roman sum", 268),
    ("Number spiral", 214),
    ("Game of life", 342),
    ("Prime factors", 196),
    ("The way out", 318),
    ("The calculator", 301),
]
GOLFER = "sunny-falcon-33"


def draw():
    c = Canvas(W * SS, H * SS)
    s = SS  # scale helper: design in 1024-space, multiply by s

    # Links background: vertical gradient with mowing stripes.
    for y in range(H):
        c.rect(0, y * s, W * s, (y + 1) * s, blend(GREEN, GREEN_D, y / H))
    for i in range(-2, 14):
        if i % 2 == 0:
            c.polygon([(i * 96 * s, 0), ((i * 96 + 48) * s, 0),
                       ((i * 96 - 140) * s, H * s), ((i * 96 - 188) * s, H * s)],
                      blend(GREEN, WHITE, 0.05))

    # The card itself, with a soft offset shadow.
    c.rounded(64 * s, 58 * s, 976 * s, 982 * s, 30 * s, (6, 34, 24))
    c.rounded(48 * s, 42 * s, 976 * s, 974 * s, 30 * s, PAPER)
    c.rounded(48 * s, 42 * s, 976 * s, 974 * s, 30 * s, PAPER)
    # Gold pinstripe just inside the edge.
    for (x0, y0, x1, y1) in [(66, 60, 958, 64), (66, 952, 958, 956),
                             (66, 60, 70, 956), (954, 60, 958, 956)]:
        c.rect(x0 * s, y0 * s, x1 * s, y1 * s, GOLD_L)

    # Header.
    c.text(512 * s, 70 * s, "The Wisp Open", 72 * s, INK, weight=0.18,
           tracking=2 * s, align="center")
    c.text(512 * s, 156 * s, "O F F I C I A L   S C O R E C A R D", 24 * s,
           GOLD, weight=0.19, align="center")

    # The wisp itself: a glowing orb trailing sparks in a shallow arc
    # over the gold rule, the one piece of magic on an otherwise
    # disciplined clubhouse card.
    c.rect(150 * s, 210 * s, 874 * s, 213 * s, GOLD_L)
    for i in range(46):
        t = i / 45
        x = 168 + t * 688
        y = 211 - math.sin(t * math.pi) * 13 + math.sin(t * math.pi * 5) * 2
        glow = math.sin(t * math.pi)
        r = (1.4 + 2.8 * glow) * s
        c.disc(x * s, y * s, r * 2.1, blend(WISP, PAPER, 0.72))
        c.disc(x * s, y * s, r, blend(WISP, GREEN, 0.18))
    # Orb at the crest of the arc, with a bright core.
    c.disc(512 * s, 198 * s, 17 * s, blend(WISP, PAPER, 0.55))
    c.disc(512 * s, 198 * s, 10.5 * s, WISP)
    c.disc(509 * s, 195 * s, 4.5 * s, WHITE)

    # Golfer line.
    c.text(110 * s, 228 * s, "Golfer", 20 * s, MUTED, weight=0.19, tracking=3 * s)
    c.text(110 * s, 260 * s, GOLFER, 40 * s, GREEN, weight=0.21)
    c.text(914 * s, 228 * s, "Holes solved", 20 * s, MUTED, weight=0.19,
           tracking=2 * s, align="right")
    c.text(914 * s, 260 * s, "10 of 10", 40 * s, GREEN, weight=0.21, align="right")

    # Table header.
    top = 326
    c.rounded(96 * s, top * s, 928 * s, (top + 44) * s, 10 * s, GREEN)
    c.text(150 * s, (top + 11) * s, "Hole", 24 * s, WHITE, weight=0.20, tracking=2 * s)
    c.text(880 * s, (top + 11) * s, "Bytes", 24 * s, WHITE, weight=0.20,
           tracking=2 * s, align="right")

    # Ten rows, bytes treated as strokes.
    row_h = 46
    for i, (name, byts) in enumerate(HOLES):
        y = top + 44 + i * row_h
        if i % 2 == 0:
            c.rect(96 * s, y * s, 928 * s, (y + row_h) * s, blend(GREEN_L, PAPER, 0.45))
        cy = y + row_h / 2
        c.disc(140 * s, cy * s, 17 * s, GREEN if i % 2 == 0 else GOLD)
        num_size = 17 if i == 9 else 22
        c.text(140 * s, (cy - num_size / 2) * s, str(i + 1), num_size * s, WHITE,
               weight=0.22, align="center")
        c.text(182 * s, (cy - 15) * s, name, 31 * s, INK, weight=0.17)
        # Dotted leader guiding the eye to the byte count.
        name_w = c.text_width(name.upper(), 31 * s)
        lx = 182 * s + name_w + 26 * s
        while lx < 760 * s:
            c.disc(lx, (cy + 10) * s, 2.2 * s, blend(MUTED, PAPER, 0.35))
            lx += 18 * s
        c.text(884 * s, (cy - 16) * s, str(byts), 34 * s, GREEN_D,
               weight=0.21, align="right")

    # Total band, with a little pin flag planted beside the number.
    total = sum(b for _, b in HOLES)
    ty = top + 44 + 10 * row_h + 16
    c.rounded(96 * s, ty * s, 928 * s, (ty + 64) * s, 12 * s, GREEN_D)
    c.text(140 * s, (ty + 18) * s, "Total", 30 * s, GOLD_L, weight=0.20, tracking=3 * s)
    c.line(352 * s, (ty + 10) * s, 352 * s, (ty + 54) * s, 4 * s, GOLD_L)
    c.polygon([(352 * s, (ty + 10) * s), (392 * s, (ty + 19) * s),
               (352 * s, (ty + 28) * s)], (214, 84, 64))
    c.ellipse(352 * s, (ty + 55) * s, 17 * s, 4.5 * s, blend(GREEN_D, WHITE, 0.22))
    c.text(884 * s, (ty + 11) * s, f"{total:,} bytes", 44 * s, WHITE,
           weight=0.22, align="right")
    c.text(512 * s, (ty + 80) * s, "Every byte a stroke.", 24 * s, MUTED,
           weight=0.18, tracking=2 * s, align="center")
    return c


def write_png(path, w, h, rgb):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + rgb[y * w * 3:(y + 1) * w * 3] for y in range(h))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    canvas = draw()
    w, h, rgb = canvas.downscale(SS)
    out = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    if os.path.dirname(out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
    size = write_png(out, w, h, rgb)
    print(f"wrote {out}: {w}x{h}, {size} bytes")


if __name__ == "__main__":
    main()
