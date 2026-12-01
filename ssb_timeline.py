# -*- coding: utf-8 -*-
"""SimplySportsBar: the match timeline (no Enigma2 imports).

Under each match, a line as long as the match's part of the bar. It is split
into the match's periods (halves, quarters, thirds, innings), filled up to the
minute the match has reached, and the moments of the match sit on it as small
icons at their minutes: the home team's above the line, the away team's below.
The pictures are drawn once and kept in /tmp.
"""
from __future__ import absolute_import, division, print_function

import os
import re
import math
import hashlib

try:
    from . import ssb_draw as D
except (ImportError, ValueError):
    import ssb_draw as D

VERSION = 1

# how a sport is timed: (clock, regulation periods, minutes per period, minutes per extra period)
#   up: the clock counts the match minutes (football, rugby)
#   down: every period counts down (basketball, hockey, American football, lacrosse)
#   innings: baseball
SPORTS = {
    "soccer": ("up", 2, 45.0, 15.0),
    "rugby": ("up", 2, 40.0, 10.0),
    "rugby-league": ("up", 2, 40.0, 5.0),
    "basketball": ("down", 4, 12.0, 5.0),
    "football": ("down", 4, 15.0, 10.0),
    "hockey": ("down", 3, 20.0, 5.0),
    "lacrosse": ("down", 4, 15.0, 4.0),
    "baseball": ("innings", 9, 1.0, 1.0),
}
LEAGUES = {
    "basketball/wnba": ("down", 4, 10.0, 5.0),
    "basketball/mens-college-basketball": ("down", 2, 20.0, 5.0),
    "basketball/womens-college-basketball": ("down", 4, 10.0, 5.0),
    "lacrosse/pll": ("down", 4, 12.0, 4.0),
}

ICON_KINDS = ("goal", "pen", "og", "yellow", "red", "yellowred")
PRIORITY = {"goal": 3, "pen": 3, "og": 3, "red": 2, "yellowred": 2, "yellow": 1}


def _clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def spec(m):
    """How match m is timed, or None (no timeline for its sport)."""
    if not m or m.get("kind", "team") != "team":
        return None
    return LEAGUES.get(m.get("slug") or "") or SPORTS.get(m.get("sport") or "")


# ---------------------------------------------------------------------------
# clocks
# ---------------------------------------------------------------------------
_UP = re.compile(r"(\d+)\s*'?\s*(?:\+\s*(\d+))?")
_DOWN_MS = re.compile(r"^\s*(\d+):(\d{1,2}(?:\.\d+)?)\s*$")
_DOWN_S = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*$")
_INNING = re.compile(r"(top|bot|bottom|mid|middle|end)\w*\s+(?:of\s+(?:the\s+)?)?(\d+)", re.I)


def up_minute(text):
    """(minute, added minutes) from "67'", "45'+2'", "90+4"; (None, 0) when there is none."""
    m = _UP.search((text or u"").replace(u"\u2019", u"'"))
    if not m:
        return None, 0.0
    return float(m.group(1)), float(m.group(2) or 0)


def down_left(text):
    """Minutes left in the period from "5:21", "0:45", "45.3" (seconds) or "0.0"; None when unknown."""
    t = text or u""
    m = _DOWN_MS.match(t)
    if m:
        return int(m.group(1)) + float(m.group(2)) / 60.0
    m = _DOWN_S.match(t)
    if m:
        return float(m.group(1)) / 60.0
    return None


def detail_minute(display, value=None, per=45.0, periods=2, extra=15.0):
    """Where a moment goes on the line, in match minutes. Added time stays inside its
    period: "45'+2'" goes just before the half-time mark, "90'+3'" at the end."""
    base, added = up_minute(display)
    if base is None:
        try:
            v = float(value)
        except (TypeError, ValueError):
            return None
        return v / 60.0 if v > 200 else v          # ESPN gives seconds; old feeds minutes
    ends = [per * k for k in range(1, periods + 1)] + [per * periods + extra, per * periods + 2 * extra]
    if added and base in ends:
        last = base == per * periods or base == ends[-1]
        return base if last else base - 0.25
    return base


