#!/usr/bin/env python3
"""Pudding Puppy - a portrait of a puppy, drawn by a program.

Draws one 1024x1024 PNG portrait of a puppy peeking over a knitted
blanket, a small butterfly resting on the bridge of its nose, and
writes it to /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png).

Standard library only: no image libraries, no network, no fonts on
disk. The picture is drawn on a supersampled canvas with plain vector
shapes (ellipses, smooth blobs, arcs) and the PNG file is encoded by
hand (zlib). Running the program twice writes byte-identical output.
"""

import hashlib
import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersampling factor
IW, IH = W * SS, H * SS     # internal canvas size


class Canvas:
    """RGB bytearray canvas; coordinates are in 1024-space."""

    def __init__(self):
        self.buf = bytearray(IW * IH * 3)

    def _run(self, y, x0, x1, rgb):
        if y < 0 or y >= IH or x1 <= x0:
            return
        x0 = max(0, x0)
        x1 = min(IW, x1)
        if x1 <= x0:
            return
        i = (y * IW + x0) * 3
        self.buf[i:i + (x1 - x0) * 3] = bytes(rgb) * (x1 - x0)

    def _blend(self, y, x0, x1, rgb, alpha):
        if y < 0 or y >= IH or x1 <= x0:
            return
        x0 = max(0, x0)
        x1 = min(IW, x1)
        buf = self.buf
        ia = 1.0 - alpha
        r, g, b = rgb
        for x in range(x0, x1):
            i = (y * IW + x) * 3
            buf[i] = int(r * alpha + buf[i] * ia)
            buf[i + 1] = int(g * alpha + buf[i + 1] * ia)
            buf[i + 2] = int(b * alpha + buf[i + 2] * ia)

    def vgrad(self, top, bottom):
        for y in range(IH):
            t = y / (IH - 1)
            rgb = tuple(int(top[i] + (bottom[i] - top[i]) * t)
                        for i in range(3))
            i = y * IW * 3
            self.buf[i:i + IW * 3] = bytes(rgb) * IW

    def poly(self, pts, rgb, alpha=None):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys)) + 1
        n = len(pts)
        for yy in range(max(0, y0), min(IH, y1)):
            xs = []
            for i in range(n):
                x0, yp0 = pts[i]
                x1, yp1 = pts[(i + 1) % n]
                if (yp0 <= yy < yp1) or (yp1 <= yy < yp0):
                    xs.append(x0 + (yy - yp0) / (yp1 - yp0) * (x1 - x0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                if alpha is None:
                    self._run(yy, int(xs[i]), int(xs[i + 1]), rgb)
                else:
                    self._blend(yy, int(xs[i]), int(xs[i + 1]), rgb, alpha)

    def ellipse(self, cx, cy, rx, ry, rgb, ang=0, alpha=None):
        ca = math.cos(math.radians(ang))
        sa = math.sin(math.radians(ang))
        pts = []
        for i in range(72):
            t = 2 * math.pi * i / 72
            x, y = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
        self.poly(pts, rgb, alpha)

    def disc(self, cx, cy, r, rgb, alpha=None):
        self.ellipse(cx, cy, r, r, rgb, 0, alpha)

    def blob(self, pts, rgb, alpha=None, closed=True):
        """Smooth shape through pts (Catmull-Rom spline)."""
        p, n, out = pts, len(pts), []
        for i in (range(n) if closed else range(n - 1)):
            p0 = p[(i - 1) % n] if closed else p[max(0, i - 1)]
            p1 = p[i]
            p2 = p[(i + 1) % n] if closed else p[min(n - 1, i + 1)]
            p3 = p[(i + 2) % n] if closed else p[min(n - 1, i + 2)]
            for j in range(14):
                t = j / 14
                t2, t3 = t * t, t * t * t
                out.append(tuple(
                    0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t
                           + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                           + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                    for k in range(2)))
        if closed:
            self.poly(out, rgb, alpha)
        return out

    def line(self, x0, y0, x1, y1, rgb, w=3, alpha=None):
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy) or 1
        nx, ny = -dy / length * w / 2, dx / length * w / 2
        self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                   (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], rgb, alpha)
        self.disc(x0, y0, w / 2, rgb, alpha)
        self.disc(x1, y1, w / 2, rgb, alpha)

    def curve(self, pts, rgb, w=3, alpha=None):
        out = self.blob(pts, rgb, alpha, closed=False)
        for i in range(len(out) - 1):
            self.line(out[i][0], out[i][1], out[i + 1][0], out[i + 1][1],
                      rgb, w, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, rgb, w=3, alpha=None, ang=0):
        ca = math.cos(math.radians(ang))
        sa = math.sin(math.radians(ang))
        prev = None
        steps = max(4, int(abs(a1 - a0) / 3))
        for i in range(steps + 1):
            t = math.radians(a0 + (a1 - a0) * i / steps)
            x, y = rx * math.cos(t), ry * math.sin(t)
            p = (cx + x * ca - y * sa, cy + x * sa + y * ca)
            if prev is not None:
                self.line(prev[0], prev[1], p[0], p[1], rgb, w, alpha)
            prev = p

    def downsample(self):
        out = bytearray(W * H * 3)
        buf = self.buf
        for oy in range(H):
            for ox in range(W):
                i0 = ((oy * SS) * IW + ox * SS) * 3
                o = (oy * W + ox) * 3
                for k in range(3):
                    out[o + k] = (buf[i0 + k] + buf[i0 + 3 + k]
                                  + buf[i0 + IW * 3 + k]
                                  + buf[i0 + IW * 3 + 3 + k] + 2) // 4
        return bytes(out)


