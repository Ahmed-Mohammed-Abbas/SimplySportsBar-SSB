# -*- coding: utf-8 -*-
"""SimplySportsBar: anti-aliased shape images (PNG) for the bar and its parts.

Pure Python (zlib + struct), so it works on every Enigma2 image. Rows are
built from runs of one colour, and only the pixels on a curved or slanted
edge are worked out one by one, so a full-width bar takes a fraction of a
second even on a slow box. Images are cached by their parameters.
"""
from __future__ import absolute_import, division, print_function

import os
import math
import zlib
import struct
import hashlib

CACHE_DIR = "/tmp/SimplySportsBar"
SS = 4  # vertical sub-samples per pixel row (edge smoothing)
_CLEAR = b"\x00\x00\x00\x00"


# ---------------------------------------------------------------------------
# colours
# ---------------------------------------------------------------------------
def hex_rgb(h):
    h = (h or "000000").lstrip("#")
    if len(h) == 8:          # AARRGGBB: ignore alpha
        h = h[2:]
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgba(h, alpha=255):
    r, g, b = hex_rgb(h)
    return (r, g, b, int(alpha))


def mix(c1, c2, t):
    """Blend two (r,g,b[,a]) colours: t=0 -> c1, t=1 -> c2."""
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(c1, c2))


def lighten(h, t):
    r, g, b = hex_rgb(h)
    return "%02X%02X%02X" % tuple(int(round(v + (255 - v) * t)) for v in (r, g, b))


def darken(h, t):
    r, g, b = hex_rgb(h)
    return "%02X%02X%02X" % tuple(int(round(v * (1 - t))) for v in (r, g, b))


def luminance(h):
    def ch(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = hex_rgb(h)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(h1, h2):
    a, b = luminance(h1), luminance(h2)
    if a < b:
        a, b = b, a
    return (a + 0.05) / (b + 0.05)


def text_on(bg, light="FFFFFF", dark="111111"):
    """The text colour (light or dark) that reads best on `bg`."""
    return light if contrast(light, bg) >= contrast(dark, bg) else dark


def e2col(h):
    """'RRGGBB' -> Enigma2 skin colour '#00RRGGBB' (opaque)."""
    return "#00" + (h or "FFFFFF").lstrip("#")[-6:].upper()


def rgb_int(h):
    r, g, b = hex_rgb(h)
    return (r << 16) | (g << 8) | b


# ---------------------------------------------------------------------------
# PNG
# ---------------------------------------------------------------------------
def _chunk(tag, data):
    crc = zlib.crc32(tag + data) & 0xffffffff
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def encode_png(w, h, rows):
    raw = b"".join([b"\x00" + r for r in rows])
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) +
            _chunk(b"IDAT", zlib.compress(raw, 6)) + _chunk(b"IEND", b""))


# ---------------------------------------------------------------------------
# shapes
# ---------------------------------------------------------------------------
SHAPES = ("rect", "round", "pill", "slant", "tab", "leaf", "circle", "squircle")
SQUIRCLE_N = 4.0   # superellipse corners: Apple-style continuous curvature


class Shape(object):
    def __init__(self, w, h, kind="rect", radius=0, slant=0):
        self.w, self.h = float(w), float(h)
        self.kind = kind if kind in SHAPES else "rect"
        m = min(self.w, self.h) / 2.0
        r = max(0.0, min(float(radius), m))
        if self.kind in ("pill", "circle"):
            self.radii = (m, m, m, m)
        elif self.kind in ("round", "squircle"):
            self.radii = (r, r, r, r)
        elif self.kind == "tab":
            self.radii = (r, r, 0.0, 0.0)
        elif self.kind == "leaf":
            self.radii = (r, 0.0, r, 0.0)
        else:
            self.radii = (0.0, 0.0, 0.0, 0.0)
        self.slant = min(float(slant), self.w * 0.4) if self.kind == "slant" else 0.0
        self.n = SQUIRCLE_N if self.kind == "squircle" else 2.0

    def _arc(self, r, dy):
        """Horizontal extent of a corner of radius r at distance dy from its centre line."""
        if self.n == 2.0:
            return math.sqrt(max(0.0, r * r - dy * dy))
        q = min(1.0, abs(dy) / r)
        return r * (1.0 - q ** self.n) ** (1.0 / self.n)

    def span(self, y, inset=0.0):
        """[xl, xr) covered on the horizontal line y (shape shrunk by `inset`), or None."""
        w, h = self.w, self.h
        if y < inset or y > h - inset:
            return None
        if self.kind == "slant":
            s = self.slant
            k = inset * math.sqrt(1.0 + (s / h) ** 2) if h else 0.0
            xl = s * (1.0 - y / h) + k
            xr = w - s * (y / h) - k
            return (xl, xr) if xr > xl else None
        tl, tr, br, bl = [max(0.0, r - inset) for r in self.radii]
        x0, x1, y0, y1 = inset, w - inset, inset, h - inset
        xl, xr = x0, x1
        if tl > 0 and y < y0 + tl:
            xl = x0 + tl - self._arc(tl, y0 + tl - y)
        elif bl > 0 and y > y1 - bl:
            xl = x0 + bl - self._arc(bl, y - (y1 - bl))
        if tr > 0 and y < y0 + tr:
            xr = x1 - tr + self._arc(tr, y0 + tr - y)
        elif br > 0 and y > y1 - br:
            xr = x1 - br + self._arc(br, y - (y1 - br))
        return (xl, xr) if xr > xl else None


