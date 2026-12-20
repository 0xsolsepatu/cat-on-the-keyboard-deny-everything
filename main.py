#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

A deterministic, stdlib-only cartoon renderer. It paints one 1024x1024
frame -- an orange cat caught sitting on a keyboard, halo askew, one paw
raised in denial and the other still planted on ENTER while the monitor
glows with the gibberish it just sent -- and writes it as a PNG.
No fonts, no image libraries, no randomness: the same bytes every run.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2  # supersampling factor for anti-aliased edges

INK = (58, 34, 16)
NAVY_TOP = (27, 42, 74)
NAVY_BOT = (10, 16, 34)
BEZEL = (24, 31, 46)
BEZEL_EDGE = (88, 110, 148)
SCREEN = (196, 255, 222)
SCREEN_TEXT = (13, 92, 70)
ORANGE = (245, 154, 60)
ORANGE_DARK = (214, 112, 34)
ORANGE_DEEP = (176, 82, 24)
CREAM = (255, 241, 214)
PINK = (244, 130, 150)
PINK_SOFT = (252, 190, 170)
GOLD = (255, 205, 64)
GOLD_DARK = (214, 156, 24)
WHITE = (255, 255, 255)
KEY = (232, 236, 244)
KEY_SHADE = (178, 188, 206)
BOARD = (35, 43, 58)
BOARD_EDGE = (110, 128, 160)
RED = (222, 48, 48)
SWEAT = (110, 200, 255)