def save_png(cv, path):
    px = cv.downsample()
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += px[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)
    return png


# --------------------------------------------------------------------------
# Palette
# --------------------------------------------------------------------------
FUR = (244, 196, 138)
FUR_L = (252, 228, 190)
CREAM = (255, 243, 220)
FUR_D = (222, 164, 96)
EAR = (201, 128, 62)
EAR_D = (178, 104, 48)
PINK = (248, 168, 168)
PINK_D = (238, 130, 145)
BROWN = (74, 44, 26)
EYE_D = (43, 26, 18)
AMBER = (150, 88, 36)
BLUSH = (250, 170, 150)
TEAL = (92, 176, 166)
TEAL_D = (60, 140, 132)
TEAL_L = (152, 216, 205)


class Rnd:
    """Tiny deterministic generator, so every run draws the same fur."""

    def __init__(self, seed):
        self.s = seed

    def f(self):
        self.s = (self.s * 1103515245 + 12345) & 0x7FFFFFFF
        return self.s / 0x7FFFFFFF


def fur_strokes(cv, cx, cy, rx, ry, n, col, seed, ang0, ang1,
                length=24, w=5, alpha=0.35):
    r = Rnd(seed)
    for _ in range(n):
        t = math.radians(ang0 + (ang1 - ang0) * r.f())
        rr = 0.74 + 0.24 * r.f()
        x, y = cx + rx * rr * math.cos(t), cy + ry * rr * math.sin(t)
        d = length * (0.6 + r.f() * 0.7)
        cv.line(x, y, x + math.cos(t) * d, y + math.sin(t) * d,
                col, w, alpha=alpha)


def background(cv):
    cv.vgrad((255, 241, 216), (255, 203, 166))
    r = Rnd(7)
    for i in range(26):
        x, y = r.f() * 1024, r.f() * 740
        col = [(255, 255, 255), (255, 214, 160),
               (255, 190, 190), (190, 235, 225)][i % 4]
        cv.disc(x, y, 14 + r.f() * 52, col, alpha=0.15)
    # soft halo behind the head, in faint layers so no hard edge shows
    cv.ellipse(512, 450, 455, 420, (255, 255, 255), alpha=0.16)
    for (x, y, s) in [(118, 148, 14), (902, 118, 18), (846, 306, 12),
                      (88, 428, 11), (952, 528, 13), (186, 78, 10),
                      (760, 92, 9)]:
        cv.poly([(x, y - s), (x + s * 0.28, y - s * 0.28), (x + s, y),
                 (x + s * 0.28, y + s * 0.28), (x, y + s),
                 (x - s * 0.28, y + s * 0.28), (x - s, y),
                 (x - s * 0.28, y - s * 0.28)], (255, 255, 255), alpha=0.75)


