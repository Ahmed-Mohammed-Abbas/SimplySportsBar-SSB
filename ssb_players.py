# -*- coding: utf-8 -*-
"""Pictogram footballers for the SimplySportsBar animations (by reali22).

A player is drawn from a pose (a few joint angles) as rounded limbs, the way
sports pictograms are drawn: flat, clean, in the team's kit, with a soft dark
outline so the figure reads over any TV picture.

* parts(pose)        -> the limbs as capsules (figure units: standing height 1, y up)
* joints(pose)       -> where the feet, hands and head are (to meet the ball)
* geometry(H, pose)  -> which kit part covers which pixel, for a figure H px tall
                        (kept in memory and in /tmp: it does not depend on the team)
* paint(geo, kit)    -> RGBA rows in a team's colours (quick: a lookup per pixel)
* CLIPS              -> motions (run, shots, celebrations) as frame-by-frame poses

No Enigma2 imports.
"""
from __future__ import absolute_import, division, print_function

import os
import math
import struct
import hashlib

try:
    from . import ssb_draw as D
except (ImportError, ValueError):
    import ssb_draw as D

VERSION = 1
CACHE = "/tmp/SimplySportsBar/fx/poses"

# kit parts (palette indices)
SHIRT, SHIRT_D, SHORTS, SHORTS_D, SOCK, SOCK_D, BOOT, HEAD, HEAD_D = range(1, 10)

# body (fractions of the standing height)
L_TORSO, L_NECK = 0.30, 0.105
L_UARM, L_FARM = 0.155, 0.15
L_THIGH, L_SHIN, L_FOOT = 0.245, 0.245, 0.085
R_HEAD, R_CHEST, R_WAIST = 0.07, 0.072, 0.058
R_UARM, R_FARM, R_HAND = 0.032, 0.027, 0.03
R_THIGH, R_SHIN, R_FOOT, R_HIP = 0.047, 0.035, 0.027, 0.064
PELVIS = L_THIGH + L_SHIN + 0.025            # pelvis height when standing

STAND = {"view": "side", "x": 0.0, "y": PELVIS, "rot": 0.0, "t": 0.0, "h": 0.0,
         "aF": 8.0, "eF": 14.0, "aB": -8.0, "eB": 14.0, "lF": 0.0, "kF": 0.0, "lB": 0.0, "kB": 0.0,
         "fF": 0.0, "fB": 0.0}
STAND_FRONT = {"view": "front", "x": 0.0, "y": PELVIS, "rot": 0.0, "t": 0.0, "h": 0.0,
               "aL": 10.0, "eL": 6.0, "aR": 10.0, "eR": 6.0, "lL": 5.0, "kL": 0.0, "lR": 5.0, "kR": 0.0}


def _down(deg):
    """Unit vector at `deg` from straight down, positive towards the front (+x)."""
    r = math.radians(deg)
    return math.sin(r), -math.cos(r)


def _up(deg):
    """Unit vector at `deg` from straight up, positive towards the front (+x)."""
    r = math.radians(deg)
    return math.sin(r), math.cos(r)


def _add(p, v, k):
    return p[0] + v[0] * k, p[1] + v[1] * k


def _limb(base, a, l1, bend, l2):
    j = _add(base, _down(a), l1)
    e = _add(j, _down(a + bend), l2)
    return j, e


