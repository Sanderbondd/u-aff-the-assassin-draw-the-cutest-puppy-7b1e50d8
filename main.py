#!/usr/bin/env python3
"""Draw the Cutest Puppy — a pure-stdlib program that draws one cute
puppy and writes it to /output/entry.png (or MAKEFUN_OUTPUT_DIR/entry.png).

No third-party packages, no network, no files read: every pixel is drawn
with code (gradients, ellipses, polygons, arcs) at 2x supersampling and
downsampled for smooth edges.
"""

import math
import os
import struct
import sys
import zlib

SS = 2            # supersampling factor
W = 1024          # logical width
H = 1024          # logical height
CW = W * SS       # canvas width in pixels
CH = H * SS       # canvas height in pixels


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self):
        self.buf = bytearray(CW * CH * 3)

    def _idx(self, x, y):
        return (y * CW + x) * 3

    def set_px(self, x, y, rgb, alpha=1.0):
        if x < 0 or y < 0 or x >= CW or y >= CH:
            return
        i = self._idx(x, y)
        if alpha >= 0.999:
            self.buf[i] = rgb[0]
            self.buf[i + 1] = rgb[1]
            self.buf[i + 2] = rgb[2]
        else:
            a = alpha
            self.buf[i] = int(rgb[0] * a + self.buf[i] * (1 - a))
            self.buf[i + 1] = int(rgb[1] * a + self.buf[i + 1] * (1 - a))
            self.buf[i + 2] = int(rgb[2] * a + self.buf[i + 2] * (1 - a))

    def hline(self, x0, x1, y, rgb, alpha=1.0):
        if y < 0 or y >= CH:
            return
        x0 = max(0, int(x0))
        x1 = min(CW - 1, int(x1))
        if x1 < x0:
            return
        i = self._idx(x0, y)
        if alpha >= 0.999:
            for x in range(x0, x1 + 1):
                self.buf[i] = rgb[0]
                self.buf[i + 1] = rgb[1]
                self.buf[i + 2] = rgb[2]
                i += 3
        else:
            a = alpha
            for x in range(x0, x1 + 1):
                self.buf[i] = int(rgb[0] * a + self.buf[i] * (1 - a))
                self.buf[i + 1] = int(rgb[1] * a + self.buf[i + 1] * (1 - a))
                self.buf[i + 2] = int(rgb[2] * a + self.buf[i + 2] * (1 - a))
                i += 3

    def ellipse(self, cx, cy, rx, ry, rgb, alpha=1.0):
        """Filled axis-aligned ellipse, logical coordinates."""
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0 = max(0, int(cy - ry))
        y1 = min(CH - 1, int(cy + ry))
        for y in range(y0, y1 + 1):
            t = (y + 0.5 - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self.hline(cx - dx, cx + dx, y, rgb, alpha)

    def disc(self, cx, cy, r, rgb, alpha=1.0):
        self.ellipse(cx, cy, r, r, rgb, alpha)

    def polygon(self, pts, rgb, alpha=1.0):
        """Filled polygon, logical coordinates (list of (x, y))."""
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        y0 = max(0, int(min(ys)))
        y1 = min(CH - 1, int(max(ys)))
        n = len(pts)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= yc < y2p) or (y2p <= yc < y1p):
                    t = (yc - y1p) / (y2p - y1p)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.hline(xs[k], xs[k + 1], y, rgb, alpha)

    def rotated_ellipse(self, cx, cy, rx, ry, angle_deg, rgb, alpha=1.0):
        a = math.radians(angle_deg)
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        for k in range(72):
            t = 2 * math.pi * k / 72
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
        self.polygon(pts, rgb, alpha)

    def thick_line(self, x0, y0, x1, y1, width, rgb, alpha=1.0):
        """Line with round caps, drawn as a chain of discs."""
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist * SS / max(1.0, width * SS * 0.4)))
        for k in range(steps + 1):
            t = k / steps
            self.disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                      width / 2.0, rgb, alpha)

    def arc(self, cx, cy, r, a0, a1, width, rgb, alpha=1.0):
        """Arc (degrees) drawn as a chain of discs."""
        steps = max(4, int(abs(a1 - a0) / 3))
        prev = None
        for k in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * k / steps)
            p = (cx + r * math.cos(a), cy + r * math.sin(a))
            if prev is not None:
                self.thick_line(prev[0], prev[1], p[0], p[1], width, rgb, alpha)
            prev = p

    def rounded_rect(self, x0, y0, x1, y1, r, rgb, alpha=1.0):
        self.polygon([(x0 + r, y0), (x1 - r, y0), (x1, y0 + r), (x1, y1 - r),
                      (x1 - r, y1), (x0 + r, y1), (x0, y1 - r), (x0, y0 + r)],
                     rgb, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.disc(cx, cy, r, rgb, alpha)

    def vgrad(self, top, bottom):
        for y in range(CH):
            t = y / (CH - 1)
            rgb = tuple(int(top[c] + (bottom[c] - top[c]) * t) for c in range(3))
            i = y * CW * 3
            for x in range(CW):
                self.buf[i] = rgb[0]
                self.buf[i + 1] = rgb[1]
                self.buf[i + 2] = rgb[2]
                i += 3

    def downsample_png(self):
        """Box-average the 2x canvas to 1024x1024 and encode as PNG."""
        out = bytearray()
        src = self.buf
        for y in range(H):
            row = bytearray()
            row.append(0)  # filter: none
            sy = y * SS * CW * 3
            for x in range(W):
                sx = (x * SS) * 3
                r = g = b = 0
                for dy in range(SS):
                    base = sy + dy * CW * 3 + sx
                    for dx in range(SS):
                        o = base + dx * 3
                        r += src[o]
                        g += src[o + 1]
                        b += src[o + 2]
                n = SS * SS
                row.append(r // n)
                row.append(g // n)
                row.append(b // n)
            out += row

        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            c += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
            return c

        ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
        png = b"\x89PNG\r\n\x1a\n"
        png += chunk(b"IHDR", ihdr)
        png += chunk(b"IDAT", zlib.compress(bytes(out), 6))
        png += chunk(b"IEND", b"")
        return png


# ---------------------------------------------------------------- palette
CREAM_TOP = (255, 246, 232)
CREAM_BOT = (255, 222, 175)
GLOW = (255, 236, 200)
RUG = (242, 192, 148)
RUG_RIM = (224, 161, 115)
SHADOW = (120, 70, 30)
GOLD = (233, 169, 75)
GOLD_DARK = (201, 133, 47)
GOLD_LIGHT = (245, 196, 110)
EAR = (154, 95, 40)
EAR_DARK = (126, 74, 28)
CREAM_FUR = (255, 241, 214)
DARK = (58, 36, 21)
NOSE = (43, 27, 18)
PINK = (242, 139, 168)
BLUSH = (245, 163, 163)
RED = (228, 87, 46)
WHITE = (255, 255, 255)


def draw_background(cv):
    cv.vgrad(CREAM_TOP, CREAM_BOT)
    # soft warm glow behind the puppy
    for r, a in ((430, 0.35), (360, 0.30), (290, 0.30)):
        cv.ellipse(512, 470, r, r, GLOW, a)
    # faint polka dots
    for (x, y, r) in ((120, 180, 26), (900, 150, 30), (120, 700, 22),
                      (905, 640, 26), (240, 90, 18), (770, 90, 20),
                      (60, 420, 16), (965, 400, 18)):
        cv.disc(x, y, r, (255, 255, 255), 0.28)


def draw_rug_and_shadow(cv):
    cv.ellipse(512, 905, 420, 105, RUG_RIM, 1.0)
    cv.ellipse(512, 900, 400, 96, RUG, 1.0)
    cv.ellipse(512, 952, 300, 38, SHADOW, 0.14)


def draw_tail(cv):
    # one smooth wagging curve (quadratic Bezier, densely sampled discs
    # so the edge is smooth), tapering slightly toward the tip
    p0, p1, p2 = (688, 838), (800, 800), (806, 672)
    n = 90
    for k in range(n + 1):
        t = k / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        cv.disc(x, y, 24 - 6 * t, GOLD)


def draw_body(cv):
    cv.ellipse(512, 790, 218, 195, GOLD)
    # belly shading
    cv.ellipse(512, 830, 185, 150, GOLD_DARK, 0.25)
    # cream chest
    cv.ellipse(512, 805, 128, 128, CREAM_FUR)
    # front paws
    cv.ellipse(428, 912, 64, 44, GOLD)
    cv.ellipse(596, 912, 64, 44, GOLD)
    cv.ellipse(428, 918, 60, 34, CREAM_FUR)
    cv.ellipse(596, 918, 60, 34, CREAM_FUR)
    # toe lines
    for cx in (428, 596):
        cv.thick_line(cx - 18, 905, cx - 18, 932, 4, GOLD_DARK, 0.8)
        cv.thick_line(cx + 18, 905, cx + 18, 932, 4, GOLD_DARK, 0.8)


def draw_head(cv):
    # floppy ears first so the head tucks over their tops
    cv.rotated_ellipse(322, 430, 80, 168, 24, EAR)
    cv.rotated_ellipse(702, 430, 80, 168, -24, EAR)
    cv.rotated_ellipse(330, 440, 56, 128, 24, EAR_DARK, 0.55)
    cv.rotated_ellipse(694, 440, 56, 128, -24, EAR_DARK, 0.55)
    # big round head
    cv.disc(512, 415, 208, GOLD)
    cv.disc(512, 415, 208, GOLD_LIGHT, 0.18)
    # forehead tuft
    cv.polygon([(470, 222), (492, 178), (505, 222)], GOLD_DARK)
    cv.polygon([(505, 222), (528, 172), (540, 222)], GOLD)
    cv.polygon([(540, 222), (560, 182), (572, 224)], GOLD_DARK)


def draw_face(cv):
    # blush cheeks
    cv.ellipse(352, 492, 44, 26, BLUSH, 0.55)
    cv.ellipse(672, 492, 44, 26, BLUSH, 0.55)
    # cream muzzle
    cv.ellipse(512, 512, 118, 78, CREAM_FUR)
    # big round eyes with sparkle
    for cx in (424, 600):
        cv.disc(cx, 384, 37, DARK)
        cv.disc(cx - 12, 372, 13, WHITE)
        cv.disc(cx + 12, 396, 6, WHITE)
    # happy eyebrow arcs
    cv.arc(424, 340, 46, 200, 340, 9, GOLD_DARK)
    cv.arc(600, 340, 46, 200, 340, 9, GOLD_DARK)
    # shiny nose
    cv.ellipse(512, 474, 44, 30, NOSE)
    cv.ellipse(500, 464, 13, 8, WHITE, 0.85)
    # smile: philtrum line + two curves
    cv.thick_line(512, 502, 512, 530, 6, DARK)
    cv.arc(478, 522, 36, 15, 165, 7, DARK)
    cv.arc(546, 522, 36, 15, 165, 7, DARK)
    # tongue peeking out
    cv.rounded_rect(478, 548, 546, 616, 30, PINK)
    cv.thick_line(512, 556, 512, 606, 5, (214, 96, 128), 0.9)


def draw_bandana(cv):
    # neck band (shallow arc hugging the neck, just below the head)
    cv.arc(512, 380, 240, 65, 115, 34, RED)
    # hanging triangle with white polka dots
    cv.polygon([(392, 622), (632, 622), (512, 748)], RED)
    for (x, y, r) in ((452, 648, 9), (572, 648, 9), (512, 660, 10),
                      (482, 692, 8), (542, 692, 8), (512, 716, 7)):
        cv.disc(x, y, r, WHITE, 0.95)
    # knot
    cv.disc(512, 632, 20, (196, 62, 30))


def draw_heart(cv, cx, cy, s, rgb, alpha=1.0):
    cv.disc(cx - s * 0.45, cy - s * 0.25, s * 0.5, rgb, alpha)
    cv.disc(cx + s * 0.45, cy - s * 0.25, s * 0.5, rgb, alpha)
    cv.polygon([(cx - s * 0.9, cy - s * 0.1), (cx + s * 0.9, cy - s * 0.1),
                (cx, cy + s)], rgb, alpha)


def draw_paw_print(cv, cx, cy, s, rgb, alpha=0.4):
    cv.ellipse(cx, cy + s * 0.55, s * 0.62, s * 0.5, rgb, alpha)
    for dx, dy in ((-0.62, -0.35), (-0.21, -0.62), (0.21, -0.62), (0.62, -0.35)):
        cv.ellipse(cx + dx * s, cy + dy * s, s * 0.22, s * 0.30, rgb, alpha)


def draw_props(cv):
    # red ball, lower left, with a white stripe across the middle
    cv.disc(208, 884, 56, (214, 69, 52))
    cv.ellipse(208, 884, 56, 13, WHITE, 0.9)
    cv.disc(190, 864, 12, WHITE, 0.8)
    # little bone, lower right
    cv.thick_line(790, 918, 880, 918, 26, CREAM_FUR)
    for (x, y) in ((786, 906), (786, 930), (884, 906), (884, 930)):
        cv.disc(x, y, 16, CREAM_FUR)
    # floating hearts above the puppy
    draw_heart(cv, 368, 128, 26, (244, 120, 140), 0.95)
    draw_heart(cv, 668, 104, 20, (244, 120, 140), 0.9)
    draw_heart(cv, 540, 76, 15, (240, 90, 120), 0.9)
    # faint paw prints in the corners
    draw_paw_print(cv, 96, 830, 34, (190, 140, 90), 0.35)
    draw_paw_print(cv, 928, 790, 30, (190, 140, 90), 0.35)
    draw_paw_print(cv, 880, 260, 26, (190, 140, 90), 0.3)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    cv = Canvas()
    draw_background(cv)
    draw_rug_and_shadow(cv)
    draw_tail(cv)
    draw_body(cv)
    draw_head(cv)
    draw_face(cv)
    draw_bandana(cv)
    draw_props(cv)
    png = cv.downsample_png()
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(png)
    print(f"wrote {path}: {len(png)} bytes, 1024x1024")
    return 0


if __name__ == "__main__":
    sys.exit(main())