def eye(cv, cx, cy, rx, ry, lookx, looky, tilt):
    cv.ellipse(cx, cy, rx + 7, ry + 7, (255, 250, 240), ang=tilt)
    cv.ellipse(cx, cy, rx, ry, AMBER, ang=tilt)
    cv.ellipse(cx + lookx, cy + looky, rx * 0.78, ry * 0.82,
               (98, 56, 27), ang=tilt)
    cv.ellipse(cx + lookx, cy + looky, rx * 0.52, ry * 0.58,
               EYE_D, ang=tilt)
    cv.disc(cx + lookx - rx * 0.30, cy + looky - ry * 0.36,
            rx * 0.30, (255, 255, 255))
    cv.disc(cx + lookx + rx * 0.34, cy + looky + ry * 0.30,
            rx * 0.15, (255, 244, 220))
    cv.disc(cx + lookx + rx * 0.10, cy + looky - ry * 0.62,
            rx * 0.10, (255, 255, 255), alpha=0.9)
    cv.arc(cx, cy, rx + 6, ry + 6, 182, 358, BROWN, 9, ang=tilt)
    cv.arc(cx, cy + 4, rx + 2, ry + 2, 25, 155, (160, 100, 55), 4,
           alpha=0.5, ang=tilt)


def butterfly(cv, cx, cy, s=1.0):
    blue, violet = (116, 194, 234), (170, 142, 238)
    cv.ellipse(cx - 38 * s, cy - 28 * s, 42 * s, 28 * s, blue, ang=-32)
    cv.ellipse(cx + 38 * s, cy - 28 * s, 42 * s, 28 * s, blue, ang=32)
    cv.ellipse(cx - 31 * s, cy + 19 * s, 33 * s, 22 * s, violet, ang=28)
    cv.ellipse(cx + 31 * s, cy + 19 * s, 33 * s, 22 * s, violet, ang=-28)
    for dx, dy in [(-45, -35), (45, -35), (-33, 17), (33, 17)]:
        cv.disc(cx + dx * s, cy + dy * s, 7.5 * s,
                (255, 255, 255), alpha=0.85)
    cv.ellipse(cx, cy, 9 * s, 36 * s, (70, 60, 90))
    cv.disc(cx, cy - 38 * s, 11 * s, (70, 60, 90))
    cv.curve([(cx - 4 * s, cy - 46 * s), (cx - 24 * s, cy - 70 * s),
              (cx - 39 * s, cy - 65 * s)], (70, 60, 90), 4 * s)
    cv.curve([(cx + 4 * s, cy - 46 * s), (cx + 24 * s, cy - 70 * s),
              (cx + 39 * s, cy - 65 * s)], (70, 60, 90), 4 * s)
    cv.disc(cx - 40 * s, cy - 65 * s, 6 * s, PINK_D)
    cv.disc(cx + 40 * s, cy - 65 * s, 6 * s, PINK_D)