def _zones(spans):
    valid = [s for s in spans if s is not None]
    if not valid:
        return None
    lo = min(s[0] for s in valid)
    hi = max(s[1] for s in valid)
    if len(valid) == len(spans):
        return lo, hi, max(s[0] for s in valid), min(s[1] for s in valid)
    return lo, hi, None, None


def _cls(z, a, b):
    """0: segment [a,b) fully outside, 1: fully inside, None: needs per-pixel."""
    if z is None:
        return 0
    lo, hi, fl, fr = z
    if b <= math.floor(lo) or a >= math.ceil(hi):
        return 0
    if fl is not None and fl <= fr and a >= math.ceil(fl) and b <= math.floor(fr):
        return 1
    return None


def _cov(spans, x):
    c = 0.0
    for s in spans:
        if s is None:
            continue
        lo = s[0] if s[0] > x else x
        hi = s[1] if s[1] < x + 1 else x + 1
        if hi > lo:
            c += hi - lo
    return c / len(spans)


def _f(c):
    c = tuple(c) + (255,) * (4 - len(c))
    return (c[0] / 255.0, c[1] / 255.0, c[2] / 255.0, c[3] / 255.0)


def _bytes(c):
    """float rgba -> 4 bytes (straight alpha)."""
    return bytes(bytearray([max(0, min(255, int(v * 255.0 + 0.5))) for v in c]))


def _over(top, base):
    """Alpha-composite float rgba `top` over `base`."""
    ta, ba = top[3], base[3]
    a = ta + ba * (1.0 - ta)
    if a <= 0:
        return (0.0, 0.0, 0.0, 0.0)
    return tuple((top[i] * ta + base[i] * ba * (1.0 - ta)) / a for i in range(3)) + (a,)


def _paint(runs, x0, x1, col, blend=False):
    """Repaint [x0, x1) of a run list [(a, b, colour)]."""
    if x1 <= x0:
        return runs
    out = []
    for a, b, c in runs:
        if b <= x0 or a >= x1:
            out.append((a, b, c))
            continue
        if a < x0:
            out.append((a, x0, c))
        out.append((max(a, x0), min(b, x1), _over(col, c) if blend else col))
        if b > x1:
            out.append((x1, b, c))
    return out