def _skeleton(p):
    """Body-frame joints (pelvis at 0,0; y up) of a side or front pose."""
    if p.get("view") == "front":
        t = p.get("t", 0.0)
        up = _up(t)
        neck = _add((0.0, 0.0), up, L_TORSO)
        head = _add(neck, _up(t + p.get("h", 0.0)), L_NECK)
        sh_l = _add(_add((0.0, 0.0), up, L_TORSO * 0.88), (-1.0, 0.0), 0.085)
        sh_r = _add(_add((0.0, 0.0), up, L_TORSO * 0.88), (1.0, 0.0), 0.085)
        hp_l, hp_r = (-0.05, 0.0), (0.05, 0.0)
        # front view: angles open outwards (left side mirrored)
        el_l, hd_l = _limb((-sh_l[0], sh_l[1]), p["aL"] - t, L_UARM, p["eL"], L_FARM)
        el_r, hd_r = _limb(sh_r, p["aR"] + t, L_UARM, p["eR"], L_FARM)
        kn_l, an_l = _limb((-hp_l[0], hp_l[1]), p["lL"], L_THIGH, -p["kL"], L_SHIN)
        kn_r, an_r = _limb(hp_r, p["lR"], L_THIGH, -p["kR"], L_SHIN)
        m = lambda q: (-q[0], q[1])
        return {"view": "front", "neck": neck, "head": head, "chest": _add((0.0, 0.0), up, L_TORSO * 0.45),
                "sh_l": sh_l, "el_l": m(el_l), "hand_l": m(hd_l), "sh_r": sh_r, "el_r": el_r, "hand_r": hd_r,
                "hip_l": hp_l, "knee_l": m(kn_l), "ankle_l": m(an_l), "toe_l": _add(m(an_l), (-1.0, 0.0), 0.045),
                "hip_r": hp_r, "knee_r": kn_r, "ankle_r": an_r, "toe_r": _add(an_r, (1.0, 0.0), 0.045)}
    t = p.get("t", 0.0)
    up = _up(t)
    neck = _add((0.0, 0.0), up, L_TORSO)
    shoulder = _add((0.0, 0.0), up, L_TORSO * 0.88)
    head = _add(neck, _up(t + p.get("h", 0.0)), L_NECK)
    el_f, hd_f = _limb(shoulder, p["aF"] + t, L_UARM, p["eF"], L_FARM)
    el_b, hd_b = _limb(shoulder, p["aB"] + t, L_UARM, p["eB"], L_FARM)
    kn_f, an_f = _limb((0.0, 0.0), p["lF"], L_THIGH, -p["kF"], L_SHIN)
    kn_b, an_b = _limb((0.0, 0.0), p["lB"], L_THIGH, -p["kB"], L_SHIN)
    toe_f = _add(an_f, _down(p["lF"] - p["kF"] + 90.0 + p.get("fF", 0.0)), L_FOOT)
    toe_b = _add(an_b, _down(p["lB"] - p["kB"] + 90.0 + p.get("fB", 0.0)), L_FOOT)
    return {"view": "side", "neck": neck, "head": head, "chest": _add((0.0, 0.0), up, L_TORSO * 0.45),
            "shoulder": shoulder, "el_f": el_f, "hand_f": hd_f, "el_b": el_b, "hand_b": hd_b,
            "knee_f": kn_f, "ankle_f": an_f, "toe_f": toe_f, "knee_b": kn_b, "ankle_b": an_b, "toe_b": toe_b}


def _place(p):
    """Body frame -> figure frame: turn by rot (clockwise, positive = forward roll), then move."""
    r = math.radians(p.get("rot", 0.0) % 360.0)
    c, s = math.cos(r), math.sin(r)
    x0, y0 = p.get("x", 0.0), p.get("y", PELVIS)
    return lambda q: (x0 + q[0] * c + q[1] * s, y0 - q[0] * s + q[1] * c)


def joints(p):
    """Feet, hands, head ... in figure units (x forward, y up from the ground)."""
    sk = _skeleton(p)
    f = _place(p)
    out = {"pelvis": f((0.0, 0.0))}
    for k, v in sk.items():
        if k != "view":
            out[k] = f(v)
    return out


