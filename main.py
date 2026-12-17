#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Deny Everything: a golden retriever, an exploded cushion, zero remorse.

Pure-stdlib editorial cartoon renderer. The scene is drawn at 2x with simple
scanline shapes (ellipses, polygons, thick strokes), box-downsampled for
smooth edges, and written as a deterministic 1024x1024 PNG.
"""
import math
import os
import struct
import zlib

W = H = 1024
S = 2                      # supersample factor
IW, IH = W * S, H * S
buf = bytearray(IW * IH * 3)

# palette (r, g, b)
CREAM   = (247, 231, 199)
WALL_LO = (238, 213, 170)
FLOOR   = (176, 116, 72)
FLOOR_D = (150, 94, 56)
RUG     = (190, 82, 58)
RUG_D   = (158, 62, 44)
TEAL    = (20, 107, 107)
TEAL_L  = (35, 138, 133)
TEAL_D  = (13, 74, 78)
CORAL   = (224, 102, 66)
CORAL_D = (183, 72, 44)
GOLD    = (232, 163, 61)
GOLD_L  = (246, 198, 103)
GOLD_D  = (185, 106, 37)
EAR     = (166, 92, 32)
DOGCRM  = (255, 240, 208)
FLUFF   = (255, 253, 248)
FLUFF_S = (214, 226, 235)
INK     = (43, 30, 20)
NOSE    = (38, 28, 26)
PINK    = (232, 140, 140)
GREY    = (140, 150, 158)


def _row(y, x0, x1, c):
    if y < 0 or y >= IH:
        return
    x0 = max(0, x0); x1 = min(IW - 1, x1)
    if x1 < x0:
        return
    i = (y * IW + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)


def rect(x, y, w, h, c):
    for yy in range(int(y * S), int((y + h) * S)):
        _row(yy, int(x * S), int((x + w) * S) - 1, c)


def ellipse(cx, cy, rx, ry, c):
    for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
        t = ((yy / S) - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _row(yy, int((cx - dx) * S), int((cx + dx) * S), c)


def poly(pts, c):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
        y = yy / S
        xs = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _row(yy, int(xs[i] * S), int(xs[i + 1] * S), c)


def stroke(pts, width, c, cap=True):
    """Thick polyline: stamps discs along every segment."""
    r = width / 2
    for i in range(len(pts) - 1):
        x1, y1 = pts[i]; x2, y2 = pts[i + 1]
        steps = max(1, int(math.hypot(x2 - x1, y2 - y1) / (r * 0.45)))
        for k in range(steps + 1):
            t = k / steps
            ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, c)
    if cap and pts:
        ellipse(pts[0][0], pts[0][1], r, r, c)
        ellipse(pts[-1][0], pts[-1][1], r, r, c)


def arc(cx, cy, rx, ry, a0, a1, width, c):
    pts = []
    steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 6))
    for k in range(steps + 1):
        a = a0 + (a1 - a0) * k / steps
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    stroke(pts, width, c)


def bez(p0, p1, p2, p3, n=24):
    pts = []
    for k in range(n + 1):
        t = k / n; u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return pts


def rrect(x, y, w, h, r, c):
    rect(x + r, y, w - 2 * r, h, c)
    rect(x, y + r, w, h - 2 * r, c)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r), (x + r, y + h - r), (x + w - r, y + h - r)):
        ellipse(cx, cy, r, r, c)


def outlined_ellipse(cx, cy, rx, ry, fill, line=7):
    ellipse(cx, cy, rx + line / 2, ry + line / 2, INK)
    ellipse(cx, cy, rx, ry, fill)


def puff(cx, cy, r, shade=True):
    """One wad of cushion stuffing: overlapping scalloped lobes, never a
    perfect circle, so it reads as torn-out fluff rather than soap."""
    wob = ((int(cx) * 7 + int(cy) * 13) % 10) / 10.0     # deterministic wobble
    lobes = [(0, 0, 1.0), (-0.55, 0.18, 0.62), (0.55, 0.14, 0.58),
             (-0.22, -0.34, 0.6), (0.3, -0.3, 0.52)]
    for dx, dy, k in lobes:
        lx, ly, lr = cx + dx * r, cy + dy * r, r * k * (0.92 + 0.16 * wob)
        ellipse(lx, ly, lr + 3.5, lr * 0.86 + 3.5, INK)
        ellipse(lx, ly, lr, lr * 0.86, FLUFF)
    if shade and r > 26:
        arc(cx - r * 0.15, cy + r * 0.3, r * 0.4, r * 0.26,
            0.5, math.pi - 0.9, 5, FLUFF_S)


def fluff_cluster(cells):
    for cx, cy, r in cells:
        puff(cx, cy, r)


# ---------------------------------------------------------------- room
def room():
    rect(0, 0, W, H, CREAM)
    rect(0, 300, W, 8, WALL_LO)                       # picture rail
    rect(0, 812, W, H - 812, FLOOR)
    for i, y in enumerate(range(850, 1024, 44)):      # floorboards
        rect(0, y, W, 5, FLOOR_D)
        rect((i * 317) % 900, y - 38, 5, 38, FLOOR_D)
    ellipse(512, 905, 430, 92, RUG_D)                 # rug
    ellipse(512, 898, 415, 84, RUG)
    arc(512, 898, 360, 64, 0, 2 * math.pi, 6, RUG_D)
    # crooked framed paw print: the first casualty of the afternoon
    frame = [(96, 96), (286, 70), (306, 238), (116, 264)]
    poly(frame, INK)
    poly([(112, 110), (272, 88), (288, 226), (128, 248)], (255, 250, 238))
    ellipse(200, 190, 34, 27, CORAL)
    for dx, dy in ((-44, -34), (-16, -48), (16, -48), (44, -34)):
        ellipse(200 + dx, 190 + dy, 13, 17, CORAL)


# ---------------------------------------------------------------- sofa
def sofa():
    rrect(98, 338, 828, 400, 58, INK)
    rrect(106, 346, 812, 384, 52, TEAL)
    for x in (150, 578):                              # intact back cushions
        rrect(x - 4, 376, 292, 218, 40, TEAL_D)
        rrect(x, 380, 284, 210, 38, TEAL_L)
        for bx in (x + 72, x + 142, x + 212):         # button tufts
            for by in (440, 520):
                ellipse(bx, by, 9, 9, TEAL_D)
    rrect(112, 652, 800, 188, 42, INK)                # seat base
    rrect(120, 660, 784, 172, 38, TEAL_D)
    for x in (196, 584):                              # intact seat cushions
        rrect(x - 4, 606, 248, 112, 34, INK)
        rrect(x, 610, 240, 104, 32, CORAL)
        stroke([(x + 18, 636), (x + 222, 636)], 6, CORAL_D)
    for x in (74, 800):                               # arms
        rrect(x - 5, 512, 160, 322, 62, INK)
        rrect(x, 517, 150, 312, 58, TEAL)
        ellipse(x + 75, 545, 62, 30, TEAL_L)
    for x in (160, 820):                              # stubby legs
        rect(x, 832, 34, 46, INK)
    # (the burst centre cushion is drawn over the fluff, below)


def fluff_mountain():
    back = [(330, 640, 66), (410, 585, 76), (512, 560, 86), (614, 585, 76),
            (694, 640, 66), (300, 715, 62), (724, 715, 62), (380, 690, 78),
            (644, 690, 78), (512, 655, 92)]
    fluff_cluster(back)
    # airborne evidence, still settling
    fluff_cluster([(238, 470, 30), (300, 392, 22), (742, 420, 26),
                   (806, 500, 20), (196, 600, 24), (838, 640, 28),
                   (356, 300, 18), (676, 306, 16)])
    fluff_cluster([(150, 545, 30), (874, 545, 30)])   # on both armrests


def torn_cushion():
    """The burst centre cushion, drawn over the fluff so the wreckage reads:
    jagged coral shell flaps, ripped stitching, escaped springs, and a
    matching scrap of fabric that landed on the rug."""
    flap_l = [(430, 716), (300, 672), (348, 636), (262, 596), (356, 588),
              (300, 520), (404, 566), (452, 640)]
    flap_r = [(594, 716), (724, 672), (676, 636), (762, 596), (668, 588),
              (724, 520), (620, 566), (572, 640)]
    for flap in (flap_l, flap_r):
        poly([(x, y + 8) for x, y in flap], INK)
        poly(flap, CORAL)
        poly([(x, y) for x, y in flap[:4]], CORAL_D)
    for pts in ([(386, 596), (350, 640), (392, 682)],
                [(638, 596), (674, 640), (632, 682)]):
        for i in range(len(pts) - 1):                 # dashed ripped seam
            x1, y1 = pts[i]; x2, y2 = pts[i + 1]
            for k in range(4):
                t0, t1 = k / 4, k / 4 + 0.14
                stroke([(x1 + (x2 - x1) * t0, y1 + (y2 - y1) * t0),
                        (x1 + (x2 - x1) * t1, y1 + (y2 - y1) * t1)], 7, DOGCRM)
    for cx in (296, 728):                             # escaped springs
        pts = [(cx + (17 if i % 2 else -17), 716 - i * 18) for i in range(6)]
        stroke(pts, 10, INK)
        stroke(pts, 6, GREY)
    scrap = [(150, 886), (238, 862), (214, 896), (268, 900), (196, 934),
             (160, 916)]
    poly([(x, y + 7) for x, y in scrap], INK)
    poly(scrap, CORAL)
    puff(212, 892, 30)


# ---------------------------------------------------------------- dog
def dog():
    # tail, curled round with a guilty tuft on the tip
    tail = bez((630, 745), (740, 720), (800, 790), (742, 848))
    stroke(tail, 58, INK); stroke(tail, 44, GOLD_D)
    stroke(bez((650, 738), (738, 722), (782, 778), (738, 830)), 20, GOLD_L)
    # haunches and proud upright body
    outlined_ellipse(402, 725, 96, 88, GOLD)
    outlined_ellipse(622, 725, 96, 88, GOLD)
    outlined_ellipse(512, 612, 142, 178, GOLD)
    ellipse(512, 628, 90, 138, DOGCRM)                # cream chest
    for i in range(3):                                # chest feathering
        y = 580 + i * 58
        stroke(bez((466, y), (492, y + 26), (532, y + 26), (558, y)), 7,
               (240, 205, 150))
    # planted front leg
    stroke([(452, 650), (446, 786)], 76, INK)
    stroke([(452, 650), (446, 786)], 60, GOLD)
    outlined_ellipse(444, 800, 50, 30, GOLD_L)
    for dx in (-18, 0, 18):
        stroke([(444 + dx, 786), (444 + dx, 806)], 6, INK)
    # raised paw: talk to it. The cushion has never been mentioned.
    stroke([(578, 606), (688, 472)], 74, INK)
    stroke([(578, 606), (688, 472)], 58, GOLD)
    outlined_ellipse(706, 438, 54, 64, GOLD_L)
    ellipse(706, 458, 27, 21, PINK)                   # main pad
    for dx, dy in ((-34, -34), (-12, -46), (12, -46), (34, -34)):
        ellipse(706 + dx, 438 + dy, 11, 14, PINK)     # toe beans
    # ears first, then the head they frame
    outlined_ellipse(382, 368, 60, 128, EAR)
    outlined_ellipse(642, 368, 60, 128, EAR)
    ellipse(390, 380, 34, 96, GOLD_D)
    ellipse(634, 380, 34, 96, GOLD_D)
    outlined_ellipse(512, 348, 140, 126, GOLD)
    ellipse(512, 300, 104, 66, GOLD_L)                # sunlit crown
    # muzzle, nose, and a smirk doing all the denying
    outlined_ellipse(512, 414, 84, 58, DOGCRM, line=6)
    outlined_ellipse(512, 380, 35, 25, NOSE, line=5)
    ellipse(500, 371, 11, 7, (255, 255, 255))
    stroke([(512, 404), (512, 426)], 7, INK)
    stroke(bez((512, 426), (540, 438), (566, 430), (574, 408)), 8, INK)
    stroke(bez((512, 426), (492, 434), (474, 432), (466, 424)), 7, INK)
    ellipse(574, 404, 7, 7, INK)                      # smirk dimple
    # half-lidded eyes, looking anywhere but at the cushion
    for cx, brow_y, tilt in ((452, 272, -14), (572, 282, 6)):
        outlined_ellipse(cx, 330, 31, 25, (255, 255, 255), line=6)
        ellipse(cx - 13, 322, 12, 13, INK)            # pupils slid sideways
        ellipse(cx - 17, 317, 4, 4, (255, 255, 255))
        poly([(cx - 34, 306), (cx + 34, 306), (cx + 34, 322),
              (cx - 34, 326)], GOLD)                  # heavy lid
        stroke([(cx - 33, 324), (cx + 33, 320)], 8, INK)
        stroke([(cx - 30, brow_y - tilt), (cx + 28, brow_y + tilt)], 10, EAR)
    # the fluff wig he is absolutely not wearing
    fluff_cluster([(448, 238, 44), (512, 220, 52), (576, 238, 44)])
    puff(424, 420, 23)                                # stuck to one cheek
    puff(648, 300, 20)                                # and one ear


def front_fluff():
    fluff_cluster([(312, 786, 56), (414, 820, 62), (538, 836, 64),
                   (652, 814, 58), (730, 772, 50), (258, 842, 42),
                   (778, 850, 44), (862, 888, 40), (500, 888, 46),
                   (366, 868, 40), (616, 872, 42), (452, 776, 38)])
    # a trail of paw prints leading away from the scene, to nowhere
    for cx, cy, r in ((250, 930, 17), (330, 962, 15), (700, 946, 16),
                      (786, 922, 14)):
        ellipse(cx, cy, r, r * 0.78, FLUFF)
        for dx, dy in ((-r, -r * 0.7), (0, -r), (r, -r * 0.7)):
            ellipse(cx + dx, cy + dy, r * 0.42, r * 0.5, FLUFF)


# ---------------------------------------------------------------- lettering
GLYPHS = {
    'C': [[(0.85, 0.18), (0.55, 0.02), (0.2, 0.1), (0.05, 0.5), (0.2, 0.9), (0.55, 0.98), (0.85, 0.82)]],
    'U': [[(0.08, 0.02), (0.08, 0.72), (0.28, 0.96), (0.72, 0.96), (0.92, 0.72), (0.92, 0.02)]],
    'S': [[(0.85, 0.15), (0.55, 0.02), (0.18, 0.12), (0.12, 0.38), (0.5, 0.52), (0.88, 0.64), (0.82, 0.9), (0.45, 0.98), (0.12, 0.85)]],
    'H': [[(0.1, 0.02), (0.1, 0.98)], [(0.9, 0.02), (0.9, 0.98)], [(0.1, 0.5), (0.9, 0.5)]],
    'I': [[(0.5, 0.02), (0.5, 0.98)], [(0.18, 0.02), (0.82, 0.02)], [(0.18, 0.98), (0.82, 0.98)]],
    'O': [[(0.5, 0.02), (0.88, 0.14), (0.96, 0.5), (0.88, 0.86), (0.5, 0.98), (0.12, 0.86), (0.04, 0.5), (0.12, 0.14), (0.5, 0.02)]],
    'N': [[(0.1, 0.98), (0.1, 0.02), (0.9, 0.98), (0.9, 0.02)]],
    'E': [[(0.88, 0.02), (0.12, 0.02), (0.12, 0.98), (0.88, 0.98)], [(0.12, 0.5), (0.72, 0.5)]],
    'V': [[(0.05, 0.02), (0.5, 0.98), (0.95, 0.02)]],
    'R': [[(0.12, 0.98), (0.12, 0.02), (0.68, 0.02), (0.9, 0.2), (0.88, 0.42), (0.62, 0.54), (0.12, 0.54)], [(0.55, 0.54), (0.92, 0.98)]],
    'A': [[(0.05, 0.98), (0.5, 0.02), (0.95, 0.98)], [(0.26, 0.64), (0.74, 0.64)]],
    'D': [[(0.12, 0.98), (0.12, 0.02), (0.55, 0.02), (0.9, 0.28), (0.9, 0.72), (0.55, 0.98), (0.12, 0.98)]],
    'F': [[(0.88, 0.02), (0.12, 0.02), (0.12, 0.98)], [(0.12, 0.5), (0.7, 0.5)]],
    'T': [[(0.05, 0.02), (0.95, 0.02)], [(0.5, 0.02), (0.5, 0.98)]],
    '?': [[(0.15, 0.16), (0.45, 0.02), (0.8, 0.12), (0.82, 0.38), (0.5, 0.56), (0.5, 0.72)]],
    '.': [],
}


def text_line(s, cx, y, cw=23, ch=36, gap=7):
    total = len(s) * (cw + gap) - gap
    x = cx - total / 2
    for ch_ in s:
        if ch_ == '.':
            ellipse(x + cw / 2, y + ch - 4, 5, 5, INK)
        elif ch_ == '?':
            for line in GLYPHS[ch_]:
                stroke([(x + px * cw, y + py * ch) for px, py in line], 7, INK)
            ellipse(x + cw / 2, y + ch - 4, 5, 5, INK)
        elif ch_ in GLYPHS:
            for line in GLYPHS[ch_]:
                stroke([(x + px * cw, y + py * ch) for px, py in line], 7, INK)
        x += cw + gap


def speech():
    poly([(668, 218), (742, 218), (612, 368)], INK)   # bubble tail
    poly([(676, 210), (730, 210), (624, 344)], FLUFF)
    rrect(632, 48, 362, 192, 46, INK)
    rrect(639, 55, 348, 178, 42, FLUFF)
    text_line("CUSHION?", 813, 78)
    text_line("NEVER HEARD", 813, 128)
    text_line("OF IT.", 813, 178)


# ---------------------------------------------------------------- output
def render():
    room()
    sofa()
    fluff_mountain()
    torn_cushion()
    dog()
    front_fluff()
    speech()
    # box-downsample 2x -> 1024x1024
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        r0 = (2 * y) * IW * 3
        r1 = (2 * y + 1) * IW * 3
        for x in range(W):
            i0 = r0 + 6 * x; i1 = r1 + 6 * x
            for c in range(3):
                raw.append((buf[i0 + c] + buf[i0 + 3 + c] +
                            buf[i1 + c] + buf[i1 + 3 + c] + 2) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
    except OSError:
        out = "entry.png"
    with open(out, "wb") as f:
        f.write(png)
    print(f"wrote {out}: {W}x{H}, {len(png)} bytes")


if __name__ == "__main__":
    render()