# ---------------------------------------------------------------------------
# where the match is
# ---------------------------------------------------------------------------
def progress(m):
    """(done, total, ticks) for match m's line, or None when its sport has none.
    done: 0-1 (None before the start), total: length in minutes (innings for
    baseball), ticks: fractions where one period ends and the next begins."""
    sp = spec(m)
    if sp is None:
        return None
    clock, n, per, ot = sp
    cat, flag = m.get("cat"), m.get("flag") or ""
    try:
        period = int(m.get("period") or 0)
    except (TypeError, ValueError):
        period = 0
    if clock == "innings":
        inning, half = _inning(m)
        played = max(n, inning or 0, period if cat != "pre" else 0)
        total = float(played)
        ticks = [k / total for k in range(1, int(played))]
        if cat == "pre" or flag in ("PPD", "CAN"):
            return None if flag in ("PPD", "CAN") else (None, total, ticks)
        if cat == "post":
            return 1.0, total, ticks
        if inning is None:
            inning, half = max(1, period), 0.5
        return _clamp((inning - 1 + half) / total, 0.0, 1.0), total, ticks
    if flag in ("PPD", "CAN"):
        return None
    reg = n * per
    if clock == "up":
        et = period > n or (cat == "post" and _extra_time_detail(m))
        total = reg + (2 * ot if et else 0.0)
        ticks = [per * k / total for k in range(1, n)]
        if et:
            ticks += [reg / total, (reg + ot) / total]
    else:
        extra = max(0, period - n)
        total = reg + extra * ot
        ticks = [per * k / total for k in range(1, n)] + [(reg + j * ot) / total for j in range(extra)]
    if cat == "pre":
        return None, total, ticks
    if cat == "post":
        return 1.0, total, ticks
    done = _elapsed(m, clock, n, per, ot, period, flag)
    if done is None:
        return None, total, ticks
    return _clamp(done / total, 0.0, 1.0), total, ticks


def _extra_time_detail(m):
    d = (m.get("detail") or u"").upper()
    return u"AET" in d or u"PEN" in d or u"ET" == d.strip()