def parts(p):
    """[(material, a, b, radius)] from the back to the front, in figure units."""
    sk = _skeleton(p)
    f = _place(p)
    o = (0.0, 0.0)
    seg = []
    if sk["view"] == "front":
        for s in ("l", "r"):
            seg += [(SHORTS, sk["hip_" + s], sk["knee_" + s], R_THIGH),
                    (SOCK, sk["knee_" + s], sk["ankle_" + s], R_SHIN),
                    (BOOT, sk["ankle_" + s], sk["toe_" + s], R_FOOT)]
        seg += [(SHIRT, o, sk["chest"], R_WAIST * 1.08), (SHIRT, sk["chest"], sk["sh_r"], R_CHEST),
                (SHIRT, sk["chest"], sk["sh_l"], R_CHEST), (SHORTS, (-0.03, 0.0), (0.03, 0.0), R_HIP)]
        for s in ("l", "r"):
            seg += [(SHIRT, sk["sh_" + s], sk["el_" + s], R_UARM), (SHIRT, sk["el_" + s], sk["hand_" + s], R_FARM),
                    (HEAD, sk["hand_" + s], sk["hand_" + s], R_HAND)]
        seg += [(HEAD, sk["head"], sk["head"], R_HEAD)]
    else:
        seg += [(SHIRT_D, sk["shoulder"], sk["el_b"], R_UARM), (SHIRT_D, sk["el_b"], sk["hand_b"], R_FARM),
                (HEAD_D, sk["hand_b"], sk["hand_b"], R_HAND),
                (SHORTS_D, o, sk["knee_b"], R_THIGH), (SOCK_D, sk["knee_b"], sk["ankle_b"], R_SHIN),
                (BOOT, sk["ankle_b"], sk["toe_b"], R_FOOT),
                (SHIRT, o, sk["chest"], R_WAIST), (SHIRT, sk["chest"], sk["shoulder"], R_CHEST),
                (SHORTS, o, o, R_HIP),
                (HEAD, sk["head"], sk["head"], R_HEAD),
                (SHORTS, o, sk["knee_f"], R_THIGH), (SOCK, sk["knee_f"], sk["ankle_f"], R_SHIN),
                (BOOT, sk["ankle_f"], sk["toe_f"], R_FOOT),
                (SHIRT, sk["shoulder"], sk["el_f"], R_UARM), (SHIRT, sk["el_f"], sk["hand_f"], R_FARM),
                (HEAD, sk["hand_f"], sk["hand_f"], R_HAND)]
    return [(m, f(a), f(b), r) for m, a, b, r in seg]


# ---------------------------------------------------------------------------
# pixels
# ---------------------------------------------------------------------------
class Geometry(object):
    """Which kit part covers each pixel (mat), how much (cov) and the outline (oc).
    (ox, oy): where the figure's ground point (x=0, y=0) is in the image."""
    __slots__ = ("w", "h", "ox", "oy", "mat", "cov", "oc")

    def __init__(self, w, h, ox, oy, mat, cov, oc):
        self.w, self.h, self.ox, self.oy = w, h, ox, oy
        self.mat, self.cov, self.oc = mat, cov, oc


def _key(p):
    items = []
    for k in sorted(p):
        v = p[k]
        if isinstance(v, float) or isinstance(v, int):
            v = round((v % 360.0) if k == "rot" else v, 3 if k in ("x", "y") else 1)
        items.append((k, v))
    return tuple(items)


_MEM = {}


