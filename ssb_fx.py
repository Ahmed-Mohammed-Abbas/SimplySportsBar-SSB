# -*- coding: utf-8 -*-
"""SimplySportsBar animations.

An animation is a short sequence of related images (frames) that plays in a
lane beside the bar: under a bar in the top half of the screen, above a bar
in the bottom half. The lane follows the bar:

* its length is the part of the bar that shows the match (or the whole bar),
  and its ends follow the bar's outline on that edge (rounded corners, pill
  ends, the slanted sides);
* the ball, net, cards and text plate are sized from the bar's height.

The pitch is seen from above, so the same pictures work on both sides of the
bar. Every frame is drawn in pure Python from small pre-drawn pieces
(sprites) and written as a PNG. Frames that repeat (pauses) share one file,
so a four-second animation is usually 50-90 small files. The plugin shows
them one after another, 25 per second.

No Enigma2 imports: animations can be built and checked anywhere.
"""
from __future__ import absolute_import, division, print_function

import os
import json
import math
import random
import shutil
import struct
import zlib
import hashlib

try:
    from . import ssb_draw as D
    from . import ssb_layout as LAY
    from . import ssb_players as PL
except (ImportError, ValueError):
    import ssb_draw as D
    import ssb_layout as LAY
    import ssb_players as PL

FX_DIR = "/tmp/SimplySportsBar/fx"
FPS = 25
VERSION = 2
MAX_FRAMES = 220
KEEP_ANIMS = 8
SPEEDS = {"slow": 1.35, "normal": 1.0, "fast": 0.72}
KINDS = ("goal", "var", "red", "kickoff", "halftime", "second", "fulltime")
RED = "E53935"
GOLD = "FFD54F"


def _r(v):
    return int(round(v))


def _clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def _ease_out(t, p=2.0):
    t = _clamp(t, 0.0, 1.0)
    return 1.0 - (1.0 - t) ** p


def _ease_in_out(t):
    t = _clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _rgbf(h):
    r, g, b = D.hex_rgb(h)
    return (r / 255.0, g / 255.0, b / 255.0)