def head(cv, cx, cy, s):
    # left ear: long and floppy
    cv.blob([(cx - 205 * s, cy - 160 * s), (cx - 322 * s, cy - 70 * s),
             (cx - 348 * s, cy + 140 * s), (cx - 292 * s, cy + 302 * s),
             (cx - 188 * s, cy + 306 * s), (cx - 148 * s, cy + 90 * s),
             (cx - 160 * s, cy - 95 * s)], EAR)
    cv.blob([(cx - 222 * s, cy - 88 * s), (cx - 300 * s, cy + 12 * s),
             (cx - 298 * s, cy + 192 * s), (cx - 242 * s, cy + 272 * s),
             (cx - 196 * s, cy + 180 * s), (cx - 190 * s, cy + 0 * s)],
            EAR_D, alpha=0.5)
    fur_strokes(cv, cx - 256 * s, cy + 82 * s, 68 * s, 188 * s, 20,
                EAR_D, 11, 95, 265, 20 * s, 6 * s, 0.18)
    fur_strokes(cv, cx - 256 * s, cy + 82 * s, 74 * s, 198 * s, 14,
                (234, 172, 108), 12, 95, 265, 18 * s, 5 * s, 0.18)
    # right ear: flipped over, pink inner side showing
    cv.blob([(cx + 168 * s, cy - 185 * s), (cx + 282 * s, cy - 292 * s),
             (cx + 392 * s, cy - 268 * s), (cx + 398 * s, cy - 128 * s),
             (cx + 318 * s, cy - 38 * s), (cx + 208 * s, cy - 52 * s)], EAR)
    cv.blob([(cx + 218 * s, cy - 172 * s), (cx + 298 * s, cy - 254 * s),
             (cx + 362 * s, cy - 238 * s), (cx + 360 * s, cy - 130 * s),
             (cx + 296 * s, cy - 72 * s), (cx + 228 * s, cy - 92 * s)], PINK)
    cv.blob([(cx + 252 * s, cy - 158 * s), (cx + 304 * s, cy - 216 * s),
             (cx + 336 * s, cy - 202 * s), (cx + 330 * s, cy - 136 * s),
             (cx + 288 * s, cy - 104 * s)], (252, 198, 198))
    # head, with soft cheek fluff
    cv.blob([(cx, cy - 288 * s), (cx + 152 * s, cy - 258 * s),
             (cx + 246 * s, cy - 152 * s), (cx + 264 * s, cy - 12 * s),
             (cx + 282 * s, cy + 66 * s), (cx + 240 * s, cy + 92 * s),
             (cx + 260 * s, cy + 172 * s), (cx + 182 * s, cy + 254 * s),
             (cx + 72 * s, cy + 300 * s), (cx - 72 * s, cy + 300 * s),
             (cx - 182 * s, cy + 254 * s), (cx - 260 * s, cy + 172 * s),
             (cx - 240 * s, cy + 92 * s), (cx - 282 * s, cy + 66 * s),
             (cx - 264 * s, cy - 12 * s), (cx - 246 * s, cy - 152 * s),
             (cx - 152 * s, cy - 258 * s)], FUR)
    cv.ellipse(cx, cy - 188 * s, 150 * s, 104 * s, FUR_L, alpha=0.6)
    # soft tuft on top
    cv.blob([(cx - 84 * s, cy - 252 * s), (cx - 58 * s, cy - 306 * s),
             (cx - 8 * s, cy - 278 * s), (cx + 34 * s, cy - 312 * s),
             (cx + 78 * s, cy - 276 * s), (cx + 108 * s, cy - 244 * s),
             (cx + 30 * s, cy - 228 * s), (cx - 40 * s, cy - 234 * s)], FUR)
    cv.arc(cx + 8 * s, cy - 272 * s, 34 * s, 20 * s, 190, 340,
           FUR_D, 6 * s, alpha=0.35)
    fur_strokes(cv, cx, cy - 46 * s, 248 * s, 252 * s, 22,
                FUR_D, 21, 185, 355, 16 * s, 5 * s, 0.14)
    # pale brow spots
    cv.ellipse(cx - 130 * s, cy - 130 * s, 54 * s, 27 * s,
               (250, 222, 178), ang=-12, alpha=0.9)
    cv.ellipse(cx + 130 * s, cy - 130 * s, 54 * s, 27 * s,
               (250, 222, 178), ang=12, alpha=0.9)
    # muzzle
    cv.blob([(cx, cy + 56 * s), (cx + 120 * s, cy + 78 * s),
             (cx + 154 * s, cy + 152 * s), (cx + 106 * s, cy + 240 * s),
             (cx, cy + 264 * s), (cx - 106 * s, cy + 240 * s),
             (cx - 154 * s, cy + 152 * s), (cx - 120 * s, cy + 78 * s)],
            CREAM)
    cv.ellipse(cx - 88 * s, cy + 152 * s, 62 * s, 58 * s,
               (255, 250, 235), alpha=0.8)
    cv.ellipse(cx + 88 * s, cy + 152 * s, 62 * s, 58 * s,
               (255, 250, 235), alpha=0.8)
    # blush
    cv.ellipse(cx - 206 * s, cy + 106 * s, 58 * s, 34 * s,
               BLUSH, ang=-10, alpha=0.5)
    cv.ellipse(cx + 206 * s, cy + 106 * s, 58 * s, 34 * s,
               BLUSH, ang=10, alpha=0.5)
    for dx in (-229, -206, -183, 183, 206, 229):
        cv.line(cx + (dx - 12) * s, cy + 99 * s,
                cx + (dx + 12) * s, cy + 117 * s,
                PINK_D, 5 * s, alpha=0.4)
    # big eyes, glancing in and up at the butterfly
    eye(cv, cx - 130 * s, cy - 38 * s, 60 * s, 74 * s,
        13 * s, -11 * s, tilt=-6)
    eye(cv, cx + 130 * s, cy - 38 * s, 60 * s, 74 * s,
        -13 * s, -11 * s, tilt=6)
    # nose
    cv.blob([(cx - 59 * s, cy + 94 * s), (cx + 59 * s, cy + 94 * s),
             (cx + 43 * s, cy + 150 * s), (cx, cy + 174 * s),
             (cx - 43 * s, cy + 150 * s)], (88, 52, 40))
    cv.ellipse(cx - 21 * s, cy + 114 * s, 22 * s, 11 * s,
               (255, 235, 225), ang=-18, alpha=0.85)
    cv.disc(cx + 25 * s, cy + 130 * s, 7 * s, (255, 255, 255), alpha=0.7)
    # mouth, and a tongue blep
    cv.arc(cx - 35 * s, cy + 170 * s, 37 * s, 31 * s, 10, 170, BROWN, 7 * s)
    cv.arc(cx + 35 * s, cy + 170 * s, 37 * s, 31 * s, 10, 170, BROWN, 7 * s)
    cv.blob([(cx + 18 * s, cy + 194 * s), (cx + 80 * s, cy + 198 * s),
             (cx + 84 * s, cy + 260 * s), (cx + 53 * s, cy + 294 * s),
             (cx + 24 * s, cy + 264 * s), (cx + 16 * s, cy + 224 * s)],
            (248, 150, 165))
    cv.line(cx + 51 * s, cy + 214 * s, cx + 51 * s, cy + 270 * s,
            PINK_D, 5 * s, alpha=0.65)
    cv.ellipse(cx + 39 * s, cy + 224 * s, 10 * s, 20 * s,
               (255, 202, 208), ang=8, alpha=0.8)
    for dx, dy in [(-96, 152), (-73, 170), (-113, 177),
                   (96, 152), (73, 170), (113, 177)]:
        cv.disc(cx + dx * s, cy + dy * s, 4.5 * s,
                (196, 140, 90), alpha=0.65)


