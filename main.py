# Saturday 28 November 2026 — The World in One Day.
#
# A make.fun news-image-20261128 entry. The program draws one 1024x1024
# newspaper front page that sums up the world's news of Saturday
# 28 November 2026 and writes it to /output/entry.png (or to
# $MAKEFUN_OUTPUT_DIR/entry.png outside the grader's container).
#
# Everything is drawn in code with the Python 3.13 standard library only:
# a tiny PNG writer, a small vector canvas and a hand-made 5x7 bitmap
# font. No network, no files read, no randomness, no clock: two runs
# write the same bytes.
#
# The 42 stories on the page were checked against the day's reporting
# (AP, Reuters, AFP, BBC, Al Jazeera, ABC, USGS, Adobe Analytics):
# the Kunar school blast, the Taiwan and Victoria votes, the record
# drone night over Ukraine, the Myanmar wedding strike, the 18-3
# Falklands tribunal ruling, the Riyadh missile intercept, Black
# Friday's record $13.1bn, and 35 more, across 10 regions.
#
# Run it:  mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py

import binascii
import hashlib
import os
import struct
import sys
import zlib

W = 1024
H = 1024

# Pinned after the first local run: the exact bytes and sha256 the program
# writes. The program only warns when they differ (a different zlib can
# encode the same pixels differently); it never fails on a mismatch, so
# the two runs the grader does still decide determinism.
EXPECTED_SHA256 = "be4ef094c72f26a429f83a92c2817e67a037efd653aa777aeb60b5f934d55748"
EXPECTED_BYTES = 50261


# ---------------------------------------------------------------- PNG ---

