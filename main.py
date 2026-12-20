#!/usr/bin/env python3
"""One Image: Santa's Reindeer Caught Napping on the Job.

Wordless 1024x1024 PNG, standard library only.
A chubby reindeer sleeps leaning on a blank North Pole signpost, its
harness clipped to the post while the gift-loaded sleigh waits behind.
Rendered at 2x and box-downsampled for smooth edges. Deterministic.
"""
import math
import os
import random
import struct
import sys
import zlib

W = H = 1024
SS = 2                      # supersample factor
CW, CH = W * SS, H * SS     # internal canvas size


def C(hexstr):
    h = hexstr.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t + 0.5) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    # -- low level ------------------------------------------------------
    def _row(self, y, x0, x1, col):
        """Fill horizontal span [x0, x1) on internal row y."""
        if y < 0 or y >= CH:
            return
        x0 = max(0, x0)
        x1 = min(CW, x1)
        if x1 <= x0:
            return
        i = (y * CW + x0) * 3
        self.px[i:i + (x1 - x0) * 3] = bytes(col) * (x1 - x0)

    def gradient(self, y0, y1, top, bottom):
        for yy in range(int(y0 * SS), int(y1 * SS)):
            t = (yy / SS - y0) / max(1.0, (y1 - y0))
            self._row(yy, 0, CW, mix(top, bottom, min(1.0, max(0.0, t))))

    def rect(self, x, y, w, h, col):
        b = bytes(col)
        x0, x1 = int(x * SS), int((x + w) * SS)
        for yy in range(int(y * SS), int((y + h) * SS)):
            if 0 <= yy < CH:
                i = (yy * CW + max(0, x0)) * 3
                n = min(CW, x1) - max(0, x0)
                if n > 0:
                    self.px[i:i + n * 3] = b * n

    def ellipse(self, cx, cy, rx, ry, col, angle=0.0):
        """Filled ellipse, angle in degrees (image coords, y down)."""
        a = math.radians(angle)
        ca, sa = math.cos(a), math.sin(a)
        ext = math.sqrt((rx * ca) ** 2 + (ry * sa) ** 2)
        eyt = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)
        y_lo = int((cy - eyt) * SS)
        y_hi = int((cy + eyt) * SS) + 1
        # Quadratic in dx for each row: (dx*ca+dy*sa)^2/rx^2 + (-dx*sa+dy*ca)^2/ry^2 = 1
        A = (ca / rx) ** 2 + (sa / ry) ** 2
        for yy in range(y_lo, y_hi):
            dy = yy / SS - cy
            B = 2.0 * dy * ca * sa * (1.0 / rx ** 2 - 1.0 / ry ** 2)
            Cc = (dy * sa / rx) ** 2 + (dy * ca / ry) ** 2 - 1.0
            disc = B * B - 4 * A * Cc
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            dx0 = (-B - sq) / (2 * A)
            dx1 = (-B + sq) / (2 * A)
            self._row(yy, int((cx + dx0) * SS), int((cx + dx1) * SS) + 1, col)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def ring(self, cx, cy, r, width, col):
        """Annulus (hollow circle outline)."""
        ro, ri = r + width / 2.0, max(0.5, r - width / 2.0)
        for yy in range(int((cy - ro) * SS), int((cy + ro) * SS) + 1):
            dy = yy / SS - cy
            if abs(dy) > ro:
                continue
            xo = math.sqrt(ro * ro - dy * dy)
            if abs(dy) < ri:
                xi = math.sqrt(ri * ri - dy * dy)
                self._row(yy, int((cx - xo) * SS), int((cx - xi) * SS) + 1, col)
                self._row(yy, int((cx + xi) * SS), int((cx + xo) * SS) + 1, col)
            else:
                self._row(yy, int((cx - xo) * SS), int((cx + xo) * SS) + 1, col)

    def ellipse_ring(self, cx, cy, rx, ry, width, col, angle=0.0):
        """Thick rotated ellipse outline, stamped along the perimeter."""
        a = math.radians(angle)
        ca, sa = math.cos(a), math.sin(a)
        steps = max(24, int(2 * math.pi * max(rx, ry) / max(2.0, width * 0.35)))
        for i in range(steps):
            t = 2 * math.pi * i / steps
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            self.circle(cx + ex * ca - ey * sa, cy + ex * sa + ey * ca,
                        width / 2.0, col)

    def polygon(self, pts, col):
        ys = [p[1] for p in pts]
        n = len(pts)
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = yy / SS
            xs = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._row(yy, int(xs[i] * SS), int(xs[i + 1] * SS) + 1, col)

    def line(self, p1, p2, width, col):
        """Thick segment with round caps."""
        x1, y1 = p1
        x2, y2 = p2
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2.0, dx / length * width / 2.0
        self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                      (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col)
        self.circle(x1, y1, width / 2.0, col)
        self.circle(x2, y2, width / 2.0, col)

    def polyline(self, pts, width, col):
        for i in range(len(pts) - 1):
            self.line(pts[i], pts[i + 1], width, col)

    def curve(self, p0, p1, p2, width, col, steps=28):
        """Quadratic Bezier thick stroke."""
        pts = []
        for i in range(steps + 1):
            t = i / steps
            u = 1 - t
            pts.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                        u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
        self.polyline(pts, width, col)
        return pts

    def arc(self, cx, cy, r, a0, a1, width, col, ry=None):
        ry = r if ry is None else ry
        steps = max(12, int(abs(a1 - a0) * r / 4))
        pts = [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
                cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / steps)))
               for i in range(steps + 1)]
        self.polyline(pts, width, col)

    def stepped_glow(self, cx, cy, r, inner, outer, steps=10, ry=None):
        """Concentric ellipses approximating a soft radial glow."""
        ry = r if ry is None else ry
        for i in range(steps, 0, -1):
            t = i / steps
            self.ellipse(cx, cy, r * t, ry * t, mix(inner, outer, t ** 1.4))

    def glow(self, cx, cy, rx, ry, col, amax):
        """Soft radial alpha ellipse (true blending, smooth falloff)."""
        px = self.px
        cr, cg, cb = col
        inv_rx2 = 1.0 / (rx * rx)
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            if yy < 0 or yy >= CH:
                continue
            dy = yy / SS - cy
            t = 1.0 - (dy / ry) ** 2
            if t <= 0:
                continue
            dxm = rx * math.sqrt(t)
            x0 = max(0, int((cx - dxm) * SS))
            x1 = min(CW, int((cx + dxm) * SS) + 1)
            base = yy * CW * 3
            dy2 = (dy / ry) ** 2
            for xx in range(x0, x1):
                dx = xx / SS - cx
                a = amax * (1.0 - dx * dx * inv_rx2 - dy2)
                if a <= 0.004:
                    continue
                if a > 1.0:
                    a = 1.0
                i = base + xx * 3
                px[i] = int(px[i] + (cr - px[i]) * a)
                px[i + 1] = int(px[i + 1] + (cg - px[i + 1]) * a)
                px[i + 2] = int(px[i + 2] + (cb - px[i + 2]) * a)