def _mixf(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def _valid_hex(h):
    h = (h or "").lstrip("#")[-6:]
    if len(h) != 6:
        return None
    try:
        int(h, 16)
    except ValueError:
        return None
    return h.upper()


def vivid(h, fallback="FFD54F"):
    """A team colour that shows up on a TV picture (too dark ones are lifted)."""
    h = _valid_hex(h) or fallback
    lum = D.luminance(h)
    if lum < 0.035:
        return D.lighten(h, 0.55)
    if lum < 0.08:
        return D.lighten(h, 0.30)
    return h


# ---------------------------------------------------------------------------
# sprites
# ---------------------------------------------------------------------------
_ALPHA_T = [bytes(bytearray([(v * k + 8) // 16 for v in range(256)])) for k in range(17)]


def _row_span(row):
    a = bytearray(row[3::4])
    n = len(a)
    lo = n - len(a.lstrip(b"\x00"))
    hi = len(a.rstrip(b"\x00"))
    return (lo, hi) if hi > lo else None


class Sprite(object):
    """A small RGBA picture (straight alpha) kept as rows of bytes."""

    def __init__(self, w, h, rows):
        self.w, self.h = int(w), int(h)
        self.rows = [bytes(r) for r in rows]
        self.spans = [_row_span(r) for r in self.rows]
        self._fade = {}

    def faded(self, alpha):
        k = int(round(alpha * 16))
        if k >= 16:
            return self.rows
        if k <= 0:
            return None
        rows = self._fade.get(k)
        if rows is None:
            rows = []
            t = _ALPHA_T[k]
            for r in self.rows:
                b = bytearray(r)
                b[3::4] = bytes(b[3::4]).translate(t)
                rows.append(bytes(b))
            self._fade[k] = rows
        return rows

    def mirrored(self):
        out = []
        for r in self.rows:
            b = bytearray(r)
            o = bytearray(len(b))
            for c in range(4):
                o[c::4] = b[c::4][::-1]
            out.append(o)
        return Sprite(self.w, self.h, out)

    def flipped(self):
        return Sprite(self.w, self.h, self.rows[::-1])


def raster(w, h, fn, ss=2):
    """Sprite from fn(x, y) -> (r, g, b, a) floats (0-1, straight alpha) or None,
    with ss x ss samples per pixel for smooth edges."""
    w, h = max(1, int(w)), max(1, int(h))
    offs = [(i + 0.5) / ss for i in range(ss)]
    n = float(ss * ss)
    rows = []
    for py in range(h):
        row = bytearray(w * 4)
        for px in range(w):
            R = G = B = A = 0.0
            for oy in offs:
                yy = py + oy
                for ox in offs:
                    c = fn(px + ox, yy)
                    if c is None:
                        continue
                    a = c[3]
                    if a <= 0.0:
                        continue
                    R += c[0] * a
                    G += c[1] * a
                    B += c[2] * a
                    A += a
            if A <= 0.0:
                continue
            i = px * 4
            row[i] = min(255, int(R / A * 255.0 + 0.5))
            row[i + 1] = min(255, int(G / A * 255.0 + 0.5))
            row[i + 2] = min(255, int(B / A * 255.0 + 0.5))
            row[i + 3] = min(255, int(A / n * 255.0 + 0.5))
        rows.append(row)
    return Sprite(w, h, rows)


_SOLIDS = {}


def solid(w, h, rgb, alpha=1.0):
    w, h = max(1, int(w)), max(1, int(h))
    key = (w, h, rgb, round(alpha, 3))
    spr = _SOLIDS.get(key)
    if spr is None:
        r, g, b = D.hex_rgb(rgb)
        px = bytes(bytearray([r, g, b, _clamp(_r(alpha * 255), 0, 255)]))
        spr = Sprite(w, h, [px * w] * h)
        if len(_SOLIDS) > 400:
            _SOLIDS.clear()
        _SOLIDS[key] = spr
    return spr


_MEM = {}


def _spr_path(key):
    return os.path.join(FX_DIR, "sprites", key + ".bin")


def _load_sprite(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
        if data[:4] != b"SSBS":
            return None
        w, h = struct.unpack(">HH", data[4:8])
        st = w * 4
        if len(data) != 8 + st * h:
            return None
        return Sprite(w, h, [data[8 + i * st:8 + (i + 1) * st] for i in range(h)])
    except Exception:
        return None


def _save_sprite(path, spr):
    try:
        d = os.path.dirname(path)
        if not os.path.isdir(d):
            os.makedirs(d)
        tmp = "%s.%d.%x.part" % (path, os.getpid(), id(spr))
        with open(tmp, "wb") as f:
            f.write(b"SSBS" + struct.pack(">HH", spr.w, spr.h) + b"".join(spr.rows))
        os.rename(tmp, path)
    except Exception:
        pass


def cached(name, args, make, disk=True):
    """A sprite from memory, from the /tmp cache, or drawn now."""
    key = "%s_%s" % (name, hashlib.md5(repr((VERSION, args)).encode("utf-8")).hexdigest()[:14])
    spr = _MEM.get(key)
    if spr is not None:
        return spr
    path = _spr_path(key)
    spr = _load_sprite(path) if disk else None
    if spr is None:
        spr = make()
        if disk:
            _save_sprite(path, spr)
    if len(_MEM) > 600:
        _MEM.clear()
    _MEM[key] = spr
    return spr


# --- the ball -----------------------------------------------------------------
PHI = (1.0 + 5 ** 0.5) / 2.0
BALL_STEPS = 8            # frames for 72 degrees: the ball looks the same every fifth of a turn
_TAN_V = 0.3656           # gnomonic radius of a pentagon corner on a truncated icosahedron
_FACES = None


def _norm(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _faces():
    """Pentagon centres of a football, one of them facing the viewer, with each
    pentagon's corner direction (towards a neighbouring pentagon)."""
    global _FACES
    if _FACES is not None:
        return _FACES
    vs = []
    for a in (-1.0, 1.0):
        for b in (-1.0, 1.0):
            vs += [(0.0, a, b * PHI), (a, b * PHI, 0.0), (b * PHI, 0.0, a)]
    vs = [_norm(v) for v in vs]
    v0 = _norm((0.0, 1.0, PHI))
    k = _norm(_cross(v0, (0.0, 0.0, 1.0)))
    th = math.acos(_clamp(v0[2], -1.0, 1.0))
    ct, st = math.cos(th), math.sin(th)

    def rot(v):
        kv = _cross(k, v)
        kd = _dot(k, v)
        return tuple(v[i] * ct + kv[i] * st + k[i] * kd * (1 - ct) for i in range(3))
    vs = [rot(v) for v in vs]
    faces = []
    for c in vs:
        nb = max((o for o in vs if o is not c), key=lambda o: _dot(o, c))
        dd = _dot(nb, c)
        e1 = _norm(tuple(nb[i] - dd * c[i] for i in range(3)))
        e2 = _cross(c, e1)
        faces.append((c, e1, e2))
    _FACES = faces
    return faces


def ball_sprite(d, idx):
    """Football of diameter d, turned by idx/BALL_STEPS of 72 degrees, lit from the top left."""
    idx = idx % BALL_STEPS

    def make():
        faces = _faces()
        ang = math.radians(72.0 * idx / BALL_STEPS)
        ca, sa = math.cos(ang), math.sin(ang)
        R = d / 2.0
        W = d + 2
        c0 = W / 2.0
        Lx, Ly, Lz = _norm((-0.45, -0.62, 0.64))
        Hx, Hy, Hz = _norm((Lx, Ly, Lz + 1.0))
        rin = _TAN_V * math.cos(math.radians(36))
        nrm = [(math.cos(math.radians(36 + 72 * j)), math.sin(math.radians(36 + 72 * j))) for j in range(5)]
        seam = 0.028 + 0.35 / R
        halo = (1.0 + 1.3 / R) ** 2
        step = math.radians(72)

        def fn(x, y):
            u = (x - c0) / R
            v = (y - c0) / R
            q = u * u + v * v
            if q >= 1.0:
                return (0.07, 0.08, 0.10, 0.5) if q < halo else None
            z = math.sqrt(1.0 - q)
            pu = u * ca - v * sa
            pv = u * sa + v * ca
            best, f = -2.0, None
            for fc in faces:
                c = fc[0]
                dd = pu * c[0] + pv * c[1] + z * c[2]
                if dd > best:
                    best, f = dd, fc
            e1, e2 = f[1], f[2]
            X = (pu * e1[0] + pv * e1[1] + z * e1[2]) / best
            Y = (pu * e2[0] + pv * e2[1] + z * e2[2]) / best
            inside = True
            for nx, ny in nrm:
                if X * nx + Y * ny > rin:
                    inside = False
                    break
            if inside:
                base = (0.10, 0.10, 0.12)
            else:
                tk = round(math.atan2(Y, X) / step) * step
                along = X * math.cos(tk) + Y * math.sin(tk)
                perp = abs(-X * math.sin(tk) + Y * math.cos(tk))
                base = (0.64, 0.66, 0.70) if (along > _TAN_V * 0.92 and perp < seam) else (0.97, 0.97, 0.98)
            lam = u * Lx + v * Ly + z * Lz
            sh = 0.38 + 0.68 * (lam if lam > 0 else 0.0)
            sp = u * Hx + v * Hy + z * Hz
            sp = (sp ** 26) * 0.55 if sp > 0 else 0.0
            rim = 0.78 + 0.22 * z
            return (min(1.0, base[0] * sh * rim + sp), min(1.0, base[1] * sh * rim + sp),
                    min(1.0, base[2] * sh * rim + sp), 1.0)
        return raster(W, W, fn, 2)
    return cached("ball", (d, idx), make)


def shadow_sprite(d):
    def make():
        R = d / 2.0 + 0.5
        W = int(math.ceil(2 * R + 4))
        c0 = W / 2.0

        def fn(x, y):
            dist = math.hypot(x - c0, y - c0)
            if dist > R:
                return None
            return (0.0, 0.0, 0.0, 0.40 * min(1.0, (R - dist) / 2.5))
        return raster(W, W, fn, 2)
    return cached("shadow", (d,), make)


# --- the goal (seen from above) ---------------------------------------------------
NET_LEVELS = 5


class NetGeom(object):
    def __init__(self, d, gh):
        self.pr = max(1.8, d * 0.12)                 # post radius
        self.depth = d * 1.10                        # net depth behind the line
        self.bmax = d * 0.55                         # how far the net bulges
        self.gh = gh                                 # goal width (mouth)
        self.gl = self.pr + 1.5                      # goal line x in the sprite
        self.w = int(math.ceil(self.gl + self.depth + self.bmax + 2.5))
        self.h = int(math.ceil(gh + 2 * self.pr + 3))
        self.y0 = self.pr + 1.5
        self.y1 = self.y0 + gh


def net_sprite(d, gh, level):
    """Goal on the right-hand end (the ball comes from the left); level = bulge 0..NET_LEVELS-1."""
    G = NetGeom(d, gh)

    def make():
        bulge = level / float(NET_LEVELS - 1)
        yc = (G.y0 + G.y1) / 2.0
        hg = G.gh / 2.0
        cell = max(3.2, d * 0.21)
        gl, y0, y1, pr = G.gl, G.y0, G.y1, G.pr

        def dep(y):
            t = (y - yc) / hg
            b = bulge * G.bmax * max(0.0, 1.0 - (t / 0.8) ** 2)
            return G.depth * (1.0 - 0.22 * t * t) + b

        def fn(x, y):
            for py in (y0, y1):
                dd = math.hypot(x - gl, y - py)
                if dd <= pr + 0.8:
                    return (1.0, 1.0, 1.0, 1.0) if dd < pr - 0.6 else (0.10, 0.10, 0.12, 0.85)
            if y < y0 or y > y1 or x < gl - 1.6:
                return None
            if x <= gl + 1.1:
                if x < gl - 0.9:
                    return (0.10, 0.10, 0.12, 0.6)
                return (0.98, 0.98, 0.98, 0.97)          # crossbar
            dx = x - gl
            dd = dep(y)
            if dx > dd + 0.9:
                return None
            if dx > dd - 0.9:
                return (0.94, 0.95, 0.97, 0.85)          # back of the net
            if y < y0 + 0.9 or y > y1 - 0.9:
                return (0.94, 0.95, 0.97, 0.80)          # side netting
            s = dx / dd * G.depth
            a1 = (s + (y - y0)) / cell
            a2 = (s - (y - y0)) / cell
            f = min(abs(a1 - round(a1)), abs(a2 - round(a2))) * cell
            if f < 0.55:
                return (0.95, 0.96, 0.98, 0.60)
            return (1.0, 1.0, 1.0, 0.10)
        return raster(G.w, G.h, fn, 2)
    return cached("net", (d, _r(gh), level), make)


# --- cards, whistle, marks ----------------------------------------------------------
def card_sprite(ch, scale, angle):
    """Red card (height ch) at a scale and tilt (degrees)."""
    scale = round(scale, 2)
    angle = int(round(angle))

    def make():
        w, h = ch * 0.68 * scale, ch * scale
        rr = max(1.0, w * 0.14)
        side = int(math.ceil(math.hypot(w, h))) + 5
        c0 = side / 2.0
        a = math.radians(-angle)
        ca, sa = math.cos(a), math.sin(a)
        top, bot = _rgbf("F44336"), _rgbf("B71C1C")

        def fn(x, y):
            dx, dy = x - c0, y - c0
            lx = dx * ca - dy * sa
            ly = dx * sa + dy * ca
            qx = abs(lx) - (w / 2.0 - rr)
            qy = abs(ly) - (h / 2.0 - rr)
            dist = math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - rr
            if dist > 1.4:
                return None
            if dist > 0.0:
                return (0.04, 0.04, 0.05, 0.55 * (1.0 - dist / 1.4))
            col = _mixf(top, bot, _clamp((ly + h / 2.0) / h, 0.0, 1.0))
            if lx + 0.45 * ly < -w * 0.05 and dist < -1.2:
                col = _mixf(col, (1.0, 1.0, 1.0), 0.14)
            return col + (1.0,)
        return raster(side, side, fn, 2)
    return cached("card", (_r(ch), scale, angle), make)


def whistle_sprite(s):
    """Referee's whistle (size s), mouthpiece to the right."""
    def make():
        R = s * 0.34
        tl = s * 0.98
        th = s * 0.36
        W = int(math.ceil(R + tl + 4))
        H = int(math.ceil(2 * R + 4))
        cx, cy = R + 2.0, H - R - 2.0
        tx0, tx1 = cx, cx + tl
        ty0, ty1 = cy - R, cy - R + th
        light, dark = _rgbf("F4F6FA"), _rgbf("8A93A0")

        def fn(x, y):
            dc = math.hypot(x - cx, y - cy) - R
            qx = max(tx0 - x, x - tx1, 0.0)
            qy = max(ty0 - y, y - ty1, 0.0)
            inside_t = tx0 <= x <= tx1 and ty0 <= y <= ty1
            dt = -min(x - tx0, tx1 - x, y - ty0, ty1 - y) if inside_t else math.hypot(qx, qy)
            dist = min(dc, dt)
            if dist > 1.3:
                return None
            if dist > 0.0:
                return (0.10, 0.11, 0.13, 0.85 * (1.0 - dist / 1.3))
            if tx0 + s * 0.06 <= x <= tx0 + s * 0.30 and y <= ty0 + s * 0.11 and dt <= 0:
                return (0.16, 0.17, 0.20, 1.0)         # the opening
            if x > tx1 - s * 0.16 and dt <= 0 and dc > 0:
                return (0.22, 0.23, 0.26, 1.0)         # mouthpiece
            t = _clamp((y - (cy - R)) / (2 * R), 0.0, 1.0)
            col = _mixf(light, dark, t)
            if abs(y - (cy - R * 0.55)) < max(0.8, s * 0.04):
                col = _mixf(col, (1.0, 1.0, 1.0), 0.6)
            return col + (1.0,)
        return raster(W, H, fn, 2)
    return cached("whistle", (_r(s),), make)


def waves_sprite(s, n):
    """n (1-3) sound waves to the left of the whistle; the sprite's right-middle
    point is the whistle chamber centre."""
    def make():
        R = s * 0.34
        radii = [R * 1.50, R * 2.05, R * 2.60][:max(1, min(3, n))]
        t = max(1.4, s * 0.075)
        rmax = R * 2.60 + t + 2
        W = int(math.ceil(rmax))
        span = math.radians(40)
        H = int(math.ceil(2 * rmax * math.sin(span) + 4))
        cx, cy = float(W), H / 2.0

        def fn(x, y):
            dist = math.hypot(x - cx, y - cy)
            ang = abs(math.atan2(y - cy, cx - x))
            if ang > span:
                return None
            fade = min(1.0, (span - ang) / 0.18)
            for rr in radii:
                e = abs(dist - rr)
                if e < t / 2.0:
                    return (1.0, 1.0, 1.0, 0.95 * fade)
                if e < t / 2.0 + 1.0:
                    return (0.08, 0.08, 0.10, 0.55 * fade)
            return None
        return raster(W, H, fn, 2)
    return cached("waves", (_r(s), n), make)


def ring_sprite(radius, thick, color, alpha):
    alpha = round(alpha, 2)

    def make():
        W = int(math.ceil(2 * (radius + thick) + 3))
        c0 = W / 2.0
        col = _rgbf(color)

        def fn(x, y):
            e = abs(math.hypot(x - c0, y - c0) - radius)
            if e > thick / 2.0 + 0.5:
                return None
            return col + (alpha * min(1.0, (thick / 2.0 + 0.5 - e)),)
        return raster(W, W, fn, 2)
    return cached("ring", (_r(radius), round(thick, 1), color, alpha), make)


def confetti_sprite(size, color, rot):
    def make():
        w, h = max(2.2, size), max(1.4, size * 0.55)
        side = int(math.ceil(math.hypot(w, h))) + 2
        c0 = side / 2.0
        a = math.radians(rot * 45)
        ca, sa = math.cos(a), math.sin(a)
        col = _rgbf(color)
        shade = _mixf(col, (0.0, 0.0, 0.0), 0.25)

        def fn(x, y):
            dx, dy = x - c0, y - c0
            lx = dx * ca - dy * sa
            ly = dx * sa + dy * ca
            if abs(lx) <= w / 2.0 and abs(ly) <= h / 2.0:
                return (shade if ly > 0 else col) + (1.0,)
            return None
        return raster(side, side, fn, 3)
    return cached("conf", (round(size, 1), color, rot % 4), make, disk=False)


def centre_sprite(lh, rc):
    """Halfway line, centre circle and spot (faint white), lane-high."""
    def make():
        W = int(math.ceil(2 * rc + 4))
        H = int(lh)
        cx, cy = W / 2.0, H / 2.0
        t = max(1.2, lh * 0.03)

        def fn(x, y):
            dist = math.hypot(x - cx, y - cy)
            if abs(dist - rc) < t / 2.0 or abs(x - cx) < t / 2.0 or dist < t * 1.4:
                return (1.0, 1.0, 1.0, 0.62)
            if abs(dist - rc) < t / 2.0 + 0.9 or abs(x - cx) < t / 2.0 + 0.9:
                return (0.0, 0.0, 0.0, 0.25)
            return None
        return raster(W, H, fn, 2)
    return cached("centre", (_r(lh), _r(rc)), make)


def cross_sprite(size, progress):
    """Red X (VAR: no goal), drawn up to `progress` (0-1): first stroke, then the second."""
    progress = round(progress, 2)

    def make():
        S = int(math.ceil(size)) + 4
        t = max(2.4, size * 0.14)
        a0, a1 = 2 + size * 0.12, 2 + size * 0.88
        strokes = [((a0, a0), (a1, a1)), ((a1, a0), (a0, a1))]
        red, white = _rgbf(RED), (1.0, 1.0, 1.0)

        def seg(x, y, p, q, frac):
            if frac <= 0:
                return 99.0
            ex, ey = p[0] + (q[0] - p[0]) * frac, p[1] + (q[1] - p[1]) * frac
            vx, vy = ex - p[0], ey - p[1]
            L2 = vx * vx + vy * vy or 1e-9
            u = _clamp(((x - p[0]) * vx + (y - p[1]) * vy) / L2, 0.0, 1.0)
            return math.hypot(x - (p[0] + vx * u), y - (p[1] + vy * u))

        def fn(x, y):
            f1 = _clamp(progress * 2.0, 0.0, 1.0)
            f2 = _clamp(progress * 2.0 - 1.0, 0.0, 1.0)
            dist = min(seg(x, y, strokes[0][0], strokes[0][1], f1), seg(x, y, strokes[1][0], strokes[1][1], f2))
            if dist < t / 2.0:
                return red + (1.0,)
            if dist < t / 2.0 + 1.2:
                return white + (0.95,)
            return None
        return raster(S, S, fn, 2)
    return cached("cross", (_r(size), progress), make)


def plate_sprite(w, h, bg, stripe, alpha=230, side="left"):
    """Text plate (pill) with the team colour as its cap where the text starts."""
    def make():
        spec = {"shape": "pill", "fill": D.rgba(D.lighten(bg, 0.06), alpha), "fill2": D.rgba(bg, alpha),
                "gloss": 0.2, "border": 1, "border_color": D.rgba(stripe, 200),
                "stripes": [(side, max(3, _r(h * 0.30)), D.rgba(stripe))]}
        return Sprite(w, h, D.render_rows(w, h, spec))
    return cached("plate", (_r(w), _r(h), bg, stripe, alpha, side), make)


_TRAILS = {}


def trail_sprite(length, thick, color, direction):
    """Fading streak behind a moving ball; the bright end is the ball's end."""
    length = max(6, int(length) // 6 * 6)
    thick = max(2, int(thick))
    key = (length, thick, color, direction > 0)
    spr = _TRAILS.get(key)
    if spr is not None:
        return spr
    r, g, b = D.hex_rgb(color)
    rows = []
    for j in range(thick):
        tj = abs((j + 0.5) - thick / 2.0) / (thick / 2.0)
        vk = max(0.0, 1.0 - tj * tj)
        row = bytearray(length * 4)
        for i in range(length):
            t = (i + 0.5) / length
            if direction < 0:
                t = 1.0 - t
            a = int(255 * 0.62 * t * t * vk)
            row[i * 4:i * 4 + 4] = bytearray((r, g, b, a))
        rows.append(row)
    spr = Sprite(length, thick, rows)
    if len(_TRAILS) > 200:
        _TRAILS.clear()
    _TRAILS[key] = spr
    return spr


# ---------------------------------------------------------------------------
# frames
# ---------------------------------------------------------------------------
def _over_row(src, dst):
    out = bytearray(dst)
    s = bytearray(src)
    for i in range(0, len(s), 4):
        sa = s[i + 3]
        if not sa:
            continue
        da = out[i + 3]
        if sa == 255 or not da:
            out[i:i + 4] = s[i:i + 4]
            continue
        k = da * (255 - sa) // 255
        ra = sa + k
        out[i] = (s[i] * sa + out[i] * k) // ra
        out[i + 1] = (s[i + 1] * sa + out[i + 1] * k) // ra
        out[i + 2] = (s[i + 2] * sa + out[i + 2] * k) // ra
        out[i + 3] = ra
    return out


class Canvas(object):
    """One frame. Rows carry PNG's filter byte, so encoding is a single compress."""

    def __init__(self, w, h):
        self.w, self.h = int(w), int(h)
        self.st = self.w * 4 + 1
        self.buf = bytearray(self.st * self.h)
        self.zero = bytearray(self.w * 4)

    def blit(self, spr, x0, y0, alpha=1.0):
        rows = spr.rows if alpha >= 0.97 else spr.faded(alpha)
        if rows is None:
            return
        W, H, st, buf, zero = self.w, self.h, self.st, self.buf, self.zero
        x0, y0 = int(x0), int(y0)
        for j in range(spr.h):
            y = y0 + j
            if y < 0 or y >= H:
                continue
            sp = spr.spans[j]
            if sp is None:
                continue
            a, b = sp
            if x0 + a < 0:
                a = -x0
            if x0 + b > W:
                b = W - x0
            if b <= a:
                continue
            src = rows[j][a * 4:b * 4]
            o = y * st + 1 + (x0 + a) * 4
            n = (b - a) * 4
            dst = buf[o:o + n]
            if dst == zero[:n]:
                buf[o:o + n] = src
            else:
                buf[o:o + n] = _over_row(src, dst)

    def png(self):
        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 6, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + D._chunk(b"IHDR", ihdr) +
                D._chunk(b"IDAT", zlib.compress(bytes(self.buf), 3)) + D._chunk(b"IEND", b""))


# ---------------------------------------------------------------------------
# the lane beside the bar
# ---------------------------------------------------------------------------
class Geo(object):
    """Where an animation plays (desktop pixels) and its sizes."""

    def key(self):
        return (self.x, self.y, self.w, self.h, self.side, self.d, self.ph, _r(self.hx), _r(self.ax))


def lane_size(H, sy):
    """(ball size, text plate height, lane height, gap to the bar) for a bar H pixels high."""
    d = _clamp(_r(H * 0.44), max(12, _r(15 * sy)), max(12, _r(42 * sy)))
    d += d % 2
    ph = _clamp(_r(d * 1.2), _r(26 * sy), _r(46 * sy))
    lh = max(_r(H * 1.08), _r(d * 2.15), ph + 2 * max(2, _r(4 * sy)))
    return d, ph, lh, max(1, _r(2 * sy))


def _side_lane(L, slot, dw, dh):
    """A vertical bar: the lane runs beside the match's card, on the side away from the screen edge."""
    sy = L.sy
    R = (slot or {}).get("row_h") or getattr(L, "row_h", 40)
    d, ph, lh, gap = lane_size(R * 1.05, sy)
    gap = max(gap, _r(8 * L.sx))
    left = L.x + L.w / 2.0 < dw / 2.0
    room = (dw - (L.x + L.w) - gap) if left else (L.x - gap)
    w = min(room - max(2, _r(16 * L.sx)), max(_r(L.w * 1.5), _r(14 * d)))
    if w < 7 * d:
        return None
    G = Geo()
    G.side, G.d, G.ph, G.sx, G.sy = "beside", d, ph, L.sx, sy
    G.w, G.h = _r(w), lh
    G.x = _r(L.x + L.w + gap) if left else _r(L.x - gap - w)
    cy = L.y + ((slot["y0"] + slot["y1"]) / 2.0 if slot is not None and "y1" in slot else L.h / 2.0)
    G.y = _clamp(_r(cy - lh / 2.0), 0, max(0, dh - lh))
    G.cy = lh / 2.0
    G.edge_y = float(lh)
    G.hx = _clamp(G.w * 0.2, d * 1.2, G.w - d * 1.2)
    G.ax = _clamp(G.w * 0.8, d * 1.2, G.w - d * 1.2)
    return G


def lane(L, slot=None, path="match", side="auto", dw=1920, dh=1080):
    """Lane for the match shown in `slot` (a layout slot), or for the whole bar.

    L is the bar's Layout. Returns a Geo, or None when there is no room."""
    if getattr(L, "vertical", False):
        return _side_lane(L, slot, dw, dh)
    H, W = L.h, L.w
    sy = L.sy
    d, ph, lh, gap = lane_size(getattr(L, "lane_h", H), sy)      # sized by the match row, not the timeline
    if side not in ("above", "below"):
        side = "below" if L.y + H / 2.0 < dh / 2.0 else "above"

    def fits(sd):
        return (L.y + H + gap + lh <= dh) if sd == "below" else (L.y - gap - lh >= 0)
    if not fits(side):
        side = "above" if side == "below" else "below"
        if not fits(side):
            return None
    shp = D.Shape(W, H, getattr(L, "shape", "rect"), getattr(L, "radius", 0), getattr(L, "slant", 0))
    span = shp.span(H - 1.0 if side == "below" else 1.0) or (0.0, float(W))
    m = max(2.0, d * 0.15)
    ex0, ex1 = span[0] + m, span[1] - m
    whole = (ex0, ex1)
    p0, p1 = whole
    if path == "match" and slot is not None and "x1" in slot:
        p0, p1 = max(ex0, slot["x0"] + m), min(ex1, slot["x1"] - m)
        if p1 - p0 < 7 * d:          # too short for this match: use the whole bar
            p0, p1 = whole
    if p1 - p0 < 6 * d:
        return None
    G = Geo()
    G.side, G.d, G.ph, G.sx, G.sy = side, d, ph, L.sx, sy
    G.w, G.h = _r(p1 - p0), lh
    G.x = _clamp(_r(L.x + p0), 0, max(0, dw - G.w))
    G.y = (L.y + H + gap) if side == "below" else (L.y - gap - lh)
    G.cy = lh / 2.0
    G.edge_y = 0.0 if side == "below" else float(lh)      # the bar's edge, in lane pixels
    if slot is not None and "x1" in slot:
        sw = slot["x1"] - slot["x0"]
        hx, ax = slot["x0"] + sw * 0.2 - p0, slot["x0"] + sw * 0.8 - p0
    else:
        hx, ax = G.w * 0.2, G.w * 0.8
    G.hx = _clamp(hx, d * 1.2, G.w - d * 1.2)
    G.ax = _clamp(ax, d * 1.2, G.w - d * 1.2)
    return G


# ---------------------------------------------------------------------------
# storyboards: per frame, what goes where
# ---------------------------------------------------------------------------
class Story(object):
    """Base: frames are lists of (sprite, x, y, alpha). Text (a widget in the
    plugin) shows from frame text_from to text_to over the plate."""

    def __init__(self, G, ev, theme, opts):
        self.G, self.ev, self.theme, self.opts = G, ev, theme, opts
        self.k = SPEEDS.get(opts.get("speed", "normal"), 1.0)
        self.frames = []
        self.text = u""
        self.text_rect = None
        self.text_from = self.text_to = -1
        self.font_px = _r(G.ph * 0.60)
        self.rnd = random.Random(repr((ev.get("kind"), ev.get("side"), G.key())))
        side = ev.get("side") or "h"
        c = ev.get("colors") or {}
        self.team = vivid(c.get(side), theme.get("accent", GOLD))
        self.team2 = vivid(c.get(side + "2"), "FFFFFF")
        if self.team2 == self.team:
            self.team2 = "FFFFFF"

    def n(self, secs):
        return max(1, _r(secs * FPS * self.k))

    # helpers ---------------------------------------------------------------
    @staticmethod
    def at(spr, cx, cy, alpha=1.0):
        return (spr, _r(cx - spr.w / 2.0), _r(cy - spr.h / 2.0), alpha)

    def plate(self, cx, stripe, texts, max_w=None):
        """Choose the longest text that fits, place the plate centred on cx."""
        G = self.G
        ph = G.ph
        pad_l, pad_r = _r(ph * 0.55), _r(ph * 0.45)
        max_w = max_w or G.w * 0.66
        text = u""
        for t in texts:
            if t and LAY.text_width(t, self.font_px) + pad_l + pad_r <= max_w:
                text = t
                break
        if not text:
            text = LAY.fit_text([t for t in texts if t][-1:] or [u""], max_w - pad_l - pad_r, self.font_px)
        rtl = any(u"\u0600" <= ch <= u"\u06ff" for ch in text)
        if rtl:                                   # Arabic starts on the right: the cap goes there
            pad_l, pad_r = pad_r, pad_l
        pw = _r(min(max_w, max(ph * 2.6, LAY.text_width(text, self.font_px) + pad_l + pad_r + ph * 0.2)))
        x0 = _r(_clamp(cx - pw / 2.0, 1, G.w - pw - 1))
        y0 = _r(G.cy - ph / 2.0)
        spr = plate_sprite(pw, ph, self.theme.get("bg", "111827"), stripe, side="right" if rtl else "left")
        self.text = text
        self.text_rect = (x0 + pad_l, y0, pw - pad_l - pad_r, ph)
        return spr, x0, y0

    def confetti(self, f, f0, ox, oy, dirx, colors, count=26, life=(22, 34), spread=1.0):
        """Particles thrown from (ox, oy) at frame f0, mostly towards dirx."""
        if f < f0 or not self.opts.get("confetti", True):
            return []
        out = []
        G = self.G
        rnd = random.Random(repr((f0, _r(ox), count)))
        size = max(2.4, G.d * 0.24)
        for i in range(count):
            ang = (rnd.random() - 0.5) * 2.6 * spread
            sp = (2.2 + rnd.random() * 4.6) * G.d / FPS * (1.0 / self.k)
            vx = math.cos(ang) * sp * dirx
            vy = math.sin(ang) * sp * 1.25
            lf = rnd.randint(*life)
            t = f - f0
            if t >= lf:
                continue
            drag = 0.90
            dist = (1 - drag ** t) / (1 - drag)
            x = ox + vx * dist
            y = oy + vy * dist + 0.04 * G.d * t * (1 if i % 2 else -1) * 0.3
            a = 1.0 if t < lf - 8 else max(0.0, (lf - t) / 8.0)
            col = colors[i % len(colors)]
            spr = confetti_sprite(size * (0.8 + 0.4 * (i % 3) / 2.0), col, (i + t // 2) % 4)
            out.append(self.at(spr, x, y, a))
        return out

    def ring(self, f, f0, cx, cy, color, frames=7):
        t = f - f0
        if t < 0 or t >= frames:
            return []
        G = self.G
        rmax = G.h / 2.0 - 1.5
        r = rmax * (0.35 + 0.65 * _ease_out((t + 1) / float(frames)))
        a = 0.85 * (1.0 - t / float(frames))
        spr = ring_sprite(r, max(1.6, G.d * 0.10), color, round(a * 8) / 8.0)
        return [self.at(spr, cx, cy, 1.0)]

    def build(self):
        raise NotImplementedError


class Roller(object):
    """Turns the ball as it rolls (a 72-degree pattern in BALL_STEPS steps)."""

    def __init__(self, d):
        self.d = d
        self.ang = 0.0
        self.last = None

    def idx(self, x):
        if self.last is not None:
            step = (x - self.last) / (self.d / 2.0) * 0.55
            step = _clamp(step, -0.47, 0.47)          # at most ~27 degrees a frame
            self.ang += math.degrees(step)
        self.last = x
        return int(round(self.ang / (72.0 / BALL_STEPS))) % BALL_STEPS


# ---------------------------------------------------------------------------
# side view: the strip beside the bar seen from the stands (players, goal, ball)
# ---------------------------------------------------------------------------
SHOTS = ("strike", "flick", "bicycle", "header", "chip", "volley")
CELEBRATIONS = ("slide", "jump", "backflip", "siuu", "sky")
GOAL_CLIPS = ("run", "strike", "chip", "volley", "flick", "bicycle", "header", "slide", "slide_pump", "jump",
              "backflip", "siuu", "sky", "hold_slide", "hold_siuu", "hold_sky", "stand", "ref_tv", "ref_card",
              "stand_front", "ref_point")


def _pick(seed, options, salt):
    h = int(hashlib.md5(("%s|%s" % (seed, salt)).encode("utf-8")).hexdigest()[:8], 16)
    return options[h % len(options)]


_TALLEST = []


def tallest():
    """Highest point any goal-animation pose reaches (figure units)."""
    if not _TALLEST:
        _TALLEST.append(max(PL.extent(PL.CLIPS[c])[0] for c in GOAL_CLIPS))
    return _TALLEST[0]


class Scene(object):
    """Sizes of the side view in a lane: the ground line near the bottom, one
    figure size for every motion (the highest jump still fits), ball and goal."""

    def __init__(self, G):
        self.w, self.lh = G.w, G.h
        self.yg = G.h - max(3, _r(G.h * 0.085))                     # ground line (room below for knees on the grass)
        self.Hf = max(16, int(min(G.h * 0.80, (self.yg - 1.5) / tallest())))
        self.db = max(10, _r(G.h * 0.19))
        self.db += self.db % 2
        self.rb = self.db / 2.0
        self.gh = max(14, _r(min(G.h * 0.84, self.Hf * 1.12)))


class SideGoalGeom(object):
    """A goal seen from the side: the near post on the goal line, the net behind it."""

    def __init__(self, gh):
        self.gh = float(gh)
        self.pw = max(2.0, gh * 0.065)
        self.depth = gh * 0.80
        self.roof = gh * 0.30
        self.bmax = gh * 0.26
        self.pl = self.pw / 2.0 + 1.5
        self.top = self.pw / 2.0 + 1.5
        self.ground = self.top + self.gh
        self.w = int(math.ceil(self.pl + self.depth + self.bmax + 3))
        self.h = int(math.ceil(self.ground + 2))

    def back(self, y, bulge=0.0):
        """x of the back of the net at row y (sprite pixels)."""
        t = _clamp((y - self.top) / self.gh, 0.0, 1.0)
        x = self.pl + self.roof + (self.depth - self.roof) * t
        if bulge:
            x += bulge * self.bmax * math.exp(-((t - 0.58) / 0.28) ** 2)
        return x


def side_goal_sprite(gh, level):
    """Goal at the right-hand end, from the side; level = how far the net bulges (0-4)."""
    S = SideGoalGeom(gh)

    def make():
        bulge = level / float(NET_LEVELS - 1)
        cell = max(3.0, gh * 0.12)
        hw = S.pw / 2.0

        def fn(x, y):
            if abs(x - S.pl) <= hw and S.top <= y <= S.ground:
                return (0.98, 0.98, 0.99, 1.0)                     # post
            if math.hypot(x - S.pl, y - S.top) <= hw * 1.25:
                return (0.98, 0.98, 0.99, 1.0)                     # crossbar end
            if abs(x - S.pl) <= hw + 1.0 and S.top - hw <= y <= S.ground:
                return (0.06, 0.07, 0.09, 0.6)                     # dark edge: shows on a white picture
            if y < S.top - 0.9 or y > S.ground or x < S.pl:
                return None
            xb = S.back(y, bulge)
            if x > xb + 0.9:
                return None
            if abs(y - S.top) < 0.9 and x <= S.pl + S.roof + 0.6:
                return (0.95, 0.96, 0.98, 0.88)                    # roof
            if x > xb - 0.9:
                return (0.95, 0.96, 0.98, 0.82)                    # back of the net
            if y > S.ground - 1.0:
                return (0.95, 0.96, 0.98, 0.55)
            if y < S.top:
                return None
            s = (x - S.pl) / max(1.0, xb - S.pl) * (S.back(y) - S.pl)
            a1 = (s + (y - S.top)) / cell
            a2 = (s - (y - S.top)) / cell
            if min(abs(a1 - round(a1)), abs(a2 - round(a2))) * cell < 0.5:
                return (0.95, 0.96, 0.98, 0.55)                    # mesh
            return (1.0, 1.0, 1.0, 0.08)
        return raster(S.w, S.h, fn, 2)
    return cached("sgoal", (_r(gh), level), make)


def ellipse_sprite(w, h, alpha):
    """Soft shadow on the ground."""
    w, h = max(3, _r(w)), max(2, _r(h))
    alpha = round(alpha, 2)

    def make():
        cx, cy, rx, ry = (w + 2) / 2.0, (h + 2) / 2.0, w / 2.0, h / 2.0

        def fn(x, y):
            q = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
            if q > 1.0:
                return None
            return (0.0, 0.0, 0.0, alpha * min(1.0, (1.0 - q) * 2.2))
        return raster(w + 2, h + 2, fn, 2)
    return cached("ell", (w, h, alpha), make, disk=False)


def sparkle_sprite(size, color="FFFFFF"):
    """Four-point sparkle (celebrations)."""
    size = max(4.0, round(size, 1))

    def make():
        S = int(math.ceil(size)) + 2
        c, r = S / 2.0, size / 2.0
        col = _rgbf(color)

        def fn(x, y):
            dx, dy = abs(x - c) / r, abs(y - c) / r
            if dx > 1.0 or dy > 1.0:
                return None
            v = math.sqrt(dx) + math.sqrt(dy)
            if v > 1.0:
                return None
            return _mixf(col, (1.0, 1.0, 1.0), 0.6 * (1.0 - v)) + (min(1.0, 0.45 + 1.8 * (1.0 - v)),)
        return raster(S, S, fn, 3)
    return cached("spark", (size, color), make, disk=False)


_GROUNDS = {}


def ground_sprite(w, alpha=0.24):
    """A hairline for the pitch, fading out at both ends."""
    w = max(4, int(w))
    spr = _GROUNDS.get((w, alpha))
    if spr is None:
        row = bytearray(w * 4)
        fade = max(4.0, w * 0.12)
        for i in range(w):
            a = alpha * min(1.0, (i + 0.5) / fade, (w - i - 0.5) / fade)
            row[i * 4:i * 4 + 4] = bytearray((255, 255, 255, int(255 * a)))
        spr = Sprite(w, 1, [row])
        _GROUNDS[(w, alpha)] = spr
    return spr


_PAINTED = {}


def player_sprite(Hf, p, palette, facing):
    """A pictogram player in a kit (facing +1: towards the right)."""
    g = PL.geometry(Hf, p, cache_dir=os.path.join(FX_DIR, "poses"))
    key = (id(g), tuple(sorted(palette.items())), facing)
    spr = _PAINTED.get(key)
    if spr is None:
        spr = Sprite(g.w, g.h, PL.paint(g, palette))
        spr.ox, spr.oy = g.ox, g.oy
        if facing < 0:
            m = spr.mirrored()
            m.ox, m.oy = g.w - g.ox, g.oy
            spr = m
        if len(_PAINTED) > 700:
            _PAINTED.clear()
        _PAINTED[key] = spr
    return spr


class SideStory(Story):
    """Helpers for the side-view animations."""

    def setup(self):
        G = self.G
        self.sc = sc = Scene(G)
        self.dirx = 1 if self.ev.get("side", "h") == "h" else -1
        self.SG = SideGoalGeom(sc.gh)
        self.u_line = sc.w - (self.SG.w - self.SG.pl) - 1           # the goal line, from the scorer's end
        self.ball = [ball_sprite(sc.db, i) for i in range(BALL_STEPS)]
        self.ground = ground_sprite(sc.w)
        self.kit = PL.kit(self.team, self.team2)
        self.ref_kit = PL.kit(self.team, None, ref=True)

    def X(self, u):
        return u if self.dirx > 0 else self.sc.w - u

    def nets(self):
        nets = [side_goal_sprite(self.sc.gh, i) for i in range(NET_LEVELS)]
        return [n.mirrored() for n in nets] if self.dirx < 0 else nets

    def net_op(self, spr, alpha=1.0):
        sg, sc = self.SG, self.sc
        x0 = self.X(self.u_line) - sg.pl if self.dirx > 0 else self.X(self.u_line) - (sg.w - sg.pl)
        return (spr, _r(x0), _r(sc.yg - sg.ground), alpha)

    def player_ops(self, p, u, facing, alpha=1.0, kit=None):
        sc = self.sc
        spr = player_sprite(sc.Hf, p, kit or self.kit, facing)
        x = self.X(u)
        lift = (p.get("y", PL.PELVIS) - PL.PELVIS) / 0.6 if p.get("view") != "front" or True else 0
        sh = ellipse_sprite(sc.Hf * 0.5, max(3, sc.Hf * 0.09), 0.34 * (1.0 - _clamp(lift, 0.0, 0.85)))
        return [(sh, _r(x - sh.w / 2.0), _r(sc.yg - sh.h / 2.0), alpha),
                (spr, _r(x - spr.ox), _r(sc.yg - spr.oy), alpha)]

    def ball_ops(self, u, h, idx, alpha=1.0):
        sc = self.sc
        x, y = self.X(u), sc.yg - h
        sh = ellipse_sprite(sc.db * 1.1, max(2, sc.db * 0.32), 0.32 * (1.0 - _clamp((h - sc.rb) / (sc.Hf * 0.9), 0.0, 0.85)))
        b = self.ball[idx]
        return [(sh, _r(x - sh.w / 2.0), _r(sc.yg - sh.h / 2.0), alpha), (b, _r(x - b.w / 2.0), _r(y - b.h / 2.0), alpha)]

    def contact(self, clip, i, part):
        """Ball centre (forward from the pelvis, height) when `part` of pose clip[i] meets it."""
        sc = self.sc
        j = PL.joints(PL.CLIPS[clip][i])
        jx, jy = j[part]
        if part == "head":
            return jx * sc.Hf + PL.R_HEAD * sc.Hf + sc.rb * 0.9, jy * sc.Hf
        return jx * sc.Hf + sc.rb * 0.85, max(sc.rb, jy * sc.Hf)

    def target(self, h):
        """Where the ball ends up in the net when it comes in at height h."""
        sg = self.SG
        back = sg.back(sg.ground - h) - sg.pl
        return self.u_line + back * 0.78 - self.sc.rb * 0.4

    def confetti_side(self, f, f0, ox, oy, dirx, colors, count=28, life=(22, 34)):
        """Confetti with gravity and flutter (side view)."""
        if f < f0 or not self.opts.get("confetti", True):
            return []
        out = []
        sc = self.sc
        rnd = random.Random(repr((f0, _r(ox), count)))
        size = max(2.6, sc.Hf * 0.07)
        t = f - f0
        for i in range(count):
            ang = math.radians(25 + rnd.random() * 120)               # mostly up and back
            sp = (2.2 + rnd.random() * 3.2) * sc.Hf / FPS / self.k * 1.6
            vx, vy = math.cos(ang) * sp * dirx, -math.sin(ang) * sp
            lf = rnd.randint(*life)
            if t >= lf:
                continue
            drag = 0.9
            dist = (1 - drag ** t) / (1 - drag)
            x = ox + vx * dist + math.sin(t * 0.5 + i) * sc.Hf * 0.04
            y = oy + vy * dist + 0.012 * sc.Hf * t * t / (self.k * self.k)
            if y > sc.yg:
                y = sc.yg
            a = 1.0 if t < lf - 8 else max(0.0, (lf - t) / 8.0)
            spr = confetti_sprite(size * (0.8 + 0.4 * (i % 3) / 2.0), colors[i % len(colors)], (i + t // 2) % 4)
            out.append(self.at(spr, x, y, a))
        return out

    def sparkles(self, f, f0, cx, cy, spread, colors=("FFFFFF", GOLD)):
        if f < f0:
            return []
        out = []
        t = (f - f0) // 3 * 3                     # twinkle every third frame: pauses share frames
        rnd = random.Random(repr((f0, _r(cx))))
        for i in range(6):
            ph = rnd.random() * 6.28
            px = cx + math.cos(i * 1.05 + ph) * spread * (0.7 + 0.5 * rnd.random())
            py = cy + math.sin(i * 1.05 + ph) * spread * 0.55
            tw = 0.5 + 0.5 * math.sin(t * 0.55 + ph)
            if tw < 0.15:
                continue
            size = self.sc.Hf * (0.10 + 0.10 * tw) * (1.0 if i % 2 else 0.75)
            out.append(self.at(sparkle_sprite(round(size), colors[i % len(colors)]), px, py, tw))
        return out

    def clip_frame(self, name, fl):
        frames = PL.CLIPS[name]
        return frames[min(len(frames) - 1, int(fl / self.k))]

    def clip_len(self, name):
        return int(math.ceil(len(PL.CLIPS[name]) * self.k))


class GoalStory(SideStory):
    """A player runs in from the scoring team's side and scores at the other end:
    a strike, a chip, a volley, a double kick (flick up, volley in), a bicycle kick
    or a diving header; penalties from the spot. Then he celebrates: knee slide,
    jump and punch, backflip, the Siuu turn or pointing to the sky."""

    def build(self):
        self.setup()
        G, ev, sc, k = self.G, self.ev, self.sc, self.k
        seed = ev.get("seed") or repr(ev.get("texts"))
        if ev.get("og"):
            return self.build_own_goal()
        shot = "penalty" if ev.get("pen") else (ev.get("shot") or _pick(seed, SHOTS, "shot"))
        celeb = ev.get("celebration") or _pick(seed, CELEBRATIONS, "celebration")
        Hf, rb, w = sc.Hf, sc.rb, sc.w
        clip = {"penalty": "strike", "flick": "volley"}.get(shot, shot)
        part = "head" if shot == "header" else "toe_f"
        hit_i = PL.HITS[clip]
        cdx, ch = self.contact(clip, hit_i, part)
        dist = {"strike": max(3.4 * Hf, 0.26 * w), "chip": max(3.4 * Hf, 0.26 * w), "penalty": max(2.8 * Hf, 0.2 * w),
                "volley": max(2.6 * Hf, 0.2 * w), "flick": max(2.6 * Hf, 0.2 * w),
                "bicycle": max(2.2 * Hf, 0.17 * w), "header": max(2.0 * Hf, 0.15 * w)}[shot]
        u_p = self.u_line - dist - cdx                                   # pelvis when the ball is struck
        u_p = max(u_p, 1.6 * Hf)
        u_c = u_p + cdx
        v = 0.27 * Hf / k                                                 # running speed (pixels a frame)
        dive = 1.1 * Hf if shot == "header" else 0.0                      # a diving header flies this far
        P, B = [], []                                                     # per frame: player, ball
        roll = Roller(sc.db)

        def ball_at(u, h):
            return (u, h, roll.idx(u + h))

        # 1. run in (dribbling, or waiting for the cross)
        aerial = shot in ("volley", "bicycle", "header")
        if shot == "penalty":
            u_run0 = u_p - 2.3 * Hf
            for f in range(int(10 * k)):
                P.append(("stand", 0, u_run0))
                B.append(ball_at(u_c, rb))
        else:
            u_run0 = max(-0.3 * Hf, u_p - dive - 26 * v)                 # at most about a second of running
        u_run1 = u_p - dive
        n_run = max(6, int((u_run1 - u_run0) / v))
        for f in range(n_run):
            u = u_run0 + (u_run1 - u_run0) * f / float(n_run)
            P.append(("run", f, u))
            if shot == "penalty":
                B.append(ball_at(u_c, rb))
            elif aerial:
                B.append(None)
            else:
                B.append(ball_at(min(u_c, u + 0.62 * Hf + 0.08 * Hf * math.sin(f * 0.6)), rb))
        # 2. the shot
        main = []
        if shot == "flick":
            fl_hit = PL.HITS["flick"]
            fdx, _fh = self.contact("flick", fl_hit, "toe_f")
            u_f = u_p + fdx
            n_fl = self.clip_len("flick")
            hit_fl = int(fl_hit * k)
            v_hit = int(PL.HITS["volley"] * k)
            n_air = (n_fl - hit_fl) + v_hit
            top = min(sc.yg - rb - 2, 1.05 * Hf)
            for f in range(n_fl):
                P.append(("flick", f, u_p))
                if f <= hit_fl:
                    B.append(ball_at(u_f, rb))
                else:
                    t = (f - hit_fl) / float(n_air)
                    B.append(ball_at(u_f + (u_c - u_f) * t, (1 - t) ** 2 * rb + 2 * (1 - t) * t * top * 1.6 + t * t * ch))
            main = [("volley", f, u_p) for f in range(self.clip_len("volley"))]
            hit_at = len(P) + v_hit
            for f in range(v_hit):
                t = (n_fl - hit_fl + f) / float(n_air)
                B.append(ball_at(u_f + (u_c - u_f) * t, (1 - t) ** 2 * rb + 2 * (1 - t) * t * top * 1.6 + t * t * ch))
            P.extend(main[:v_hit])
            main = main[v_hit:]
        else:
            n_clip = self.clip_len(clip)
            hit_f = int(hit_i * k)
            hit_at = len(P) + hit_f
            if aerial:                                                      # the cross comes in from above
                n_cross = int(16 * k)
                h0 = sc.yg - rb - 1
                u0 = u_c - 3.2 * Hf - dive
                start = hit_at - n_cross
                for i in range(len(B)):
                    if i >= start:
                        t = (i - start) / float(n_cross)
                        B[i] = ball_at(u0 + (u_c - u0) * t, (1 - t) ** 2 * h0 + 2 * (1 - t) * t * h0 + t * t * ch)
            for f in range(n_clip):
                u = u_p - dive + dive * _ease_out(min(1.0, f / float(max(1, hit_f))), 1.6) if dive else u_p
                if dive and f > hit_f:
                    u = u_p + dive * 0.15 * min(1.0, (f - hit_f) / 6.0)
                main.append((clip, f, u))
            for f in range(n_clip):
                if f < hit_f:
                    if aerial:
                        t = (len(B) - (hit_at - int(16 * k))) / float(int(16 * k))
                        u0 = u_c - 3.2 * Hf - dive
                        h0 = sc.yg - rb - 1
                        B.append(ball_at(u0 + (u_c - u0) * t, (1 - t) ** 2 * h0 + 2 * (1 - t) * t * h0 + t * t * ch))
                    else:
                        last = B[-1] if B and B[-1] else (u_c, rb, 0)
                        t = (f + 1) / float(max(1, hit_f))
                        B.append(ball_at(last[0] + (u_c - last[0]) * _ease_out(t, 2.0), rb))
                P.append(main[f])
            main = []
        # 3. into the net
        frac = {"chip": 0.45, "penalty": _pick(seed, (0.3, 0.75), "corner"), "header": 0.42,
                "bicycle": 0.62}.get(shot, _pick(seed, (0.3, 0.5, 0.68), "height"))
        h_t = sc.gh * frac
        u_t = self.target(h_t)
        arc = {"strike": 0.25 * Hf, "penalty": 0.1 * Hf, "volley": 0.08 * Hf, "flick": 0.08 * Hf, "header": 0.0,
               "bicycle": 0.0, "chip": None}[shot]
        n_fly = int(_clamp((u_t - u_c) / (0.85 * Hf), 4, 12) * k)
        if arc is None:
            h1 = sc.yg - rb - 1
            n_fly = int(n_fly * 1.6)
        else:
            h1 = max(ch, h_t) + arc
        while len(B) < hit_at:
            B.append(B[-1] if B else ball_at(u_c, ch))
        B = B[:hit_at]
        for f in range(1, n_fly + 1):
            t = f / float(n_fly)
            u = u_c + (u_t - u_c) * t
            h = (1 - t) ** 2 * ch + 2 * (1 - t) * t * h1 + t * t * h_t
            B.append(ball_at(u, h))
        impact = len(B) - 1
        drop = int(7 * k)
        for f in range(1, drop + 1):                                       # drops to the bottom of the net
            t = f / float(drop)
            B.append(ball_at(u_t - 0.12 * Hf * t, h_t + (rb - h_t) * t * t))
        # 4. the player follows through, then celebrates
        P.extend(main)
        u_now = P[-1][2]
        cel = []
        if celeb == "slide":
            u_end = min(self.u_line - 1.0 * Hf, max(u_now + 1.2 * Hf, self.u_line - 1.3 * Hf))
            u_end = max(u_end, u_now)
            n_r = max(4, int((u_end - u_now) * 0.45 / v))
            for f in range(n_r):
                cel.append(("run", f, u_now + (u_end - u_now) * 0.45 * f / float(n_r)))
            u_s = u_now + (u_end - u_now) * 0.45
            n_s = self.clip_len("slide")
            for f in range(n_s):
                cel.append(("slide", f, u_s + (u_end - u_s) * _ease_out((f + 1) / float(n_s), 2.0)))
            hold = ("slide_pump", None, u_end)
        elif celeb == "siuu":
            n_r = int(10 * k)
            go = _clamp(self.u_line - 1.6 * Hf - u_now, 0.0, 1.0 * Hf)
            for f in range(n_r):
                cel.append(("run", f, u_now + go * f / float(n_r)))
            for f in range(self.clip_len("siuu")):
                cel.append(("siuu", f, u_now + go + 0.4 * go * min(1.0, f / (8.0 * k))))
            hold = ("hold_siuu", 0, u_now + 1.4 * go)
        elif celeb == "sky":
            for f in range(self.clip_len("sky")):
                cel.append(("sky", f, u_now))
            hold = ("hold_sky", 0, u_now)
        else:                                                               # jump (twice), backflip
            for _rep in range(2 if celeb == "jump" else 1):
                for f in range(self.clip_len(celeb)):
                    cel.append((celeb, f, u_now))
            hold = (celeb, len(PL.CLIPS[celeb]) * k - 1, u_now)
        P.extend(cel)
        f_hold = max(self.n(2.6), _r(2.2 * FPS))
        plate_at = impact + 3
        total = max(len(P), plate_at + f_hold) + 7
        total = min(total, MAX_FRAMES)
        # the caption plate goes where nobody plays: between the scorer's end and the shot
        zone0, zone1 = 0.15 * Hf, min(u_p, u_now) - 0.9 * Hf
        cx_plate = self.X((zone0 + max(zone0 + 1, zone1)) / 2.0)
        pspr, px0, py0 = self.plate(cx_plate, self.team, ev.get("texts") or [u"GOAL!"],
                                    max_w=max(G.ph * 3.0, zone1 - zone0))
        nets = self.nets()
        bounce = [1.0, 0.85, 0.65, 0.48, 0.32, 0.2, 0.1, 0.0]
        frames = []
        spark_at = len(P) - len(cel) + max(4, len(cel) // 2)
        for f in range(total):
            out_a = 1.0 if f < total - 7 else max(0.0, (total - f) / 8.0)
            fa = min(1.0, (f + 1) / 4.0) * out_a
            ops = [(self.ground, 0, _r(sc.yg), 0.9 * fa)]
            if f >= plate_at:
                ops.append((pspr, px0, py0, min(1.0, (f - plate_at + 1) / 3.0) * out_a))
            b = B[f] if f < len(B) else B[-1]
            lvl = 0
            if f >= impact:
                lvl = int(round(bounce[min(len(bounce) - 1, f - impact)] * (NET_LEVELS - 1)))
            in_net = b is not None and b[0] > self.u_line - rb * 0.5
            if b is not None and in_net:
                ops += self.ball_ops(b[0], b[1], b[2], fa)
            ops.append(self.net_op(nets[lvl], fa))
            if b is not None and not in_net:
                ops += self.ball_ops(b[0], b[1], b[2], fa)
            if f < len(P):
                name, fi, u = P[f]
            else:
                name, fi, u = hold
            if name == "slide_pump":
                fi = (f - len(P)) % max(1, self.clip_len("slide_pump"))
            pz = self.clip_frame(name, fi if fi is not None else 0)
            ops += self.player_ops(pz, u, self.dirx, fa)
            ops += self.ring(f, impact, self.X(self.u_line), sc.yg - sc.gh * 0.55, self.team)
            if f < total - 7:
                ops += self.confetti_side(f, impact, self.X(self.u_line - 0.1 * Hf), sc.yg - sc.gh * 0.7,
                                          -self.dirx, [self.team, self.team2, GOLD])
                ops += self.sparkles(f, spark_at, self.X(u), sc.yg - sc.Hf * 0.95, sc.Hf * 0.55)
            frames.append(ops)
        self.frames = frames
        self.text_from, self.text_to = plate_at + 2, total - 7
        self.duration = len(frames) / float(FPS)
        self.shot, self.celebration = shot, celeb

    def build_own_goal(self):
        """Own goal: the ball comes back from midfield into the net; no scorer to celebrate."""
        G, ev, sc, k = self.G, self.ev, self.sc, self.k
        rb, Hf = sc.rb, sc.Hf
        roll = Roller(sc.db)
        u0 = sc.w * 0.42
        h_t = sc.gh * 0.3
        u_t = self.target(h_t)
        n = int(_clamp((u_t - u0) / (0.5 * Hf), 8, 30) * k)
        B = []
        for f in range(n):
            t = (f + 1) / float(n)
            u = u0 + (u_t - u0) * t
            h = rb + abs(math.sin(t * math.pi * 2.0)) * Hf * 0.35 * (1 - t) + (h_t - rb) * t * t
            B.append((u, h, roll.idx(u + h)))
        impact = len(B) - 1
        for f in range(1, int(7 * k) + 1):
            t = f / (7.0 * k)
            B.append((u_t - 0.1 * Hf * t, h_t + (rb - h_t) * t * t, B[-1][2]))
        f_hold = max(self.n(2.4), _r(2.0 * FPS))
        plate_at = impact + 3
        total = min(MAX_FRAMES, plate_at + f_hold + 7)
        pspr, px0, py0 = self.plate(self.X(u0 * 0.5), self.team, ev.get("texts") or [u"OWN GOAL!"],
                                    max_w=max(G.ph * 3.0, u0 - 0.4 * Hf))
        nets = self.nets()
        bounce = [1.0, 0.85, 0.65, 0.48, 0.32, 0.2, 0.1, 0.0]
        frames = []
        for f in range(total):
            out_a = 1.0 if f < total - 7 else max(0.0, (total - f) / 8.0)
            fa = min(1.0, (f + 1) / 4.0) * out_a
            ops = [(self.ground, 0, _r(sc.yg), 0.9 * fa)]
            if f >= plate_at:
                ops.append((pspr, px0, py0, min(1.0, (f - plate_at + 1) / 3.0) * out_a))
            b = B[min(f, len(B) - 1)]
            lvl = int(round(bounce[min(len(bounce) - 1, f - impact)] * (NET_LEVELS - 1))) if f >= impact else 0
            ops += self.ball_ops(b[0], b[1], b[2], fa)
            ops.append(self.net_op(nets[lvl], fa))
            ops += self.ring(f, impact, self.X(self.u_line), sc.yg - sc.gh * 0.55, self.team)
            frames.append(ops)
        self.frames = frames
        self.text_from, self.text_to = plate_at + 2, total - 7
        self.duration = len(frames) / float(FPS)
        self.shot, self.celebration = "own_goal", None


class VarStory(SideStory):
    """Goal taken back: the referee draws the TV screen in the air, a red X covers
    the goal and the ball rolls back out of the net."""

    def build(self):
        self.setup()
        G, ev, sc = self.G, self.ev, self.sc
        Hf, rb = sc.Hf, sc.rb
        roll = Roller(sc.db)
        net = self.nets()[0]
        u_in = self.target(rb)
        u_out = self.u_line - 0.9 * Hf
        u_ref = self.u_line - 2.4 * Hf
        zone0, zone1 = 0.15 * Hf, u_ref - 0.8 * Hf
        pspr, px0, py0 = self.plate(self.X((zone0 + max(zone0 + 1, zone1)) / 2.0), "FFFFFF",
                                    ev.get("texts") or [u"NO GOAL - VAR"], max_w=max(G.ph * 3.0, zone1 - zone0))
        pad = max(3, _r(G.h * 0.06))
        rx0, rx1 = px0 - pad, px0 + pspr.w + pad
        ry0, ry1 = max(1, py0 - pad), min(G.h - 2, py0 + pspr.h + pad)
        th = max(2, _r(G.h * 0.045))
        n_tv = self.clip_len("ref_tv")
        t_draw, f_draw = 3, n_tv
        t_plate = t_draw + f_draw
        t_cross = t_plate + 3
        f_cross = 7
        t_roll = t_cross + f_cross + self.n(0.4)
        f_roll = self.n(0.7)
        f_hold = max(self.n(1.5), _r(1.3 * FPS))
        total = min(MAX_FRAMES, t_roll + f_roll + f_hold + 7)
        half = (rx1 - rx0) / 2.0 + (ry1 - ry0)
        gx = self.X(self.u_line + self.SG.depth * 0.3)
        cs_size = sc.gh * 0.62
        frames = []
        for f in range(total):
            out_a = 1.0 if f < total - 7 else max(0.0, (total - f) / 8.0)
            fa = min(1.0, (f + 1) / 4.0) * out_a
            ops = [(self.ground, 0, _r(sc.yg), 0.9 * fa)]
            if f < t_roll:
                u = u_in
            else:
                t = min(1.0, (f - t_roll + 1) / float(f_roll))
                u = u_in + (u_out - u_in) * _ease_out(t, 2.2)
            ops += self.ball_ops(u, rb, roll.idx(u), fa)
            ops.append(self.net_op(net, fa))
            if f >= t_draw:
                p = min(1.0, (f - t_draw + 1) / float(f_draw)) * half
                ops += VarStory._screen(p, rx0, rx1, ry0, ry1, th, out_a)
            if f >= t_plate:
                ops.append((pspr, px0, py0, min(1.0, (f - t_plate + 1) / 3.0) * out_a))
            if f >= t_cross:
                pr = min(1.0, (f - t_cross + 1) / float(f_cross))
                cs = cross_sprite(cs_size, round(pr * 6) / 6.0)
                ops.append((cs, _r(gx - cs.w / 2.0), _r(sc.yg - sc.gh * 0.5 - cs.h / 2.0), out_a))
            name = "ref_tv" if f < t_draw + n_tv else "stand_front"
            ops += self.player_ops(self.clip_frame(name, max(0, f - t_draw)), u_ref, 1, fa, kit=self.ref_kit)
            frames.append(ops)
        self.frames = frames
        self.text_from, self.text_to = t_plate + 2, total - 7
        self.duration = len(frames) / float(FPS)

    @staticmethod
    def _screen(p, x0, x1, y0, y1, th, alpha):
        """Outline of a TV screen traced from the top middle with both hands; p = length so far."""
        ops = []
        mid = (x0 + x1) / 2.0
        top = min(p, mid - x0)
        segs = []
        if top > 0:
            segs.append((mid - top, y0, top * 2, th))
        down = min(max(0.0, p - (mid - x0)), y1 - y0)
        if down > 0:
            segs.append((x0, y0, th, down))
            segs.append((x1 - th, y0, th, down))
        bot = max(0.0, p - (mid - x0) - (y1 - y0))
        if bot > 0:
            bot = min(bot, mid - x0)
            segs.append((x0, y1 - th, bot, th))
            segs.append((x1 - bot, y1 - th, bot, th))
        for x, y, w, h in segs:
            ops.append((solid(w, h, "000000", 0.45), _r(x) + 1, _r(y) + 1, alpha))
        for x, y, w, h in segs:
            ops.append((solid(w, h, "FFFFFF", 0.95), _r(x), _r(y), alpha))
        return ops


class RedStory(SideStory):
    """The referee at the team's side reaches for his pocket and holds the red card up high."""

    def build(self):
        self.setup()
        G, ev, sc, k = self.G, self.ev, self.sc, self.k
        Hf = sc.Hf
        side = ev.get("side", "h")
        u_ref = G.hx if side == "h" else G.ax           # lane x of the team's part of the bar
        toward = 1 if side == "h" else -1               # the referee faces the middle
        n_card = self.clip_len("ref_card")
        f_hold = max(self.n(2.4), _r(2.0 * FPS))
        total = min(MAX_FRAMES, n_card + f_hold + 7)
        up_at = int(9 * k)                                # arm high: the card is shown
        plate_cx = u_ref + toward * (0.9 * Hf + G.ph * 2.2)
        pspr, px0, py0 = self.plate(plate_cx, RED, ev.get("texts") or [u"RED CARD"])
        old = px0
        if toward > 0 and px0 < u_ref + 0.75 * Hf:
            px0 = min(G.w - pspr.w - 1, _r(u_ref + 0.75 * Hf))
        elif toward < 0 and px0 + pspr.w > u_ref - 0.75 * Hf:
            px0 = max(1, _r(u_ref - 0.75 * Hf - pspr.w))
        tr = self.text_rect
        self.text_rect = (tr[0] + px0 - old, tr[1], tr[2], tr[3])
        ch = Hf * 0.26
        frames = []
        for f in range(total):
            out_a = 1.0 if f < total - 7 else max(0.0, (total - f) / 8.0)
            fa = min(1.0, (f + 1) / 4.0) * out_a
            ops = [(self.ground, 0, _r(sc.yg), 0.9 * fa)]
            if f >= up_at:
                ops.append((pspr, px0, py0, min(1.0, (f - up_at + 1) / 3.0) * out_a))
            pz = self.clip_frame("ref_card", min(f, n_card - 1))
            # the side view is drawn facing right; X() is not used here (u_ref is already a lane x)
            spr = player_sprite(sc.Hf, pz, self.ref_kit, toward)
            sh = ellipse_sprite(Hf * 0.5, max(3, Hf * 0.09), 0.34)
            ops.append((sh, _r(u_ref - sh.w / 2.0), _r(sc.yg - sh.h / 2.0), fa))
            ops.append((spr, _r(u_ref - spr.ox), _r(sc.yg - spr.oy), fa))
            if f >= up_at - 3:
                j = PL.joints(pz)
                hx, hy = j["hand_f"]
                pop = [1.25, 1.15, 1.05, 1.0]
                sc_k = pop[min(len(pop) - 1, max(0, f - up_at))] if f >= up_at else 0.8
                wob = [10, -7, 5, -3, 2, 0][min(5, max(0, f - up_at))] if f >= up_at else 12
                card = card_sprite(ch, round(sc_k, 2), toward * wob)
                cx = u_ref + toward * (hx * Hf + ch * 0.12)
                cy = max(card.h / 2.0 + 1, sc.yg - hy * Hf - ch * 0.22)     # held in the hand, inside the strip
                ops += self.ring(f, up_at, cx, cy, RED, frames=8)
                ops.append(self.at(card, cx, cy, fa))
            frames.append(ops)
        self.frames = frames
        self.text_from, self.text_to = up_at + 3, total - 7
        self.duration = len(frames) / float(FPS)


class WhistleStory(Story):
    """Kick-off, half-time, second half and full-time: the referee's whistle
    (one, two or three blasts) over the centre circle."""
    BLASTS = {"kickoff": [(0.9, 0)], "second": [(0.9, 0)],
              "halftime": [(0.45, 0.22), (0.75, 0)],
              "fulltime": [(0.32, 0.18), (0.32, 0.18), (1.0, 0)]}

    def build(self):
        G, ev = self.G, self.ev
        kind = ev.get("kind", "kickoff")
        d = G.d
        ws = G.h * 0.62
        wh = whistle_sprite(ws)
        rc = G.h * 0.40
        centre = centre_sprite(G.h, rc)
        texts = ev.get("texts") or [kind.upper()]
        # group: [whistle] (circle) [plate]
        tw = LAY.text_width(texts[0], self.font_px) + G.ph * 1.2
        gap = G.ph * 0.6
        group = wh.w + ws * 0.9 + gap + 2 * rc + G.ph * 0.5 + tw
        if group > G.w * 0.96:
            rc = 0.0
            group = wh.w + ws * 0.9 + gap + d + G.ph * 0.5 + tw
        gx0 = _clamp((G.w - group) / 2.0, 2.0, G.w)
        wcx = gx0 + ws * 0.9 + wh.w / 2.0          # whistle centre (waves to its left)
        ccx = gx0 + ws * 0.9 + wh.w + gap + (rc if rc else d / 2.0)
        plate_x0 = ccx + (rc if rc else d / 2.0) + G.ph * 0.35
        max_w = G.w - plate_x0 - 2
        pspr, px0, py0 = self.plate(plate_x0 + min(max_w, tw) / 2.0, self.theme.get("accent", GOLD), texts,
                                    max_w=max(G.ph * 3.0, max_w))
        ball = [ball_sprite(d, i) for i in range(BALL_STEPS)]
        shadow = shadow_sprite(d)
        roll = Roller(d)
        # timeline
        f_in = 6
        blasts = []
        f = f_in
        rolling_in = kind == "halftime"
        if rolling_in:
            f += self.n(0.7)
        for on, off in self.BLASTS.get(kind, self.BLASTS["kickoff"]):
            a, b = f, f + max(4, self.n(on))
            blasts.append((a, b))
            f = b + (max(2, self.n(off)) if off else 0)
        t_after = f
        ball_from = ball_to = ccx
        f_roll = 0
        if kind in ("kickoff", "second"):
            ball_to = ccx - (rc * 0.62 if rc else d * 0.8)     # the first pass goes back
            f_roll = self.n(0.55)
        elif kind == "halftime":
            ball_from = G.w - d * 1.2
        winner = ev.get("winner")
        if kind == "fulltime" and winner in ("h", "a"):
            ball_to = G.hx if winner == "h" else G.ax
            if abs(ball_to - ccx) < d * 1.5:
                ball_to = ccx + (-1 if winner == "h" else 1) * d * 2.0
            f_roll = self.n(0.8)
        f_hold = max(self.n(1.7), _r(1.5 * FPS))
        f_out = 7
        total = t_after + f_roll + f_hold + f_out
        wc = None
        if kind == "fulltime" and winner in ("h", "a"):
            cc = ev.get("colors") or {}
            wc = [vivid(cc.get(winner), GOLD), vivid(cc.get(winner + "2"), "FFFFFF"), GOLD]
        frames = []
        for f in range(min(total, MAX_FRAMES)):
            ops = []
            out_a = 1.0 if f < total - f_out else max(0.0, (total - f) / float(f_out + 1))
            fa = min(1.0, (f + 1) / float(f_in)) * out_a
            if rc:
                ops.append(self.at(centre, ccx, G.cy, fa * 0.9))
            # ball
            if rolling_in and f < f_in + self.n(0.7):
                t = (f + 1) / float(f_in + self.n(0.7))
                bx = ball_from + (ccx - ball_from) * _ease_out(t, 2.4)
            elif f_roll and f >= t_after:
                t = min(1.0, (f - t_after + 1) / float(f_roll))
                bx = ccx + (ball_to - ccx) * _ease_out(t, 2.2)
            else:
                bx = ccx
            if wc and f_roll and f < total - f_out:
                ops += self.confetti(f, t_after + f_roll - 2, ball_to, G.cy, 1 if winner == "a" else -1, wc,
                                     count=16, life=(16, 26), spread=2.2)
            ops.append(self.at(shadow, bx + d * 0.10, G.cy + d * 0.14, fa))
            ops.append(self.at(ball[roll.idx(bx)], bx, G.cy, fa))
            # whistle and its sound
            blowing = next((i for i, (a, b) in enumerate(blasts) if a <= f < b), None)
            jig = 0
            if blowing is not None:
                a, _b = blasts[blowing]
                n = 1 + ((f - a) // 2) % 3
                wv = waves_sprite(ws, n)
                ops.append((wv, _r(wcx - wh.w / 2.0 - ws * 0.08 - wv.w), _r(G.cy + wh.h / 2.0 - ws * 0.34 - 2 - wv.h / 2.0), fa))
                jig = 1 if (f - a) % 2 else -1
            ops.append((wh, _r(wcx - wh.w / 2.0), _r(G.cy - wh.h / 2.0) + jig, fa))
            if f >= f_in:
                ops.append((pspr, px0, py0, min(1.0, (f - f_in + 1) / 3.0) * out_a))
            frames.append(ops)
        self.frames = frames
        self.text_from, self.text_to = f_in + 2, total - f_out
        self.duration = len(frames) / float(FPS)


STORIES = {"goal": GoalStory, "var": VarStory, "red": RedStory,
           "kickoff": WhistleStory, "halftime": WhistleStory, "second": WhistleStory, "fulltime": WhistleStory}


# ---------------------------------------------------------------------------
# building: frames -> PNG files
# ---------------------------------------------------------------------------
class Anim(object):
    """A ready animation: lane rectangle (desktop pixels), frame files, text."""

    def to_json(self):
        return {"x": self.x, "y": self.y, "w": self.w, "h": self.h, "fps": self.fps, "frames": self.frames,
                "text": self.text, "text_rect": list(self.text_rect or (0, 0, 0, 0)), "text_from": self.text_from,
                "text_to": self.text_to, "font_px": self.font_px, "text_color": self.text_color,
                "kind": self.kind, "files": self.files}

    @classmethod
    def from_json(cls, data):
        a = cls()
        for k, v in data.items():
            setattr(a, k, v)
        a.text_rect = tuple(a.text_rect)
        return a


def _clean(root, keep=KEEP_ANIMS):
    try:
        dirs = [os.path.join(root, n) for n in os.listdir(root) if n.startswith("a_")]
        if len(dirs) <= keep:
            return
        dirs.sort(key=lambda p: os.path.getmtime(p))
        for p in dirs[:len(dirs) - keep]:
            shutil.rmtree(p, ignore_errors=True)
    except Exception:
        pass


def build(ev, G, theme, opts, root=None):
    """Draw (or reuse) the frames of one animation. ev: kind, side, texts,
    pen, og, winner, colors {h, h2, a, a2}; theme: bg, text, accent; opts:
    speed, confetti, text."""
    root = root or FX_DIR
    kind = ev.get("kind")
    if kind not in STORIES or G is None:
        return None
    if not opts.get("text", True):
        ev = dict(ev, texts=[ev.get("texts", [u""])[-1]])
    sig = repr((VERSION, kind, ev.get("side"), ev.get("pen"), ev.get("og"), ev.get("winner"), ev.get("texts"),
                ev.get("shot"), ev.get("celebration"), ev.get("seed"),
                sorted((ev.get("colors") or {}).items()), G.key(), sorted(theme.items()),
                opts.get("speed"), opts.get("confetti")))
    key = "a_" + hashlib.md5(sig.encode("utf-8")).hexdigest()[:16]
    folder = os.path.join(root, key)
    manifest = os.path.join(folder, "anim.json")
    if os.path.exists(manifest):
        try:
            with open(manifest) as f:
                a = Anim.from_json(json.load(f))
            if all(os.path.exists(p) for p in a.files):
                os.utime(folder, None)
                return a
        except Exception:
            pass
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    story = STORIES[kind](G, ev, theme, opts)
    story.build()
    paths, seen, files = [], {}, []
    prev_key, prev_path = None, None
    for ops in story.frames:
        fk = tuple((id(s), x, y, int(round(a * 16))) for s, x, y, a in ops if a > 0.03)
        if fk == prev_key:
            paths.append(prev_path)
            continue
        path = seen.get(fk)
        if path is None:
            cv = Canvas(G.w, G.h)
            for s, x, y, a in ops:
                if a > 0.03:
                    cv.blit(s, x, y, a)
            path = os.path.join(folder, "f%03d.png" % len(files))
            with open(path, "wb") as f:
                f.write(cv.png())
            files.append(path)
            seen[fk] = path
        paths.append(path)
        prev_key, prev_path = fk, path
    a = Anim()
    a.kind = kind
    a.x, a.y, a.w, a.h, a.fps = G.x, G.y, G.w, G.h, FPS
    a.frames, a.files = paths, files
    a.text = story.text
    a.text_rect = story.text_rect or (0, 0, 0, 0)
    a.text_from, a.text_to = story.text_from, story.text_to
    a.font_px = story.font_px
    a.text_color = theme.get("text", "FFFFFF")
    with open(manifest + ".part", "w") as f:
        json.dump(a.to_json(), f)
    os.rename(manifest + ".part", manifest)
    _clean(root)
    return a


def warm(G, theme, colors=None):
    """Draw ahead of time what the animations of this lane size need (ball, nets,
    cards, whistle, and every player pose), so the first real one starts quickly.
    Kept in /tmp; no frames are written."""
    cols = colors or {"h": "C8102E", "h2": "F6EB61", "a": "1E63D0", "a2": "FFFFFF"}
    for kind, kw in (("kickoff", {}), ("fulltime", {"winner": "h"}), ("red", {"side": "h"}), ("var", {"side": "a"})):
        try:
            st = STORIES[kind](G, dict(kind=kind, colors=cols, texts=[u"WARM"], **kw), theme, {"speed": "normal"})
            st.build()
        except Exception:
            pass
    try:
        sc = Scene(G)
        for i in range(NET_LEVELS):
            side_goal_sprite(sc.gh, i)
        for i in range(BALL_STEPS):
            ball_sprite(sc.db, i)
        cache = os.path.join(FX_DIR, "poses")
        for p in PL.all_poses():
            PL.geometry(sc.Hf, p, cache_dir=cache)
    except Exception:
        pass