def paw(cv, cx, cy, s, ang):
    cv.ellipse(cx + 6, cy + 12, 90 * s, 106 * s, TEAL_D, ang=ang, alpha=0.35)
    cv.ellipse(cx, cy, 88 * s, 106 * s, FUR_L, ang=ang)
    cv.ellipse(cx, cy - 18 * s, 72 * s, 84 * s, CREAM, ang=ang)
    cv.ellipse(cx, cy + 36 * s, 35 * s, 28 * s, PINK, ang=ang)
    for dx, dy in [(-49, -12), (-17, -31), (17, -31), (49, -12)]:
        cv.ellipse(cx + dx * s, cy + dy * s, 15 * s, 19 * s,
                   PINK, ang=dx * 0.4)
    fur_strokes(cv, cx, cy, 80 * s, 97 * s, 10, FUR_D, 31,
                0, 360, 13 * s, 4 * s, 0.15)


def blanket(cv):
    cv.blob([(-20, 806), (180, 766), (380, 796), (560, 768),
             (760, 798), (1044, 770), (1044, 1044), (-20, 1044)], TEAL)
    # folded-over top band
    cv.blob([(-20, 806), (180, 766), (380, 796), (560, 768),
             (760, 798), (1044, 770), (1044, 838), (760, 864),
             (520, 836), (260, 866), (-20, 870)], TEAL_L)
    cv.blob([(-20, 852), (260, 848), (520, 820), (760, 848),
             (1044, 822), (1044, 852), (760, 878), (520, 850),
             (260, 880), (-20, 884)], TEAL_D, alpha=0.18)
    # stitching along the fold
    for x in range(28, 1010, 46):
        y = 818 + 14 * math.sin(x / 150.0)
        cv.line(x, y, x + 22, y + 2, (255, 255, 255), 5, alpha=0.7)
    # knitted chevrons
    for row, y in enumerate([922, 976, 1030]):
        for x in range(36, 1000, 92):
            cv.arc(x + (46 if row % 2 else 0), y, 34, 22, 15, 165,
                   TEAL_D, 6, alpha=0.5)
    # a small stitched heart patch
    hx, hy, hs = 512, 948, 34
    cv.blob([(hx, hy + hs), (hx - hs * 1.15, hy - hs * 0.1),
             (hx - hs * 0.5, hy - hs * 0.95), (hx, hy - hs * 0.3),
             (hx + hs * 0.5, hy - hs * 0.95),
             (hx + hs * 1.15, hy - hs * 0.1)], (248, 170, 178))
    cv.disc(hx - 13, hy - 14, 7, (255, 255, 255), alpha=0.55)


def draw():
    cv = Canvas()
    background(cv)
    # chest behind the blanket
    cv.ellipse(512, 768, 302, 224, FUR)
    cv.ellipse(512, 742, 184, 154, CREAM)
    fur_strokes(cv, 512, 720, 270, 190, 18, FUR_D, 43,
                200, 340, 22, 5, 0.25)
    head(cv, 512, 424, 0.96)
    # butterfly resting on the bridge of the nose
    butterfly(cv, 512, 500, 0.92)
    blanket(cv)
    paw(cv, 292, 822, 0.98, ang=-8)
    paw(cv, 732, 822, 0.98, ang=8)
    return cv


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    png = save_png(draw(), path)
    print(path, len(png), hashlib.sha256(png).hexdigest())


if __name__ == "__main__":
    main()