class Canvas:
    """A supersampled RGB framebuffer with scanline shape fills."""

    def __init__(self, size, ss):
        self.ss = ss
        self.w = size * ss
        self.h = size * ss
        self.rows = [bytearray(self.w * 3) for _ in range(self.h)]

    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        row = self.rows[y]
        row[x0 * 3:(x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        s = self.ss
        for y in range(int(y0 * s), int(y1 * s) + 1):
            self.span(y, x0 * s, x1 * s, color)

    def rrect(self, x0, y0, x1, y1, r, color):
        s = self.ss
        for yy in range(int(y0 * s), int(y1 * s) + 1):
            y = yy / s
            inset = 0.0
            if y < y0 + r:
                dy = (y0 + r) - y
                inset = r - math.sqrt(max(0.0, r * r - dy * dy))
            elif y > y1 - r:
                dy = y - (y1 - r)
                inset = r - math.sqrt(max(0.0, r * r - dy * dy))
            self.span(yy, (x0 + inset) * s, (x1 - inset) * s, color)

    def ellipse(self, cx, cy, rx, ry, color):
        s = self.ss
        for yy in range(int((cy - ry) * s), int((cy + ry) * s) + 1):
            t = ((yy / s) - cy) / ry
            if -1.0 <= t <= 1.0:
                dx = rx * math.sqrt(1.0 - t * t)
                self.span(yy, (cx - dx) * s, (cx + dx) * s, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def poly(self, points, color):
        s = self.ss
        ys = [p[1] for p in points]
        for yy in range(int(min(ys) * s), int(max(ys) * s) + 1):
            y = yy / s
            nodes = []
            n = len(points)
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, nodes[i] * s, nodes[i + 1] * s, color)

    def capsule(self, x0, y0, x1, y1, r, color):
        s = self.ss
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * s / 2))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color)

    def arc(self, cx, cy, rx, ry, a0, a1, thick, color, tilt=0.0):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 3))
        ct, st = math.cos(tilt), math.sin(tilt)
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            self.circle(cx + ex * ct - ey * st, cy + ex * st + ey * ct,
                        thick / 2, color)

    def outline_ellipse(self, cx, cy, rx, ry, thick, color):
        self.arc(cx, cy, rx, ry, 0, 2 * math.pi, thick, color)

    def gradient(self, top, bottom):
        for yy in range(self.h):
            t = yy / (self.h - 1)
            color = tuple(int(top[i] + (bottom[i] - top[i]) * t)
                          for i in range(3))
            self.span(yy, 0, self.w - 1, color)

    def downsample(self):
        """Box-average the supersampled buffer down to final size."""
        s = self.ss
        out_w = self.w // s
        out = []
        for oy in range(self.h // s):
            row = bytearray(out_w * 3)
            src = [self.rows[oy * s + k] for k in range(s)]
            for ox in range(out_w):
                base = ox * s * 3
                for c in range(3):
                    total = 0
                    for k in range(s):
                        r = src[k]
                        for j in range(s):
                            total += r[base + j * 3 + c]
                    row[ox * 3 + c] = total // (s * s)
            out.append(bytes(row))
        return out


# A chunky hand-drawn 5x7 bitmap font, just the glyphs this frame needs.
GLYPHS = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["###..", "#..#.", "#...#", "#...#", "#...#", "#..#.", "###.."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "0": [".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "3": ["#####", "...#.", "..#..", "...#.", "....#", "#...#", ".###."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    "?": [".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."],
    ";": [".....", "..#..", "..#..", ".....", "..#..", "..#..", ".#..."],
    ":": [".....", "..#..", "..#..", ".....", "..#..", "..#..", "....."],
    ".": [".....", ".....", ".....", ".....", ".....", ".....", "..#.."],
    ",": [".....", ".....", ".....", ".....", "..#..", "..#..", ".#..."],
    "'": ["..#..", "..#..", ".#...", ".....", ".....", ".....", "....."],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    " ": [".....", ".....", ".....", ".....", ".....", ".....", "....."],
}


def text_width(msg, scale):
    return len(msg) * 6 * scale - scale


def draw_text(cv, msg, x, y, scale, color, bold=True):
    """Draw bitmap text with its top-left corner at (x, y)."""
    cx = x
    for ch in msg.upper():
        glyph = GLYPHS.get(ch, GLYPHS[" "])
        for gy, line in enumerate(glyph):
            for gx, bit in enumerate(line):
                if bit == "#":
                    cv.rect(cx + gx * scale, y + gy * scale,
                            cx + (gx + 1) * scale - 1,
                            y + (gy + 1) * scale - 1, color)
                    if bold:
                        cv.rect(cx + gx * scale + scale * 0.45,
                                y + gy * scale,
                                cx + (gx + 1) * scale - 1 + scale * 0.45,
                                y + (gy + 1) * scale - 1, color)
        cx += 6 * scale


def draw_text_centered(cv, msg, cx, y, scale, color, bold=True):
    draw_text(cv, msg, cx - text_width(msg, scale) / 2, y, scale, color, bold)


def sweat_drop(cv, cx, cy, r):
    cv.poly([(cx, cy - r * 1.7), (cx - r * 0.8, cy + r * 0.4),
             (cx + r * 0.8, cy + r * 0.4)], SWEAT)
    cv.circle(cx, cy + r * 0.35, r * 0.8, SWEAT)
    cv.circle(cx - r * 0.3, cy + r * 0.15, r * 0.22, WHITE)


def flying_key(cv, cx, cy, half, angle, label, face):
    ct, st = math.cos(angle), math.sin(angle)
    pts = []
    for dx, dy in [(-half, -half), (half, -half), (half, half), (-half, half)]:
        pts.append((cx + dx * ct - dy * st, cy + dx * st + dy * ct))
    shadow = [(x, y + 8) for x, y in pts]
    cv.poly(shadow, INK)
    cv.poly(pts, face)
    draw_text_centered(cv, label, cx, cy - 14, 4, INK)


def paint():
    cv = Canvas(SIZE, SS)
    cv.gradient(NAVY_TOP, NAVY_BOT)

    # Screen glow spilling into the dark room.
    for rx, ry, shade in [(560, 420, (34, 66, 84)), (480, 350, (40, 84, 96)),
                          (400, 290, (48, 104, 108))]:
        cv.ellipse(512, 300, rx, ry, shade)

    # ---- Monitor with the incriminating gibberish ----
    cv.rrect(64, 48, 960, 458, 34, BEZEL_EDGE)
    cv.rrect(72, 56, 952, 450, 28, BEZEL)
    cv.rrect(98, 82, 926, 408, 16, SCREEN)
    # Faint scanline bands on the glass.
    for i in range(6):
        cv.rect(98, 110 + i * 52, 926, 122 + i * 52, (176, 242, 204))
    # Addressed to the boss, naturally. The cat denies all of it.
    draw_text(cv, "TO: BOSS", 128, 94, 5, SCREEN_TEXT)
    draw_text(cv, "ASDFJKL;", 128, 138, 9, SCREEN_TEXT)
    draw_text(cv, "QWERTYUIOP!!", 128, 222, 8, SCREEN_TEXT)
    draw_text(cv, "ZXCV", 706, 206, 7, SCREEN_TEXT)
    draw_text(cv, "BNM!!", 706, 272, 7, SCREEN_TEXT)
    cv.rect(852, 356, 914, 370, SCREEN_TEXT)  # blinking cursor block

    # The message already went out. A red stamp says so.
    cv.rrect(688, 84, 916, 168, 12, WHITE)
    cv.rrect(696, 92, 908, 160, 9, (255, 232, 232))
    draw_text_centered(cv, "SENT!", 802, 106, 7, RED)

    # ---- Tail curling up on the right, striped ----
    tail_pts = []
    for i in range(41):
        t = i / 40
        x = 742 + 215 * math.sin(t * 2.4)
        y = 940 - 300 * t
        tail_pts.append((x, y))
    for x, y in tail_pts:
        cv.circle(x, y, 40, INK)
    for i, (x, y) in enumerate(tail_pts):
        cv.circle(x, y, 33, ORANGE_DARK if (i // 6) % 2 else ORANGE)

    # ---- Body sitting squarely on the keyboard ----
    cv.ellipse(512, 782, 272, 238, INK)
    cv.ellipse(512, 778, 262, 228, ORANGE)
    cv.ellipse(512, 826, 158, 152, CREAM)

    # ---- Ears ----
    for sign in (-1, 1):
        base_x = 512 + sign * 205
        tip_x = 512 + sign * 168
        inner_x = 512 + sign * 52
        cv.poly([(base_x - sign * 18, 392), (tip_x, 148),
                 (inner_x, 268)], INK)
        cv.poly([(base_x - sign * 26, 380), (tip_x, 168),
                 (inner_x + sign * 6, 272)], ORANGE)
        cv.poly([(base_x - sign * 52, 352), (tip_x + sign * 4, 212),
                 (inner_x + sign * 34, 282)], PINK)

    # ---- Head: huge, front and centre, caught mid-crime ----
    cv.ellipse(512, 478, 252, 222, INK)
    cv.ellipse(512, 474, 242, 212, ORANGE)
    # Forehead stripes.
    for dx, tilt in [(-72, -14), (0, 0), (72, 14)]:
        cv.capsule(512 + dx, 282, 512 + dx + tilt, 348, 13, ORANGE_DEEP)
    # Cheek stripes.
    for sign in (-1, 1):
        cv.capsule(512 + sign * 196, 500, 512 + sign * 238, 486, 10,
                   ORANGE_DEEP)
        cv.capsule(512 + sign * 192, 548, 512 + sign * 232, 548, 10,
                   ORANGE_DEEP)

    # Muzzle.
    cv.ellipse(512, 576, 152, 96, CREAM)
    cv.ellipse(448, 586, 78, 62, CREAM)
    cv.ellipse(576, 586, 78, 62, CREAM)

    # Enormous innocent eyes, pupils slid up and away from the evidence.
    for sign in (-1, 1):
        ex = 512 + sign * 96
        cv.ellipse(ex, 462, 66, 82, INK)
        cv.ellipse(ex, 460, 59, 75, WHITE)
        cv.circle(ex - 20, 430, 31, INK)
        cv.circle(ex - 30, 418, 11, WHITE)
        cv.circle(ex - 8, 446, 5, WHITE)
        # Raised, pleading brows.
        cv.arc(ex, 372, 52, 30, math.pi * 1.12, math.pi * 1.88, 13, INK)

    # Blush of the falsely accused.
    cv.ellipse(330, 556, 42, 24, PINK_SOFT)
    cv.ellipse(694, 556, 42, 24, PINK_SOFT)

    # Nose and a tiny wobbling denial of a mouth, one fang showing.
    cv.poly([(484, 540), (540, 540), (512, 572)], INK)
    cv.poly([(490, 544), (534, 544), (512, 568)], PINK)
    cv.arc(484, 574, 28, 22, 0.15 * math.pi, 0.95 * math.pi, 9, INK)
    cv.arc(540, 574, 28, 22, 0.05 * math.pi, 0.85 * math.pi, 9, INK)
    cv.poly([(548, 592), (566, 592), (557, 620)], WHITE)
    cv.poly([(548, 592), (566, 592), (557, 620)], WHITE)

    # Whiskers, all of them pointing away from the keyboard.
    for sign in (-1, 1):
        for dy, lift in [(-16, -26), (8, -4), (32, 20)]:
            cv.capsule(512 + sign * 118, 566 + dy,
                       512 + sign * 262, 566 + dy + lift, 5, CREAM)

    # The halo, knocked crooked by the whole affair.
    cv.arc(512, 196, 138, 38, 0, 2 * math.pi, 26, GOLD_DARK, tilt=-0.16)
    cv.arc(512, 192, 138, 38, 0, 2 * math.pi, 17, GOLD, tilt=-0.16)

    # Sweat: the only honest witness.
    sweat_drop(cv, 238, 352, 26)
    sweat_drop(cv, 792, 330, 30)
    sweat_drop(cv, 830, 430, 20)

    # ---- Raised paw: the universal sign for "wasn't me" ----
    cv.capsule(348, 716, 222, 540, 66, INK)
    cv.capsule(348, 716, 222, 540, 57, ORANGE)
    cv.ellipse(208, 492, 76, 92, INK)
    cv.ellipse(208, 490, 68, 84, ORANGE)
    for dx, dy in [(-44, -52), (-15, -68), (15, -68), (44, -52)]:
        cv.ellipse(208 + dx, 490 + dy, 15, 20, PINK)
    cv.ellipse(208, 508, 30, 24, PINK)

    # ---- Keyboard in chunky perspective ----
    cv.poly([(52, 1024), (128, 812), (896, 812), (972, 1024)], BOARD_EDGE)
    cv.poly([(64, 1024), (138, 824), (886, 824), (960, 1024)], BOARD)
    rows = [
        (836, 874, "QWERTYUIOP"),
        (880, 922, "ASDFGHJKL"),
        (928, 966, "ZXCVBNM"),
    ]
    for top, bottom, letters in rows:
        t = (top - 824) / 200
        left = 138 - 74 * t + 18
        right = 886 + 74 * t - 18
        count = len(letters) + 2
        step = (right - left) / count
        for i in range(count):
            kx0 = left + i * step + 4
            kx1 = left + (i + 1) * step - 4
            cv.rrect(kx0, top + 5, kx1, bottom, 8, KEY_SHADE)
            cv.rrect(kx0, top, kx1, bottom - 5, 8, KEY)
            if 1 <= i <= len(letters):
                draw_text_centered(cv, letters[i - 1], (kx0 + kx1) / 2,
                                   top + 8, 3, INK, bold=False)
    # Spacebar, already dented by the sitter.
    cv.rrect(330, 978, 694, 1018, 10, KEY_SHADE)
    cv.rrect(330, 972, 694, 1012, 10, KEY)

    # Haunches planted on the keys either side.
    for sign in (-1, 1):
        hx = 512 + sign * 218
        cv.ellipse(hx, 896, 104, 78, INK)
        cv.ellipse(hx, 892, 95, 70, ORANGE)
        cv.ellipse(hx + sign * 14, 940, 66, 36, INK)
        cv.ellipse(hx + sign * 14, 936, 58, 30, CREAM)
        for toe in (-32, 0, 32):
            cv.capsule(hx + sign * 14 + toe, 918,
                       hx + sign * 14 + toe, 938, 4, INK)

    # ENTER, in alarm red, wide enough to read beside the guilty paw.
    cv.rrect(688, 926, 902, 974, 10, (150, 26, 26))
    cv.rrect(688, 920, 902, 968, 10, RED)
    draw_text(cv, "ENTER", 692, 934, 3, WHITE)

    # Impact starburst where the paw lands.
    for ang in (0.2, 0.9, 1.6, 2.4, 3.4, 4.2, 5.2):
        cv.capsule(838 + 62 * math.cos(ang), 922 + 44 * math.sin(ang),
                   838 + 96 * math.cos(ang), 922 + 68 * math.sin(ang),
                   7, GOLD)

    # ---- The other paw, still on ENTER, denying everything ----
    cv.capsule(676, 726, 812, 880, 64, INK)
    cv.capsule(676, 726, 812, 880, 55, ORANGE)
    cv.ellipse(850, 916, 76, 58, INK)
    cv.ellipse(850, 912, 68, 50, ORANGE)
    for dx in (-38, -13, 13, 38):
        cv.capsule(850 + dx, 944, 850 + dx, 964, 5, INK)

    # Keys launched by the landing, still airborne.
    flying_key(cv, 150, 742, 34, -0.4, "!", KEY)
    flying_key(cv, 852, 700, 34, 0.45, "?", KEY)
    flying_key(cv, 796, 606, 30, 0.25, "Z", KEY)
    for x0, y0, x1, y1 in [(104, 800, 128, 772), (930, 776, 906, 748),
                           (852, 664, 832, 642)]:
        cv.capsule(x0, y0, x1, y1, 6, GOLD)

    # ---- Speech bubble: the entire defence ----
    cv.poly([(252, 376), (348, 540), (186, 398)], INK)
    cv.poly([(246, 372), (338, 528), (186, 390)], WHITE)
    cv.rrect(14, 236, 310, 404, 44, INK)
    cv.rrect(22, 244, 302, 396, 38, WHITE)
    draw_text_centered(cv, "WHO,", 162, 266, 9, INK)
    draw_text_centered(cv, "ME?", 162, 336, 9, INK)

    return cv


def write_png(path, rows, width, height):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height,
                                        8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out_dir = "/output" if os.path.isdir("/output") else "."
    path = os.path.join(out_dir, "entry.png")
    canvas = paint()
    size = write_png(path, canvas.downsample(), SIZE, SIZE)
    print(f"wrote {path}: {SIZE}x{SIZE}, {size} bytes")


if __name__ == "__main__":
    main()
