# -*- coding: utf-8 -*-
"""SimplySportsBar layouts: where every part of the bar goes.

build_layout(options, desktop_w, desktop_h) returns a Layout with the skin
XML (in the receiver's own pixels), the widget names per match slot, the
pre-drawn images (background, score box, badges ...) and font sizes.
No Enigma2 imports, so layouts can be checked anywhere.

Sizes follow the bar height. A slot that is too narrow for its height first
drops extras (league logo, then red cards, then team logos), and if that is
not enough its contents are drawn smaller and centred vertically.

The vertical layout stacks the matches as cards down a side of the screen;
there the height setting is the size of a card's rows. With the timeline on,
every match gets a line under it (the bar grows by a strip).
"""
from __future__ import absolute_import, division, print_function

import hashlib

try:
    from . import ssb_draw as D
    from . import ssb_timeline as TL
except (ImportError, ValueError):
    import ssb_draw as D
    import ssb_timeline as TL

MIN_SLOT = {"compact": 300, "classic": 440, "scoreboard": 320}   # 1920-wide units
MIN_SLOT_K = {"compact": 6.1, "classic": 3.4, "scoreboard": 4.8}  # slot width per unit of height
CLASSIC_MIN_H = 70
RED_CARD = "E53935"
V_UNITS = 2.98            # a vertical card is this many rows high (header, two teams, padding)
V_TIMELINE = 0.92         # ... plus this with the timeline
TL_ICONS = 6              # timeline icons per team


def _r(v):
    return int(round(v))


class Layout(object):
    pass


def timeline_on(o):
    return o.get("timeline", "off") in ("on", "line")


def timeline_h(h):
    """Height of the timeline strip under a bar `h` high (1920x1080 units)."""
    return max(26, _r(h * 0.66))


def vertical_dims(o):
    """A vertical bar: (width, height, cards, card height, row height, top pad, bottom pad), 1920x1080 units."""
    W = max(260, min(720, int(o["width"])))
    R = max(22.0, min(int(o["height"]) * 0.72, W / 4.4))     # a narrow card keeps its rows in proportion
    U = V_UNITS + (V_TIMELINE if timeline_on(o) else 0.0)
    radius = int(o.get("radius", 16)) if o.get("shape") not in ("rect", "slant") else 0
    pad = max(6.0, radius * 0.34) + int(o.get("border", 0) or 0)
    if o.get("stripes") in ("top", "bottom"):
        pad += int(o.get("stripe_w", 6))
    pad_b = pad + (R * 0.62 if o.get("show_pager") else 0.0)
    room = (1080 - 2 * int(o.get("margin", 24))) if o.get("position", "") != "custom" else 1080
    n = max(1, int(o.get("slots", 1)))
    while n > 1 and pad + pad_b + n * R * U > room:
        n -= 1
    return W, _r(pad + pad_b + n * R * U), n, R * U, R, pad, pad_b


def bar_size(o):
    """(width, height) of the bar in 1920x1080 units."""
    if o.get("layout") == "vertical":
        W, H = vertical_dims(o)[:2]
        return W, min(1080, H)
    W = max(200, min(1920, int(o["width"])))
    H = max(30, min(400, int(o["height"])))
    if timeline_on(o):
        H = min(560, H + timeline_h(H))
    return W, H


def bar_rect(o, dw, dh):
    """(x, y, w, h) of the bar in desktop pixels, plus the scale factors."""
    sx, sy = dw / 1920.0, dh / 1080.0
    W, H = bar_size(o)
    m = int(o.get("margin", 24))
    pos = o.get("position", "top_center")
    if pos == "custom":
        x, y = int(o.get("pos_x", 0)), int(o.get("pos_y", 0))
    else:
        vert, horiz = pos.split("_")
        x = {"left": m, "center": (1920 - W) / 2.0, "right": 1920 - W - m}.get(horiz, (1920 - W) / 2.0)
        y = {"top": m, "bottom": 1080 - H - m, "middle": (1080 - H) / 2.0}.get(vert, m)
    x = max(0, min(1920 - W, x))
    y = max(0, min(1080 - H, y))
    return _r(x * sx), _r(y * sy), max(1, _r(W * sx)), max(1, _r(H * sy)), sx, sy


def design_pos(o, dw, dh):
    """Top-left of the bar in 1920x1080 units (what the editor starts from)."""
    x, y, _w, _h, sx, sy = bar_rect(o, dw, dh)
    return _r(x / sx), _r(y / sy)


# ---------------------------------------------------------------------------
# text width estimate (for choosing a team name that fits)
# ---------------------------------------------------------------------------
_NARROW = set(u"il.,'|!:;ftrj()[]")
_WIDE = set(u"mwMW@%")


def text_width(text, px):
    w = 0.0
    for ch in text or u"":
        if ch == u" ":
            w += 0.28
        elif ch in _NARROW:
            w += 0.32
        elif ch in _WIDE:
            w += 0.86
        elif u"؀" <= ch <= u"ۿ":
            w += 0.50
        elif ch.isdigit():
            w += 0.58
        elif ch.isupper():
            w += 0.68
        else:
            w += 0.55
    return w * px * 1.04