def _load(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
        if data[:4] != b"SSBP":
            return None
        w, h, ox, oy = struct.unpack(">HHhh", data[4:12])
        n = w * h
        if len(data) != 12 + 3 * n:
            return None
        return Geometry(w, h, ox, oy, bytearray(data[12:12 + n]), bytearray(data[12 + n:12 + 2 * n]),
                        bytearray(data[12 + 2 * n:]))
    except Exception:
        return None


def _save(path, g):
    try:
        d = os.path.dirname(path)
        if not os.path.isdir(d):
            os.makedirs(d)
        tmp = "%s.%d.%x.part" % (path, os.getpid(), id(g))
        with open(tmp, "wb") as f:
            f.write(b"SSBP" + struct.pack(">HHhh", g.w, g.h, g.ox, g.oy) + bytes(g.mat) + bytes(g.cov) + bytes(g.oc))
        os.rename(tmp, path)
    except Exception:
        pass


def geometry(H, p, cache_dir=None):
    """Pixel coverage of pose p for a figure H px tall (memory, /tmp, or drawn now)."""
    H = float(int(round(H)))
    key = hashlib.md5(repr((VERSION, H, _key(p))).encode("utf-8")).hexdigest()[:18]
    g = _MEM.get(key)
    if g is not None:
        return g
    path = os.path.join(cache_dir or CACHE, key + ".bin")
    g = _load(path)
    if g is None:
        g = _draw(H, p)
        _save(path, g)
    if len(_MEM) > 900:
        _MEM.clear()
    _MEM[key] = g
    return g


def _draw(H, p):
    segs = parts(p)
    ow = max(1.0, H * 0.026)                        # outline width
    pad = ow + 2.0
    xs, ys = [], []
    for _m, a, b, r in segs:
        rr = r * H + pad
        for q in (a, b):
            xs += [q[0] * H - rr, q[0] * H + rr]
            ys += [-q[1] * H - rr, -q[1] * H + rr]
    x0, x1 = int(math.floor(min(xs))), int(math.ceil(max(xs)))
    y0, y1 = int(math.floor(min(ys))), int(math.ceil(max(ys)))
    w, h = max(1, x1 - x0), max(1, y1 - y0)
    ox, oy = -x0, -y0
    n = w * h
    mat, cov, oc = bytearray(n), bytearray(n), bytearray(n)
    px = [((ox + a[0] * H, oy - a[1] * H), (ox + b[0] * H, oy - b[1] * H), r * H, m) for m, a, b, r in segs]
    for a, b, r, _m in px:
        _capsule(oc, None, 0, w, h, a, b, r + ow)
    for a, b, r, m in px:
        _capsule(cov, mat, m, w, h, a, b, r)
    return Geometry(w, h, ox, oy, mat, cov, oc)


def _capsule(cov, mat, m, w, h, a, b, r):
    """Coverage of a capsule (segment a-b, radius r) into cov; the front part takes the pixel."""
    ax, ay = a
    vx, vy = b[0] - ax, b[1] - ay
    l2 = vx * vx + vy * vy
    inv = 1.0 / l2 if l2 > 1e-9 else 0.0
    xa = max(0, int(min(ax, b[0]) - r - 1))
    xb = min(w, int(max(ax, b[0]) + r + 2))
    ya = max(0, int(min(ay, b[1]) - r - 1))
    yb = min(h, int(max(ay, b[1]) + r + 2))
    sqrt = math.sqrt
    for y in range(ya, yb):
        dy = y + 0.5 - ay
        row = y * w
        for x in range(xa, xb):
            dx = x + 0.5 - ax
            t = (dx * vx + dy * vy) * inv
            if t < 0.0:
                t = 0.0
            elif t > 1.0:
                t = 1.0
            ex = dx - vx * t
            ey = dy - vy * t
            d = sqrt(ex * ex + ey * ey) - r
            if d >= 0.5:
                continue
            c = 255 if d <= -0.5 else int((0.5 - d) * 255.0)
            i = row + x
            prev = cov[i]
            if mat is not None and (c >= 128 or prev < 128):
                mat[i] = m
            if c > prev:
                cov[i] = prev + (c * (255 - prev)) // 255 if prev else c


def kit(team, team2=None, ref=False):
    """Palette (material -> hex) for a team: shirt and socks in the team colour,
    shorts in its second colour (or a darker shade), dark boots."""
    shirt = team
    if team2 and D.contrast(team2, team) >= 1.6:
        shorts = team2
    else:
        shorts = D.darken(team, 0.45) if D.luminance(team) > 0.12 else D.lighten(team, 0.55)
    if ref:
        shirt, shorts = "FFD600", "1C1C1E"
    return {SHIRT: shirt, SHIRT_D: D.darken(shirt, 0.28), SHORTS: shorts, SHORTS_D: D.darken(shorts, 0.28),
            SOCK: shirt, SOCK_D: D.darken(shirt, 0.28), BOOT: "1C1C1E", HEAD: D.lighten(shirt, 0.18),
            HEAD_D: D.darken(D.lighten(shirt, 0.18), 0.28)}


def paint(g, palette, outline=(8, 9, 12), outline_alpha=0.58):
    """RGBA rows of a geometry in a kit palette (part colour over a soft dark outline)."""
    n = g.w * g.h
    tr = [bytearray(256), bytearray(256), bytearray(256)]
    for m, hx in palette.items():
        rgb = D.hex_rgb(hx)
        for c in range(3):
            tr[c][m] = rgb[c]
    out = bytearray(4 * n)
    mat, cov, oc = bytes(g.mat), g.cov, g.oc
    out[0::4] = mat.translate(bytes(tr[0]))
    out[1::4] = mat.translate(bytes(tr[1]))
    out[2::4] = mat.translate(bytes(tr[2]))
    out[3::4] = bytes(cov)
    orr, og, ob = outline
    for i in range(n):
        c = cov[i]
        if c == 255:
            continue
        o = oc[i]
        if not o:
            continue
        ac = c / 255.0
        ao = o * outline_alpha / 255.0 * (1.0 - ac)
        A = ac + ao
        if A <= 0.002:
            continue
        j = 4 * i
        out[j] = int((out[j] * ac + orr * ao) / A + 0.5)
        out[j + 1] = int((out[j + 1] * ac + og * ao) / A + 0.5)
        out[j + 2] = int((out[j + 2] * ac + ob * ao) / A + 0.5)
        out[j + 3] = min(255, int(A * 255.0 + 0.5))
    st = 4 * g.w
    return [bytes(out[k * st:(k + 1) * st]) for k in range(g.h)]


# ---------------------------------------------------------------------------
# motions: keyframes -> one pose per frame (25 a second)
# ---------------------------------------------------------------------------
def _smooth(t):
    return t * t * (3.0 - 2.0 * t)


def pose(base=None, **kw):
    p = dict(STAND_FRONT if (kw.get("view") == "front" or (base and base.get("view") == "front")) else STAND)
    if base:
        p.update(base)
    p.update(kw)
    return p


def clip(keys, ease=True):
    """keys: [(frames, pose), ...]: `frames` frames from this pose to the next one.
    The last pose is held once. A change of view (side/front) cuts."""
    out = []
    for i, (n, a) in enumerate(keys):
        if i + 1 >= len(keys):
            out.append(dict(a))
            break
        b = keys[i + 1][1]
        if a.get("view") != b.get("view"):
            out.extend(dict(a) for _ in range(max(1, n)))
            continue
        for f in range(max(1, n)):
            t = f / float(max(1, n))
            if ease:
                t = _smooth(t)
            q = dict(a)
            for k, v in a.items():
                if isinstance(v, (int, float)) and k in b:
                    q[k] = v + (b[k] - v) * t
            out.append(q)
    return out


def mirror_lr(p):
    """Side pose with front and back limbs swapped (the other foot forward)."""
    q = dict(p)
    for f, b in (("aF", "aB"), ("eF", "eB"), ("lF", "lB"), ("kF", "kB"), ("fF", "fB")):
        q[f], q[b] = p[b], p[f]
    return q


# --- the poses ------------------------------------------------------------------------
_C1 = pose(t=14, y=0.50, h=-4, lF=32, kF=12, lB=-28, kB=58, aF=-40, eF=78, aB=42, eB=88)
_M1 = pose(t=15, y=0.478, h=-4, lF=3, kF=30, lB=18, kB=108, aF=-6, eF=88, aB=8, eB=88)
_P1 = pose(t=16, y=0.53, h=-4, lF=-34, kF=16, lB=50, kB=78, aF=42, eF=82, aB=-38, eB=78)
RUN = clip([(2, _C1), (1, _M1), (2, _P1), (2, mirror_lr(_C1)), (1, mirror_lr(_M1)), (2, mirror_lr(_P1)),
            (1, _C1)], ease=False)[:-1]                                      # 10 frames, two strides

_PLANT = pose(t=-2, y=0.50, lB=8, kB=18, lF=-52, kF=104, aF=-22, eF=24, aB=72, eB=12)
STRIKE = clip([(2, pose(_C1)), (3, _PLANT),
               (2, pose(t=-8, y=0.50, lB=4, kB=16, lF=26, kF=18, aF=-46, eF=30, aB=82, eB=10)),
               (3, pose(t=-18, y=0.52, lB=-4, kB=10, lF=86, kF=8, aF=-62, eF=22, aB=96, eB=14)),
               (4, pose(t=-4, y=0.505, lB=2, kB=10, lF=38, kF=36, aF=-18, eF=30, aB=40, eB=30)),
               (1, pose())])
STRIKE_HIT = 5                                 # the frame the boot meets the ball

CHIP = clip([(2, pose(_C1)), (3, _PLANT),
             (2, pose(t=-12, y=0.50, lB=6, kB=18, lF=22, kF=48, fF=-25, aF=-40, eF=30, aB=80, eB=10)),
             (3, pose(t=-16, y=0.51, lB=0, kB=14, lF=58, kF=26, aF=-55, eF=24, aB=90, eB=14)),
             (4, pose(t=-4, y=0.505, lF=30, kF=30, aF=-15, aB=35)), (1, pose())])
CHIP_HIT = 5

VOLLEY = clip([(3, pose(t=-5, y=0.53, lB=-5, kB=36, lF=-36, kF=92, aF=-30, eF=30, aB=62, eB=20)),
               (2, pose(t=-36, y=0.56, h=10, lB=-8, kB=22, lF=92, kF=8, aF=-70, eF=20, aB=122, eB=20)),
               (3, pose(t=-30, y=0.54, h=8, lB=-6, kB=26, lF=116, kF=10, aF=-80, eF=20, aB=100, eB=20)),
               (4, pose(t=-4, y=0.50, lB=4, kB=30, lF=30, kF=40, aF=-15, aB=35)), (1, pose())])
VOLLEY_HIT = 3

FLICK = clip([(2, pose(_C1)), (2, pose(t=6, y=0.50, lB=-4, kB=12, lF=26, kF=62, fF=-30, aF=-20, eF=40, aB=30)),
              (3, pose(t=2, y=0.51, lB=-2, kB=10, lF=52, kF=18, fF=-20, aF=-28, eF=30, aB=40)),
              (3, pose(t=0, y=0.50, lF=6, kF=14, lB=-6, kB=16, aF=-10, aB=20))])
FLICK_HIT = 3

BICYCLE = clip([
    (3, pose(t=-12, y=0.44, lF=26, kF=76, lB=-6, kB=70, aF=22, eF=40, aB=-22, eB=40)),
    (3, pose(rot=-40, t=-10, y=0.70, lB=96, kB=40, lF=10, kF=62, aF=100, eF=20, aB=72, eB=20)),
    (3, pose(rot=-105, t=-5, y=0.76, lB=62, kB=72, lF=140, kF=26, aF=150, eF=15, aB=122, eB=15)),
    (2, pose(rot=-142, t=0, y=0.76, h=10, lF=176, kF=4, lB=56, kB=62, aF=166, eF=10, aB=136, eB=10)),
    (3, pose(rot=-162, t=0, y=0.52, lF=112, kF=30, lB=72, kB=60, aF=176, eF=30, aB=150, eB=30)),
    (4, pose(rot=-96, t=0, y=0.20, lF=100, kF=62, lB=82, kB=84, aF=160, eF=20, aB=140, eB=30)),
    (4, pose(rot=-30, t=0, y=0.27, lF=82, kF=112, lB=80, kB=122, aF=30, eF=20, aB=-30, eB=20)),
    (5, pose(rot=0, t=6, y=0.42, lF=30, kF=70, lB=-10, kB=60, aF=10, aB=-10)), (1, pose())])
BICYCLE_HIT = 11

HEADER = clip([
    (2, pose(_C1)),
    (2, pose(t=36, y=0.56, lB=-36, kB=26, lF=40, kF=82, aF=-40, eF=60, aB=40, eB=60)),
    (3, pose(rot=72, t=8, y=0.56, h=-28, lF=-14, kF=14, lB=-26, kB=34, aF=-150, eF=-30, aB=-160, eB=-30)),
    (2, pose(rot=82, t=8, y=0.48, h=-30, lF=-12, kF=12, lB=-24, kB=30, aF=-150, eF=-30, aB=-160, eB=-30)),
    (4, pose(rot=88, t=6, y=0.21, h=-30, lF=-8, kF=20, lB=-14, kB=40, aF=-120, eF=-40, aB=-130, eB=-40)),
    (4, pose(rot=40, t=0, y=0.36, lF=40, kF=90, lB=10, kB=100, aF=-60, eF=-20, aB=-70, eB=-20)),
    (5, pose(rot=0, t=8, y=0.44, lF=28, kF=60, lB=-8, kB=50)), (1, pose())])
HEADER_HIT = 6

SLIDE = clip([(3, pose(_C1)), (3, pose(t=-8, y=0.36, lF=22, kF=96, lB=-20, kB=100, aF=90, eF=20, aB=90, eB=20)),
              (4, pose(t=-26, y=0.27, h=-26, lF=12, kF=106, lB=-8, kB=110, aF=156, eF=10, aB=142, eB=12))])
SLIDE_HOLD = pose(t=-26, y=0.27, h=-26, lF=12, kF=106, lB=-8, kB=110, aF=156, eF=10, aB=142, eB=12)
SLIDE_PUMP = clip([(3, SLIDE_HOLD), (3, pose(SLIDE_HOLD, aF=176, eF=2, aB=150)), (1, SLIDE_HOLD)])

_CROUCH = pose(t=10, y=0.43, lF=26, kF=62, lB=-10, kB=56, aF=-22, eF=50, aB=-30, eB=50)
JUMP_PUNCH = clip([(3, pose()), (3, _CROUCH),
                   (4, pose(t=-5, y=0.66, h=-16, lF=40, kF=82, lB=-14, kB=72, aF=178, eF=0, aB=-10, eB=112)),
                   (2, pose(t=-5, y=0.70, h=-18, lF=36, kF=78, lB=-12, kB=70, aF=178, eF=0, aB=-10, eB=112)),
                   (4, pose(t=8, y=0.45, h=-10, lF=24, kF=58, lB=-8, kB=52, aF=150, eF=10, aB=-20, eB=90)),
                   (3, pose(t=0, y=PELVIS, h=-12, aF=165, eF=5, aB=-10, eB=60))])

_TUCK = dict(lF=112, kF=132, lB=104, kB=138, aF=100, eF=100, aB=92, eB=104)
BACKFLIP = clip([(3, pose()), (3, _CROUCH),
                 (3, pose(rot=-40, t=-6, y=0.74, **_TUCK)),
                 (3, pose(rot=-130, t=0, y=0.84, **_TUCK)),
                 (3, pose(rot=-220, t=0, y=0.86, **_TUCK)),
                 (3, pose(rot=-310, t=0, y=0.78, **_TUCK)),
                 (4, pose(rot=-360, t=6, y=0.45, lF=26, kF=60, lB=-8, kB=52, aF=150, eF=10, aB=140, eB=10)),
                 (3, pose(rot=-360, t=0, y=PELVIS, h=-14, aF=168, eF=4, aB=160, eB=4))])

SIUU = clip([(3, pose()), (3, _CROUCH),
             (3, pose(t=-4, y=0.68, lF=40, kF=86, lB=20, kB=90, aF=-30, eF=20, aB=-40, eB=20)),
             (3, pose(view="front", y=0.70, lL=20, kL=60, lR=20, kR=60, aL=50, eL=10, aR=50, eR=10)),
             (4, pose(view="front", y=0.46, h=-8, lL=26, kL=14, lR=26, kR=14, aL=36, eL=0, aR=36, eR=0)),
             (1, pose(view="front", y=0.47, h=-12, lL=26, kL=12, lR=26, kR=12, aL=36, eL=0, aR=36, eR=0))])
SIUU_HOLD = pose(view="front", y=0.47, h=-12, lL=26, kL=12, lR=26, kR=12, aL=36, eL=0, aR=36, eR=0)

SKY = clip([(3, pose()), (3, pose(view="front", y=PELVIS)),
            (4, pose(view="front", y=PELVIS, h=-18, aL=168, eL=-6, aR=168, eR=-6, lL=8, lR=8)),
            (3, pose(view="front", y=0.60, h=-20, aL=172, eL=-4, aR=172, eR=-4, lL=4, kL=30, lR=4, kR=30)),
            (3, pose(view="front", y=PELVIS, h=-18, aL=168, eL=-6, aR=168, eR=-6, lL=8, lR=8))])
SKY_HOLD = pose(view="front", y=PELVIS, h=-18, aL=168, eL=-6, aR=168, eR=-6, lL=8, lR=8)

# referee: VAR check (draws the screen in the air) and the red card
REF_TV = clip([(3, pose(view="front")),
               (3, pose(view="front", aL=150, eL=40, aR=150, eR=40)),
               (4, pose(view="front", aL=118, eL=10, aR=118, eR=10)),
               (4, pose(view="front", aL=70, eL=0, aR=70, eR=0)),
               (4, pose(view="front", aL=40, eL=30, aR=40, eR=30)),
               (3, pose(view="front"))])
REF_POINT = pose(aF=95, eF=0, aB=-10, eB=20)          # points to the centre spot / the tunnel
REF_CARD = clip([(2, pose()), (3, pose(aF=-30, eF=60)), (4, pose(aF=150, eF=8, aB=-12, eB=24, h=-8)),
                 (1, pose(aF=150, eF=8, aB=-12, eB=24, h=-8))])

CLIPS = {"run": RUN, "strike": STRIKE, "chip": CHIP, "volley": VOLLEY, "flick": FLICK, "bicycle": BICYCLE,
         "header": HEADER, "slide": SLIDE, "slide_pump": SLIDE_PUMP, "jump": JUMP_PUNCH, "backflip": BACKFLIP,
         "siuu": SIUU, "sky": SKY, "ref_tv": REF_TV, "ref_card": REF_CARD,
         "hold_slide": [SLIDE_HOLD], "hold_siuu": [SIUU_HOLD], "hold_sky": [SKY_HOLD], "stand": [pose()],
         "stand_front": [pose(view="front")], "ref_point": [REF_POINT]}
HITS = {"strike": STRIKE_HIT, "chip": CHIP_HIT, "volley": VOLLEY_HIT, "flick": FLICK_HIT, "bicycle": BICYCLE_HIT,
        "header": HEADER_HIT}


def extent(frames):
    """(highest, lowest) point of a list of poses, in figure units."""
    top, bottom = 0.0, 0.0
    for p in frames:
        for _m, a, b, r in parts(p):
            top = max(top, a[1] + r, b[1] + r)
            bottom = min(bottom, a[1] - r, b[1] - r)
    return top, bottom


def all_poses():
    """Every pose any animation uses (drawn ahead of time by the warm-up)."""
    out = []
    for frames in CLIPS.values():
        out.extend(frames)
    return out