def render_rows(w, h, spec):
    """Rows (bytes, RGBA) of a shape image. spec keys:
    shape, radius, slant, fill (rgba), fill2 (rgba, bottom of a gradient), gloss (0-1),
    border (px), border_color (rgba), border_color2 (rgba, bottom of the border: a glass rim
    that is bright on top and faint below), stripes [(side, width, rgba)], seps [(x, width, rgba, inset)],
    hseps [(y, height, rgba, inset px)]: lines across (between the cards of a vertical bar)."""
    w, h = int(w), int(h)
    shape = Shape(w, h, spec.get("shape", "rect"), spec.get("radius", 0), spec.get("slant", 0))
    top = _f(spec.get("fill", (0, 0, 0, 255)))
    bottom = _f(spec.get("fill2") or spec.get("fill", (0, 0, 0, 255)))
    gloss = float(spec.get("gloss", 0) or 0)
    bw = float(spec.get("border", 0) or 0)
    bc_top = _f(spec.get("border_color") or (0, 0, 0, 0))
    bc_bot = _f(spec.get("border_color2") or spec.get("border_color") or (0, 0, 0, 0))
    stripes = [(s, int(sw), _f(c)) for s, sw, c in spec.get("stripes", ()) if int(sw) > 0]
    seps = [(int(x), max(1, int(sw)), _f(c), float(ins)) for x, sw, c, ins in spec.get("seps", ())]
    hseps = [(int(y0), max(1, int(sh)), _f(c), float(ins)) for y0, sh, c, ins in spec.get("hseps", ())]
    rows = []
    for y in range(h):
        subs = [y + (k + 0.5) / SS for k in range(SS)]
        outer = [shape.span(t) for t in subs]
        if not any(s is not None for s in outer):
            rows.append(_CLEAR * w)
            continue
        inner = [shape.span(t, bw) for t in subs] if bw > 0 else outer
        t = (y + 0.5) / h
        base = tuple(top[i] + (bottom[i] - top[i]) * t for i in range(4))
        bc = bc_top if bc_top == bc_bot else tuple(bc_top[i] + (bc_bot[i] - bc_top[i]) * t for i in range(4))
        bc_bytes = _bytes(bc)
        if gloss > 0 and t < 0.5:
            k = gloss * (1.0 - t / 0.5) * 0.45
            base = (base[0] + (1 - base[0]) * k, base[1] + (1 - base[1]) * k,
                    base[2] + (1 - base[2]) * k, base[3] + (1 - base[3]) * k * 0.5)
        valid = [s for s in outer if s is not None]
        ml = sum(s[0] for s in valid) / len(valid)
        mr = sum(s[1] for s in valid) / len(valid)
        runs = [(0, w, base)]
        for side, sw, col in stripes:
            if side == "left":
                runs = _paint(runs, max(0, int(round(ml))), min(w, int(round(ml + sw))), col)
            elif side == "right":
                runs = _paint(runs, max(0, int(round(mr - sw))), min(w, int(round(mr))), col)
            elif (side == "top" and y < sw) or (side == "bottom" and y >= h - sw):
                runs = [(0, w, col)]
        for x, sw, col, ins in seps:
            if ins * h <= y < h - ins * h:
                runs = _paint(runs, max(0, x), min(w, x + sw), col, blend=True)
        for y0, sh, col, ins in hseps:
            if y0 <= y < y0 + sh:
                runs = _paint(runs, max(0, int(round(ml + ins))), min(w, int(round(mr - ins))), col, blend=True)
        zo = _zones(outer)
        zi = _zones(inner) if bw > 0 else zo
        pts = set([0, w])
        for z in (zo, zi):
            if z:
                lo, hi, fl, fr = z
                pts.update([int(math.floor(lo)), int(math.ceil(hi))])
                if fl is not None:
                    pts.update([int(math.ceil(fl)), int(math.floor(fr))])
        for a, b, _c in runs:
            pts.update([a, b])
        pts = sorted(p for p in pts if 0 <= p <= w)
        parts = []
        ri = 0
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            if b <= a:
                continue
            while runs[ri][1] <= a:
                ri += 1
            fc = runs[ri][2]
            co = _cls(zo, a, b)
            ci = _cls(zi, a, b) if bw > 0 else co
            if co == 0:
                parts.append(_CLEAR * (b - a))
            elif co == 1 and ci == 1:
                parts.append(_bytes(fc) * (b - a))
            elif co == 1 and ci == 0:
                parts.append(bc_bytes * (b - a))
            else:
                px = []
                for x in range(a, b):
                    c_o = _cov(outer, x) if co is None else float(co)
                    c_i = (_cov(inner, x) if ci is None else float(ci)) if bw > 0 else c_o
                    c_i = min(c_i, c_o)
                    af = fc[3] * c_i
                    ab = bc[3] * (c_o - c_i)
                    A = af + ab
                    if A <= 0.0005:
                        px.append(_CLEAR)
                        continue
                    px.append(_bytes(tuple((fc[j] * af + bc[j] * ab) / A for j in range(3)) + (A,)))
                parts.append(b"".join(px))
        rows.append(b"".join(parts))
    return rows


def make_png(w, h, spec, cache_dir=None):
    """Path of a cached PNG for this shape (created if needed)."""
    cache_dir = cache_dir or CACHE_DIR
    w, h = max(1, int(w)), max(1, int(h))
    key = hashlib.md5(repr((w, h, sorted(spec.items()))).encode("utf-8")).hexdigest()[:20]
    path = os.path.join(cache_dir, "s_%s.png" % key)
    if os.path.exists(path) and os.path.getsize(path) > 40:
        return path
    if not os.path.isdir(cache_dir):
        os.makedirs(cache_dir)
    data = encode_png(w, h, render_rows(w, h, spec))
    tmp = path + ".part"
    with open(tmp, "wb") as f:
        f.write(data)
    os.rename(tmp, path)
    return path


def clean_cache(cache_dir=None, keep=400):
    """Remove the oldest cached images when there are too many."""
    cache_dir = cache_dir or CACHE_DIR
    try:
        files = [os.path.join(cache_dir, f) for f in os.listdir(cache_dir) if f.startswith("s_")]
        if len(files) <= keep:
            return
        files.sort(key=lambda p: os.path.getmtime(p))
        for p in files[:len(files) - keep]:
            os.remove(p)
    except Exception:
        pass