# ---------------------------------------------------------------- palette
SKY_TOP, SKY_LOW = C('0a1c44'), C('33507e')
SNOW_HI, SNOW_LO = C('f4f8ff'), C('c9dcf2')
SNOW_SHADOW = C('a9c2e2')
PINE_FAR, PINE_NEAR = C('1d3d5c'), C('14304a')
BROWN, BROWN_DK, BROWN_LT = C('9a5a33'), C('7a4223'), C('b87947')
CREAM, MUZZLE = C('f3e2c2'), C('e8c99a')
ANTLER, ANTLER_DK = C('dcb57e'), C('c49a5c')
RED, RED_DK = C('c62f36'), C('9c1f28')
GOLD, GOLD_LT = C('e8a91c'), C('ffd34d')
SILVER, STEEL_DK = C('e8eef4'), C('3a4a5e')
DARK = C('2b1a10')
PINK = C('f2a0a8')
WOOD = C('8a5a36')


def pine(cv, x, base, h, col, snow=True):
    w = h * 0.42
    cv.rect(x - h * 0.03, base - h * 0.12, h * 0.06, h * 0.14, C('3a2a1c'))
    for i, (fy, fw) in enumerate(((0.0, 1.0), (0.30, 0.78), (0.58, 0.52))):
        yb = base - h * fy
        yt = base - h * (fy + 0.52)
        cv.polygon([(x - w * fw / 2, yb), (x + w * fw / 2, yb), (x, yt)], col)
        if snow:
            cv.polygon([(x - w * fw * 0.20, yb - h * 0.30),
                        (x + w * fw * 0.20, yb - h * 0.30),
                        (x, yt + h * 0.05)], mix(col, SNOW_HI, 0.55))