def fits(text, width, px):
    return text_width(text, px) <= width


def fit_text(candidates, width, px, fits=fits):
    """First candidate that fits `width`, else the last one shortened with an ellipsis."""
    cands = [c for c in candidates if c]
    if not cands:
        return u""
    for c in cands:
        if fits(c, width, px):
            return c
    c = cands[-1]
    while len(c) > 1 and not fits(c + u"…", width, px):
        c = c[:-1]
    return c.rstrip() + u"…" if c != cands[-1] else c


# ---------------------------------------------------------------------------
# skin pieces
# ---------------------------------------------------------------------------
class _Builder(object):
    def __init__(self, font):
        self.font = font
        self.xml = []
        self.labels = []
        self.pixmaps = []
        self.dy = 0          # vertical offset of the slot being built

    def label(self, name, x, y, w, h, px, fg, halign="center", bg="000000", z=4, valign="center", wrap=False):
        px = min(int(px), max(10, int(h * 0.92)))     # never taller than its own box
        self.labels.append(name)
        self.xml.append(
            '<widget name="%s" position="%d,%d" size="%d,%d" font="%s;%d" foregroundColor="%s" '
            'backgroundColor="%s" transparent="1" halign="%s" valign="%s" zPosition="%d"%s />'
            % (name, x, y + self.dy, max(1, w), max(1, h), self.font, max(10, px), D.e2col(fg), D.e2col(bg),
               halign, valign, z, "" if wrap else ' noWrap="1"'))
        return px

    def pix(self, name, x, y, w, h, z=2, path=None, scale=True):
        self.pixmaps.append(name)
        self.xml.append('<widget name="%s" position="%d,%d" size="%d,%d" alphatest="blend" zPosition="%d"%s%s />'
                        % (name, x, y + self.dy, max(1, w), max(1, h), z, ' scale="1"' if scale else "",
                           (' pixmap="%s"' % path) if path else ""))

    def image(self, x, y, w, h, path, z=0):
        self.xml.append('<ePixmap position="%d,%d" size="%d,%d" pixmap="%s" alphatest="blend" zPosition="%d" />'
                        % (x, y, max(1, w), max(1, h), path, z))


def _piece(kind, w, h, color, cache, radius=None, alpha=255, gloss=0.0, rim=False):
    """A small shape image (score box, badge, plate ...). kind 'none' -> None.
    rim: a Liquid Glass edge (bright on top, faint below)."""
    if kind == "none" or w < 1 or h < 1:
        return None
    if radius is None:
        radius = h * (0.5 if kind == "squircle" else 0.28)
    spec = {"shape": kind, "radius": radius, "fill": D.rgba(color, alpha),
            "fill2": D.rgba(D.darken(color, 0.10), alpha) if gloss else D.rgba(color, alpha), "gloss": gloss}
    if rim:
        spec.update(border=max(1, _r(h * 0.04)), border_color=(255, 255, 255, 120), border_color2=(255, 255, 255, 28))
    return D.make_png(w, h, spec, cache)


AUTO_FALLBACK = {"layout": "compact", "shape": "round", "bg_style": "glass", "stripes": "both", "box_shape": "round",
                 "badge_shape": "pill", "logo_plate": "none"}


def _settle(o):
    """Never draw "auto": the controller replaces it with the current pick; a plain default otherwise."""
    if any(o.get(k) == "auto" for k in AUTO_FALLBACK):
        o = dict(o)
        for k, v in AUTO_FALLBACK.items():
            if o.get(k) == "auto":
                o[k] = v
    return o


def _logo(B, S, side, x, y, size, o, L, cache):
    """Logo with an optional backing plate."""
    plate = o.get("logo_plate", "none")
    if plate != "none":
        kind = "circle" if plate == "circle" else "round"
        path = _piece(kind, size, size, o["colors"]["plate"], cache, radius=size * 0.24, alpha=235)
        B.pix(S + side + "plate", x, y, size, size, z=2, path=path, scale=False)
        L[side + "plate"] = S + side + "plate"
        ins = _r(size * 0.13)
        B.pix(S + side + "logo", x + ins, y + ins, size - 2 * ins, size - 2 * ins, z=3)
        L["logo_px"] = size - 2 * ins
    else:
        B.pix(S + side + "logo", x, y, size, size, z=3)
        L["logo_px"] = size
    L[side + "logo"] = S + side + "logo"


def score_chars(matches):
    """Characters in the longest score of these matches: 2 (football), 3 (basketball), 4+ (cricket)."""
    n = 1
    for m in matches or []:
        if m.get("kind", "team") != "team":
            continue
        for side in ("h", "a"):
            n = max(n, len(((m.get(side) or {}).get("score") or u"").strip()))
    return min(4, max(2, n))


def _sep_w(px, w):
    return max(_r(px * 0.62), _r(w * 0.16))