def _elapsed(m, clock, n, per, ot, period, flag):
    reg = n * per
    if clock == "up":
        if flag == "HT":
            return per if period <= 1 or period == 2 else reg + ot
        minute, _added = up_minute(m.get("clock") or m.get("detail"))
        if minute is None:
            return None
        p = max(1, period)
        if p <= n:
            lo, hi = per * (p - 1), per * p
        elif p == n + 1:
            lo, hi = reg, reg + ot
        elif p == n + 2:
            lo, hi = reg + ot, reg + 2 * ot
        else:                                   # penalty shoot-out: the line is full
            return reg + 2 * ot
        return _clamp(minute, lo, hi)
    left = down_left(m.get("clock"))
    p = max(1, period)
    if left is None:
        if flag == "HT":
            return per * (n // 2)
        return None
    if p <= n:
        return _clamp((p - 1) * per + (per - left), 0.0, reg)
    return reg + (p - n - 1) * ot + _clamp(ot - left, 0.0, ot)


def _inning(m):
    """(inning, how far through it) from "Top 5th", "Mid 5th", "Bot 5th", "End 5th"."""
    mt = _INNING.search(m.get("detail") or u"")
    if not mt:
        return None, 0.0
    word = mt.group(1).lower()
    half = {"top": 0.25, "mid": 0.5, "middle": 0.5, "bot": 0.75, "bottom": 0.75, "end": 1.0}.get(word, 0.5)
    return int(mt.group(2)), half


# ---------------------------------------------------------------------------
# the moments on the line
# ---------------------------------------------------------------------------
def spread(xs, width, size):
    """Icon centres near xs (sorted), at least most of an icon apart, inside [0, width]."""
    d = size * 0.80
    lo, hi = size / 2.0, max(size / 2.0, width - size / 2.0)
    out = []
    for x in xs:
        x = max(x, lo, (out[-1] + d) if out else lo)
        out.append(x)
    limit = hi
    for i in range(len(out) - 1, -1, -1):
        if out[i] > limit:
            out[i] = limit
        limit = out[i] - d
    return [max(lo, x) for x in out]


def place(m, total, width, size, per_side=6):
    """[(kind, side, centre x)] for match m's moments on a line `width` long."""
    out = []
    if not total:
        return out
    evs_all = [e for e in (m.get("tl") or []) if e and e[0] in ICON_KINDS and e[2] is not None]
    for side in ("h", "a"):
        evs = [(k, float(mn)) for k, s, mn in evs_all if s == side]
        if len(evs) > per_side:
            order = sorted(range(len(evs)), key=lambda i: (-PRIORITY[evs[i][0]], -evs[i][1]))
            evs = [evs[i] for i in sorted(order[:per_side])]
        evs.sort(key=lambda e: e[1])
        xs = spread([_clamp(mn / total, 0.0, 1.0) * width for _k, mn in evs], width, size)
        out += [(k, side, x) for (k, _mn), x in zip(evs, xs)]
    return out


# ---------------------------------------------------------------------------
# pictures
# ---------------------------------------------------------------------------
def _dir(cache=None):
    return os.path.join(cache or D.CACHE_DIR, "tl")


def _path(name, args, cache=None):
    key = hashlib.md5(repr((VERSION, name, args)).encode("utf-8")).hexdigest()[:18]
    return os.path.join(_dir(cache), "%s_%s.png" % (name, key))


def _write(path, data):
    d = os.path.dirname(path)
    if not os.path.isdir(d):
        os.makedirs(d)
    tmp = "%s.%d.part" % (path, os.getpid())
    with open(tmp, "wb") as f:
        f.write(data)
    os.rename(tmp, path)
    return path


def _have(path):
    try:
        return os.path.getsize(path) > 40
    except OSError:
        return False


def line_png(w, h, ticks, color, alpha=255, cache=None):
    """The line: a capsule w x h, cut into periods by small gaps at `ticks`."""
    w, h = max(2, int(w)), max(1, int(h))
    ticks = tuple(round(t, 4) for t in ticks if 0.0 < t < 1.0)
    path = _path("line", (w, h, ticks, color, int(alpha)), cache)
    if _have(path):
        return path
    rows = [bytearray(r) for r in D.render_rows(w, h, {"shape": "pill", "fill": D.rgba(color, alpha)})]
    gap = max(2, int(round(h * 0.6)))
    for t in ticks:
        a = int(round(t * w - gap / 2.0))
        a, b = max(0, a), min(w, a + gap)
        if b > a:
            for r in rows:
                r[a * 4:b * 4] = b"\x00" * ((b - a) * 4)
    return _write(path, D.encode_png(w, h, [bytes(r) for r in rows]))


def knob_png(d, color="FFFFFF", cache=None):
    """The marker at the minute the match has reached (like a media scrubber's knob)."""
    d = max(4, int(d))
    return D.make_png(d, d, {"shape": "circle", "fill": D.rgba(color), "border": max(1, int(round(d * 0.08))),
                             "border_color": (0, 0, 0, 110)}, _dir(cache))


def _rgbf(h):
    r, g, b = D.hex_rgb(h)
    return r / 255.0, g / 255.0, b / 255.0


def _card(cx, cy, w, h, angle, top, bottom):
    """fn(x, y) for a card with rounded corners, tilted by `angle` degrees (None outside)."""
    rr = max(0.8, w * 0.16)
    a = math.radians(-angle)
    ca, sa = math.cos(a), math.sin(a)
    t0, t1 = _rgbf(top), _rgbf(bottom)

    def fn(x, y):
        dx, dy = x - cx, y - cy
        lx, ly = dx * ca - dy * sa, dx * sa + dy * ca
        qx, qy = abs(lx) - (w / 2.0 - rr), abs(ly) - (h / 2.0 - rr)
        dist = math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - rr
        if dist > 1.0:
            return None
        if dist > 0.0:
            return (0.05, 0.05, 0.06, 0.5 * (1.0 - dist))
        k = _clamp((ly + h / 2.0) / h, 0.0, 1.0)
        col = tuple(t0[i] + (t1[i] - t0[i]) * k for i in range(3))
        if lx + 0.5 * ly < -w * 0.1 and dist < -1.0:
            col = tuple(c + (1.0 - c) * 0.16 for c in col)
        return col + (1.0,)
    return fn


YELLOW = ("FFE14D", "F5B800")
RED = ("FF5A4F", "C62828")


def icon_png(kind, s, cache=None):
    """Picture for a moment: a ball for goals (with a red dot for an own goal), cards."""
    s = max(8, int(s))
    path = _path("icon", (kind, s), cache)
    if _have(path):
        return path
    try:
        from . import ssb_fx as FX
    except (ImportError, ValueError):
        import ssb_fx as FX
    cv = FX.Canvas(s, s)
    if kind in ("goal", "pen", "og"):
        d = s - (s % 2) - (2 if s >= 14 else 0)
        ball = FX.ball_sprite(d, 0)
        cv.blit(ball, (s - ball.w) // 2, (s - ball.h) // 2)
        if kind == "og":
            r = s * 0.20
            cx, cy = s - r - 0.5, r + 0.5
            dot = FX.raster(s, s, lambda x, y: ((0.95, 0.22, 0.21, 1.0) if math.hypot(x - cx, y - cy) <= r else
                                               ((1.0, 1.0, 1.0, 1.0) if math.hypot(x - cx, y - cy) <= r + 1.1 else None)), 3)
            cv.blit(dot, 0, 0)
    else:
        ch = s * 0.84
        cw = ch * 0.68
        if kind == "yellowred":
            back = _card(s * 0.40, s * 0.52, cw * 0.92, ch * 0.92, -16, *YELLOW)
            front = _card(s * 0.60, s * 0.50, cw * 0.92, ch * 0.92, 6, *RED)

            def fn(x, y):
                c = front(x, y)
                if c is not None and c[3] >= 1.0:
                    return c
                return back(x, y) or c
        else:
            fn = _card(s / 2.0, s / 2.0, cw, ch, -10, *(YELLOW if kind == "yellow" else RED))
        cv.blit(FX.raster(s, s, fn, 3), 0, 0)
    return _write(path, cv.png())