def gift(cv, x, y, w, h, box, ribbon):
    cv.rect(x, y, w, h, box)
    cv.rect(x, y, w, 7, mix(box, C('ffffff'), 0.25))
    cv.rect(x + w / 2 - 6, y, 12, h, ribbon)
    cv.rect(x, y + h / 2 - 5, w, 10, ribbon)
    cv.ellipse(x + w / 2 - 13, y - 7, 14, 8, ribbon, -25)
    cv.ellipse(x + w / 2 + 13, y - 7, 14, 8, ribbon, 25)


def bell(cv, x, y, r=13):
    cv.circle(x, y, r + 2.5, C('8a5a08'))
    cv.circle(x, y, r, GOLD)
    cv.circle(x - r * 0.35, y - r * 0.35, r * 0.32, GOLD_LT)
    cv.line((x - r * 0.6, y + r * 0.45), (x + r * 0.6, y + r * 0.45), 3.5,
            C('8a5a08'))


def draw():
    cv = Canvas()
    rng = random.Random(20261220)

    # ---- sky, stars, moon -------------------------------------------
    cv.gradient(0, 700, SKY_TOP, SKY_LOW)
    for _ in range(150):
        x, y = rng.uniform(8, 1016), rng.uniform(8, 560)
        if math.hypot(x - 868, y - 122) < 105:
            continue
        r = rng.choice((1.6, 2.0, 2.0, 2.8, 3.6))
        cv.circle(x, y, r, mix(SKY_LOW, C('ffffff'), rng.uniform(0.45, 1.0)))
    for x, y in ((120, 90), (640, 70), (760, 250), (60, 430)):
        cv.line((x - 11, y), (x + 11, y), 3.5, C('eaf2ff'))
        cv.line((x, y - 11), (x, y + 11), 3.5, C('eaf2ff'))
        cv.circle(x, y, 4, C('ffffff'))
    cv.glow(868, 122, 125, 125, C('f7ecc8'), 0.34)
    cv.circle(868, 122, 57, C('f7ecc8'))
    cv.circle(845, 102, 11, C('e8d9ae'))
    cv.circle(888, 142, 8, C('e8d9ae'))
    cv.circle(862, 152, 6, C('ecdfba'))

    # ---- distant pines + snowy ground --------------------------------
    for x, h in ((36, 250), (105, 330), (178, 215), (952, 300), (1005, 225),
                 (700, 180), (250, 165)):
        pine(cv, x, 712, h, PINE_FAR)
    cv.ellipse(512, 905, 760, 275, SNOW_HI)          # hill crest
    cv.gradient(845, 1024, mix(SNOW_HI, SNOW_LO, 0.35), SNOW_LO)
    cv.ellipse(180, 742, 330, 62, mix(SNOW_HI, SNOW_SHADOW, 0.18))
    cv.ellipse(860, 760, 300, 58, mix(SNOW_HI, SNOW_SHADOW, 0.12))
    # warm lantern pool on the snow (stepped approximation of alpha)
    cv.glow(760, 810, 350, 112, C('ffd98e'), 0.42)

    # ---- sleigh (behind reindeer, right) ------------------------------
    cv.glow(905, 792, 175, 36, SNOW_SHADOW, 0.55)
    # lantern pole + lantern
    cv.line((966, 640), (966, 432), 9, WOOD)
    cv.glow(966, 404, 92, 92, C('ffdf8e'), 0.5)
    cv.rect(946, 376, 40, 56, C('5a3a1c'))
    cv.rect(952, 382, 28, 44, C('ffd34d'))
    cv.circle(966, 404, 11, C('fff3c0'))
    cv.polygon([(940, 376), (992, 376), (966, 354)], RED_DK)
    cv.ellipse(966, 352, 26, 8, SNOW_HI)
    # gifts
    gift(cv, 812, 486, 92, 88, C('2e7d5b'), GOLD_LT)
    gift(cv, 892, 452, 86, 104, C('7a4a9e'), C('f2a0a8'))
    gift(cv, 846, 404, 80, 74, RED, C('ffffff'))
    # sleigh body
    cv.polygon([(748, 592), (992, 578), (972, 688), (792, 706),
                (752, 652)], RED)
    cv.polygon([(748, 592), (992, 578), (986, 616), (758, 630)], RED_DK)
    cv.line((760, 604), (984, 590), 10, GOLD)
    cv.ellipse(872, 648, 40, 26, GOLD)
    cv.ellipse(872, 648, 28, 17, RED_DK)
    # runner with front curl
    cv.line((768, 736), (978, 724), 11, GOLD)
    cv.arc(768, 712, 26, 90, 320, 11, GOLD)
    cv.line((812, 702), (818, 732), 9, WOOD)
    cv.line((930, 694), (934, 726), 9, WOOD)

    # ---- signpost (blank arrows, no words anywhere) -------------------
    cv.glow(335, 852, 125, 28, SNOW_SHADOW, 0.5)
    # arrows first (behind post cap, in front of sky)
    for (y, direction, col) in ((228, -1, RED), (306, 1, C('2e7d5b'))):
        tip = 335 + direction * 168
        base = 335 - direction * 16
        pts = [(base, y - 27), (335 + direction * 108, y - 27), (tip, y),
               (335 + direction * 108, y + 27), (base, y + 27)]
        cv.polygon([(px, py + 6) for px, py in pts], C('5a3a1c'))  # shadow edge
        cv.polygon(pts, col)
        inner = [(base + direction * 8, y - 17),
                 (335 + direction * 104, y - 17),
                 (335 + direction * 140, y),
                 (335 + direction * 104, y + 17),
                 (base + direction * 8, y + 17)]
        cv.polygon(inner, mix(col, C('ffffff'), 0.16))
        cv.ellipse(335 + direction * 58, y - 28, 40, 6, SNOW_HI)  # snow on top
    # striped post: white body, red diagonal bands
    cv.rect(316, 178, 38, 672, C('f6f1e4'))
    for i in range(9):
        y = 196 + i * 74
        cv.polygon([(316, y + 34), (354, y), (354, y + 34), (316, y + 68)], RED)
    cv.rect(316, 178, 7, 672, mix(C('f6f1e4'), SNOW_SHADOW, 0.5))
    cv.rect(347, 178, 7, 672, mix(RED, C('000000'), 0.12))
    cv.circle(335, 168, 24, GOLD)
    cv.circle(327, 160, 8, GOLD_LT)
    cv.ellipse(335, 150, 30, 11, SNOW_HI)
    cv.ellipse(335, 852, 74, 24, SNOW_HI)            # snow mound at base
    # iron ring bolted to the post (the clip target)
    cv.ring(368, 612, 22, 18, STEEL_DK)
    cv.ring(368, 612, 22, 12, GOLD)
    cv.circle(352, 612, 9, STEEL_DK)

    # ---- reindeer ------------------------------------------------------
    # far legs (darker)
    cv.line((648, 726), (632, 848), 46, BROWN_DK)
    cv.ellipse(630, 856, 30, 15, DARK)
    cv.line((536, 714), (526, 846), 44, BROWN_DK)   # far front
    cv.ellipse(524, 856, 30, 14, DARK)
    # tail
    cv.ellipse(838, 548, 34, 52, BROWN_DK, 28)
    cv.ellipse(850, 570, 22, 36, CREAM, 28)
    # body shadow + body
    cv.glow(598, 868, 330, 46, SNOW_SHADOW, 0.5)
    cv.ellipse(602, 602, 248, 172, BROWN_DK, -7)
    cv.ellipse(596, 592, 244, 168, BROWN, -7)
    cv.ellipse(590, 548, 220, 128, BROWN_LT, -8)    # lit back
    cv.ellipse(600, 600, 238, 156, BROWN, -7)
    cv.ellipse(622, 672, 164, 94, CREAM, -7)        # belly crescent
    # near legs
    cv.line((720, 700), (738, 844), 64, BROWN)
    cv.ellipse(742, 856, 37, 17, DARK)
    cv.line((712, 706), (728, 840), 22, BROWN_LT)
    cv.line((472, 706), (454, 844), 64, BROWN)      # near front, by the post
    cv.ellipse(452, 856, 37, 17, DARK)
    cv.line((462, 712), (446, 840), 22, BROWN_LT)
    # neck + chest ruff
    cv.line((478, 572), (430, 452), 158, BROWN)
    cv.ellipse(452, 540, 84, 104, CREAM, 18)
    cv.ellipse(466, 522, 70, 92, mix(CREAM, BROWN_LT, 0.18), 18)

    # antlers (behind head)
    def antler(base, pts, tines):
        cv.polyline([base] + pts, 22, ANTLER_DK)
        cv.polyline([base] + pts, 15, ANTLER)
        for a, b in tines:
            cv.line(a, b, 15, ANTLER_DK)
            cv.line(a, b, 10, ANTLER)
    antler((392, 368), [(352, 282), (338, 202)],
           [((358, 268), (300, 224)), ((346, 232), (392, 176)),
            ((340, 206), (292, 168))])
    antler((458, 362), [(512, 282), (548, 196)],
           [((498, 296), (566, 262)), ((528, 240), (612, 214)),
            ((544, 204), (588, 140))])

    # head leaning into the post, muzzle drooping down-left
    cv.ellipse(492, 398, 60, 25, BROWN_DK, 38)      # flopped far ear
    cv.ellipse(402, 444, 112, 84, BROWN_DK, 24)
    cv.ellipse(398, 438, 108, 80, BROWN, 24)
    cv.ellipse(330, 498, 66, 48, MUZZLE, 24)        # muzzle
    cv.ellipse(318, 488, 48, 34, mix(MUZZLE, C('ffffff'), 0.22), 24)
    cv.circle(272, 524, 25, RED)                    # shiny red nose
    cv.circle(272, 524, 25, RED)
    cv.ellipse(263, 514, 9, 6, C('ffb3b8'), -30)
    # near ear, flopped flat in sleep
    cv.ellipse(474, 428, 54, 23, BROWN, 42)
    cv.ellipse(478, 432, 34, 12, PINK, 42)
    # blissful face: closed eye, blush, tiny smile, tongue tip
    cv.arc(408, 438, 21, 15, 165, 7, DARK, ry=15)
    cv.ellipse(392, 482, 24, 13, mix(PINK, BROWN, 0.35), 15)
    cv.arc(322, 532, 17, 20, 130, 5.5, DARK, ry=12)
    cv.ellipse(306, 552, 13, 18, PINK, 18)
    cv.line((306, 540), (308, 560), 3.5, mix(PINK, RED_DK, 0.4))
    # tuft
    cv.arc(428, 366, 26, 190, 330, 13, BROWN_DK, ry=20)
    cv.arc(452, 372, 20, 200, 340, 11, BROWN_DK, ry=15)

    # tiny bird asleep on the right antler
    bx, by = 574, 238
    cv.line((bx + 16, by + 16), (bx + 44, by + 34), 13, C('3a6ea8'))  # tail
    cv.ellipse(bx, by, 34, 27, C('5b93c9'), -12)
    cv.ellipse(bx - 4, by + 10, 22, 15, C('dbeafe'), -12)
    cv.circle(bx - 26, by - 16, 19, C('6ea8d8'))
    cv.polygon([(bx - 44, by - 14), (bx - 30, by - 20), (bx - 30, by - 8)],
               GOLD)
    cv.arc(bx - 28, by - 18, 8, 10, 170, 4, DARK, ry=6)   # closed eye
    cv.ellipse(bx + 6, by - 2, 20, 12, C('3a6ea8'), 24)   # wing
    cv.ellipse(bx - 24, by - 6, 8, 5, PINK, 0)            # blush

    # ---- harness: half-on, clipped to the post ------------------------
    # sagging belly strap, slipped loose around the barrel
    cv.curve((566, 432), (700, 596), (676, 768), 32, RED_DK)
    cv.curve((566, 432), (700, 596), (676, 768), 23, RED)
    bell(cv, 688, 640, 14)
    bell(cv, 676, 742, 13)
    # chest strap curving round the neck
    cv.curve((424, 470), (486, 566), (528, 678), 42, RED_DK)
    cv.curve((424, 470), (486, 566), (528, 678), 32, RED)
    for (x, y) in ((448, 522), (478, 584), (506, 646)):
        bell(cv, x, y, 14)
    # empty traces lying in the snow, sleigh -> post (foreground)
    for (y0, y1, col) in ((748, 866, C('5e3018')), (778, 894, C('6e3a22'))):
        pts = []
        for i in range(25):
            t = i / 24
            pts.append((828 - 392 * t,
                        y0 + (y1 - y0) * t + 13 * math.sin(t * 9.0)))
        cv.polyline(pts, 8, col)
    # hoofprints that stop at the post
    for (x, y) in ((726, 916), (656, 898), (588, 920), (520, 900),
                   (456, 920)):
        cv.ellipse(x, y, 16, 8, mix(SNOW_SHADOW, SKY_LOW, 0.25), -16)
        cv.ellipse(x + 26, y + 18, 16, 8, mix(SNOW_SHADOW, SKY_LOW, 0.25), -16)
    # loose strap dangling into the snow, bells and all
    cv.curve((478, 634), (420, 752), (478, 842), 25, RED_DK)
    cv.curve((478, 634), (420, 752), (478, 842), 18, RED)
    cv.curve((478, 842), (556, 872), (644, 856), 18, RED)
    bell(cv, 446, 766, 13)
    bell(cv, 530, 862, 13)
    bell(cv, 626, 854, 12)
    # THE GAG: big shiny carabiner clipping harness to the post ring
    cv.ellipse_ring(422, 618, 58, 29, 23, STEEL_DK, 8)
    cv.ellipse_ring(422, 618, 58, 29, 15, SILVER, 8)
    cv.arc(422, 618, 52, 195, 290, 5, C('ffffff'), ry=24)    # shine
    cv.circle(468, 636, 8, STEEL_DK)                          # hinge rivet
    # interlinked rings at both ends, drawn over the clip
    cv.ring(362, 612, 20, 16, STEEL_DK)
    cv.ring(362, 612, 20, 10, GOLD)
    cv.ring(484, 626, 20, 16, STEEL_DK)
    cv.ring(484, 626, 20, 10, GOLD)

    # ---- empty sleep bubbles rising from the nose (circles only) -----
    for (x, y, r) in ((238, 478, 13), (206, 424, 19), (162, 356, 27),
                      (108, 272, 37)):
        cv.ring(x, y, r, 7, C('bcd6f2'))
        cv.arc(x, y, r - 4, 200, 290, 5, C('ffffff'))

    # ---- foreground snow + sparkle ------------------------------------
    cv.ellipse(40, 1032, 280, 72, mix(SNOW_HI, SNOW_LO, 0.25))
    cv.ellipse(985, 1038, 300, 78, mix(SNOW_HI, SNOW_LO, 0.25))
    for _ in range(46):
        x, y = rng.uniform(10, 1014), rng.uniform(730, 1006)
        cv.circle(x, y, rng.choice((2.0, 2.6, 3.2)), C('ffffff'))
    for _ in range(26):                     # gentle falling snow
        x, y = rng.uniform(10, 1014), rng.uniform(10, 660)
        cv.circle(x, y, rng.choice((2.4, 3.2, 4.2)),
                  mix(SKY_LOW, C('ffffff'), 0.75))
    return cv


def downsample(cv):
    """2x2 box average -> 1024x1024 RGB bytes."""
    src, out = cv.px, bytearray(W * H * 3)
    stride = CW * 3
    for y in range(H):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * W * 3
        for x in range(W):
            i = r0 + x * 6
            j = r1 + x * 6
            out[o] = (src[i] + src[i + 3] + src[j] + src[j + 3] + 2) >> 2
            out[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4] + 2) >> 2
            out[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5] + 2) >> 2
            o += 3
    return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    row = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * row:(y + 1) * row]

    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data +
                struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff))

    ihdr = struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) +
            chunk(b'IDAT', zlib.compress(bytes(raw), 9)) +
            chunk(b'IEND', b''))


def main(argv):
    out_path = argv[1] if len(argv) > 1 else '/output/entry.png'
    data = png_bytes(downsample(draw()))
    if len(data) > 1024 * 1024:
        raise SystemExit(f'entry.png too large: {len(data)} bytes > 1 MiB')
    parent = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(parent, exist_ok=True)
    with open(out_path, 'wb') as f:
        f.write(data)
    print(f'wrote {out_path}: {W}x{H} PNG, {len(data)} bytes')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