def score_box_w(base_w, h, k, chars):
    """Score box width: base_w, or wider so `chars` digits a side fit at the text size
    (basketball's 112 - 108, or large text)."""
    px = min(_r(h * 0.64 * k), max(10, int(h * 0.92)))
    side = text_width(u"8" * min(3, max(2, chars)), px) / 0.95 + 2     # longer (cricket) scores shrink instead
    return max(base_w, _r(2 * side + _sep_w(px, base_w)))


def fit_px(text, width, px, least=0.55):
    """Font size (px or smaller) at which `text` fits `width`."""
    p = int(px)
    floor = max(10, int(px * least))
    while p > floor and text_width(text, p) > width * 0.96:
        p -= 1
    return p


def _score_box(B, S, x, y, w, h, k, o, M, L):
    c = o["colors"]
    L["box_pix"] = M["box"](w, h)
    if L["box_pix"]["normal"]:
        B.pix(S + "box", x, y, w, h, z=2, path=L["box_pix"]["normal"], scale=False)
        L["box"] = S + "box"
        fg, bg = c["box_text"], c["box"]
    else:
        fg, bg = c["text"], c["bg1"]
    px = _r(h * 0.64 * k)
    sep = _sep_w(px, w)
    side = (w - sep) // 2
    px = B.label(S + "hs", x, y, side, h, px, fg, "center", bg, z=4)
    B.label(S + "sep", x + side, y, w - 2 * side, h, _r(px * 0.8), fg, "center", bg, z=4)
    B.label(S + "as", x + w - side, y, side, h, px, fg, "center", bg, z=4)
    mid_px = B.label(S + "mid", x, y, w, h, _r(h * 0.46 * k), fg, "center", bg, z=4)
    L.update(hs=S + "hs", sep=S + "sep", as_=S + "as", mid=S + "mid", box_w=w, mid_px=mid_px,
             score_px=px, score_w=side)


def _badge(B, S, x, y, w, h, k, o, M, L):
    c = o["colors"]
    L["badge_pix"] = M["badge"](w, h)
    if L["badge_pix"]["pre"]:
        B.pix(S + "badge", x, y, w, h, z=2, path=L["badge_pix"]["pre"], scale=False)
        L["badge"] = S + "badge"
        bg = c["pre"]
    else:
        bg = c["bg1"]
    px = B.label(S + "btxt", x, y, w, h, _r(h * 0.60 * k), c["pre_text"], "center", bg, z=4)
    L.update(btxt=S + "btxt", badge_w=w, badge_px=px)


def _cards(B, S, side, x, y, w, h, M, L):
    B.pix(S + side + "rc", x, y, w, h, z=3, path=M["card"](w, h), scale=False)
    B.label(S + side + "rcn", x, y, w, h, _r(h * 0.62), "FFFFFF", "center", RED_CARD, z=5)
    L[side + "rc"] = S + side + "rc"
    L[side + "rcn"] = S + side + "rcn"