def png_bytes(cv):
    """Encode the canvas as a deterministic PNG (filter 0, zlib level 9)."""
    raw = bytearray()
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * cv.w * 3:(y + 1) * cv.w * 3]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        return out + struct.pack(">I", binascii.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


# -------------------------------------------------------------- canvas ---

class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)
        self.fill(0, 0, w, h, bg)

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = c[0]
            self.px[i + 1] = c[1]
            self.px[i + 2] = c[2]

    def fill(self, x, y, w, h, c):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(c) * (x1 - x0)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            self.px[base:base + len(row)] = row

    def hline(self, x0, x1, y, c):
        if x1 < x0:
            x0, x1 = x1, x0
        self.fill(x0, y, x1 - x0 + 1, 1, c)

    def vline(self, x, y0, y1, c):
        if y1 < y0:
            y0, y1 = y1, y0
        self.fill(x, y0, 1, y1 - y0 + 1, c)

    def line(self, x0, y0, x1, y1, c):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.set(x0, y0, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, c, filled=True):
        if r <= 0:
            return
        if filled:
            for dy in range(-r, r + 1):
                dx = int((r * r - dy * dy) ** 0.5)
                self.hline(cx - dx, cx + dx, cy + dy, c)
        else:
            steps = max(8, r * 6)
            for i in range(steps):
                a = 2 * 3.141592653589793 * i / steps
                self.set(int(cx + r * _cos(a)), int(cy + r * _sin(a)), c)

    def ellipse(self, cx, cy, rx, ry, c, filled=True):
        if rx <= 0 or ry <= 0:
            return
        if filled:
            for dy in range(-ry, ry + 1):
                dx = int(rx * (1 - (dy * dy) / (ry * ry)) ** 0.5)
                self.hline(cx - dx, cx + dx, cy + dy, c)
        else:
            steps = max(12, (rx + ry) * 3)
            for i in range(steps):
                a = 2 * 3.141592653589793 * i / steps
                self.set(int(cx + rx * _cos(a)), int(cy + ry * _sin(a)), c)

    def poly(self, pts, c):
        """Scanline-fill a polygon given as [(x, y), ...]."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(min(ys), max(ys) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.hline(int(xs[i]), int(xs[i + 1]), y, c)

    def ring(self, cx, cy, r, c):
        self.circle(cx, cy, r, c, filled=False)


def _cos(a):
    return __import__("math").cos(a)


def _sin(a):
    return __import__("math").sin(a)


# ---------------------------------------------------------------- font ---
# A hand-made 5x7 bitmap font. Each glyph is 7 rows of 5 bits, rows joined
# with "/". Lowercase letters sit on the same 7-row grid (x-height 5,
# descenders on rows 5-6). Only ASCII plus en dash, em dash, middot and
# the multiplication sign are defined; anything else draws as "?".

FONT = {
    "A": "01110/10001/10001/11111/10001/10001/10001",
    "B": "11110/10001/10001/11110/10001/10001/11110",
    "C": "01110/10001/10000/10000/10000/10001/01110",
    "D": "11110/10001/10001/10001/10001/10001/11110",
    "E": "11111/10000/10000/11110/10000/10000/11111",
    "F": "11111/10000/10000/11110/10000/10000/10000",
    "G": "01110/10001/10000/10111/10001/10001/01111",
    "H": "10001/10001/10001/11111/10001/10001/10001",
    "I": "01110/00100/00100/00100/00100/00100/01110",
    "J": "00111/00010/00010/00010/00010/10010/01100",
    "K": "10001/10010/10100/11000/10100/10010/10001",
    "L": "10000/10000/10000/10000/10000/10000/11111",
    "M": "10001/11011/10101/10101/10001/10001/10001",
    "N": "10001/11001/10101/10011/10001/10001/10001",
    "O": "01110/10001/10001/10001/10001/10001/01110",
    "P": "11110/10001/10001/11110/10000/10000/10000",
    "Q": "01110/10001/10001/10001/10101/10010/01101",
    "R": "11110/10001/10001/11110/10100/10010/10001",
    "S": "01111/10000/10000/01110/00001/00001/11110",
    "T": "11111/00100/00100/00100/00100/00100/00100",
    "U": "10001/10001/10001/10001/10001/10001/01110",
    "V": "10001/10001/10001/10001/10001/01010/00100",
    "W": "10001/10001/10001/10101/10101/11011/10001",
    "X": "10001/10001/01010/00100/01010/10001/10001",
    "Y": "10001/10001/01010/00100/00100/00100/00100",
    "Z": "11111/00001/00010/00100/01000/10000/11111",
    "a": "00000/00000/01110/00001/01111/10001/01111",
    "b": "10000/10000/11110/10001/10001/10001/11110",
    "c": "00000/00000/01110/10001/10000/10001/01110",
    "d": "00001/00001/01111/10001/10001/10001/01111",
    "e": "00000/00000/01110/10001/11111/10000/01110",
    "f": "00110/01001/01000/11110/01000/01000/01000",
    "g": "00000/01111/10001/10001/01111/00001/01110",
    "h": "10000/10000/11110/10001/10001/10001/10001",
    "i": "00100/00000/01100/00100/00100/00100/01110",
    "j": "00010/00000/00110/00010/00010/10010/01100",
    "k": "10000/10000/10010/10100/11000/10100/10010",
    "l": "01100/00100/00100/00100/00100/00100/01110",
    "m": "00000/00000/11010/10101/10101/10101/10101",
    "n": "00000/00000/11110/10001/10001/10001/10001",
    "o": "00000/00000/01110/10001/10001/10001/01110",
    "p": "00000/11110/10001/10001/11110/10000/10000",
    "q": "00000/01111/10001/10001/01111/00001/00001",
    "r": "00000/00000/10110/11001/10000/10000/10000",
    "s": "00000/00000/01111/10000/01110/00001/11110",
    "t": "01000/01000/11110/01000/01000/01000/00110",
    "u": "00000/00000/10001/10001/10001/10011/01101",
    "v": "00000/00000/10001/10001/10001/01010/00100",
    "w": "00000/00000/10001/10001/10101/10101/01010",
    "x": "00000/00000/10001/01010/00100/01010/10001",
    "y": "00000/00000/10001/10001/01111/00001/01110",
    "z": "00000/00000/11111/00010/00100/01000/11111",
}

FONT.update({
    "0": "01110/10001/10011/10101/11001/10001/01110",
    "1": "00100/01100/00100/00100/00100/00100/01110",
    "2": "01110/10001/00001/00110/01000/10000/11111",
    "3": "11110/00001/00001/01110/00001/00001/11110",
    "4": "00010/00110/01010/10010/11111/00010/00010",
    "5": "11111/10000/11110/00001/00001/10001/01110",
    "6": "00110/01000/10000/11110/10001/10001/01110",
    "7": "11111/00001/00010/00100/01000/01000/01000",
    "8": "01110/10001/10001/01110/10001/10001/01110",
    "9": "01110/10001/10001/01111/00001/00010/01100",
    " ": "00000/00000/00000/00000/00000/00000/00000",
    ".": "00000/00000/00000/00000/00000/01100/01100",
    ",": "00000/00000/00000/00000/01100/00100/01000",
    ":": "00000/01100/01100/00000/01100/01100/00000",
    ";": "00000/01100/01100/00000/01100/00100/01000",
    "!": "00100/00100/00100/00100/00100/00000/00100",
    "?": "01110/10001/00001/00110/00100/00000/00100",
    "'": "00100/00100/01000/00000/00000/00000/00000",
    '"': "01010/01010/00000/00000/00000/00000/00000",
    "-": "00000/00000/00000/01110/00000/00000/00000",
    "\u2013": "00000/00000/00000/01110/00000/00000/00000",
    "\u2014": "00000/00000/00000/11111/00000/00000/00000",
    "/": "00001/00010/00010/00100/01000/01000/10000",
    "\\": "10000/01000/01000/00100/00010/00010/00001",
    "(": "00010/00100/01000/01000/01000/00100/00010",
    ")": "01000/00100/00010/00010/00010/00100/01000",
    "%": "11001/11010/00010/00100/01000/01011/10011",
    "$": "00100/01111/10100/01110/00101/11110/00100",
    "&": "01100/10010/10100/01000/10101/10010/01101",
    "+": "00000/00100/00100/11111/00100/00100/00000",
    "=": "00000/00000/11111/00000/11111/00000/00000",
    "*": "00000/10101/01110/11111/01110/10101/00000",
    "#": "01010/01010/11111/01010/11111/01010/01010",
    "@": "01110/10001/10111/10101/10110/10000/01110",
    "_": "00000/00000/00000/00000/00000/00000/11111",
    "\u00b7": "00000/00000/00000/01100/01100/00000/00000",
    "\u00d7": "00000/10001/01010/00100/01010/10001/00000",
    ">": "10000/01000/00100/00010/00100/01000/10000",
    "<": "00001/00010/00100/01000/00100/00010/00001",
    "[": "01110/01000/01000/01000/01000/01000/01110",
    "]": "01110/00010/00010/00010/00010/00010/01110",
    "~": "00000/00000/01001/10110/00000/00000/00000",
})


def text_width(s, scale):
    return len(s) * (6 * scale) - scale


def draw_text(cv, x, y, s, scale, color, bold=False, align="left"):
    """Draw text with the 5x7 font. align: left, center or right of x."""
    if align == "center":
        x -= text_width(s, scale) // 2
    elif align == "right":
        x -= text_width(s, scale)
    adv = 6 * scale
    for ch in s:
        glyph = FONT.get(ch, FONT["?"]).split("/")
        for row, bits in enumerate(glyph):
            for col, bit in enumerate(bits):
                if bit == "1":
                    cv.fill(x + col * scale, y + row * scale, scale, scale, color)
                    if bold:
                        cv.fill(x + col * scale + 1, y + row * scale, scale, scale, color)
        x += adv


def wrap(s, max_chars):
    """Greedy word wrap into lines of at most max_chars characters."""
    lines = []
    for raw in s.split("\n"):
        words = raw.split(" ")
        cur = ""
        for w in words:
            add = w if not cur else " " + w
            if len(cur) + len(add) <= max_chars:
                cur += add
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
    return lines


# -------------------------------------------------------------- palette ---

PAPER = (247, 241, 222)
INK = (22, 22, 22)
NAVY = (24, 40, 70)
RED = (178, 39, 30)
BLUE = (38, 84, 140)
GOLD = (198, 142, 30)
GREEN = (46, 110, 60)
GREY = (112, 112, 105)
LINE = (198, 188, 162)
CREAM = (250, 246, 232)
SKY = (176, 208, 224)
SKY_DARK = (52, 74, 110)
NIGHT = (18, 28, 52)
LAND = (201, 214, 184)
SEA = (214, 228, 232)
WHITE = (255, 255, 255)
ORANGE = (232, 116, 30)
YELLOW = (240, 200, 60)


# ------------------------------------------------------- drawing helpers ---

def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def sky_band(cv, x, y, w, h, top, bottom):
    for i in range(h):
        cv.fill(x, y + i, w, 1, lerp(top, bottom, i / max(1, h - 1)))


def building(cv, x, y, w, h, color, win=WHITE):
    cv.fill(x, y, w, h, color)
    for wy in range(y + 5, y + h - 4, 9):
        for wx in range(x + 4, x + w - 4, 8):
            cv.fill(wx, wy, 4, 5, win)


def explosion(cv, cx, cy, r, core=YELLOW):
    pts = []
    for i in range(16):
        a = 3.141592653589793 * i / 8
        rr = r if i % 2 == 0 else r // 2
        pts.append((int(cx + rr * _cos(a)), int(cy + rr * _sin(a))))
    cv.poly(pts, ORANGE)
    cv.circle(cx, cy, max(2, r // 2), core)


def smoke(cv, cx, cy, r, color=(150, 150, 145)):
    for dx, dy, rr in ((-r, 0, r // 2), (0, -r // 2, r // 2),
                       (r // 2, -r, r // 3), (-r // 2, -r, r // 3)):
        cv.circle(cx + dx, cy + dy, rr, color)


def mountains(cv, x, y, w, h, color):
    n = 3
    for i in range(n):
        x0 = x + i * w // n
        x1 = x + (i + 1) * w // n
        peak = (x0 + x1) // 2
        cv.poly([(x0, y + h), (peak, y), (x1, y + h)], color)


def ballot_box(cv, x, y, w, h):
    # Red box with a darker lid, a slot, and a ballot paper sticking out
    # of the slot with a green check on it.
    cv.fill(x, y + h // 3, w, h - h // 3, RED)
    cv.fill(x, y + h // 3 - 4, w, 4, (200, 60, 50))
    cv.fill(x + w // 4, y + h // 3 - 1, w // 2, 3, INK)
    px = x + w // 2 - 5
    py = y + h // 3 - 14
    cv.fill(px, py, 10, 14, WHITE)
    cv.line(px + 1, py + 8, px + 4, py + 12, GREEN)
    cv.line(px + 4, py + 12, px + 9, py + 2, GREEN)


# ------------------------------------------------------------ the scenes ---
# Each scene draws inside (x, y, w, h): a small flat illustration of one
# story. Scenes are numbered 1-12 in the order the page lists them.

def scene_kunar(cv, x, y, w, h):
    sky_band(cv, x, y, w, h, (232, 160, 90), (247, 222, 170))
    mountains(cv, x, y + h * 2 // 3, w, h // 3, (150, 120, 95))
    cv.fill(x, y + h * 3 // 4, w, h // 4, (190, 170, 130))
    cv.fill(x + w // 8, y + h // 3, w // 2, h // 2, (240, 230, 200))
    cv.poly([(x + w // 8 - 6, y + h // 3), (x + w // 8 + w // 4, y + h // 6),
             (x + w // 8 + w // 2 + 6, y + h // 3)], RED)
    for i in range(3):
        cv.fill(x + w // 8 + 8 + i * 18, y + h // 3 + 10, 10, 12, SKY_DARK)
    cv.fill(x + w // 8 + w // 4 - 5, y + h // 2, 10, h // 3, (90, 60, 40))
    cv.fill(x + w * 3 // 4, y + h // 2, w // 6, h // 4, (120, 85, 50))
    cv.poly([(x + w * 3 // 4 - 3, y + h // 2), (x + w * 3 // 4 + w // 12, y + h // 2 - 10),
             (x + w * 5 // 6 + 3, y + h // 2)], (90, 60, 40))
    explosion(cv, x + w * 5 // 6, y + h // 4, 26)
    smoke(cv, x + w * 5 // 6, y + h // 6, 12)


def scene_taipei(cv, x, y, w, h):
    sky_band(cv, x, y, w, h, SKY, (235, 240, 235))
    cv.circle(x + w * 4 // 5, y + h // 5, 12, YELLOW)
    for i, bh in enumerate((34, 52, 44, 62, 40)):
        bx = x + 6 + i * (w // 6)
        building(cv, bx, y + h - bh - 8, w // 8, bh, (120, 130, 140))
    tx = x + w * 2 // 3
    for i in range(6):
        seg = 26 - i * 3
        cv.fill(tx - seg // 2, y + h - 96 + i * 12, seg, 11, (60, 90, 110))
    cv.vline(tx, y + h - 100, y + h - 96, (60, 90, 110))
    ballot_box(cv, x + w // 8, y + h - 52, 44, 40)


def scene_kyiv(cv, x, y, w, h):
    cv.fill(x, y, w, h, NIGHT)
    for sx, sy in ((12, 10), (40, 22), (80, 8), (120, 18), (160, 12), (200, 26),
                   (240, 10), (280, 20), (60, 34), (180, 36), (300, 32)):
        if sx < w:
            cv.fill(x + sx, y + sy, 2, 2, WHITE)
    cv.circle(x + w - 30, y + 22, 14, (235, 235, 210))
    for i, bh in enumerate((30, 46, 38, 56, 42, 34)):
        bx = x + 4 + i * (w // 7)
        building(cv, bx, y + h - bh, w // 9, bh, (10, 14, 30), win=YELLOW)
    for dx, dy in ((30, 30), (90, 45), (150, 28), (210, 50), (260, 34)):
        if dx < w - 10:
            cv.line(x + dx, y + dy, x + dx + 14, y + dy + 8, (200, 200, 190))
            cv.fill(x + dx - 2, y + dy - 2, 5, 4, (220, 220, 205))
    explosion(cv, x + w // 4, y + h // 3, 16)
    explosion(cv, x + w * 3 // 4, y + h // 4, 12)


def scene_myanmar(cv, x, y, w, h):
    sky_band(cv, x, y, w, h, (250, 210, 140), (250, 235, 200))
    mountains(cv, x, y + h * 2 // 3, w, h // 3, (120, 140, 100))
    cv.fill(x, y + h * 3 // 4, w, h // 4, (170, 190, 130))
    cv.poly([(x + w // 6, y + h // 2), (x + w // 2, y + h // 5),
             (x + w * 5 // 6, y + h // 2)], (200, 60, 50))
    cv.vline(x + w // 6 + 4, y + h // 2, y + h * 3 // 4, (90, 60, 40))
    cv.vline(x + w * 5 // 6 - 4, y + h // 2, y + h * 3 // 4, (90, 60, 40))
    cv.fill(x + w // 4, y + h * 2 // 3, w // 2, 6, (240, 230, 210))
    explosion(cv, x + w * 3 // 4, y + h // 3, 18)
    smoke(cv, x + w * 3 // 4, y + h // 5, 10)


def scene_falklands(cv, x, y, w, h):
    sky_band(cv, x, y, w, h, SKY, CREAM)
    cv.fill(x, y + h * 2 // 3, w, h // 3, (70, 110, 140))
    # Scales of justice on the left half.
    sx = x + w // 4
    top = y + h // 4
    cv.fill(sx - 2, top, 4, h // 2, (120, 80, 40))
    cv.fill(sx - 26, top, 52, 4, (120, 80, 40))
    cv.circle(sx, top - 5, 4, GOLD)
    for ex in (sx - 26, sx + 22):
        cv.line(ex + 2, top + 4, ex - 4, top + 20, (120, 80, 40))
        cv.line(ex + 2, top + 4, ex + 8, top + 20, (120, 80, 40))
        cv.poly([(ex - 8, top + 20), (ex + 12, top + 20), (ex + 2, top + 30)], GOLD)
    cv.fill(sx - 14, y + h * 3 // 4 - 4, 28, 4, (120, 80, 40))
    # Oil rig on the sea, right half.
    rx = x + w * 2 // 3
    cv.fill(rx - 16, y + h // 3, 4, h // 3, INK)
    cv.fill(rx + 12, y + h // 3, 4, h // 3, INK)
    cv.fill(rx - 20, y + h // 3 - 6, 44, 6, INK)
    cv.fill(rx - 6, y + h // 3 - 22, 4, 16, INK)
    cv.fill(rx + 2, y + h // 3 - 22, 4, 16, INK)
    cv.poly([(rx - 6, y + h // 3 - 22), (rx + 6, y + h // 3 - 22),
             (rx, y + h // 3 - 32)], INK)
    cv.circle(rx, y + h // 3 - 36, 4, ORANGE)


def scene_riyadh(cv, x, y, w, h):
    cv.fill(x, y, w, h, NIGHT)
    for sx, sy in ((10, 8), (50, 16), (100, 6), (150, 14), (190, 8)):
        if sx < w:
            cv.fill(x + sx, y + sy, 2, 2, WHITE)
    for i, bh in enumerate((26, 40, 32, 48, 36)):
        bx = x + 6 + i * (w // 6)
        building(cv, bx, y + h - bh, w // 9, bh, (30, 38, 62), win=YELLOW)
    tx = x + w * 3 // 4
    cv.fill(tx - 8, y + h - 78, 16, 78, (40, 52, 84))
    cv.poly([(tx - 8, y + h - 78), (tx + 8, y + h - 78), (tx, y + h - 62)], NIGHT)
    for i in range(9):
        t = i / 8
        px = int(x + w // 8 + t * w * 3 // 5)
        py = int(y + h // 4 - t * t * h // 5)
        cv.fill(px, py, 3, 3, WHITE)
    explosion(cv, x + w * 3 // 4, y + h // 5, 14)


def scene_blackfriday(cv, x, y, w, h):
    sky_band(cv, x, y, w, h, (255, 220, 130), (255, 245, 210))
    cv.fill(x, y + h * 3 // 4, w, h // 4, (200, 170, 120))
    for i, bh in enumerate((18, 30, 44, 58)):
        bx = x + w // 8 + i * (w // 5)
        cv.fill(bx, y + h * 3 // 4 - bh, w // 8, bh, BLUE)
    cv.line(x + w // 8, y + h * 3 // 4 - 64, x + w - 10, y + h // 6, RED)
    cv.line(x + w - 14, y + h // 6, x + w - 24, y + h // 6 + 10, RED)
    cv.line(x + w - 14, y + h // 6, x + w - 26, y + h // 6, RED)
    for bx, col in ((w // 6, RED), (w // 2, BLUE), (w * 3 // 4, GREEN)):
        cv.fill(x + bx, y + h // 2, 26, 30, col)
        cv.line(x + bx + 5, y + h // 2, x + bx + 13, y + h // 2 - 10, INK)
        cv.line(x + bx + 21, y + h // 2, x + bx + 13, y + h // 2 - 10, INK)


def scene_entebbe(cv, x, y, w, h):
    sky_band(cv, x, y, w, h, (200, 230, 200), CREAM)
    cv.circle(x + w - 24, y + 20, 12, YELLOW)
    af = [(8, 14), (26, 8), (44, 16), (52, 30), (44, 48), (30, 58),
          (16, 50), (6, 32)]
    cv.poly([(x + p[0] * w // 64, y + h // 4 + p[1] * h // 72) for p in af], LAND)
    cv.fill(x + w // 2 - 3, y + h // 2, 6, 22, WHITE)
    cv.fill(x + w // 2 - 11, y + h // 2 + 8, 22, 6, WHITE)
    cv.fill(x + w // 6, y + h * 2 // 3, 14, 20, (210, 230, 240))
    cv.fill(x + w // 6 + 3, y + h * 2 // 3 - 6, 8, 6, RED)
    cv.line(x + w // 2 + 8, y + h * 2 // 3 + 4, x + w * 3 // 4, y + h * 2 // 3 + 16, INK)
    cv.fill(x + w * 3 // 4 - 2, y + h * 2 // 3 + 14, 4, 4, INK)


def scene_melbourne(cv, x, y, w, h):
    sky_band(cv, x, y, w, h, (250, 190, 110), (250, 230, 190))
    cv.circle(x + w // 2, y + h * 2 // 3, 20, ORANGE)
    for i, bh in enumerate((30, 48, 38, 56, 44)):
        bx = x + 6 + i * (w // 6)
        building(cv, bx, y + h - bh - 6, w // 8, bh, (110, 100, 110))
    ballot_box(cv, x + w // 8, y + h - 48, 40, 36)


def scene_macys(cv, x, y, w, h):
    sky_band(cv, x, y, w, h, SKY, CREAM)
    for bx in (0, w - 26):
        building(cv, x + bx, y + h // 3, 26, h * 2 // 3, (140, 130, 130))
    cv.ellipse(x + w // 2, y + h // 3, w // 4, h // 5, RED)
    cv.ellipse(x + w // 2 - w // 5, y + h // 3 + 6, 10, 8, RED)
    cv.ellipse(x + w // 2 + w // 5, y + h // 3 + 6, 10, 8, RED)
    cv.line(x + w // 2 - 12, y + h // 3 + h // 5, x + w // 2 - 20, y + h * 3 // 4, INK)
    cv.line(x + w // 2 + 12, y + h // 3 + h // 5, x + w // 2 + 20, y + h * 3 // 4, INK)
    for cx, cy, col in ((w // 5, h // 2, BLUE), (w * 4 // 5, h // 2, GOLD),
                        (w // 3, h * 2 // 3, GREEN), (w * 2 // 3, h * 2 // 3, RED)):
        cv.fill(x + cx, y + cy, 4, 4, col)
    cv.fill(x + w // 2 - 14, y + h * 3 // 4, 28, 14, (120, 80, 50))
    cv.ellipse(x + w // 2, y + h * 3 // 4, 14, 5, CREAM)


def scene_laquake(cv, x, y, w, h):
    sky_band(cv, x, y, w, h, SKY, CREAM)
    cv.fill(x, y + h * 2 // 3, w, h // 3, SEA)
    cv.fill(x + w // 2, y + h // 2, w // 2, h // 2, (210, 200, 170))
    for i, bh in enumerate((28, 40, 34)):
        bx = x + w // 2 + 8 + i * (w // 7)
        building(cv, bx, y + h - bh - 4, w // 9, bh, (130, 125, 115))
    pts = [(x + 4, y + h // 4)]
    for i in range(1, 9):
        px = x + 4 + i * (w - 12) // 8
        py = y + h // 4 + (14 if i % 2 else -14)
        pts.append((px, py))
    for a, b in zip(pts, pts[1:]):
        cv.line(a[0], a[1], b[0], b[1], RED)
    cv.line(x + w // 4, y + h * 2 // 3, x + w // 4 + 12, y + h, INK)
    cv.line(x + w // 4 + 12, y + h, x + w // 4 + 26, y + h * 2 // 3 + 8, INK)


def scene_vraem(cv, x, y, w, h):
    sky_band(cv, x, y, w, h, SKY, CREAM)
    mountains(cv, x, y + h // 2, w, h // 2, (90, 130, 80))
    mountains(cv, x + w // 3, y + h * 2 // 3, w * 2 // 3, h // 3, (60, 100, 60))
    cv.fill(x, y + h * 4 // 5, w, h // 5, (140, 170, 110))
    hx, hy = x + w // 2, y + h // 3
    cv.ellipse(hx, hy, 26, 12, (60, 70, 80))
    cv.fill(hx + 20, hy - 4, 26, 7, (60, 70, 80))
    cv.line(hx - 34, hy - 8, hx + 40, hy - 8, INK)
    cv.line(hx - 6, hy + 10, hx - 10, hy + 18, INK)
    cv.line(hx + 6, hy + 10, hx + 10, hy + 18, INK)
    cv.circle(hx - 14, hy - 2, 4, SKY)
    smoke(cv, hx - 30, hy + 16, 8)


# ----------------------------------------------------------------- map ---

CONTINENTS = [
    # North America
    [(-168, 66), (-145, 70), (-128, 71), (-115, 73), (-100, 72), (-90, 73),
     (-85, 69), (-80, 73), (-75, 72), (-65, 60), (-55, 52), (-60, 47),
     (-65, 44), (-70, 42), (-74, 39), (-76, 35), (-80, 32), (-81, 26),
     (-85, 29), (-90, 21), (-97, 26), (-102, 23), (-106, 23), (-110, 24),
     (-114, 29), (-117, 33), (-122, 37), (-124, 42), (-124, 48), (-130, 55),
     (-140, 60), (-150, 59), (-158, 58), (-165, 60)],
    # South America
    [(-79, 9), (-77, 8), (-72, 11), (-64, 10), (-58, 6), (-52, 4), (-50, 0),
     (-44, -3), (-35, -8), (-38, -15), (-40, -22), (-48, -27), (-55, -34),
     (-62, -38), (-66, -42), (-68, -50), (-70, -54), (-73, -45), (-72, -35),
     (-70, -23), (-70, -18), (-76, -14), (-79, -6), (-81, 2), (-80, 8)],
    # Europe
    [(-10, 36), (-9, 43), (-4, 48), (-2, 49), (2, 51), (5, 53), (8, 57),
     (10, 58), (13, 56), (18, 56), (21, 55), (24, 59), (28, 60), (30, 65),
     (35, 66), (40, 67), (44, 68), (42, 64), (38, 60), (34, 55), (30, 50),
     (28, 46), (26, 44), (23, 40), (20, 40), (16, 42), (12, 44), (8, 44),
     (4, 43), (0, 40), (-2, 37), (-6, 36), (-9, 38)],
    # Africa
    [(-17, 15), (-16, 21), (-12, 27), (-9, 31), (-5, 35), (0, 36), (10, 37),
     (15, 35), (20, 32), (25, 32), (30, 31), (32, 31), (34, 28), (36, 24),
     (38, 20), (40, 15), (43, 12), (46, 11), (51, 11), (48, 5), (44, 0),
     (41, -5), (40, -12), (36, -18), (34, -24), (32, -28), (28, -33),
     (22, -35), (18, -33), (16, -28), (14, -22), (12, -17), (13, -11),
     (10, -4), (9, 1), (6, 4), (0, 6), (-6, 5), (-11, 7), (-15, 11)],
    # Asia
    [(30, 70), (40, 68), (48, 66), (52, 64), (55, 62), (58, 58), (60, 55),
     (62, 52), (65, 50), (68, 48), (70, 45), (72, 42), (74, 40), (76, 36),
     (78, 32), (80, 28), (82, 22), (84, 18), (86, 20), (88, 22), (90, 22),
     (92, 20), (94, 17), (96, 14), (98, 10), (100, 8), (102, 8), (104, 9),
     (106, 10), (108, 14), (109, 18), (110, 20), (113, 22), (116, 24),
     (118, 26), (120, 28), (121, 32), (122, 36), (124, 39), (126, 40),
     (128, 38), (130, 36), (132, 34), (134, 34), (136, 36), (138, 38),
     (140, 40), (141, 44), (142, 48), (144, 52), (146, 55), (148, 58),
     (150, 60), (152, 60), (155, 58), (158, 55), (160, 56), (162, 60),
     (160, 64), (158, 68), (155, 70), (150, 71), (145, 72), (140, 72),
     (135, 72), (130, 72), (125, 72), (120, 73), (115, 73), (110, 74),
     (105, 76), (100, 77), (95, 76), (90, 75), (85, 74), (80, 73),
     (75, 72), (70, 71), (65, 70), (60, 70), (55, 69), (50, 69),
     (45, 69), (40, 69), (35, 70)],
    # Australia
    [(113, -22), (114, -28), (115, -33), (118, -35), (122, -34), (126, -32),
     (129, -32), (132, -32), (135, -35), (138, -35), (140, -38), (143, -39),
     (146, -39), (149, -37), (150, -34), (152, -31), (153, -27), (152, -24),
     (150, -22), (147, -19), (144, -15), (142, -11), (141, -13), (139, -15),
     (136, -15), (135, -12), (133, -12), (131, -12), (129, -14), (126, -14),
     (124, -16), (122, -18), (120, -20), (117, -21), (114, -22)],
]

PINS = [(67, 35), (121, 25), (30.5, 50.5), (97, 19.7), (10, 53.5),
        (46.7, 24.6), (-74, 40.7), (32.5, 0), (145, -37.8), (-74, 40.7),
        (-118, 34), (-74, -12)]


def draw_map(cv, mx, my, mw, mh):
    cv.fill(mx, my, mw, mh, SEA)
    for cont in CONTINENTS:
        pts = [(mx + int((lon + 180) / 360 * mw),
                my + int((78 - lat) / 136 * mh)) for lon, lat in cont]
        cv.poly(pts, LAND)
    for i, (lon, lat) in enumerate(PINS):
        px = mx + int((lon + 180) / 360 * mw)
        py = my + int((78 - lat) / 136 * mh)
        if i == 9:  # second New York story: nudge the pin so both show
            px += 9
            py += 9
        cv.circle(px, py, 8, RED)
        draw_text(cv, px, py - 3, str(i + 1), 1, WHITE, bold=True, align="center")


# -------------------------------------------------------------- content ---
# (place, field, headline, caption, status tag, source, painter)

TAG_COLOR = {"OFFICIAL": GREEN, "CONFIRMED": BLUE, "REPORTED": (170, 120, 20),
             "CLAIM": RED}

SCENES = [
    ("KUNAR", "DISASTER",
     "Blast beside Afghan school kills 10",
     "A mining-explosives depot beside a middle school in Asadabad blew "
     "up; officials blame negligence.",
     "OFFICIAL", "AP · Al Jazeera", scene_kunar),
    ("TAIPEI", "ELECTION",
     "KMT holds Taipei as Taiwan votes",
     "Chiang Wan-an is re-elected mayor with 53.7%; the DPP's Puma Shen "
     "concedes. The KMT keeps 12 of 22 posts.",
     "CONFIRMED", "AP · CNA", scene_taipei),
    ("KYIV", "WAR",
     "Russia claims 1,246 drones downed",
     "Moscow says it shot down a near-record number overnight; at least "
     "nine people were killed across Ukraine.",
     "CLAIM", "Reuters · AP", scene_kyiv),
    ("MOE BYE", "WAR",
     "Myanmar strike hits wedding",
     "About 20 dead at a wedding in Moe Bye; 30+ in the day's strikes.",
     "REPORTED", "AFP · AP", scene_myanmar),
    ("HAMBURG", "LAW",
     "Tribunal rejects Argentina bid",
     "Judges vote 18-3 in Hamburg; the Sea Lion oil project can proceed.",
     "OFFICIAL", "Reuters · AP", scene_falklands),
    ("RIYADH", "WAR",
     "Saudi intercepts Houthi missile",
     "A cruise missile aimed at the capital is downed; strikes hit Sanaa.",
     "REPORTED", "AP", scene_riyadh),
    ("NEW YORK", "BUSINESS",
     "Black Friday hits $13.1bn",
     "Adobe counts US online takings up 11.1% on last year.",
     "OFFICIAL", "Reuters · Adobe", scene_blackfriday),
    ("ENTEBBE", "HEALTH",
     "Uganda starts mRNA Ebola trial",
     "The trial targets Bundibugyo Ebola after the record outbreak in Congo.",
     "OFFICIAL", "Uganda govt", scene_entebbe),
    ("MELBOURNE", "ELECTION",
     "Labor loses Victoria after 12 years",
     "The Coalition wins a majority; Jess Wilson becomes the first elected "
     "woman premier.",
     "CONFIRMED", "ABC · AAP", scene_melbourne),
    ("NEW YORK", "CULTURE",
     "Macy's 100th parade marches late",
     "Thursday's storm forced the first postponement in the parade's history.",
     "CONFIRMED", "AP · NBC", scene_macys),
    ("LOS ANGELES", "DISASTER",
     "Magnitude 5.0 quake shakes LA",
     "The tremor struck on Saturday morning near LAX; no major damage reported.",
     "OFFICIAL", "USGS", scene_laquake),
    ("VRAEM", "DISASTER",
     "Peru helicopter crash kills eight",
     "The aircraft came down on a rescue mission in the VRAEM valley; "
     "the pilot survived.",
     "REPORTED", "AFP · Reuters", scene_vraem),
]

# The other 30 stories, one line each: place, then the news in a few words.
MORE = [
    "GAZA CITY — MSF: two staff killed at clinic",
    "GULF OF OMAN — US disables ship in blockade",
    "JERUSALEM — Netanyahu offers rival first turn",
    "TIRANA — Protesters clash with police; 8 hurt",
    "MOMBASA — Cult leader guilty over 123 deaths",
    "EXESI — S. Africa buries Mlambo-Ngcuka",
    "OTTAWA — Court upholds Quebec symbols ban",
    "BRUSSELS — EU fails to agree 2028–34 budget",
    "PYONGYANG — N. Korea hackers launder $6.3bn",
    "LONDON — UK net migration falls to 77,000",
    "SAN JOSE — Costa Rica bars UN rapporteur",
    "PENNSYLVANIA — Storms cut power to ~1m",
    "DHAKA — Bus torched in Mirpur amid lockdown",
    "GAVDOS — Greece rescues hundreds; two die",
    "PARIS — S&P cuts France outlook to negative",
    "LONDON — Energy bills to rise 26% in January",
    "SHANGHAI — Stocks jump 3.7%; Wall St +1.6%",
    "GENEVA — WHO: measles deaths at historic low",
    "S. CHINA — Denisovan remains found",
    "SAN FRANCISCO — OpenAI countersues Apple",
    "SPACE — NASA Escapade probes photograph Earth",
    "GANGWON — S. Korea breaks ground on AI centre",
    "MONTEVIDEO — Palmeiras win 4th Libertadores",
    "TOKYO — Malinin sets short-program record",
    "LUSAIL — Russell takes Qatar GP pole",
    "CANBERRA — Matildas beat Colombia 3–1",
    "MELBOURNE — North Melbourne win 3rd AFLW flag",
    "BANGKOK — Thailand to ban mining chemicals",
    "MADRID — Spain votes Sunday in snap election",
    "PIURA — El Nino floods kill 34 in Ecuador",
]

NUMBERS = [
    ("10", "DEAD — KUNAR BLAST"),
    ("110", "HURT IN KUNAR"),
    ("1,246", "DRONES: RUSSIA'S CLAIM"),
    ("$13.1bn", "BLACK FRIDAY ONLINE"),
    ("18–3", "FALKLANDS TRIBUNAL"),
    ("12 YRS", "LABOR RULE ENDS"),
]

REGIONS = [
    ("EUROPE 10", NAVY), ("MIDDLE EAST 5", RED), ("E. ASIA 6", BLUE),
    ("S. & C. ASIA 2", (150, 100, 20)), ("SE ASIA 2", GREEN),
    ("AFRICA 3", (120, 60, 120)), ("N. AMERICA 6", (0, 120, 120)),
    ("LATIN AM. 4", (170, 60, 60)), ("OCEANIA 3", (90, 90, 160)),
    ("SPACE 1", GREY),
]


# --------------------------------------------------------------- layout ---

def draw_scene(cv, x, y, w, art_h, num, scene):
    place, field, headline, caption, tag, source, painter = scene
    painter(cv, x, y, w, art_h)
    cv.circle(x + 12, y + 12, 10, RED)
    draw_text(cv, x + 12, y + 9, str(num), 1, WHITE, bold=True, align="center")
    ty = y + art_h + 6
    draw_text(cv, x, ty, "%s — %s" % (place, field), 1, RED, bold=True)
    draw_text(cv, x + w, ty, tag, 1, TAG_COLOR[tag], bold=True, align="right")
    ty += 11
    for line in wrap(headline, w // 12)[:2]:
        draw_text(cv, x, ty, line, 2, INK, bold=True)
        ty += 16
    ty += 2
    for line in wrap(caption, w // 7)[:3]:
        draw_text(cv, x, ty, line, 1, INK, bold=True)
        ty += 9
    draw_text(cv, x, ty + 2, source, 1, GREY)


def draw_page():
    cv = Canvas(W, H, PAPER)

    # Top bar.
    cv.fill(0, 0, W, 24, NAVY)
    draw_text(cv, 16, 8, "THE WORLD IN ONE DAY", 1, WHITE, bold=True)
    draw_text(cv, 1008, 8, "42 STORIES · 10 REGIONS · 12 DRAWN SCENES",
              1, WHITE, bold=True, align="right")

    # Masthead.
    draw_text(cv, 512, 30, "SATURDAY 28 NOVEMBER 2026", 5, INK, bold=True,
              align="center")
    cv.fill(16, 70, 992, 3, RED)
    draw_text(cv, 512, 78,
              "A blast beside an Afghan school kills 10 · Taiwan and Victoria vote",
              2, RED, bold=True, align="center")
    draw_text(cv, 512, 96, "Black Friday online spend hits a record $13.1bn",
              2, RED, bold=True, align="center")

    # The day in numbers.
    for i, (num, label) in enumerate(NUMBERS):
        cx = 16 + i * 165
        if i:
            cv.vline(cx - 6, 116, 148, LINE)
        draw_text(cv, cx + 80, 118, num, 3, NAVY, bold=True, align="center")
        draw_text(cv, cx + 80, 142, label, 1, GREY, bold=True, align="center")

    # Region pills.
    px = 16
    for label, color in REGIONS:
        w = text_width(label, 1) + 14
        cv.fill(px, 152, w, 18, color)
        draw_text(cv, px + 7, 157, label, 1, WHITE, bold=True)
        px += w + 8

    # The day in UTC.
    cv.fill(0, 172, W, 20, NAVY)
    draw_text(cv, 512, 178,
              "SATURDAY IN UTC — OVERNIGHT Russia claims 1,246 drones downed · "
              "05:30 Kunar depot blast · 13:30 Macy's 100th parade steps off · "
              "18:00 Russell takes Qatar pole",
              1, WHITE, bold=True, align="center")

    # Heroes: scenes 1-3, wide.
    for i in range(3):
        draw_scene(cv, 16 + i * 336, 194, 320, 114, i + 1, SCENES[i])
    cv.hline(16, 1008, 398, LINE)

    # Row two: scenes 4-8, five across.
    for i in range(5):
        draw_scene(cv, 18 + i * 200, 400, 188, 84, i + 4, SCENES[i + 3])
    cv.hline(16, 1008, 590, LINE)

    # Row three: scenes 9-12, four across.
    for i in range(4):
        draw_scene(cv, 16 + i * 252, 592, 239, 84, i + 9, SCENES[i + 8])
    cv.hline(16, 1008, 782, LINE)

    # Bottom band: the other 30 stories, the map, and the date check.
    draw_text(cv, 16, 788, "ALSO ON SATURDAY 28 NOVEMBER — 30 MORE STORIES",
              1, INK, bold=True)
    cv.hline(16, 688, 799, INK)
    for i, item in enumerate(MORE):
        col = i // 15
        row = i % 15
        draw_text(cv, 16 + col * 340, 803 + row * 11, item, 1, INK, bold=True)
    draw_text(cv, 16, 971,
              "HOW SURE — OFFICIAL: an authority's own word or count · "
              "CONFIRMED: a wire or two sources",
              1, GREY, bold=True)
    draw_text(cv, 16, 982,
              "REPORTED: one named outlet · CLAIM: one side's word, unverified · "
              "Scenes are drawn, not photographs.",
              1, GREY, bold=True)

    draw_text(cv, 700, 788, "WHERE IT HAPPENED — PINS 1–12", 1, INK, bold=True)
    cv.hline(700, 1008, 799, INK)
    draw_map(cv, 700, 803, 308, 135)
    for j, line in enumerate([
            "1 Asadabad · 2 Taipei · 3 Kyiv · 4 Moe Bye",
            "5 Hamburg · 6 Riyadh · 7 New York",
            "8 Entebbe · 9 Melbourne · 10 New York",
            "11 Los Angeles · 12 VRAEM"]):
        draw_text(cv, 700, 944 + j * 11, line, 1, INK, bold=True)

    # Date check: the news that is NOT this page's.
    cv.fill(14, 991, 996, 1, RED)
    draw_text(cv, 16, 994, "DATE CHECK — NOT ON THIS PAGE:", 1, RED, bold=True)
    draw_text(cv, 16, 1004,
              "Thanksgiving Thu 26 Nov · Macy's parade postponed Thu 26 Nov · "
              "Black Friday Fri 27 Nov",
              1, INK, bold=True)
    draw_text(cv, 16, 1013,
              "(the $13.1bn count is Sat) · Mlambo-Ngcuka died Fri 20 Nov · "
              "Spain votes Sun 29 Nov · Qatar GP race Sun 29 Nov",
              1, INK, bold=True)
    return cv


def main():
    cv = draw_page()
    data = png_bytes(cv)
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    sha = hashlib.sha256(data).hexdigest()
    print("wrote %s: %d bytes sha256=%s %dx%d" % (path, len(data), sha, W, H))
    if len(data) > 1048576:
        print("WARNING: over the 1 MiB cap", file=sys.stderr)
    if EXPECTED_SHA256 != "PENDING" and sha != EXPECTED_SHA256:
        print("WARNING: sha differs from pinned %s" % EXPECTED_SHA256,
              file=sys.stderr)
    if EXPECTED_BYTES and len(data) != EXPECTED_BYTES:
        print("WARNING: bytes differ from pinned %d" % EXPECTED_BYTES,
              file=sys.stderr)


if __name__ == "__main__":
    main()