# ---------------------------------------------------------------------------
# slot layouts: X, Wd = slot left and width; H = content height (B.dy centres it)
# ---------------------------------------------------------------------------
def _compact(B, i, X, Wd, H, o, k, M, cache):
    S = "s%d_" % i
    c = o["colors"]
    p, g = max(3, _r(H * 0.14)), max(2, _r(H * 0.08))
    logo = _r(H * 0.66) if o["show_logos"] else 0
    llogo = _r(H * 0.50) if o["show_league"] else 0
    sbh = _r(H * 0.70)
    sbw = score_box_w(_r(H * 1.62), sbh, k, o.get("score_chars", 2))
    bw, bh = _r(H * 1.40), _r(H * 0.52)
    rc = _r(H * 0.17) if o["show_cards"] else 0

    def room():
        need = (2 * p + (llogo + g if llogo else 0) + (2 * (logo + g) if logo else 0) +
                (2 * (rc + 3) if rc else 0) + sbw + 3 * g + bw)
        return (Wd - need) // 2

    min_name = _r(H * 1.45)
    if room() < min_name and llogo:
        llogo = 0
    if room() < min_name:
        sbw, bw = score_box_w(_r(H * 1.36), sbh, k, o.get("score_chars", 2)), _r(H * 1.18)
    if room() < min_name and rc:
        rc = 0
    if room() < min_name and logo:
        logo = 0
    if room() < min_name:            # names give way down to a box where the digits stay readable
        sbw = max(score_box_w(_r(H * 1.36), sbh, k * 0.72, o.get("score_chars", 2)), sbw - 2 * (min_name - room()))
    name_w = max(4, room())
    name_px = min(_r(H * 0.40 * k), _r(H * 0.62))
    L = {"kind": "compact", "name_w": name_w, "name_px": name_px}
    x = X + p
    if llogo:
        B.pix(S + "llogo", x, (H - llogo) // 2, llogo, llogo, z=3)
        L["llogo"], L["llogo_px"] = S + "llogo", llogo
        x += llogo + g
    if logo:
        _logo(B, S, "h", x, (H - logo) // 2, logo, o, L, cache)
        x += logo + g
    L["name_px"] = B.label(S + "home", x, 0, name_w, H, name_px, c["text"], "right", c["bg1"])
    L["home"] = S + "home"
    x += name_w
    rch = _r(rc * 1.38)
    if rc:
        _cards(B, S, "h", x + 3, (H - rch) // 2, rc, rch, M, L)
        x += rc + 3
    x += g
    _score_box(B, S, x, (H - sbh) // 2, sbw, sbh, k, o, M, L)
    x += sbw + g
    if rc:
        _cards(B, S, "a", x, (H - rch) // 2, rc, rch, M, L)
        x += rc + 3
    B.label(S + "away", x, 0, name_w, H, name_px, c["text"], "left", c["bg1"])
    L["away"] = S + "away"
    x += name_w + g
    if logo:
        _logo(B, S, "a", x, (H - logo) // 2, logo, o, L, cache)
        x += logo + g
    _badge(B, S, x, (H - bh) // 2, bw, bh, k, o, M, L)
    return L


def _classic(B, i, X, Wd, H, o, k, M, cache):
    S = "s%d_" % i
    c = o["colors"]
    p, g = max(3, _r(H * 0.10)), max(2, _r(H * 0.06))
    t = _r(H * 0.36)
    mH = H - t
    L = {"kind": "classic"}
    bw, bh = _r(mH * 1.55), _r(t * 0.82)
    x = X + p
    if o["show_league"]:
        ll = _r(t * 0.80)
        B.pix(S + "llogo", x, (t - ll) // 2 + 1, ll, ll, z=3)
        L["llogo"], L["llogo_px"] = S + "llogo", ll
        x += ll + g
        lw = max(4, X + Wd - p - bw - g - x)
        L["league_w"] = lw
        L["league_px"] = B.label(S + "league", x, 0, lw, t, _r(t * 0.60 * k), c["league"], "left", c["bg1"])
        L["league"] = S + "league"
    _badge(B, S, X + Wd - p - bw, (t - bh) // 2 + 1, bw, bh, k, o, M, L)
    logo = _r(mH * 0.80) if o["show_logos"] else 0
    sbh = _r(mH * 0.80)
    sbw = score_box_w(_r(mH * 1.70), sbh, k, o.get("score_chars", 2))
    rc = _r(mH * 0.22) if o["show_cards"] else 0

    def room():
        return (Wd - (2 * p + (2 * (logo + g) if logo else 0) + (2 * (rc + 3) if rc else 0) + sbw + 2 * g)) // 2

    if room() < _r(mH * 1.4) and rc:
        rc = 0
    if room() < _r(mH * 1.4) and logo:
        logo = 0
    if room() < _r(mH * 1.4):
        sbw = max(score_box_w(_r(mH * 1.70), sbh, k * 0.72, o.get("score_chars", 2)),
                  sbw - 2 * (_r(mH * 1.4) - room()))
    name_w = max(4, room())
    name_px = min(_r(mH * 0.50 * k), _r(mH * 0.70))
    L.update(name_w=name_w, name_px=name_px)
    y0 = t
    x = X + p
    if logo:
        _logo(B, S, "h", x, y0 + (mH - logo) // 2, logo, o, L, cache)
        x += logo + g
    L["name_px"] = B.label(S + "home", x, y0, name_w, mH, name_px, c["text"], "right", c["bg1"])
    L["home"] = S + "home"
    x += name_w
    rch = _r(rc * 1.38)
    if rc:
        _cards(B, S, "h", x + 3, y0 + (mH - rch) // 2, rc, rch, M, L)
        x += rc + 3
    x += g
    _score_box(B, S, x, y0 + (mH - sbh) // 2, sbw, sbh, k, o, M, L)
    x += sbw + g
    if rc:
        _cards(B, S, "a", x, y0 + (mH - rch) // 2, rc, rch, M, L)
        x += rc + 3
    B.label(S + "away", x, y0, name_w, mH, name_px, c["text"], "left", c["bg1"])
    L["away"] = S + "away"
    x += name_w + g
    if logo:
        _logo(B, S, "a", x, y0 + (mH - logo) // 2, logo, o, L, cache)
    return L


def _scoreboard(B, i, X, Wd, H, o, k, M, cache):
    S = "s%d_" % i
    c = o["colors"]
    p, g = max(3, _r(H * 0.10)), max(2, _r(H * 0.07))
    gap = max(1, _r(H * 0.03))
    bh = _r(H * 0.74)
    sbh = _r(H * 0.84)
    sbw = score_box_w(_r(H * 1.30), sbh, k, o.get("score_chars", 2))
    tw, th = _r(H * 1.40), _r(H * 0.62)
    llogo = _r(H * 0.56) if o["show_league"] else 0
    lsz = _r(bh * 0.72) if o["show_logos"] else 0
    ins = _r(bh * 0.14)
    rc = _r(bh * 0.24) if o["show_cards"] else 0
    name_px = min(_r(bh * 0.50 * k), _r(bh * 0.74))
    min_name = max(_r(H * 0.75), _r(text_width(u"MUN", name_px) * 1.06))       # room for the three-letter names

    def room():
        return (Wd - (2 * p + (llogo + g if llogo else 0) + sbw + 2 * gap + g + tw)) // 2

    def blk_min():
        return 2 * ins + (lsz + ins if lsz else 0) + (rc + 2 if rc else 0) + min_name

    if room() < blk_min() and llogo:
        llogo = 0
    if room() < blk_min():
        sbw, tw = score_box_w(_r(H * 1.10), sbh, k, o.get("score_chars", 2)), _r(H * 1.15)
    if room() < blk_min() and rc:
        rc = 0
    if room() < blk_min() and lsz:
        lsz = 0
    if room() < blk_min():
        sbw = max(score_box_w(_r(H * 1.10), sbh, k * 0.72, o.get("score_chars", 2)), sbw - 2 * (blk_min() - room()))
    blk_w = max(4, room())
    L = {"kind": "scoreboard", "block_w": blk_w, "block_h": bh, "logo_px": lsz}
    x = X + p
    if llogo:
        B.pix(S + "llogo", x, (H - llogo) // 2, llogo, llogo, z=3)
        L["llogo"], L["llogo_px"] = S + "llogo", llogo
        x += llogo + g
    by = (H - bh) // 2
    rch = _r(rc * 1.38)
    # home block: [logo | name | card]
    B.pix(S + "hblock", x, by, blk_w, bh, z=1, scale=False)
    L["hblock"] = S + "hblock"
    nx = x + ins + (lsz + ins if lsz else 0)
    if lsz:
        B.pix(S + "hlogo", x + ins, by + (bh - lsz) // 2, lsz, lsz, z=3)
        L["hlogo"] = S + "hlogo"
    nw = max(4, x + blk_w - ins - (rc + 2 if rc else 0) - nx)
    name_px = B.label(S + "home", nx, by, nw, bh, name_px, "FFFFFF", "center", c["bg1"])
    L["home"] = S + "home"
    if rc:
        _cards(B, S, "h", x + blk_w - ins - rc, by + (bh - rch) // 2, rc, rch, M, L)
    x += blk_w + gap
    _score_box(B, S, x, (H - sbh) // 2, sbw, sbh, k, o, M, L)
    x += sbw + gap
    # away block: [card | name | logo]
    B.pix(S + "ablock", x, by, blk_w, bh, z=1, scale=False)
    L["ablock"] = S + "ablock"
    nx = x + ins + (rc + 2 if rc else 0)
    if rc:
        _cards(B, S, "a", x + ins, by + (bh - rch) // 2, rc, rch, M, L)
    nw = max(4, x + blk_w - ins - (lsz + ins if lsz else 0) - nx)
    B.label(S + "away", nx, by, nw, bh, name_px, "FFFFFF", "center", c["bg1"])
    L["away"] = S + "away"
    if lsz:
        B.pix(S + "alogo", x + blk_w - ins - lsz, by + (bh - lsz) // 2, lsz, lsz, z=3)
        L["alogo"] = S + "alogo"
    x += blk_w + g
    _badge(B, S, x, (H - th) // 2, tw, th, k, o, M, L)
    L.update(name_w=nw, name_px=name_px)
    return L


STYLES = {"compact": _compact, "classic": _classic, "scoreboard": _scoreboard}


def _vertical(B, i, X, Wd, R, o, k, M, cache):
    """A match card: [league logo, league ... status] over two team rows, the score box
    on the right across both rows (the Apple Sports widget's arrangement)."""
    S = "s%d_" % i
    c = o["colors"]
    p, pv, g = max(4, _r(R * 0.24)), max(2, _r(R * 0.16)), max(3, _r(R * 0.14))
    hh = _r(R * 0.66)
    L = {"kind": "vertical", "row_h": R}
    bw, bh = _r(R * 1.62), _r(hh * 0.86)
    _badge(B, S, X + Wd - p - bw, pv + (hh - bh) // 2, bw, bh, k, o, M, L)
    if o["show_league"]:
        ll = _r(hh * 0.78)
        B.pix(S + "llogo", X + p, pv + (hh - ll) // 2, ll, ll, z=3)
        L["llogo"], L["llogo_px"] = S + "llogo", ll
        lx = X + p + ll + g
        lw = max(4, X + Wd - p - bw - g - lx)
        L["league_w"] = lw
        L["league_px"] = B.label(S + "league", lx, pv, lw, hh, _r(hh * 0.60 * k), c["league"], "left", c["bg1"])
        L["league"] = S + "league"
    y0 = pv + hh
    gv = max(2, _r(R * 0.12))
    sbh = 2 * _r(R) - gv
    half = sbh // 2
    spx = min(_r(half * 0.74 * k), max(10, int(half * 0.92)))
    chars = min(3, max(2, o.get("score_chars", 2)))
    sbw = max(_r(R * 1.25), _r(text_width(u"8" * chars, spx) / 0.92 + R * 0.36))
    bx, by = X + Wd - p - sbw, y0 + gv // 2
    L["box_pix"] = M["box"](sbw, sbh)
    if L["box_pix"]["normal"]:
        B.pix(S + "box", bx, by, sbw, sbh, z=2, path=L["box_pix"]["normal"], scale=False)
        L["box"] = S + "box"
        fg, bg = c["box_text"], c["box"]
    else:
        fg, bg = c["text"], c["bg1"]
    spx = B.label(S + "hs", bx, by, sbw, half, spx, fg, "center", bg, z=4)
    B.label(S + "as", bx, by + sbh - half, sbw, half, spx, fg, "center", bg, z=4)
    mid_px = B.label(S + "mid", bx, by, sbw, sbh, _r(R * 0.44 * k), fg, "center", bg, z=4)
    L.update(hs=S + "hs", as_=S + "as", mid=S + "mid", box_w=sbw, mid_px=mid_px, score_px=spx,
             score_w=sbw - 2 * max(2, _r(R * 0.12)))
    logo = _r(R * 0.70) if o["show_logos"] else 0
    rc = _r(R * 0.20) if o["show_cards"] else 0

    def room():
        return (bx - g - (rc + g if rc else 0)) - (X + p + (logo + g if logo else 0))
    if room() < _r(R * 1.8) and rc:
        rc = 0
    if room() < _r(R * 1.8) and logo:
        logo = 0
    rch = _r(rc * 1.38)
    nx = X + p + (logo + g if logo else 0)
    rx = bx - g - rc
    nw = max(4, (rx - g if rc else bx - g) - nx)
    name_px = min(_r(R * 0.50 * k), _r(R * 0.70))
    for row, side, key in ((0, "h", "home"), (1, "a", "away")):
        ry = y0 + _r(row * R)
        if logo:
            _logo(B, S, side, X + p, ry + (_r(R) - logo) // 2, logo, o, L, cache)
        name_px = B.label(S + key, nx, ry, nw, _r(R), name_px, c["text"], "left", c["bg1"])
        L[key] = S + key
        if rc:
            _cards(B, S, side, rx, ry + (_r(R) - rch) // 2, rc, rch, M, L)
    L.update(name_w=nw, name_px=name_px, pad=p, team_y=y0)
    return L


def _timeline(B, S, x, y, w, h, k, o, L, cache):
    """A match's timeline strip (dialog pixels): the line, its filled part, the knob at the
    minute reached, icons for the moments (home above, away below) and a short text
    (kick-off countdown) for matches that have not started."""
    c = o["colors"]
    lt = max(2, _r(h * 0.10))
    s = max(8, min(_r(h * 0.46), (h - lt) // 2 - 1))
    lx, lw = x + s // 2 + 1, max(8, w - s - 2)
    cy = y + h / 2.0
    ly = int(cy - lt / 2.0)
    kd = max(lt * 2 + 2, _r(h * 0.34))
    kd += (kd - lt) % 2
    B.dy = 0
    B.pix(S + "tlt", lx, ly, lw, lt, z=3, scale=False)
    B.pix(S + "tlf", lx, ly, lw, lt, z=4, scale=False)
    B.pix(S + "tlk", lx, ly + (lt - kd) // 2, kd, kd, z=6, path=TL.knob_png(kd, cache=cache), scale=False)
    icons = []
    if o.get("timeline") == "on":
        for j in range(2 * TL_ICONS):
            n = S + "tli%d" % j
            B.pix(n, lx, y, s, s, z=5, scale=False)
            icons.append(n)
    px = B.label(S + "tlx", x, y, w, h, _r(h * 0.60 * k), c["league"], "center", c["bg1"], z=5)
    L.update(tl_track=S + "tlt", tl_fill=S + "tlf", tl_knob=S + "tlk", tl_icons=icons, tl_text=S + "tlx",
             tl_line=(lx, ly, lw, lt), tl_icon=s, tl_rows=(ly - 1 - s, ly + lt + 1), tl_knob_d=kd, tl_px=px,
             tl_strip=(x, y, w, h))


# ---------------------------------------------------------------------------
# whole bar
# ---------------------------------------------------------------------------
def build_layout(o, dw=1920, dh=1080, cache=None, font="Regular"):
    o = _settle(o)
    c = o["colors"]
    x, y, W, H, sx, sy = bar_rect(o, dw, dh)
    style = o.get("layout", "compact")
    vertical = style == "vertical"
    if style == "classic" and int(o["height"]) < CLASSIC_MIN_H:
        style = "compact"
    if style not in STYLES and not vertical:
        style = "compact"
    k = int(o.get("text_size", 100)) / 100.0
    alpha = _r(255 * int(o.get("opacity", 88)) / 100.0)
    tl = timeline_on(o)

    # background geometry
    shape = o.get("shape", "round")
    radius = _r(int(o.get("radius", 16)) * sy)
    if vertical:
        # a tall panel: no slant or capsule ends; and like Apple's sidebars, a little more opaque
        if shape in ("pill", "slant"):
            shape = "round"
        alpha = min(255, alpha + 20)
    slant = max(_r(H * 0.25), _r(radius * 1.5)) if shape == "slant" else 0
    bw = max(1, _r(int(o.get("border", 0)) * sy)) if int(o.get("border", 0)) else 0
    sw = max(1, _r(int(o.get("stripe_w", 6)) * sx))
    st = o.get("stripes", "none")
    stripes = []
    if st in ("left", "both"):
        stripes.append(("left", sw, D.rgba(c["accent1"])))
    if st in ("right", "both"):
        stripes.append(("right", sw, D.rgba(c["accent2"])))
    if st == "top":
        stripes.append(("top", sw, D.rgba(c["accent1"])))
    if st == "bottom":
        stripes.append(("bottom", sw, D.rgba(c["accent2"])))
    if shape == "pill":
        edge = H * 0.32
    elif shape in ("round", "tab", "leaf", "squircle"):
        edge = min(radius, H / 2.0) * (0.30 if shape == "squircle" else 0.38)
    elif shape == "slant":
        edge = slant * 0.62
    else:
        edge = 0
    if vertical:
        edge = min(radius, W / 2.0) * 0.16
    x0 = _r(edge + bw + (sw if st in ("left", "both") else 0))
    x1 = W - _r(edge + bw + (sw if st in ("right", "both") else 0))
    top_pad = (sw if st == "top" else 0) + bw
    bottom_pad = (sw if st == "bottom" else 0) + bw

    seps, hseps, cards = [], [], []
    if vertical:
        _vw, _vh, n, _card, _R, pad_d, pad_b_d = vertical_dims(o)
        vt, vb = _r(pad_d * sy), _r(pad_b_d * sy)
        card_h = (H - vt - vb) / float(n)
        R = card_h / (V_UNITS + (V_TIMELINE if tl else 0.0))
        cards = [(vt + i * card_h, card_h) for i in range(n)]
        if o.get("separators", True):
            for i in range(1, n):
                hseps.append((_r(vt + i * card_h), max(1, _r(2 * sy)), D.rgba(c["text"], 64), _r(R * 0.24)))
    else:
        Hc_bar = max(10, H - top_pad - bottom_pad - (_r(timeline_h(int(o["height"])) * sy) if tl else 0))
        n = max(1, int(o.get("slots", 1)))
        # long scores or big text widen the score box: fewer matches at once rather than squeezed names
        extra = score_box_w(_r(Hc_bar * 1.3), _r(Hc_bar * 0.84), k, o.get("score_chars", 2)) - _r(Hc_bar * 1.3)
        while n > 1 and (x1 - x0) / float(n) < max(MIN_SLOT[style] * sx, MIN_SLOT_K[style] * Hc_bar) + extra:
            n -= 1
        slot_w = (x1 - x0) / float(n)
        if o.get("separators", True):
            for i in range(1, n):
                seps.append((_r(x0 + i * slot_w), max(1, _r(2 * sx)), D.rgba(c["text"], 64), 0.18))

    bg = o.get("bg_style")
    spec = {"shape": shape, "radius": radius, "slant": slant,
            "fill": D.rgba(c["bg1"], alpha),
            "fill2": D.rgba(c["bg2"] if bg != "solid" else c["bg1"], alpha),
            "gloss": 0.55 if bg == "glass" else 0.0,
            "border": bw, "border_color": D.rgba(c["border"]), "stripes": stripes, "seps": seps}
    if hseps:
        spec["hseps"] = hseps
    liquid = bg == "liquid"
    if liquid:
        # Liquid Glass: a lighter luminous top, a soft sheen and a specular rim that is
        # bright along the top edge and fades towards the bottom
        spec.update(fill=D.rgba(D.lighten(c["bg1"], 0.06), alpha), gloss=0.34,
                    border=max(bw, max(1, _r(1.5 * sy))), border_color=(255, 255, 255, 150),
                    border_color2=(255, 255, 255, 36))
    bg_path = D.make_png(W, H, spec, cache)

    bshape, xshape = o.get("badge_shape", "pill"), o.get("box_shape", "round")
    # concentric corners (Apple): an inner squircle follows the bar's own corner, minus the gap
    outer_r = H / 2.0 if shape == "pill" else (radius if shape in ("round", "squircle", "tab", "leaf") else 0)
    if vertical:
        outer_r = 0

    def inner_r(kind, h):
        if kind != "squircle":
            return None
        gap = (H - h) / 2.0
        return max(h * 0.30, min(h / 2.0, outer_r - gap)) if outer_r else h * 0.5
    M = {
        "badge": lambda w, h: dict((s, _piece(bshape, w, h, c[s], cache, radius=inner_r(bshape, h), rim=liquid))
                                   for s in ("live", "pre", "post", "goal")),
        "box": lambda w, h: {"normal": _piece(xshape, w, h, c["box"], cache, gloss=0.25, radius=inner_r(xshape, h),
                                              rim=liquid),
                             "goal": _piece(xshape, w, h, c["goal"], cache, gloss=0.25, radius=inner_r(xshape, h),
                                            rim=liquid)},
        "card": lambda w, h: D.make_png(max(4, w), max(6, h), {"shape": "round", "radius": max(1, w * 0.18),
                                                               "fill": D.rgba(RED_CARD)}, cache),
    }

    B = _Builder(font)
    B.image(0, 0, W, H, bg_path, z=0)
    slots = []
    if vertical:
        for i, (Y, ch) in enumerate(cards):
            B.dy = _r(Y)
            sl = _vertical(B, i, x0, x1 - x0, R, o, k, M, cache)
            if tl:
                p = sl["pad"]
                ty = _r(Y + (sl["team_y"] + 2 * R) + R * 0.04)
                _timeline(B, "s%d_" % i, x0 + p, ty, x1 - x0 - 2 * p, max(10, _r(R * 0.84)), k, o, sl, cache)
            B.dy = 0
            sl["x0"], sl["x1"] = x0, x1
            sl["y0"], sl["y1"] = _r(Y), _r(Y + ch)
            slots.append(sl)
        msg_px = _r(R * 0.46 * k)
        mh = _r(cards[0][1]) if cards else H
        B.label("msg", x0 + _r(R * 0.24), _r(cards[0][0]) if cards else 0, x1 - x0 - _r(R * 0.48), mh,
                min(msg_px, _r(R * 0.62)), c["text"], "center", c["bg1"], z=6, wrap=True)
        Hc_bar = _r(R)
    else:
        tl_px = _r(timeline_h(int(o["height"])) * sy) if tl else 0
        for i in range(n):
            X = _r(x0 + i * slot_w)
            Wd = _r(x0 + (i + 1) * slot_w) - X
            Hc = min(Hc_bar, int(Wd / MIN_SLOT_K[style]))
            B.dy = top_pad + (Hc_bar - Hc) // 2
            sl = STYLES[style](B, i, X, Wd, Hc, o, k, M, cache)
            B.dy = 0
            if tl:
                p = max(4, _r(Hc * 0.16))
                _timeline(B, "s%d_" % i, X + p, top_pad + Hc_bar, Wd - 2 * p, tl_px - 2, k, o, sl, cache)
            sl["x0"], sl["x1"] = X, X + Wd          # the match's part of the bar (animations)
            slots.append(sl)
        msg_px = _r(H * (0.30 if style == "classic" else 0.36) * k)
        if tl:
            msg_px = _r(Hc_bar * 0.40 * k)
        B.label("msg", x0, 0, x1 - x0, H, min(msg_px, _r(H * 0.6)), c["text"], "center", c["bg1"], z=6)
    pager = None
    if o.get("show_pager"):
        if vertical:
            ph = max(12, _r(R * 0.46))
            B.label("pager", x0, H - vb + max(0, (vb - ph) // 2), x1 - x0 - _r(R * 0.24), ph, _r(ph * 0.80),
                    c["league"], "right", c["bg1"], z=7)
        else:
            pw, ph = _r(H * 1.0), max(12, _r(min(H, Hc_bar * 1.2) * 0.30))
            B.label("pager", W - pw - max(2, _r(edge * 0.5)) - bw, 1 + bw, pw, ph, _r(ph * 0.78), c["league"],
                    "right", c["bg1"], z=7)
        pager = "pager"

    L = Layout()
    L.x, L.y, L.w, L.h, L.sx, L.sy = x, y, W, H, sx, sy
    L.style, L.slots, L.font, L.k = style, slots, font, k
    L.vertical = vertical
    L.row_h = Hc_bar if not vertical else R
    L.lane_h = R if vertical else H - (tl_px if tl else 0)      # what the animations are sized from
    L.timeline = tl
    L.labels, L.pixmaps = B.labels, B.pixmaps
    L.msg, L.pager = "msg", pager
    L.colors = c
    L.badge_text = {"live": c["live_text"], "pre": c["pre_text"], "post": c["post_text"],
                    "goal": D.text_on(c["goal"])}
    if bshape == "none":     # no badge shape: colour the text instead
        L.badge_text = {"live": c["live"], "pre": c["text"], "post": c["text"], "goal": c["goal"]}
    L.box_text = {"normal": c["box_text"] if xshape != "none" else c["text"],
                  "goal": D.text_on(c["goal"]) if xshape != "none" else c["goal"]}
    L.block_spec = {"shape": xshape if xshape != "none" else "rect", "radius_k": 0.22}
    L.bg = bg_path
    L.shape, L.radius, L.slant = shape, radius, slant      # outline (animations follow it)
    L.x0, L.x1 = x0, x1
    L.cache = cache
    body = "".join(B.xml)
    L.key = hashlib.md5(body.encode("utf-8") + ("%d,%d,%d,%d" % (x, y, W, H)).encode("ascii")).hexdigest()[:10]
    L.skin = ('<screen name="SimplySportsBar_%s" position="%d,%d" size="%d,%d" flags="wfNoBorder" '
              'backgroundColor="#ff000000">%s</screen>' % (L.key, x, y, W, H, body))
    return L


def block_png(color_hex, slot, L, cache=None):
    """Team colour block for a scoreboard slot (cached per colour and size)."""
    w, h = slot.get("block_w", 100), slot.get("block_h", 40)
    spec = {"shape": L.block_spec["shape"], "radius": h * L.block_spec["radius_k"],
            "fill": D.rgba(D.lighten(color_hex, 0.08)), "fill2": D.rgba(D.darken(color_hex, 0.12)), "gloss": 0.25}
    return D.make_png(w, h, spec, cache)
