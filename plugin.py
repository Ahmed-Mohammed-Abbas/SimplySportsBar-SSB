# -*- coding: utf-8 -*-
"""SimplySportsBar (SSB) for Enigma2, by reali22.

A score bar derived from the SimplySports mini bars. It draws over live TV
as an overlay that never takes the remote:

* it is shown with session.instantiateDialog() + show(), so the TV screen
  (InfoBar) keeps every key;
* a high-priority key map only looks at UP / DOWN / LEFT / RIGHT, EXIT and
  MENU. The arrows close the bar (or hide it for a while) and are passed on
  (return 0), so the same press still zaps or opens the channel list;
* MENU on the bar opens a short menu (bar settings, move and resize,
  leagues, receiver main menu ...); everywhere else MENU works as usual;
* it steps aside when the channel banner, menus, the guide, the channel
  list or standby are on screen;
* goals, red cards, VAR and the referee's whistles play short animations
  (sequences of frame images) in a lane beside the bar.
"""
from __future__ import absolute_import, division, print_function

import os
import re
import sys
import time
import hashlib
import threading
from collections import OrderedDict

import random

from enigma import eTimer, getDesktop, gFont, gRGB, ePoint
try:
    from enigma import eSize
except ImportError:          # very old images
    eSize = None
try:
    from enigma import quitMainloop
except ImportError:
    quitMainloop = None
try:
    from enigma import addFont
except ImportError:
    addFont = None
from Plugins.Plugin import PluginDescriptor
from Screens.Screen import Screen
from Screens.MessageBox import MessageBox
from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.Pixmap import Pixmap
from Components.MenuList import MenuList
from Components.config import configfile, getConfigListEntry, ConfigNothing, ConfigSelection
from Components.ConfigList import ConfigListScreen
try:
    from Tools.LoadPixmap import LoadPixmap
except ImportError:
    LoadPixmap = None
from twisted.internet import reactor

from . import ssb_config as C
from . import ssb_data as DATA
from . import ssb_draw as DRAW
from . import ssb_layout as LAY
from . import ssb_text as TXT
from . import ssb_fx as FX
from . import ssb_update as UPD
from . import ssb_timeline as TL
from . import ssb_share as SHARE
from . import ssb_id as ID

DREAM = None         # DreamOS (Dreambox One, Two, DM900, DM920 ...): the module that adapts the bar to it
if sys.version_info[0] == 2:
    try:
        from . import ssb_dream as DREAM
    except ImportError as err:
        if str(err) != "not DreamOS":
            print("[SimplySportsBar] ssb_dream: %s" % err)
if DREAM is not None:
    from .ssb_dream import (eTimer, Screen, MessageBox, ActionMap, Label, Pixmap, MenuList,   # noqa: F811
                            ConfigListScreen, LoadPixmap)
    TXT.FITS = lambda text, width, px: DREAM.fits(text, width, px, getattr(getattr(CTRL, "layout", None), "font", "Regular"))

PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
SPLASH = os.path.join(PLUGIN_DIR, "splash.jpg")

cfg = C.cfg
T = C.T
OWN_LOGO_DIR = "/tmp/SimplySportsBar/logos"
SHARED_LOGO_DIR = "/tmp/simplysports/logos"    # SimplySports' cache (read only)
TV_CLASSES = ("InfoBar", "MoviePlayer")
CTRL = None          # the running bar (one per receiver)
SS_DAY = "ss"        # day-cache key for scores taken from SimplySports
_AUTOSTART = {}


def log(msg):
    try:
        print("[SimplySportsBar] %s" % (msg,))
    except Exception:
        pass


def make_timer(fn):
    t = eTimer()
    if hasattr(t, "callback"):
        t.callback.append(fn)
    else:
        try:
            t.timeout.get().append(fn)
        except AttributeError:
            t.timeout.append(fn)
    return t


def desktop_size():
    try:
        s = getDesktop(0).size()
        return s.width(), s.height()
    except Exception:
        return 1920, 1080


def graphics_info():
    """OpenATV 8.1+: {"hardware_accelerated": 1, ...} when the GLES renderer draws the OSD;
    {} on images without getGraphicsInfo()."""
    try:
        import enigma
        info = enigma.getGraphicsInfo()
        return dict(info) if info else {}
    except Exception:
        return {}


def gles():
    return bool(graphics_info().get("hardware_accelerated"))


def no_window_animation(dlg):
    """The bar and its animation lane appear and step aside all the time (channel banner,
    menus, zapping). OpenATV 8.1's GLES renderer would slide or fade the window each time,
    and a window animation holds the screen until it ends: turn it off for these windows.
    DreamOS fades windows in and out: neverAnimate() stops that. Menus and settings keep
    the image's animations. No effect on other images."""
    try:
        never = getattr(dlg, "neverAnimate", None)         # DreamOS
        fn = getattr(dlg, "setAnimationMode", None)
        if never is not None:
            never()
        elif fn is not None:
            fn(0)
        elif getattr(dlg, "instance", None) is not None and hasattr(dlg.instance, "setAnimationMode"):
            dlg.instance.setAnimationMode(0)
    except Exception:
        pass


def popup(session, text, kind, timeout, ident):
    """A message while TV is on (Enigma2's notifications)."""
    if DREAM is not None:
        L = CTRL.layout if CTRL is not None else None
        return DREAM.popup(session, text, kind, timeout, ident, (L.x, L.y, L.w, L.h) if L is not None else None)
    from Tools import Notifications
    Notifications.AddPopup(text, kind, timeout, ident)


def plugin_icon(width=None):
    """The plugin list stretches the icon to its 5:2 slot: 150x60 on 1080p (and 720p),
    200x80 on WQHD and larger."""
    if width is None:
        width = desktop_size()[0]
    return "plugin_wqhd.png" if width > 1920 else "plugin.png"


_FONT_ALIASES = {}


def register_font(path):
    """Font alias for the skin: 'Regular' (skin font) or one registered from /usr/share/fonts."""
    if not path or path == "skin":
        return "Regular"
    if path in _FONT_ALIASES:
        return _FONT_ALIASES[path]
    if addFont is None or not os.path.exists(path):
        return "Regular"
    alias = "SSBFont%d" % (len(_FONT_ALIASES) + 1)
    try:
        addFont(path, alias, 100, 0)
    except Exception as e:
        log("font %s: %s" % (path, e))
        return "Regular"
    _FONT_ALIASES[path] = alias
    return alias


# ---------------------------------------------------------------------------
# images
# ---------------------------------------------------------------------------
_PIX = OrderedDict()


def load_pix(path, size=None):
    """Pixmap for a file, decoded at `size` when given (logos), cached."""
    if not path:
        return None
    key = (path, size)
    if key in _PIX:
        v = _PIX.pop(key)
        _PIX[key] = v
        return v[0]
    ptr, keep = None, None
    if size and DREAM is None:            # DreamOS: the widget scales the logo (scale="1")
        try:
            from enigma import ePicLoad
            sc = ePicLoad()
            sc.setPara((size, size, 1, 1, 0, 0, "#00000000"))
            if sc.startDecode(path, 0, 0, False) == 0:
                ptr, keep = sc.getData(), sc
        except Exception:
            ptr = None
    if ptr is None and LoadPixmap:
        try:
            ptr = LoadPixmap(path=path, cached=False)
        except Exception:
            ptr = None
    if ptr is not None:
        if len(_PIX) > 220:
            _PIX.popitem(last=False)
        _PIX[key] = (ptr, keep)
    return ptr


def _png_ok(path):
    try:
        if os.path.getsize(path) < 100:
            return False
        with open(path, "rb") as f:
            return f.read(4) == b"\x89PNG"
    except Exception:
        return False


class LogoStore(object):
    """Team / league logos: SimplySports' cache when it has them, else small
    copies downloaded in the background into the bar's own cache."""

    def __init__(self, on_change):
        self.on_change = on_change
        self.state = {}         # path -> retry-after timestamp (downloading or failed)
        self.queue = []
        self.workers = 0
        self.alive = True

    @staticmethod
    def _name(url, lid):
        n = lid or hashlib.md5(url.encode("utf-8")).hexdigest()[:12]
        return re.sub(r"[^A-Za-z0-9_.-]", "_", n)

    def get(self, url, lid, size):
        if not url or not size:
            return None
        name = self._name(url, lid)
        own = os.path.join(OWN_LOGO_DIR, name + ".png")
        for p in (own, os.path.join(SHARED_LOGO_DIR, name + ".png")):
            if (p, size) in _PIX:
                return load_pix(p, size)
            if os.path.exists(p) and _png_ok(p):
                ptr = load_pix(p, size)
                if ptr is not None:
                    return ptr
        if time.time() >= self.state.get(own, 0):
            self.state[own] = time.time() + 600     # no retry for 10 minutes
            self.queue.append((url, own, 64 if size <= 48 else 128))
            self._pump()
        return None

    def _pump(self):
        while self.alive and self.workers < 2 and self.queue:
            url, path, px = self.queue.pop(0)
            self.workers += 1
            t = threading.Thread(target=self._work, args=(url, path, px))
            t.daemon = True
            t.start()

    def _work(self, url, path, px):
        try:
            ok = DATA.download_logo(url, path, px)
        except Exception:
            ok = False
        reactor.callFromThread(self._done, path, ok)

    def _done(self, path, ok):
        self.workers -= 1
        if ok:
            self.state.pop(path, None)
            if self.alive:
                self.on_change()
        self._pump()

    def stop(self):
        self.alive = False
        self.queue = []


# ---------------------------------------------------------------------------
# the bar
# ---------------------------------------------------------------------------
class SSBBar(Screen):
    def __init__(self, session, layout):
        Screen.__init__(self, session)
        self.skin = layout.skin
        self.skinName = "SimplySportsBar_" + layout.key
        self.L = layout
        for n in layout.labels:
            self[n] = Label("")
        for n in layout.pixmaps:
            self[n] = Pixmap()
        self.ready = False
        self.flash = set()       # match ids whose score box is flashing (on phase)
        self.shown_ids = []
        self.onLayoutFinish.append(self._layout_done)

    def _layout_done(self):
        self.ready = True
        for slot in self.L.slots:
            self._hide_slot(slot)

    # small helpers --------------------------------------------------------
    def _w(self, name):
        return self[name] if name and name in self else None

    def _text(self, name, text, color=None, px=None):
        w = self._w(name)
        if not w:
            return
        if color and w.instance:
            try:
                w.instance.setForegroundColor(gRGB(DRAW.rgb_int(color)))
            except Exception:
                pass
        if px and w.instance:
            try:
                w.instance.setFont(gFont(self.L.font, int(px)))
            except Exception:
                pass
        w.setText(C.native(text))
        w.show()

    def _pix(self, name, ptr):
        w = self._w(name)
        if not w:
            return
        if ptr is None:
            w.hide()
            return
        try:
            if w.instance:
                w.instance.setPixmap(ptr)
        except Exception:
            pass
        w.show()

    def _piece(self, name, path):
        """Box / badge image: swap it when it loads, otherwise keep the one from the skin."""
        w = self._w(name)
        if not w:
            return
        ptr = load_pix(path) if path else None
        if ptr is not None and w.instance:
            try:
                w.instance.setPixmap(ptr)
            except Exception:
                pass
        w.show()

    def _hide(self, name):
        w = self._w(name)
        if w:
            w.hide()

    def _place(self, name, x, y, w=None, h=None):
        """Move a widget (and resize it): the timeline's fill, knob and icons."""
        wd = self._w(name)
        if not wd or not wd.instance:
            return False
        try:
            wd.instance.move(ePoint(int(x), int(y)))
            if w is not None and eSize is not None:
                wd.instance.resize(eSize(max(1, int(w)), max(1, int(h))))
            return True
        except Exception:
            return False

    def _hide_slot(self, slot):
        for k, v in slot.items():
            for n in (v if isinstance(v, list) else [v]):
                if isinstance(n, str) and n.startswith("s") and "_" in n and n in self:
                    self[n].hide()

    # public ---------------------------------------------------------------
    def show_message(self, text):
        for slot in self.L.slots:
            self._hide_slot(slot)
        self._hide(self.L.pager)
        self._text(self.L.msg, text)
        self.shown_ids = []

    def show_page(self, items, ctl, page_text=None):
        self._hide(self.L.msg)
        L = self.L
        ids = []
        for i, slot in enumerate(L.slots):
            m = items[i] if i < len(items) else None
            if m is None:
                self._hide_slot(slot)
                continue
            ids.append(m["id"])
            self._fill(slot, m, ctl)
        self.shown_ids = ids
        if L.pager:
            if page_text:
                self._text(L.pager, page_text)
            else:
                self._hide(L.pager)

    def set_flash(self, ids, on):
        self.flash = set(ids) if on else set()
        for i, mid in enumerate(self.shown_ids):
            if mid in ids and i < len(self.L.slots):
                self._box(self.L.slots[i], on)

    def _box(self, slot, goal):
        key = "goal" if goal else "normal"
        if slot.get("box") and slot.get("box_pix"):
            self._piece(slot["box"], slot["box_pix"].get(key))
        col = self.L.box_text[key]
        for k in ("hs", "sep", "as", "mid"):
            w = self._w(slot.get(k if k != "as" else "as_"))
            if w and w.instance:
                try:
                    w.instance.setForegroundColor(gRGB(DRAW.rgb_int(col)))
                except Exception:
                    pass

    def _fill(self, slot, m, ctl):
        L, opts = self.L, ctl.opts
        tx = TXT.slot_texts(m, slot, opts, ctl.lang, C._, ctl.now, goal=ctl.goal_on(m["id"]))
        c = L.colors
        # team names (scoreboard: on the team colour blocks)
        hcol = acol = c["text"]
        if slot.get("hblock"):
            hc = (m["h"].get("color") or c["box"]).lstrip("#")[-6:] or c["box"]
            ac = (m["a"].get("color") or c["box"]).lstrip("#")[-6:] or c["box"]
            if len(hc) != 6:
                hc = c["box"]
            if len(ac) != 6:
                ac = c["box"]
            if hc.upper() == ac.upper():      # same shirt colour: use the away side's other colour
                alt = (m["a"].get("alt") or "").lstrip("#")
                if len(alt) == 6 and alt.upper() != hc.upper():
                    ac = alt
            self._pix(slot["hblock"], load_pix(LAY.block_png(hc, slot, L)))
            self._pix(slot["ablock"], load_pix(LAY.block_png(ac, slot, L)))
            hcol, acol = DRAW.text_on(hc), DRAW.text_on(ac)
        # a finished match: the loser's name and score step back (secondary colour)
        loser = None
        if m.get("cat") == "post" and tx["scores"] and not slot.get("hblock"):
            w_ = DATA.winner_of(m)
            loser = {"h": "a", "a": "h"}.get(w_) if w_ else None
            if loser == "h":
                hcol = c["league"]
            elif loser == "a":
                acol = c["league"]
        self._text(slot.get("home"), tx["home"], hcol)
        self._text(slot.get("away"), tx["away"], acol)
        # logos
        size = slot.get("logo_px")
        for side in ("h", "a"):
            name = slot.get(side + "logo")
            if not name:
                continue
            t = m[side]
            ptr = ctl.logos.get(t.get("logo"), t.get("logo_id"), size) if (opts["show_logos"] and m.get("kind") != "event") else None
            self._pix(name, ptr)
            if slot.get(side + "plate"):
                (self[slot[side + "plate"]].show if ptr is not None else self[slot[side + "plate"]].hide)()
        if slot.get("llogo"):
            self._pix(slot["llogo"], ctl.logos.get(m.get("l_logo"), m.get("l_logo_id"), slot.get("llogo_px")))
        if slot.get("league"):
            self._text(slot["league"], tx["league"])
        # score box
        flashing = m["id"] in self.flash
        box_key = "goal" if flashing else "normal"
        if slot.get("box") and slot.get("box_pix"):
            self._piece(slot["box"], slot["box_pix"].get(box_key))
        bcol = L.box_text[box_key]
        if tx["scores"]:
            # every score fits its half of the box (basketball's 112 - 108, cricket's 245/6)
            sw, spx = slot.get("score_w"), slot.get("score_px")
            px = None
            if sw and spx:
                px = min(LAY.fit_px(tx["hs"], sw, spx), LAY.fit_px(tx["as"], sw, spx))
            back = _blend(bcol, L.colors["box"] if slot.get("box") else L.colors["bg1"], 0.45)
            self._text(slot.get("hs"), tx["hs"], back if loser == "h" and not flashing else bcol, px)
            self._text(slot.get("sep"), u"-", bcol)
            self._text(slot.get("as_"), tx["as"], back if loser == "a" and not flashing else bcol, px)
            self._hide(slot.get("mid"))
        else:
            for k in ("hs", "sep", "as_"):
                self._hide(slot.get(k))
            mpx = slot.get("mid_px")
            if mpx and slot.get("box_w"):
                mpx = LAY.fit_px(tx["mid"], slot["box_w"] * 0.90, mpx)
            self._text(slot.get("mid"), tx["mid"], bcol, mpx)
        # status badge
        st = tx["state"]
        if slot.get("badge") and slot.get("badge_pix"):
            self._piece(slot["badge"], slot["badge_pix"].get(st))
        self._text(slot.get("btxt"), tx["badge"], L.badge_text.get(st, c["text"]), tx.get("badge_px"))
        # red cards
        for side, n in (("h", tx["hred"]), ("a", tx["ared"])):
            if not slot.get(side + "rc"):
                continue
            if n > 0 and opts["show_cards"]:
                self[slot[side + "rc"]].show()
                if n > 1:
                    self._text(slot.get(side + "rcn"), u"%d" % n)
                else:
                    self._hide(slot.get(side + "rcn"))
            else:
                self._hide(slot[side + "rc"])
                self._hide(slot.get(side + "rcn"))
        self._timeline(slot, m, ctl)

    def _timeline(self, slot, m, ctl):
        """The match's line: filled to the minute reached, its moments as icons."""
        if not slot.get("tl_track"):
            return
        L = self.L
        c = L.colors
        icons = slot.get("tl_icons") or []
        pr = TL.progress(m)
        if pr is None:                         # tennis, cricket, golf ...: nothing to draw
            for n in [slot["tl_track"], slot["tl_fill"], slot["tl_knob"], slot.get("tl_text")] + icons:
                self._hide(n)
            return
        done, total, ticks = pr
        lx, ly, lw, lt = slot["tl_line"]
        if done is None:                       # not started yet: when it starts
            for n in [slot["tl_track"], slot["tl_fill"], slot["tl_knob"]] + icons:
                self._hide(n)
            txt = TXT.countdown(m, ctl.now, ctl.lang, C._, ctl.opts.get("clock", "24")) if m.get("cat") == "pre" else u""
            if txt:
                self._text(slot.get("tl_text"), txt)
            else:
                self._hide(slot.get("tl_text"))
            return
        self._hide(slot.get("tl_text"))
        live = m.get("cat") == "live"
        self._piece(slot["tl_track"], TL.line_png(lw, lt, ticks, c["text"], 60, cache=L.cache))
        fill = TL.line_png(lw, lt, ticks, c["accent1"] if live else c["text"], 255 if live else 150, cache=L.cache)
        fw = max(lt, int(round(done * lw)))
        self._piece(slot["tl_fill"], fill)
        if not self._place(slot["tl_fill"], lx, ly, fw, lt) and done < 0.999:
            self._hide(slot["tl_fill"])        # an image that cannot resize its widgets: no fill
        if live:
            kd = slot["tl_knob_d"]
            self._place(slot["tl_knob"], lx + fw - kd // 2, ly + (lt - kd) // 2)
            self[slot["tl_knob"]].show()
        else:
            self._hide(slot["tl_knob"])
        s = slot["tl_icon"]
        yh, ya = slot["tl_rows"]
        placed = TL.place(m, total, lw, s, per_side=len(icons) // 2) if icons else []
        for j, n in enumerate(icons):
            if j < len(placed):
                kind, side, cx = placed[j]
                self._piece(n, TL.icon_png(kind, s, cache=L.cache))
                self._place(n, lx + int(round(cx - s / 2.0)), yh if side == "h" else ya)
            else:
                self._hide(n)


def _blend(a, b, t):
    """Hex colour between a (t=0) and b (t=1)."""
    ca, cb = DRAW.hex_rgb(a), DRAW.hex_rgb(b)
    return "%02X%02X%02X" % tuple(int(round(x + (y - x) * t)) for x, y in zip(ca, cb))


# ---------------------------------------------------------------------------
# auto style: settings set to "Auto" (or everything, with the random look)
# ---------------------------------------------------------------------------
class AutoStyle(object):
    """The current pick for every setting that changes on its own."""

    def __init__(self, seed=None):
        self.picks = {}
        self.rnd = random.Random(seed)

    @staticmethod
    def _random(o):
        return bool(o.get("auto_random")) or o.get("auto_order") == "random"

    def effective(self, o):
        """Options with each Auto setting replaced by its current pick."""
        keys = C.auto_active(o)
        if not keys:
            return o
        o = dict(o)
        for k, choices in keys:
            v = self.picks.get(k)
            if v not in choices:
                v = self.rnd.choice(choices) if self._random(o) else choices[0]
                self.picks[k] = v
            o[k] = v
        if any(k == "theme" for k, _c in keys):
            o["colors"] = dict(C.THEME_BY_KEY[o["theme"]])
        return o

    def step(self, o):
        """Move every Auto setting on to its next look."""
        for k, choices in C.auto_active(o):
            cur = self.picks.get(k)
            if self._random(o):
                others = [c for c in choices if c != cur] or choices
                self.picks[k] = self.rnd.choice(others)
            else:
                i = choices.index(cur) if cur in choices else -1
                self.picks[k] = choices[(i + 1) % len(choices)]


# ---------------------------------------------------------------------------
# start screen
# ---------------------------------------------------------------------------
class SSBSplash(Screen):
    """A short start screen: the banner, a progress line and the credit.
    OK or EXIT skips it."""
    DURATION = 1.6

    def __init__(self, session):
        Screen.__init__(self, session)
        dw, dh = desktop_size()
        k = dh / 1080.0
        iw = int(dw * 0.58) // 2 * 2
        ih = int(iw * 715 / 1280.0)
        ix, iy = (dw - iw) // 2, int(dh * 0.43 - ih / 2.0)
        self.tw = int(iw * 0.36)
        self.th = max(4, int(round(7 * k)))
        tx, ty = (dw - self.tw) // 2, iy + ih + int(46 * k)
        bg = "030A16"
        track = DRAW.make_png(self.tw, self.th, {"shape": "pill", "fill": (255, 255, 255, 46)})
        fill = DRAW.make_png(self.tw, self.th, {"shape": "pill", "fill": DRAW.rgba("30D158"),
                                                "fill2": DRAW.rgba("00C8B3"), "gloss": 0.3})
        fs, fc = int(28 * k), int(23 * k)
        self.skin = (
            '<screen name="SimplySportsBarSplash" position="0,0" size="%d,%d" flags="wfNoBorder" '
            'backgroundColor="#00%s">'
            '<ePixmap position="%d,%d" size="%d,%d" pixmap="%s" scale="1" zPosition="1" />'
            '<ePixmap position="%d,%d" size="%d,%d" pixmap="%s" alphatest="blend" zPosition="2" />'
            '<widget name="ssb_fill" position="%d,%d" size="1,%d" pixmap="%s" alphatest="blend" zPosition="3" />'
            '<widget name="ssb_status" position="0,%d" size="%d,%d" font="Regular;%d" foregroundColor="#00AEAEB2" '
            'backgroundColor="#00%s" transparent="1" halign="center" valign="center" />'
            '<widget name="ssb_credit" position="0,%d" size="%d,%d" font="Regular;%d" foregroundColor="#00636366" '
            'backgroundColor="#00%s" transparent="1" halign="center" valign="center" />'
            '</screen>' % (dw, dh, bg, ix, iy, iw, ih, SPLASH, tx, ty, self.tw, self.th, track,
                           tx, ty, self.th, fill,
                           ty + self.th + int(16 * k), dw, int(fs * 1.5), fs, bg,
                           dh - int(84 * k), dw, int(fc * 1.6), fc, bg))
        self.skinName = "SimplySportsBarSplash"
        self["ssb_fill"] = Pixmap()
        self["ssb_status"] = Label(T("Loading live scores..."))
        self["ssb_credit"] = Label(C.native(u"SimplySportsBar %s   \u00b7   %s" % (C.VERSION, C._("by reali22"))))
        self["actions"] = ActionMap(["OkCancelActions"], {"ok": self._done, "cancel": self._done}, -1)
        self.t0 = None
        self.finished = False
        self.timer = make_timer(self._tick)
        self.onLayoutFinish.append(self._begin)

    def _begin(self):
        self.t0 = time.time()
        self.timer.start(40, False)
        self._tick()

    def _tick(self):
        if self.finished or self.t0 is None:
            return
        p = min(1.0, (time.time() - self.t0) / self.DURATION)
        e = 1.0 - (1.0 - p) ** 2.2                         # quick start, gentle finish
        w = self["ssb_fill"]
        if w.instance is not None and eSize is not None:
            try:
                w.instance.resize(eSize(max(1, int(self.tw * e)), self.th))
            except Exception:
                pass
        if p >= 1.0:
            self._done()

    def _done(self):
        if self.finished:
            return
        self.finished = True
        self.timer.stop()
        self.close()


# ---------------------------------------------------------------------------
# updates from GitHub
# ---------------------------------------------------------------------------
class Updater(object):
    """Checks version.txt on GitHub (by itself once a day, or when asked) and
    installs a newer version's files."""
    DAY_MS = 24 * 3600 * 1000

    def __init__(self, ctrl):
        self.ctrl = ctrl
        self.busy = False
        self.notified = None
        self.timer = make_timer(self._auto)

    def schedule(self, first_ms=60000):
        self.timer.stop()
        if self.ctrl.opts.get("update_check"):
            self.timer.start(first_ms, True)

    def stop(self):
        self.timer.stop()

    def _auto(self):
        self.check(manual=False)
        if self.ctrl.running and self.ctrl.opts.get("update_check"):
            self.timer.start(self.DAY_MS, True)

    def _thread(self, work, done):
        def run():
            try:
                res, err = work(), None
            except Exception as e:
                res, err = None, e
            reactor.callFromThread(done, res, err)
        t = threading.Thread(target=run)
        t.daemon = True
        t.start()

    def check(self, manual=True):
        if self.busy:
            return
        self.busy = True
        self._thread(UPD.remote_version, lambda v, err: self._checked(v, err, manual))

    def _message(self, text, kind=None, timeout=-1, cb=None):
        kind = MessageBox.TYPE_INFO if kind is None else kind
        try:
            if cb is not None:
                self.ctrl.session.openWithCallback(cb, MessageBox, C.native(text), kind)
            else:
                self.ctrl.session.open(MessageBox, C.native(text), kind, timeout=timeout)
        except Exception as e:
            log("message: %s" % e)

    def _checked(self, v, err, manual):
        self.busy = False
        if v is None:
            log("update check failed: %s" % err)
            if manual:
                self._message(C._("Could not check for updates. Please try again later."), MessageBox.TYPE_ERROR, 6)
            return
        if not UPD.newer(v, C.VERSION):
            if manual:
                self._message(C._("You have the latest version (%s).") % C.VERSION, timeout=5)
            return
        if manual:
            self._message(C._("SimplySportsBar %s is available (you have %s).\n\nUpdate now?") % (v, C.VERSION),
                          MessageBox.TYPE_YESNO, cb=lambda yes: yes and self.install(v))
        elif v != self.notified:
            self.notified = v
            try:
                popup(self.ctrl.session, C.native(C._("SimplySportsBar %s is available. Open the bar settings to update.") % v),
                      MessageBox.TYPE_INFO, 8, "SimplySportsBarUpdate")
            except Exception as e:
                log("update notice: %s" % e)

    def install(self, v):
        if self.busy:
            return
        self.busy = True
        self._thread(lambda: UPD.install(expect=v), lambda n, err: self._installed(v, n, err))

    def _installed(self, v, n, err):
        self.busy = False
        if isinstance(err, UPD.NotReady):
            log("update: GitHub still serves %s files" % err)
            self._message(C._("The files on GitHub are not version %s yet. Please try again in a few minutes.") % v,
                          MessageBox.TYPE_INFO, 10)
            return
        if err is not None:
            self._message(C._("The update failed: %s") % err, MessageBox.TYPE_ERROR, 10)
            return
        log("updated to %s (%s files)" % (v, n))
        self._message(C._("Updated to %s.\n\nRestart the GUI now?") % v, MessageBox.TYPE_YESNO,
                      cb=lambda yes: yes and quitMainloop is not None and quitMainloop(3))


# ---------------------------------------------------------------------------
# animations
# ---------------------------------------------------------------------------
class SSBFx(Screen):
    """The animation lane: one image widget showing the frames one after
    another, and the caption over the text plate."""

    def __init__(self, session, anim, font):
        Screen.__init__(self, session)
        a = anim
        tx, ty, tw, th = [int(v) for v in a.text_rect]
        tx, tw = tx - th // 5, tw + 2 * (th // 5)          # the plate has room there; a wide font needs it
        self.skin = (
            '<screen name="SimplySportsBarFx" position="%d,%d" size="%d,%d" flags="wfNoBorder" '
            'backgroundColor="#ff000000">'
            '<widget name="fx_img" position="0,0" size="%d,%d" alphatest="blend" zPosition="1" />'
            '<widget name="fx_text" position="%d,%d" size="%d,%d" font="%s;%d" foregroundColor="%s" '
            'backgroundColor="#00000000" transparent="1" halign="center" valign="center" zPosition="2" noWrap="1" />'
            '</screen>' % (a.x, a.y, a.w, a.h, a.w, a.h, tx, ty, max(1, tw), max(1, th), font,
                           max(10, int(a.font_px)), DRAW.e2col(a.text_color)))
        self.skinName = "SimplySportsBarFx"
        self["fx_img"] = Pixmap()
        self["fx_text"] = Label(C.native(a.text))
        self.text_on = None
        self.ready = False
        self.onLayoutFinish.append(self._layout_done)

    def _layout_done(self):
        self.ready = True
        self["fx_text"].hide()
        self.text_on = False

    def set_frame(self, path):
        ptr = None
        if LoadPixmap is not None:
            try:
                ptr = LoadPixmap(path=path, cached=False)
            except Exception:
                ptr = None
        w = self["fx_img"]
        if ptr is not None and w.instance:
            try:
                w.instance.setPixmap(ptr)
            except Exception:
                pass

    def show_text(self, on):
        if on != self.text_on:
            self.text_on = on
            (self["fx_text"].show if on else self["fx_text"].hide)()


DEMO = [("kickoff", {}),
        ("goal", {"side": "h", "shot": "bicycle", "celebration": "slide"}),
        ("red", {"side": "a"}),
        ("goal", {"side": "a", "shot": "flick", "celebration": "siuu"}),
        ("var", {"side": "a"}),
        ("goal", {"side": "h", "pen": True, "celebration": "backflip"}),
        ("fulltime", {"winner": "h"})]


def _demo_match():
    def team(name, abbr, color, alt):
        return {"name": name, "med": name, "abbr": abbr, "id": abbr, "logo": "", "logo_id": "", "color": color,
                "alt": alt, "score": "1", "red": 0, "winner": False}
    return {"id": "ssb-demo", "kind": "team", "sport": "soccer", "cat": "live", "league": "",
            "h": team("Home", "HOM", "C8102E", "F6EB61"), "a": team("Away", "AWY", "1E63D0", "FFFFFF")}


class FxDirector(object):
    """Plays one animation at a time: frames are drawn in the background,
    and play only while the bar is on screen, on the page with the match."""
    TICK_MS = 40
    MAX_AGE = 90          # seconds: older events are dropped

    def __init__(self, ctrl):
        self.ctrl = ctrl
        self.queue = []
        self.busy = False
        self.gen = 0
        self.dialog = None
        self.anim = None
        self.cur = None
        self.t0 = 0
        self.frame = None
        self.timer = make_timer(self._tick)
        self.warm_timer = make_timer(self.warm)
        self.warm_key = None

    # events ----------------------------------------------------------------
    def wanted(self, kind):
        o = self.ctrl.opts
        if not o.get("fx"):
            return False
        key = {"goal": "fx_goal", "var": "fx_var", "red": "fx_red"}.get(kind, "fx_whistle")
        return bool(o.get(key, True))

    def add(self, events, shown_ids):
        now = time.time()
        for e in events:
            if e.get("sport") != "soccer" or e.get("mid") not in shown_ids or not self.wanted(e.get("kind")):
                continue
            self.queue.append(dict(e, t=now))
        del self.queue[:-8]
        self.next()

    def demo(self):
        """Every animation, one after another, on the first match shown (or a stand-in)."""
        items = [m for m in (self.ctrl.page_items() if self.ctrl.matches else []) if m.get("kind") == "team"]
        m = items[0] if items else _demo_match()
        now = time.time()
        self.queue = [dict({"kind": k, "mid": m["id"], "side": None, "sport": "soccer", "t": now, "demo": True,
                            "match": m}, **kw) for k, kw in DEMO]
        self.reset()
        self.next()

    def reset(self):
        """Layout changed: what was drawn no longer fits."""
        self.gen += 1
        self.busy = False
        self.stop()

    def clear(self):
        self.queue = []
        self.warm_timer.stop()
        self.reset()

    def warm(self):
        """Draw the pieces for this bar's size in the background while nothing happens."""
        c = self.ctrl
        self.warm_timer.stop()
        if not c.running or c.layout is None or not c.opts.get("fx"):
            return
        if self.busy or self.playing or self.queue:
            self.warm_timer.start(10000, True)          # later, when it is quiet
            return
        L = c.layout
        try:
            G = FX.lane(L, L.slots[0] if L.slots else None, c.opts["fx_path"], c.opts["fx_side"], *desktop_size())
        except Exception:
            G = None
        if G is None or (G.d, G.h, G.ph) == self.warm_key:
            return
        self.warm_key = (G.d, G.h, G.ph)
        theme = {"bg": L.colors["bg1"], "text": L.colors["text"], "accent": L.colors["accent1"]}
        self.busy = True
        gen = self.gen

        def work():
            try:
                FX.warm(G, theme)
            except Exception as ex:
                log("animation pieces: %s" % ex)
            reactor.callFromThread(self._warmed, gen)
        t = threading.Thread(target=work)
        t.daemon = True
        t.start()

    def _warmed(self, gen):
        if gen == self.gen:
            self.busy = False
        self.next()

    # preparing ---------------------------------------------------------------
    def next(self):
        c = self.ctrl
        if self.busy or self.dialog is not None or not self.queue:
            return
        if not c.running or not c.visible or c.layout is None:
            return
        now = time.time()
        while self.queue and not self.queue[0].get("demo") and now - self.queue[0]["t"] > self.MAX_AGE:
            self.queue.pop(0)
        if not self.queue:
            return
        e = self.queue.pop(0)
        m = e.get("match") or c.find_match(e["mid"])
        if m is None:
            return self.next()
        slot_i = c.show_match(e["mid"])
        L = c.layout
        slot = L.slots[slot_i] if slot_i is not None and slot_i < len(L.slots) else None
        o = c.opts
        dw, dh = desktop_size()
        try:
            G = FX.lane(L, slot, o["fx_path"], o["fx_side"], dw, dh)
        except Exception as ex:
            log("animation lane: %s" % ex)
            G = None
        if G is None:
            return self.next()
        cols = {}
        for sd in ("h", "a"):
            cols[sd] = (m.get(sd) or {}).get("color") or ""
            cols[sd + "2"] = (m.get(sd) or {}).get("alt") or ""
        ev = {"kind": e["kind"], "side": e.get("side"), "pen": bool(e.get("pen")), "og": bool(e.get("og")),
              "winner": e.get("winner"), "colors": cols,
              "texts": TXT.fx_texts(e, m, c.lang, C._),
              # every goal gets its own shot and celebration (the same goal always the same)
              "seed": "%s|%s|%s|%s" % (e.get("mid"), e.get("side"), e.get("minute"), e.get("player")),
              "shot": e.get("shot"), "celebration": e.get("celebration")}
        if e["kind"] == "fulltime" and not e.get("demo"):
            ev["winner"] = DATA.winner_of(m)
        theme = {"bg": L.colors["bg1"], "text": L.colors["text"], "accent": L.colors["accent1"]}
        fopts = {"speed": o["fx_speed"], "confetti": o["fx_confetti"], "text": o["fx_text"]}
        self.busy = True
        gen, key = self.gen, L.key

        def work():
            try:
                a = FX.build(ev, G, theme, fopts)
            except Exception as ex:
                log("animation: %s" % ex)
                a = None
            reactor.callFromThread(self._ready, gen, key, e, a)
        t = threading.Thread(target=work)
        t.daemon = True
        t.start()

    def _ready(self, gen, key, e, a):
        c = self.ctrl
        if gen != self.gen:
            return
        self.busy = False
        if not c.running or c.layout is None or c.layout.key != key or a is None or not a.frames:
            return self.next()
        if not c.visible:
            self.queue.insert(0, e)        # play it when the bar is back (it is cached by then)
            return
        self._play(a, e)

    # playing -------------------------------------------------------------------
    def _play(self, a, e):
        c = self.ctrl
        c.show_match(e["mid"])
        c.hold_until = max(c.hold_until, time.time() + len(a.frames) / float(a.fps) + 1.5)
        try:
            dlg = c.session.instantiateDialog(SSBFx, a, c.layout.font)
            if not isinstance(dlg, SSBFx):       # DreamOS: the screen could not be created
                raise RuntimeError("no window")
        except Exception as ex:
            log("animation dialog: %s" % ex)
            return self.next()
        no_window_animation(dlg)
        self.dialog, self.anim, self.cur = dlg, a, e
        self.frame = None
        dlg.show()
        self.t0 = time.time()
        self._tick()
        if self.dialog is not None:
            self.timer.start(self.TICK_MS, False)

    def _tick(self):
        dlg, a = self.dialog, self.anim
        if dlg is None:
            self.timer.stop()
            return
        c = self.ctrl
        if not c.running or not c.visible:
            self.stop(requeue=True)
            return
        i = int((time.time() - self.t0) * a.fps)
        if i >= len(a.frames):
            self.stop()
            self.next()
            return
        if not dlg.ready:
            return
        path = a.frames[i]
        if path != self.frame:
            dlg.set_frame(path)
            self.frame = path
        dlg.show_text(a.text_from <= i < a.text_to and bool(a.text))

    def stop(self, requeue=False):
        self.timer.stop()
        dlg, e = self.dialog, self.cur
        self.dialog = self.anim = self.cur = None
        if dlg is not None:
            self.ctrl._dispose(dlg)
            if requeue and e is not None and not e.get("retried"):
                e["retried"] = True
                self.queue.insert(0, e)

    @property
    def playing(self):
        return self.dialog is not None


# ---------------------------------------------------------------------------
# controller
# ---------------------------------------------------------------------------
class Controller(object):
    POLL_MS = 300
    FLASH_MS = 350
    GOAL_S = 20

    def __init__(self, session):
        self.session = session
        self.running = False
        self.dialog = None
        self.layout = None
        self.auto = None
        self.opts = C.options()
        self.lang = C.LANG
        self.now = time.time()
        self.day_cache = {}
        self.all = []
        self.matches = []
        self.page = 0
        self.message = C._("Loading scores...")
        self.prev_state = {}
        self.goals = {}
        self.hold_until = 0
        self.flash_ids = set()
        self.flash_left = 0
        self.preview_owner = None
        self.force_until = 0
        self.start_dialog = None
        self.nav_hidden_until = 0
        self.visible = False
        self.failures = 0
        self.fetched_any = False
        self.leagues = []
        self.league_key = None
        self.meta = {}
        self.fetch_keys = set()
        self._was_standby = False
        self.fetcher = DATA.Fetcher(lambda fn: reactor.callFromThread(fn))
        self.share = SHARE.Share(DATA.slug_of)      # scores SimplySports already has
        self.ss_live = set()                        # slugs whose scores come from SimplySports now
        self.league_logos = {}
        self._share_status = None
        self.auth = ID.Auth()                       # SimplySports' Firebase account, or ours in its file
        self.reg_timer = make_timer(self._register_tick)
        self.reg_busy = False
        self.logos = LogoStore(self._logos_changed)
        self.poll_timer = make_timer(self._poll)
        self.rotate_timer = make_timer(self._rotate)
        self.fetch_timer = make_timer(self.refresh)
        self.flash_timer = make_timer(self._flash)
        self.render_timer = make_timer(self._render)
        self.rebuild_timer = make_timer(self.rebuild)
        self.actions = None
        self.fx = FxDirector(self)
        self.auto = AutoStyle()
        self.auto_timer = make_timer(self._auto_tick)
        self.updater = Updater(self)
        self.splash = None
        self.score_chars = 2          # the longest score in the list (wider score boxes for basketball)
        self._dark_check = 0

    # life cycle -----------------------------------------------------------
    def _options(self):
        """The settings, with every Auto setting replaced by its current look."""
        return self.auto.effective(C.options())

    def start(self, manual=False):
        self.running = True
        self.opts = self._options()
        self.lang = C.LANG
        self.rebuild()
        self._bind_keys()
        self.poll_timer.start(self.POLL_MS, False)
        if manual:
            self.force_until = time.time() + 6
            cd = self._current()
            if cd is not None and not self._tv_view(cd):
                self.start_dialog = cd       # e.g. the plugin browser: show the bar over it until it closes
                self.force_until = 0
        self.refresh()
        self._warm_id()
        if not self.reg_busy:
            self.reg_timer.start(self.REG_FIRST_MS, True)
        self._poll()
        self._auto_schedule()
        self.updater.schedule()
        if manual and self.start_dialog is not None:
            self._welcome()          # started from a menu: a start screen, then back to TV
        if not cfg.tip_shown.value:
            reactor.callLater(8, self._tip)

    def _tip(self):
        """Once: where the settings are."""
        if not self.running or cfg.tip_shown.value:
            return
        cfg.tip_shown.value = True
        cfg.tip_shown.save()
        configfile.save()
        try:
            popup(self.session, T("Tip: press MENU while the bar is on screen for Simple settings and more."),
                  MessageBox.TYPE_INFO, 10, "SimplySportsBarTip")
        except Exception as e:
            log("tip: %s" % e)

    # start screen and back to TV --------------------------------------------
    def _welcome(self):
        """Started from the plugin list: a short start screen, then back to TV so the bar is seen."""
        if self.opts.get("splash") and os.path.exists(SPLASH):
            try:
                self.splash = self.session.openWithCallback(self._welcome_done, SSBSplash)
                return
            except Exception as e:
                log("start screen: %s" % e)
                self.splash = None
        self._welcome_done()

    def _welcome_done(self, *args):
        self.splash = None
        if self.running and self.opts.get("to_tv"):
            reactor.callLater(0.05, self._leave_menus)
        self._poll()

    def _leave_menus(self):
        """Close the plugin list we were started from (and the menus under it): back to TV."""
        d = self.start_dialog
        if not self.running or d is None or self._tv_view(d) or self._current() is not d:
            return
        name = d.__class__.__name__
        if "PluginBrowser" not in name and name not in ("Menu", "MainMenu"):
            return
        try:
            d.close(True)            # True: the menus that opened it close as well
        except Exception as e:
            log("back to TV: %s" % e)
        reactor.callLater(0.3, self._poll)

    # auto style --------------------------------------------------------------
    def _auto_schedule(self):
        self.auto_timer.stop()
        raw = C.options()
        if self.running and C.auto_active(raw):
            self.auto_timer.start(max(1, int(raw.get("auto_every", 5))) * 60000, True)

    def _auto_tick(self):
        if not self.running:
            return
        if self.preview_owner is not None or self.fx.playing or self.fx.busy:
            self.auto_timer.start(20000, True)          # not now: settings open or an animation is on
            return
        self.next_look()

    def next_look(self):
        """Change every Auto setting to its next look now."""
        self.auto.step(C.options())
        self.apply_options()

    def stop(self):
        global CTRL
        self.running = False
        for t in (self.poll_timer, self.rotate_timer, self.fetch_timer, self.flash_timer,
                  self.render_timer, self.rebuild_timer, self.reg_timer):
            try:
                t.stop()
            except Exception:
                pass
        self.fetcher.cancel()
        self.logos.stop()
        self.fx.clear()
        self.auto_timer.stop()
        self.updater.stop()
        if self.actions is not None:
            try:
                self.actions.execEnd()
            except Exception:
                pass
            self.actions = None
        if self.dialog is not None:
            self._dispose(self.dialog)
            self.dialog = None
        self.visible = False
        if CTRL is self:
            CTRL = None

    def _dispose(self, dlg):
        """Hide now, delete a moment later (never inside a key or timer callback)."""
        try:
            dlg.hide()
        except Exception:
            pass

        def _delete():
            try:
                self.session.deleteDialog(dlg)
            except Exception as e:
                log("deleteDialog: %s" % e)
        reactor.callLater(0.3, _delete)

    def _bar_window(self, layout):
        dlg = self.session.instantiateDialog(SSBBar, layout)
        if not isinstance(dlg, SSBBar):      # DreamOS: the window could not be created (see the log)
            raise RuntimeError("no window")
        return dlg

    def rebuild(self):
        """(Re)create the bar dialog from the current options."""
        self.rebuild_timer.stop()
        if not self.running:
            return
        dw, dh = desktop_size()
        font = register_font(self.opts["font"])
        self.opts["score_chars"] = self.score_chars
        try:
            layout = LAY.build_layout(self.opts, dw, dh, font=font)
        except Exception as e:
            log("layout failed (%s); using the default look" % e)
            safe = dict(self.opts)
            safe.update(layout="compact", shape="round", font="skin")
            layout = LAY.build_layout(safe, dw, dh, font="Regular")
        DRAW.clean_cache()
        self.fx.reset()
        old = self.dialog
        try:
            dlg = self._bar_window(layout)
        except Exception as e:
            log("bar skin failed (%s); using the default look" % e)
            safe = dict(self.opts)
            safe.update(layout="compact", shape="round", font="skin", logo_plate="none")
            layout = LAY.build_layout(safe, dw, dh, font="Regular")
            dlg = self._bar_window(layout)
        no_window_animation(dlg)
        self.layout = layout
        self.dialog = dlg
        self.visible = False
        if old is not None:
            self._dispose(old)
        self._poll()
        self._render()
        if self.opts.get("fx"):
            self.fx.warm_timer.start(4000, True)

    # keys -----------------------------------------------------------------
    # Priority of the bar's key map: called before every normal screen (they use -10 ... 0),
    # but NOT -20: OpenATV treats -20 as "modal" and then ignores every other key map,
    # which made the whole receiver stop responding in 1.0.
    KEY_PRIO = -15

    def _bind_keys(self):
        self.actions = ActionMap(["DirectionActions", "MenuActions", "InfobarMenuActions", "InfoBarMenuActions",
                                  "OkCancelActions"], {
            "up": self._nav, "down": self._nav, "left": self._nav, "right": self._nav,
            "menu": self._menu, "mainMenu": self._menu, "showMenu": self._menu, "cancel": self._exit,
        }, self.KEY_PRIO)
        self.actions.execBegin()

    def _nav(self):
        """Arrow keys: close (or hide) the bar and let the key zap as usual."""
        if not self.running or self.preview_owner is not None or not self._tv_view():
            return 0
        self.force_until = 0
        mode = self.opts["nav_keys"]
        if mode == "close":
            self.stop()
        else:
            self.nav_hidden_until = time.time() + int(mode)
            self._poll()
        return 0

    def _exit(self):
        if (self.running and self.opts["exit_closes"] and self.visible and self.preview_owner is None
                and self._tv_view()):
            self.stop()
        return 0

    def _menu(self):
        if not self.running or not self.visible or self.preview_owner is not None or not self._tv_view():
            return 0
        self.open_menu()
        return 1

    def open_menu(self):
        items = [(T("Simple settings"), "simple"), (T("Advanced settings"), "settings"),
                 (T("Quick position"), "quickpos"), (T("Move and resize"), "move"),
                 (T("Choose leagues"), "leagues"), (T("Refresh scores now"), "refresh")]
        if self.opts.get("fx"):
            items.append((T("Animation demo"), "demo"))
        if C.auto_active(C.options()):
            items.append((T("Next look"), "next_look"))
        items += [(T("Close the bar"), "close"), (T("Receiver main menu"), "mainmenu")]
        self.session.openWithCallback(self._menu_done, SSBMenu, items)

    def _menu_done(self, choice):
        if not choice or not self.running:
            return
        act = choice[1]
        if act == "simple":
            self.session.open(SSBSimple, self)
        elif act == "settings":
            self.session.open(SSBSettings, self)
        elif act == "quickpos":
            items = [(T(label), key) for key, label, _p, _v in C.SIMPLE_POSITIONS]
            self.session.openWithCallback(self._quick_position, SSBMenu, items, T("Quick position"))
        elif act == "move":
            self.session.open(SSBMover, self, True)
        elif act == "leagues":
            self.session.openWithCallback(lambda *a: self.apply_options(), SSBLeagues, self)
        elif act == "refresh":
            self.day_cache = {}
            self.refresh()
        elif act == "demo":
            self.fx.demo()
        elif act == "next_look":
            self.next_look()
        elif act == "close":
            self.stop()
        elif act == "mainmenu":
            try:
                from Screens.InfoBar import InfoBar
                ib = InfoBar.instance
                fn = getattr(ib, "showMainMenu", None) or getattr(ib, "mainMenu", None)   # OpenATV / OpenPLi
                if fn is not None:
                    fn()
            except Exception as e:
                log("main menu: %s" % e)

    def _quick_position(self, choice):
        """A position from the bar menu, saved straight away (vertical sides too)."""
        if not choice or not self.running:
            return
        C.simple_set("position", choice[1])
        for el in C.all_elements():
            el.save()
        configfile.save()
        self.apply_options()

    # visibility -----------------------------------------------------------
    def _current(self):
        return getattr(self.session, "current_dialog", None)

    def _tv_view(self, cd=None):
        cd = cd if cd is not None else self._current()
        if cd is None:
            return False
        if cd.__class__.__name__ in TV_CLASSES:
            return True
        try:
            from Screens.InfoBarGenerics import InfoBarShowHide
            return isinstance(cd, InfoBarShowHide)
        except Exception:
            return False

    @staticmethod
    def _banner_shown(cd):
        try:
            if getattr(cd, "shown", False):
                return True
            sib = getattr(cd, "secondInfoBarScreen", None)
            return bool(sib is not None and getattr(sib, "shown", False))
        except Exception:
            return False

    @staticmethod
    def _standby():
        try:
            import Screens.Standby
            return bool(Screens.Standby.inStandby)
        except Exception:
            return False

    def want_visible(self):
        now = time.time()
        cd = self._current()
        if self.preview_owner is not None:
            return cd is self.preview_owner
        if self.splash is not None:
            return False
        if self._standby():
            return False
        if self.start_dialog is not None:
            if cd is self.start_dialog and not getattr(cd, "closed", False):
                return True
            if self._tv_view(cd):
                self.start_dialog = None     # back on TV: the normal rules from now on
                self.force_until = 0
        if now < self.force_until:
            return True
        if now < self.nav_hidden_until:
            return False
        if self.message and self.fetched_any and not self.matches and self.opts["empty"] == "hide":
            return False
        if not self._tv_view(cd):
            return bool(self.opts["over_screens"])
        if self.opts["hide_banner"] and self._banner_shown(cd):
            return False
        return True

    def _poll(self):
        if not self.running or self.dialog is None:
            return
        sb = self._standby()
        if self._was_standby and not sb:
            reactor.callLater(3, self.refresh)        # just woke up: fresh scores
        self._was_standby = sb
        want = self.want_visible()
        if want and not self.visible:
            self.dialog.show()
            self.visible = True
        elif not want and self.visible:
            self.dialog.hide()
            self.visible = False
            if self.fx.playing:
                self.fx._tick()           # stops it now (it comes back once)
        if self.visible and self.fx.queue and not self.fx.playing:
            self.fx.next()
        self._appearance()

    def _appearance(self):
        """Automatic appearance: light by day, dark in the evening (checked every half minute)."""
        if self.opts.get("simple_dark") is None or cfg.simple_appearance.value != "auto":
            return
        now = time.time()
        if now - self._dark_check < 30:
            return
        self._dark_check = now
        if C.simple_is_dark("auto") != self.opts["simple_dark"] and self.preview_owner is None and \
                not self.fx.playing and not self.fx.busy:
            self.apply_options()

    # preview (settings, mover) ---------------------------------------------
    def set_preview(self, owner):
        self.preview_owner = owner
        self._poll()

    def clear_preview(self, owner):
        if self.preview_owner is owner:
            self.preview_owner = None
            self._poll()

    def apply_options(self, rebuild=True):
        """Settings changed (preview or saved): rebuild the bar, re-select matches,
        fetch again if the leagues changed."""
        self.opts = self._options()
        self.lang = C.LANG
        self.rotate_timer.stop()
        if rebuild:
            self.rebuild()
        key = (self.opts["league_source"], self.opts["leagues"], self.opts["window"])
        if key != self.league_key:
            self.refresh()
        else:
            self._select()
        self._auto_schedule()
        if self.running and self.opts.get("register") and not self.reg_busy and not self.reg_timer.isActive():
            self.reg_timer.start(self.REG_FIRST_MS, True)       # turned on in the settings

    # receiver registration (SimplySports' Firebase) ---------------------------
    REG_FIRST_MS = 120 * 1000          # a while after the bar starts
    REG_RETRY_MS = 3 * 3600 * 1000     # Firebase refused or unreachable (e.g. rules not published yet)
    REG_DAY_MS = 6 * 3600 * 1000       # look again later the same day; one record a day

    @staticmethod
    def _warm_id():
        """Work out the receiver ID in the background (reading the network address can
        start a helper program), so the settings never wait for it."""
        def work():
            try:
                ID.device_id()
                ID.device_id_stable()
            except Exception:
                pass
        th = threading.Thread(target=work)
        th.daemon = True
        th.start()

    def _register_tick(self):
        if not self.running or not self.opts.get("register", True):
            return
        if self.reg_busy or self._standby():
            self.reg_timer.start(self.REG_RETRY_MS, True)
            return
        today = time.strftime("%Y-%m-%d")
        if cfg.reg_day.value == today:
            self.reg_timer.start(self.REG_DAY_MS, True)
            return
        self.reg_busy = True
        known = cfg.reg_uid.value
        auth = self.auth

        def work():
            uid = None
            try:
                uid = ID.register(C.VERSION, known, auth)
            except Exception as e:
                log("register: %s" % e)
            reactor.callFromThread(self._registered, uid, today)
        th = threading.Thread(target=work)
        th.daemon = True
        th.start()

    def _registered(self, uid, day):
        self.reg_busy = False
        if uid:
            cfg.reg_uid.value = uid
            cfg.reg_uid.save()
            cfg.reg_day.value = day
            cfg.reg_day.save()
            configfile.save()
            log("receiver registered for %s" % day)
        if self.running:
            self.reg_timer.start(self.REG_DAY_MS if uid else self.REG_RETRY_MS, True)

    def move_bar(self):
        """Move the dialog to the custom position (editor), without rebuilding."""
        self.opts = self._options()
        if self.dialog is not None and self.dialog.instance:
            x, y, _w, _h, _sx, _sy = LAY.bar_rect(self.opts, *desktop_size())
            try:
                self.dialog.instance.move(ePoint(x, y))
                return
            except Exception:
                pass
        self.rebuild()

    # data -------------------------------------------------------------------
    def refresh(self):
        self.fetch_timer.stop()
        if not self.running:
            return
        if self._standby():
            self.fetch_timer.start(60000, True)
            return
        self.leagues = DATA.selected_leagues(self.opts["league_source"], self.opts["leagues"])
        key = (self.opts["league_source"], self.opts["leagues"], self.opts["window"])
        if key != self.league_key and self.fetcher.busy:
            self.fetcher.cancel()
        self.league_key = key
        if not self.leagues:
            self.matches, self.all = [], []
            self.message = C._("No leagues selected. Press MENU to choose leagues.")
            self._render()
            self.fetch_timer.start(60000, True)
            return
        now = time.time()
        start, end = DATA.window_bounds(self.opts["window"], now)
        days = DATA.espn_days(start - 4 * 3600, end)
        cur_days = set(DATA.espn_days(now - 1800, now + 1800))
        jobs, keys = [], set()
        self.meta = {}
        shared = self._shared(now)
        self.ss_live = set()
        for idx, (name, url, slug) in enumerate(self.leagues):
            ss_ids = self._take_shared(slug, name, idx, shared.get(slug))
            skey = (slug, SS_DAY)
            if skey in self.day_cache and now - self.day_cache[skey][0] < 900:
                keys.add(skey)                   # kept a while after SimplySports stops
                self.meta[skey] = (name, idx)
            for day in (days if DATA.takes_dates(url) else [""]):
                key = (slug, day)
                keys.add(key)
                self.meta[key] = (name, idx)
                ent = self.day_cache.get(key)
                if ent and not self._stale(ent, day in cur_days or day == "", now, ss_ids):
                    continue
                jobs.append((key, DATA.dated_url(url, day)))
        self.fetch_keys = keys
        for k in list(self.day_cache):
            if k not in keys:
                del self.day_cache[k]
        if not jobs:
            self._select()
            self._schedule()
            return
        if not self.fetcher.run(jobs, self._fetched):
            self.fetch_timer.start(5000, True)       # a batch is still running

    def _stale(self, ent, current_day, now, shared_ids=None):
        """Time to ask ESPN for this league and day again? With shared_ids (SimplySports
        has fresh scores for the league) only matches SimplySports lacks count."""
        ts, matches = ent
        age = now - ts
        active = any(m["cat"] == "live" or (m["cat"] == "pre" and m["ko"] - now < 3 * 3600) for m in matches
                     if shared_ids is None or m["id"] not in shared_ids)
        if active:
            return age > self.opts["refresh"] * 0.8
        if current_day and shared_ids is None:
            return age > 290           # quiet league today: every 5 minutes
        return age > 900

    def _shared(self, now):
        """{slug: (time, events)} that SimplySports holds fresh scores for (setting on)."""
        if not self.opts.get("share_ss", True):
            return {}
        got = self.share.scoreboards(set(s for _n, _u, s in self.leagues), now)
        if self.share.status != self._share_status:
            self._share_status = self.share.status
            log("SimplySports scores: %s" % self.share.status)
        return got

    def _take_shared(self, slug, name, idx, got):
        """Put SimplySports' scores for a league in the day cache; the match ids, or None."""
        if got is None:
            return None
        try:
            parsed = DATA.parse_scoreboard(SHARE.scoreboard_of(got[1], self.league_logos.get(slug, "")),
                                           name, slug, idx)
        except Exception as e:
            log("shared %s: %s" % (slug, e))
            return None
        self.day_cache[(slug, SS_DAY)] = (got[0], parsed)
        self.ss_live.add(slug)
        self.fetched_any = True
        return set(m["id"] for m in parsed)

    def _remember_logo(self, slug, matches):
        logo = next((m["l_logo"] for m in matches if m.get("l_logo")), "")
        if not logo:
            return
        self.league_logos[slug] = logo
        ent = self.day_cache.get((slug, SS_DAY))
        for m in (ent[1] if ent else []):
            if not m.get("l_logo"):
                m["l_logo"] = logo
                m["l_logo_id"] = "league_" + slug.replace("/", "_")

    def _fetched(self, results):
        if not self.running:
            return
        now = time.time()
        ok = 0
        for key, res in results.items():
            if isinstance(res, Exception) or key not in self.meta:
                continue
            name, idx = self.meta[key]
            try:
                parsed = DATA.parse_scoreboard(res, name, key[0], idx)
                self.day_cache[key] = (now, parsed)
                self._remember_logo(key[0], parsed)
                ok += 1
            except Exception as e:
                log("parse %s: %s" % (key, e))
        self.failures = 0 if (ok or not results) else self.failures + 1
        if ok:
            self.fetched_any = True
        self._select()
        self._schedule()

    def _schedule(self):
        secs = DATA.next_refresh(self.all, self.opts["refresh"])
        if self.failures:
            secs = min(secs, 30 * min(self.failures, 6))
        self.fetch_timer.start(int(secs * 1000), True)

    def _select(self):
        """Merge cached days, spot goals, choose and order the matches, render."""
        self.now = now = time.time()
        merged, seen = [], set()
        # SimplySports' scores first while they are fresh (it may have newer scores from
        # ESPN's match pages), then the newest data first
        for key in sorted(self.day_cache, key=lambda k: (0 if k[1] == SS_DAY and k[0] in self.ss_live else 1,
                                                         -self.day_cache[k][0])):
            if key not in self.fetch_keys:
                continue
            for m in self.day_cache[key][1]:
                if m["id"] not in seen:
                    seen.add(m["id"])
                    merged.append(m)
        self.all = merged
        events, self.prev_state = DATA.detect_events(self.prev_state, merged)
        goals = [(e["mid"], e["side"]) for e in events if e["kind"] == "goal"]
        for e in events:
            if e["kind"] == "var":
                self.goals.pop(e["mid"], None)        # taken back: the badge must not go on saying GOAL
        sel = DATA.select_matches(merged, self.opts, now, DATA.simplysports_favourites())
        self.matches = sel
        chars = LAY.score_chars(sel)
        if chars != self.score_chars:             # e.g. basketball joined: wider score boxes
            self.score_chars = chars
            if self.fx.playing or self.fx.busy:
                self.rebuild_timer.start(20000, True)
            else:
                self.rebuild()
        if sel:
            self.message = None
        elif not self.leagues:
            self.message = C._("No leagues selected. Press MENU to choose leagues.")
        elif not self.fetched_any:
            self.message = C._("Scores unavailable. Trying again...") if self.failures else C._("Loading scores...")
        else:
            self.message = C._("No matches right now in your leagues")
        ids = [m["id"] for m in sel]
        for mid in [k for k, v in self.goals.items() if v < now]:
            del self.goals[mid]
        if self.opts["goal_flash"]:
            for mid, _side in goals:
                if mid in ids:
                    self.goals[mid] = now + self.GOAL_S
                    self.page = ids.index(mid) // self._per_page()
                    self.hold_until = now + 12
                    self.flash_ids.add(mid)
                    self.flash_left = 12
                    self.flash_timer.start(self.FLASH_MS, False)
        if self.page >= self._pages():
            self.page = 0
        self._render()
        self._rotation()
        if events:
            self.fx.add(events, set(ids))

    # pages --------------------------------------------------------------------
    def _per_page(self):
        return max(1, len(self.layout.slots) if self.layout else 1)

    def _pages(self):
        n = self._per_page()
        return max(1, (len(self.matches) + n - 1) // n)

    def page_items(self):
        n = self._per_page()
        items = self.matches[self.page * n:(self.page + 1) * n]
        if len(items) < n and len(self.matches) > n:
            items = items + self.matches[:n - len(items)]     # fill the last page from the start
        return items

    def find_match(self, mid):
        for m in self.matches:
            if m["id"] == mid:
                return m
        for m in self.all:
            if m["id"] == mid:
                return m
        return None

    def show_match(self, mid):
        """Turn to the page with this match; its slot on the page (None: not shown)."""
        if self.message or not self.matches:
            return None
        ids = [m["id"] for m in self.matches]
        if mid not in ids:
            return None
        page = ids.index(mid) // self._per_page()
        if page != self.page:
            self.page = page
            self._render()
        for i, m in enumerate(self.page_items()):
            if m["id"] == mid:
                return i
        return None

    def _rotation(self):
        if self._pages() > 1:
            if not self.rotate_timer.isActive():
                self.rotate_timer.start(self.opts["rotate"] * 1000, False)
        else:
            self.rotate_timer.stop()

    def _rotate(self):
        if not self.running:
            return
        if time.time() < self.hold_until or self._pages() <= 1:
            return
        self.page = (self.page + 1) % self._pages()
        self._render()

    def goal_on(self, mid):
        return self.now < self.goals.get(mid, 0)

    def _flash(self):
        if not self.running or self.dialog is None:
            self.flash_timer.stop()
            return
        self.flash_left -= 1
        on = self.flash_left > 0 and self.flash_left % 2 == 1
        self.dialog.set_flash(self.flash_ids, on)
        if self.flash_left <= 0:
            self.flash_timer.stop()
            self.flash_ids = set()
            self._render()

    def _logos_changed(self):
        if self.running and not self.render_timer.isActive():
            self.render_timer.start(400, True)

    def _render(self):
        self.render_timer.stop()
        if not self.running or self.dialog is None or not self.dialog.ready:
            return
        self.now = time.time()
        if self.message or not self.matches:
            self.dialog.show_message(self.message or C._("No matches right now in your leagues"))
            return
        pages = self._pages()
        self.dialog.show_page(self.page_items(), self, (u"%d/%d" % (self.page + 1, pages)) if pages > 1 else None)


# ---------------------------------------------------------------------------
# settings
# ---------------------------------------------------------------------------
def _scaled(xml, desktop=None):
    """A skin designed for 1920x1080, scaled to the receiver's desktop (720p, WQHD 2560x1440,
    UHD). A list keeps room for all its rows: at WQHD (x1.333) a 50 px row becomes 67 px
    while 8 rows (400 px) would only become 533 px, hiding the last row."""
    dw, dh = desktop or desktop_size()
    if (dw, dh) == (1920, 1080):
        return xml
    sx, sy = dw / 1920.0, dh / 1080.0

    def tag(m):
        el = m.group(0)
        ih = re.search(r'itemHeight="(\d+)"', el)
        size = re.search(r'size="(\d+),(\d+)"', el)
        el = re.sub(r'(position|size)="(\d+),(\d+)"', lambda p: '%s="%d,%d"' % (
            p.group(1), int(round(int(p.group(2)) * sx)), int(round(int(p.group(3)) * sy))), el)
        el = re.sub(r'font="([^;"]+);(\d+)"', lambda f: 'font="%s;%d"' % (
            f.group(1), max(10, int(round(int(f.group(2)) * sy)))), el)
        if ih:
            n_ih = max(1, int(round(int(ih.group(1)) * sy)))
            el = re.sub(r'itemHeight="\d+"', 'itemHeight="%d"' % n_ih, el)
            if size and int(ih.group(1)) and int(size.group(2)) % int(ih.group(1)) == 0:
                rows = int(size.group(2)) // int(ih.group(1))
                el = re.sub(r'size="(\d+),(\d+)"', lambda p: 'size="%s,%d"' % (
                    p.group(1), max(int(p.group(2)), rows * n_ih)), el)
        return el
    return re.sub(r'<[^>]+>', tag, xml)


def _panel_x(ctrl, w):
    """Put a side panel on the half of the screen away from the bar."""
    try:
        bx, _by, bw, _bh, sx, _sy = LAY.bar_rect(ctrl.opts, *desktop_size())
        centre = (bx + bw / 2.0) / sx
    except Exception:
        centre = 960
    return 60 if centre > 960 else 1920 - w - 60


def _panel_y(ctrl):
    """(y, height) of the settings panel, kept clear of a bar at the top or bottom
    (and of the animation lane beside it)."""
    if ctrl.opts.get("layout") == "vertical":
        return 40, 1000                      # the bar is at a side: the panel takes the other side
    try:
        _x, by, _w, bh, _sx, sy = LAY.bar_rect(ctrl.opts, *desktop_size())
        top, bottom = by / sy, (by + bh) / sy
        if ctrl.opts.get("fx"):
            _d, _ph, lh, gap = FX.lane_size(getattr(ctrl.layout, "lane_h", bh) if ctrl.layout else bh, sy)
            room = (lh + gap) / sy
            side = ctrl.opts.get("fx_side", "auto")
            if side == "auto":
                side = "below" if (top + bottom) / 2.0 < 540 else "above"
            if side == "below":
                bottom += room
            else:
                top -= room
    except Exception:
        top, bottom = 24, 84
    if bottom <= 300:                        # bar near the top
        y = int(bottom) + 16
        return y, max(700, 1060 - y)
    if top >= 780:                           # bar near the bottom
        return 20, max(700, int(top) - 36)
    return 40, 1000


def _buttons(y, count=4, step=205):
    """The colour buttons at the bottom of a panel: the first `count` of red, green, yellow, blue."""
    out = []
    for i, (name, col) in enumerate((("ssb_red", "#00E53935"), ("ssb_green", "#002E7D32"),
                                     ("ssb_yellow", "#00F2B530"), ("ssb_blue", "#001E63D0"))[:count]):
        x = 20 + i * step
        out.append('<eLabel position="%d,%d" size="6,34" backgroundColor="%s" zPosition="2" />' % (x, y, col))
        out.append('<widget name="%s" position="%d,%d" size="%d,34" font="Regular;24" foregroundColor="#00FFFFFF" '
                   'backgroundColor="#0C111827" transparent="1" halign="left" valign="center" zPosition="2" />'
                   % (name, x + 14, y, step - 15))
    return "".join(out)


class SSBMenu(Screen):
    """The bar's own menu (MENU on the bar). Its own small skin, so it never
    depends on how the receiver's skin draws the standard ChoiceBox."""

    def __init__(self, session, choices, title=None):
        Screen.__init__(self, session)
        self.choices = list(choices)
        W, ih = 640, 50
        H = 84 + len(self.choices) * ih + 18
        self.skin = _scaled(
            '<screen name="SimplySportsBarMenu" position="%d,%d" size="%d,%d" flags="wfNoBorder" backgroundColor="#0C111827">'
            '<eLabel position="0,0" size="%d,6" backgroundColor="#00E90052" zPosition="1" />'
            '<widget name="ssb_title" position="24,14" size="%d,52" font="Regular;32" foregroundColor="#0000FF85" '
            'backgroundColor="#0C111827" transparent="1" halign="left" valign="center" />'
            '<widget name="ssb_menu" position="14,76" size="%d,%d" itemHeight="%d" font="Regular;29" '
            'scrollbarMode="showOnDemand" backgroundColor="#0C111827" transparent="1" />'
            '</screen>' % ((1920 - W) // 2, (1080 - H) // 2, W, H, W, W - 48, W - 28, len(self.choices) * ih, ih))
        self.skinName = "SimplySportsBarMenu"
        self["ssb_title"] = Label(title if title else C.native(u"SimplySportsBar  \u00b7  %s" % C._("by reali22")))
        self["ssb_menu"] = MenuList([("%d   " % (i + 1)) + t for i, (t, _k) in enumerate(self.choices)])
        actions = {"ok": self._ok, "cancel": lambda: self.close(None)}
        for i in range(min(9, len(self.choices))):
            actions["%d" % (i + 1)] = (lambda n: (lambda: self._pick(n)))(i)
        self["actions"] = ActionMap(["OkCancelActions", "NumberActions"], actions, -2)

    def _pick(self, i):
        if 0 <= i < len(self.choices):
            self.close(self.choices[i])

    def _ok(self):
        self._pick(self["ssb_menu"].getSelectedIndex())


def _settings_skin(name, x, y, W, H):
    """Skin shared by Simple and Advanced settings: title, credit, list, description, buttons."""
    lh = (H - 300) // 46 * 46
    return _scaled(
        '<screen name="%s" position="%d,%d" size="%d,%d" flags="wfNoBorder" backgroundColor="#0C111827">'
        '<eLabel position="0,0" size="%d,6" backgroundColor="#00E90052" zPosition="1" />'
        '<widget name="ssb_title" position="20,14" size="%d,50" font="Regular;34" foregroundColor="#0000FF85" '
        'backgroundColor="#0C111827" transparent="1" halign="left" valign="center" />'
        '<widget name="ssb_credit" position="%d,14" size="%d,50" font="Regular;21" foregroundColor="#008E8E93" '
        'backgroundColor="#0C111827" transparent="1" halign="right" valign="center" />'
        '<widget name="config" position="20,74" size="%d,%d" itemHeight="46" font="Regular;26" '
        'scrollbarMode="showOnDemand" backgroundColor="#0C111827" transparent="1" />'
        '<eLabel position="20,%d" size="%d,1" backgroundColor="#004A4F5C" />'
        '<widget name="ssb_desc" position="20,%d" size="%d,150" font="Regular;23" foregroundColor="#00C8D0D8" '
        'backgroundColor="#0C111827" transparent="1" halign="left" valign="top" />'
        '%s</screen>' % (name, x, y, W, H, W, (W - 40) // 2 + 60, (W - 40) // 2 - 40, (W - 40) // 2, W - 40, lh,
                         84 + lh, W - 40, 94 + lh, W - 40, _buttons(H - 54)))


def _more(label):
    """A row that opens another screen: a chevron after it (before it in Arabic)."""
    return C.native((u"\u2039  %s" if C.LANG == "ar" else u"%s  \u203a") % C._(label))


class SSBSettings(ConfigListScreen, Screen):
    """Advanced settings: every option of the bar."""

    def __init__(self, session, ctrl, from_simple=False):
        Screen.__init__(self, session)
        self.ctrl = ctrl
        self.from_simple = from_simple
        W = 860
        x = _panel_x(ctrl, W)
        y, H = _panel_y(ctrl)
        self.skin = _settings_skin("SimplySportsBarSettings", x, y, W, H)
        self.skinName = "SimplySportsBarSettings"
        self.desc = {}
        self.special = {}
        self._last_pos = cfg.position.value
        self._last_theme = cfg.theme.value
        self["ssb_title"] = Label(T("Advanced settings"))
        self["ssb_credit"] = Label(C.native(u"SimplySportsBar %s  \u00b7  %s" % (C.VERSION, C._("by reali22"))))
        self["ssb_desc"] = Label("")
        self["ssb_red"] = Label(T("Cancel"))
        self["ssb_green"] = Label(T("Save"))
        self["ssb_yellow"] = Label(T("Move / resize"))
        self["ssb_blue"] = Label(T("Leagues"))
        ConfigListScreen.__init__(self, [], session=session, on_change=self._changed)
        self["ssb_actions"] = ActionMap(["SetupActions", "ColorActions"], {
            "cancel": self._cancel, "red": self._cancel, "save": self._save, "green": self._save,
            "ok": self._ok, "yellow": self._move, "blue": self._leagues,
        }, -2)
        self.preview_timer = make_timer(self._preview)
        self._build()
        self.onLayoutFinish.append(self._ready)
        self.onClose.append(self._closed)

    def _ready(self):
        self.ctrl.set_preview(self)
        try:
            self["config"].onSelectionChanged.append(self._show_desc)
        except Exception:
            pass
        self._show_desc()

    def _closed(self):
        self.preview_timer.stop()
        self.ctrl.clear_preview(self)

    def _build(self):
        c = cfg
        L = []
        self.desc = {}
        self.special = {}

        def head(text):
            L.append(getConfigListEntry(C.native(u"—  %s  —" % C._(text)), ConfigNothing()))

        def add(label, el, d):
            L.append(getConfigListEntry(T(label), el))
            self.desc[id(el)] = d

        def action(label, key, d, more=False):
            el = ConfigNothing()
            L.append(getConfigListEntry(_more(label) if more else T(label), el))
            self.desc[id(el)] = d
            self.special[id(el)] = key

        action("Simple settings", "simple", "D_simple", more=True)
        head("Matches")
        add("Leagues", c.league_source, "D_leagues")
        action("Choose leagues", "leagues", "D_choose")
        add("Use SimplySports' scores", c.share_ss, "D_share_ss")
        add("Live matches", c.show_live, "D_window")
        add("Upcoming matches", c.show_upcoming, "D_window")
        add("Finished matches", c.show_finished, "D_window")
        add("Matches from", c.window, "D_window")
        add("Favourite teams", c.favourites, "D_fav")
        add("Order", c.order, "D_order")
        add("Most matches", c.max_matches, "D_max")
        add("When there are no matches", c.empty, "D_empty")
        head("Behaviour")
        add("Layout", c.layout, "D_layout")
        add("Match timeline", c.timeline, "D_timeline")
        add("Matches shown at once", c.slots, "D_slots")
        add("Next page every", c.rotate, "D_rotate")
        add("Team names", c.names, "D_names")
        add("Team logos", c.show_logos, "D_names")
        add("League name and logo", c.show_league, "D_layout")
        add("Red cards", c.show_cards, "D_names")
        add("Flash on goals", c.goal_flash, "D_flash")
        add("Page counter", c.show_pager, "D_pager")
        add("Arrow keys", c.nav_keys, "D_nav")
        add("EXIT closes the bar", c.exit_closes, "D_exit")
        add("Hide while the channel banner shows", c.hide_banner, "D_banner")
        add("Show over menus and other screens", c.over_screens, "D_over")
        add("Start with the receiver", c.autostart, "D_autostart")
        add("Check scores every", c.refresh, "D_refresh")
        add("Clock", c.clock, "D_clock")
        head("Position and size")
        add("Position", c.position, "D_position")
        if c.position.value != "custom":
            add("Distance from the screen edge", c.margin, "D_margin")
        add("Width", c.width, "D_size")
        add("Height", c.height, "D_size")
        action("Move and resize", "move", "D_move")
        head("Shape")
        action("Use the Apple Liquid Glass look", "apple", "D_apple")
        add("Bar shape", c.shape, "D_shape")
        if c.shape.value in ("round", "tab", "leaf", "slant", "squircle", "auto"):
            add("Corner size", c.radius, "D_radius")
        add("Border", c.border, "D_shape")
        add("Background", c.bg_style, "D_bg")
        add("Opacity", c.opacity, "D_opacity")
        add("Accent stripes", c.stripes, "D_stripes")
        if c.stripes.value != "none":
            add("Stripe width", c.stripe_w, "D_stripes")
        if int(c.slots.value) > 1:
            add("Lines between matches", c.separators, "D_seps")
        add("Score box shape", c.box_shape, "D_parts")
        add("Status badge shape", c.badge_shape, "D_parts")
        if c.show_logos.value:
            add("Logo backing", c.logo_plate, "D_plate")
        head("Colours")
        add("Colour theme", c.theme, "D_theme")
        if c.theme.value == "simple":
            add("Appearance", c.simple_appearance, "D_s_appearance")
            add("Accent colour", c.simple_accent, "D_s_accent")
        for role in (C.ROLES if c.theme.value not in ("auto", "simple") else ()):
            if role == "bg2" and c.bg_style.value == "solid":
                continue
            if role == "border" and c.border.value == "0":
                continue
            if role in ("accent1", "accent2") and c.stripes.value == "none":
                continue
            if role == "plate" and (c.logo_plate.value == "none" or not c.show_logos.value):
                continue
            if role == "league" and not (c.show_league.value or c.show_pager.value):
                continue
            add(C.ROLE_LABELS[role], getattr(c, "c_" + role), "D_colour")
        head("Auto style")
        add("Random look (changes everything)", c.auto_random, "D_auto_random")
        if C.auto_active(C.options()):
            add("Change the look every", c.auto_every, "D_auto_every")
            if not c.auto_random.value:
                add("Order of changes", c.auto_order, "D_auto_order")
            action("Show the next look now", "auto_next", "D_auto_next")
        head("Animations")
        add("Animations", c.fx, "D_fx")
        if c.fx.value:
            add("Goal", c.fx_goal, "D_fx_goal")
            add("Goal taken back (VAR)", c.fx_var, "D_fx_var")
            add("Red card", c.fx_red, "D_fx_red")
            add("Whistles (kick-off, half-time, full-time)", c.fx_whistle, "D_fx_whistle")
            add("Speed", c.fx_speed, "D_fx_speed")
            add("Path of the ball", c.fx_path, "D_fx_path")
            add("Animation side", c.fx_side, "D_fx_side")
            add("Player name and minute", c.fx_text, "D_fx_text")
            add("Confetti", c.fx_confetti, "D_fx_confetti")
            action("Play a demo", "demo", "D_fx_demo")
        head("Text")
        add("Font", c.font, "D_font")
        add("Text size", c.text_size, "D_size_text")
        add("Language", c.language, "D_language")
        head("Start")
        add("Start screen", c.splash, "D_splash")
        add("Go back to TV after starting", c.to_tv, "D_to_tv")
        head("Updates")
        add("Check for updates automatically", c.update_check, "D_update_check")
        action("Check for updates", "update", "D_update_now")
        head("Receiver")
        add("Register this receiver", c.register, "D_register")
        rid = C.native(ID.device_id())
        add("Receiver ID", ConfigSelection(choices=[(rid, rid)], default=rid),
            "D_receiver_id" if ID.device_id_stable() else "D_receiver_id_unstable")
        self.list = L
        self["config"].list = L
        try:
            self["config"].l.setList(L)
        except Exception:
            pass

    def _current(self):
        try:
            return self["config"].getCurrent()
        except Exception:
            return None

    def _show_desc(self):
        cur = self._current()
        d = self.desc.get(id(cur[1])) if cur else None
        self["ssb_desc"].setText(T(d) if d else "")

    def _changed(self):
        cur = self._current()
        el = cur[1] if cur else None
        rebuild_list = False
        if el is cfg.theme:
            if cfg.theme.value == "custom" and self._last_theme == "simple":
                C.colours_to_custom()            # keep what is on screen, now editable colour by colour
            elif cfg.theme.value not in ("custom", "auto", "simple"):
                C.apply_theme(cfg.theme.value)
            self._last_theme = cfg.theme.value
        elif el is not None and any(el is getattr(cfg, "c_" + r) for r in C.ROLES):
            if C.matching_theme() != cfg.theme.value:
                cfg.theme.value = C.matching_theme()
                rebuild_list = True
        if el in (cfg.position, cfg.shape, cfg.stripes, cfg.slots, cfg.show_logos, cfg.logo_plate, cfg.border,
                  cfg.bg_style, cfg.show_league, cfg.show_pager, cfg.theme, cfg.fx, cfg.layout, cfg.box_shape,
                  cfg.badge_shape, cfg.auto_random, cfg.timeline) or rebuild_list:
            self._rebuild_list()
        if el is cfg.position:
            if cfg.position.value == "custom" and self._last_pos != "custom":
                x, y = LAY.design_pos(dict(C.options(), position=self._last_pos), 1920, 1080)
                cfg.pos_x.value, cfg.pos_y.value = x, y
            self._last_pos = cfg.position.value
        self.preview_timer.start(450, True)

    def _rebuild_list(self):
        try:
            idx = self["config"].getCurrentIndex()
        except Exception:
            idx = None
        self._build()
        if idx is not None:
            try:
                self["config"].setCurrentIndex(min(idx, len(self.list) - 1))
            except Exception:
                try:
                    self["config"].instance.moveSelectionTo(min(idx, len(self.list) - 1))
                except Exception:
                    pass
        self._show_desc()

    def _preview(self):
        self.ctrl.apply_options()

    def _ok(self):
        cur = self._current()
        key = self.special.get(id(cur[1])) if cur else None
        if key == "simple":
            if self.from_simple:
                self.close(None)                 # back to Simple settings (nothing saved yet)
            else:
                self.session.openWithCallback(self._back, SSBSimple, self.ctrl, True)
        elif key == "leagues":
            self._leagues()
        elif key == "move":
            self._move()
        elif key == "demo":
            self._demo()
        elif key == "apple":
            C.apply_apple_look()
            self._rebuild_list()
            self.preview_timer.start(50, True)
        elif key == "auto_next":
            self.preview_timer.stop()
            self.ctrl.next_look()
        elif key == "update":
            self.ctrl.updater.check(manual=True)
        else:
            fn = getattr(self, "keyOK", None)
            if fn is not None:
                try:
                    fn()
                except Exception:
                    pass

    def _demo(self):
        """Show the animations with the settings as they are on screen now."""
        if self.preview_timer.isActive():
            self.preview_timer.stop()
            self.ctrl.apply_options()
        self.ctrl._poll()
        self.ctrl.fx.demo()

    def _move(self):
        self.session.openWithCallback(self._back, SSBMover, self.ctrl, False)

    def _leagues(self):
        self.session.openWithCallback(self._back, SSBLeagues, self.ctrl)

    def _back(self, *args):
        self.ctrl.set_preview(self)
        self._rebuild_list()
        self.ctrl.apply_options()

    def _save(self):
        lang_before = C.LANG
        for el in C.all_elements():
            el.save()
        configfile.save()
        C.refresh_labels()
        self.ctrl.clear_preview(self)
        self.ctrl.apply_options()
        if C.LANG != lang_before:
            log("language now %s" % C.LANG)
        self.close(True)

    def _cancel(self):
        for el in C.all_elements():
            el.cancel()
        self.ctrl.clear_preview(self)
        self.ctrl.apply_options()
        self.close(False)


class SSBSimple(ConfigListScreen, Screen):
    """Simple settings: a few choices, each one setting many of the advanced options
    (look, colours, size, position, what to show), previewed on the bar as you go."""
    ROWS = [("look", "Look", "D_s_look"), ("appearance", "Appearance", "D_s_appearance"),
            ("accent", "Accent colour", "D_s_accent"), ("size", "Size", "D_s_size"),
            ("position", "Position", "D_s_position"), ("slots", "Matches at once", "D_s_slots"),
            ("matches", "Which matches", "D_s_matches"), ("leagues", "Choose leagues", "D_s_leagues"),
            ("fx", "Goal animations", "D_s_fx"), ("timeline", "Match timeline", "D_s_timeline"),
            ("recommended", "Recommended settings", "D_s_recommended"), ("advanced", "Advanced settings", "D_advanced")]
    ACTIONS = ("leagues", "recommended", "advanced")

    def __init__(self, session, ctrl, from_advanced=False):
        Screen.__init__(self, session)
        self.ctrl = ctrl
        self.from_advanced = from_advanced
        W = 860
        x = _panel_x(ctrl, W)
        y, H = _panel_y(ctrl)
        self.skin = _settings_skin("SimplySportsBarSimple", x, y, W, H)
        self.skinName = "SimplySportsBarSimple"
        self.rowkeys = {}
        self.desc = {}
        self["ssb_title"] = Label(T("Simple settings"))
        self["ssb_credit"] = Label(C.native(u"SimplySportsBar %s  ·  %s" % (C.VERSION, C._("by reali22"))))
        self["ssb_desc"] = Label("")
        self["ssb_red"] = Label(T("Cancel"))
        self["ssb_green"] = Label(T("Save"))
        self["ssb_yellow"] = Label(T("Advanced"))
        self["ssb_blue"] = Label(T("Leagues"))
        ConfigListScreen.__init__(self, [], session=session, on_change=self._changed)
        self["ssb_actions"] = ActionMap(["SetupActions", "ColorActions"], {
            "cancel": self._cancel, "red": self._cancel, "save": self._save, "green": self._save,
            "ok": self._ok, "yellow": self._advanced, "blue": self._leagues,
        }, -2)
        self.preview_timer = make_timer(self._preview)
        self._build()
        self.onLayoutFinish.append(self._ready)
        self.onClose.append(self._closed)

    def _ready(self):
        self.ctrl.set_preview(self)
        try:
            self["config"].onSelectionChanged.append(self._show_desc)
        except Exception:
            pass
        self._show_desc()

    def _closed(self):
        self.preview_timer.stop()
        self.ctrl.clear_preview(self)

    def _build(self):
        st = C.simple_state()
        rows = []
        self.rowkeys, self.desc = {}, {}
        for key, label, d in self.ROWS:
            if key in ("appearance", "accent") and st["look"] in ("random", "simplysports"):
                continue                       # those looks bring their own colours
            if key in self.ACTIONS:
                el = ConfigNothing()
                text = _more(label)
            else:
                el = ConfigSelection(choices=C.simple_choices(key, st), default=st[key])
                text = T(label)
            rows.append(getConfigListEntry(text, el))
            self.rowkeys[id(el)] = key
            self.desc[id(el)] = d
        self.list = rows
        self["config"].list = rows
        try:
            self["config"].l.setList(rows)
        except Exception:
            pass

    def _current(self):
        try:
            return self["config"].getCurrent()
        except Exception:
            return None

    def _key(self):
        cur = self._current()
        return self.rowkeys.get(id(cur[1])) if cur else None

    def _show_desc(self):
        cur = self._current()
        d = self.desc.get(id(cur[1])) if cur else None
        self["ssb_desc"].setText(T(d) if d else "")

    def _changed(self):
        cur = self._current()
        key = self._key()
        if key and key not in self.ACTIONS:
            C.simple_set(key, cur[1].value)
            self._rebuild_list()             # the other rows follow (Custom goes, colour rows come and go)
        self.preview_timer.start(450, True)

    def _rebuild_list(self):
        try:
            idx = self["config"].getCurrentIndex()
        except Exception:
            idx = None
        key = self._key()
        self._build()
        if key is not None:                  # stay on the same setting, even when rows come or go
            for i, row in enumerate(self.list):
                if self.rowkeys.get(id(row[1])) == key:
                    idx = i
        if idx is not None:
            try:
                self["config"].setCurrentIndex(min(idx, len(self.list) - 1))
            except Exception:
                try:
                    self["config"].instance.moveSelectionTo(min(idx, len(self.list) - 1))
                except Exception:
                    pass
        self._show_desc()

    def _preview(self):
        self.ctrl.apply_options()

    def _ok(self):
        key = self._key()
        if key == "leagues":
            self._leagues()
        elif key == "recommended":
            C.simple_recommended()
            self._rebuild_list()
            self.preview_timer.start(50, True)
        elif key == "advanced":
            self._advanced()
        else:
            fn = getattr(self, "keyOK", None)
            if fn is not None:
                try:
                    fn()
                except Exception:
                    pass

    def _advanced(self):
        if self.from_advanced:
            self.close(None)                 # back to Advanced settings (nothing saved yet)
            return
        if self.preview_timer.isActive():
            self.preview_timer.stop()
            self.ctrl.apply_options()
        self.session.openWithCallback(self._back, SSBSettings, self.ctrl, True)

    def _leagues(self):
        self.session.openWithCallback(self._back, SSBLeagues, self.ctrl)

    def _back(self, *args):
        self.ctrl.set_preview(self)
        self._rebuild_list()
        self.ctrl.apply_options()

    def _save(self):
        for el in C.all_elements():
            el.save()
        configfile.save()
        C.refresh_labels()
        self.ctrl.clear_preview(self)
        self.ctrl.apply_options()
        self.close(True)

    def _cancel(self):
        for el in C.all_elements():
            el.cancel()
        self.ctrl.clear_preview(self)
        self.ctrl.apply_options()
        self.close(False)


class SSBMover(Screen):
    """Move and resize the bar with the remote. standalone: saves on OK
    (opened from the bar's menu); otherwise the settings screen saves."""

    def __init__(self, session, ctrl, standalone):
        Screen.__init__(self, session)
        self.ctrl = ctrl
        self.standalone = standalone
        o = ctrl.opts
        bar_y = LAY.bar_rect(o, 1920, 1080)[1]
        y = 860 if bar_y < 540 else 60
        self.skin = _scaled(
            '<screen name="SimplySportsBarMover" position="360,%d" size="1200,160" flags="wfNoBorder" backgroundColor="#0C111827">'
            '<eLabel position="0,0" size="1200,4" backgroundColor="#00F2B530" zPosition="1" />'
            '<widget name="ssb_help" position="20,10" size="1160,104" font="Regular;24" foregroundColor="#00FFFFFF" '
            'backgroundColor="#0C111827" transparent="1" halign="left" valign="top" />'
            '<widget name="ssb_info" position="20,116" size="1160,36" font="Regular;24" foregroundColor="#00F2B530" '
            'backgroundColor="#0C111827" transparent="1" halign="left" valign="center" /></screen>' % y)
        self.skinName = "SimplySportsBarMover"
        self.keep = dict((n, getattr(cfg, n).value) for n in ("position", "pos_x", "pos_y", "width", "height"))
        self.step = 10
        self["ssb_help"] = Label(C.native(u"%s    %s    %s\n%s    %s" % (
            C._("Arrows: move"), C._("RED / GREEN: narrower / wider"), C._("YELLOW / BLUE: shorter / taller"),
            C._("1 / 2 / 3: step size"), C._("OK: save   EXIT: cancel"))))
        self["ssb_info"] = Label("")
        self["actions"] = ActionMap(["DirectionActions", "ColorActions", "OkCancelActions", "NumberActions"], {
            "up": lambda: self._move(0, -1), "down": lambda: self._move(0, 1),
            "left": lambda: self._move(-1, 0), "right": lambda: self._move(1, 0),
            "red": lambda: self._size(cfg.width, -1), "green": lambda: self._size(cfg.width, 1),
            "yellow": lambda: self._size(cfg.height, -1), "blue": lambda: self._size(cfg.height, 1),
            "1": lambda: self._step(2), "2": lambda: self._step(10), "3": lambda: self._step(40),
            "ok": self._ok, "cancel": self._cancel,
        }, -2)
        x, y0 = LAY.design_pos(o, 1920, 1080)
        cfg.pos_x.value, cfg.pos_y.value = x, y0
        cfg.position.value = "custom"
        self.onLayoutFinish.append(self._ready)
        self.onClose.append(lambda: self.ctrl.clear_preview(self))

    def _ready(self):
        self.ctrl.set_preview(self)
        self.ctrl.apply_options()
        self._info()

    def _info(self):
        self["ssb_info"].setText(C.native(u"%s    %s    X %d  Y %d" % (
            C._("Step: %d px") % self.step, C._("%d x %d px") % (int(cfg.width.value), int(cfg.height.value)),
            cfg.pos_x.value, cfg.pos_y.value)))

    def _step(self, s):
        self.step = s
        self._info()

    def _move(self, dx, dy):
        w, h = LAY.bar_size(C.options())
        cfg.pos_x.value = max(0, min(1920 - w, cfg.pos_x.value + dx * self.step))
        cfg.pos_y.value = max(0, min(1080 - h, cfg.pos_y.value + dy * self.step))
        self.ctrl.move_bar()
        self._info()

    def _size(self, el, d):
        choices = None
        try:
            choices = list(el.choices.__list__())
        except Exception:
            try:
                choices = [x[0] if isinstance(x, tuple) else x for x in el.choices.choices]
            except Exception:
                choices = None
        if not choices:
            return
        i = choices.index(el.value) if el.value in choices else 0
        i = max(0, min(len(choices) - 1, i + d * max(1, self.step // 10)))
        el.value = choices[i]
        w, h = LAY.bar_size(C.options())
        cfg.pos_x.value = max(0, min(1920 - w, cfg.pos_x.value))
        cfg.pos_y.value = max(0, min(1080 - h, cfg.pos_y.value))
        self.ctrl.rebuild_timer.start(250, True)
        self.ctrl.opts = C.options()
        self._info()

    def _ok(self):
        if self.standalone:
            for n in self.keep:
                getattr(cfg, n).save()
            configfile.save()
        self.ctrl.clear_preview(self)
        self.ctrl.apply_options()
        self.close(True)

    def _cancel(self):
        for n, v in self.keep.items():
            getattr(cfg, n).value = v
        self.ctrl.clear_preview(self)
        self.ctrl.apply_options()
        self.close(False)


class SSBLeagues(Screen):
    """Pick the bar's own leagues (OK toggles, GREEN saves)."""

    def __init__(self, session, ctrl):
        Screen.__init__(self, session)
        self.ctrl = ctrl
        W, H = 900, 940
        self.skin = _scaled(
            '<screen name="SimplySportsBarLeagues" position="%d,70" size="%d,%d" flags="wfNoBorder" backgroundColor="#0C111827">'
            '<eLabel position="0,0" size="%d,6" backgroundColor="#0000FF85" zPosition="1" />'
            '<widget name="ssb_title" position="20,14" size="%d,50" font="Regular;32" foregroundColor="#0000FF85" '
            'backgroundColor="#0C111827" transparent="1" halign="left" valign="center" />'
            '<widget name="ssb_list" position="20,74" size="%d,780" itemHeight="44" font="Regular;27" '
            'scrollbarMode="showOnDemand" backgroundColor="#0C111827" transparent="1" />'
            '%s</screen>' % (_panel_x(ctrl, W), W, H, W, W - 40, W - 40, _buttons(886, 3, 285)))
        self.skinName = "SimplySportsBarLeagues"
        self.cat = DATA.bar_catalog()
        current = [s for s in cfg.leagues.value.split(",") if s]
        if cfg.league_source.value == "simplysports":
            current = DATA.simplysports_slugs() or current
        self.sel = [s for s in current if any(s == e[2] for e in self.cat)]
        first = [e for s in self.sel for e in self.cat if e[2] == s]
        rest = [e for e in self.cat if e[2] not in self.sel]
        self.entries = first + rest
        self["ssb_title"] = Label("")
        self["ssb_list"] = MenuList([])
        self["ssb_red"] = Label(T("Cancel"))
        self["ssb_green"] = Label(T("Save"))
        self["ssb_yellow"] = Label(T("Use SimplySports"))
        self["actions"] = ActionMap(["OkCancelActions", "ColorActions"], {
            "ok": self._toggle, "cancel": self._cancel, "red": self._cancel, "green": self._save,
            "yellow": self._use_ss,
        }, -2)
        self._fill()

    def _fill(self, keep=None):
        rows = []
        for name, _url, slug in self.entries:
            label = TXT.league_name(name, C.LANG)
            rows.append(C.native(u"%s  %s" % (u"[x]" if slug in self.sel else u"[  ]", label)))
        self["ssb_list"].setList(rows)
        if keep is not None:
            try:
                self["ssb_list"].moveToIndex(keep)
            except Exception:
                pass
        self["ssb_title"].setText(C.native(u"%s  (%s)   %s" % (C._("Choose leagues"), C._("%d selected") % len(self.sel),
                                                          C._("OK: select or clear"))))

    def _toggle(self):
        i = self["ssb_list"].getSelectedIndex()
        if i is None or i >= len(self.entries):
            return
        slug = self.entries[i][2]
        if slug in self.sel:
            self.sel.remove(slug)
        else:
            self.sel.append(slug)
        self._fill(i)

    def _save(self):
        cfg.leagues.value = C.native(u",".join(self.sel))
        cfg.league_source.value = "own"
        cfg.leagues.save()
        cfg.league_source.save()
        configfile.save()
        self.ctrl.apply_options(rebuild=False)
        self.close(True)

    def _use_ss(self):
        cfg.league_source.value = "simplysports"
        cfg.league_source.save()
        configfile.save()
        self.ctrl.apply_options(rebuild=False)
        self.close(True)

    def _cancel(self):
        self.close(False)


# ---------------------------------------------------------------------------
# entry points
# ---------------------------------------------------------------------------
def start_bar(session, manual=False):
    global CTRL
    if CTRL is not None and CTRL.running:
        if manual:
            CTRL.open_menu()
        return CTRL
    CTRL = Controller(session)
    CTRL.start(manual)
    return CTRL


def main(session, **kwargs):
    try:
        start_bar(session, manual=True)
    except Exception as e:
        log("start failed: %s" % e)
        try:
            session.open(MessageBox, "SimplySportsBar: %s" % e, MessageBox.TYPE_ERROR, timeout=8)
        except Exception:
            pass


def _autostart_fire():
    session = _AUTOSTART.get("session")
    if session is not None and cfg.autostart.value and CTRL is None:
        try:
            start_bar(session, manual=False)
        except Exception as e:
            log("autostart failed: %s" % e)


def sessionstart(reason, session=None, **kwargs):
    if reason != 0 or session is None:
        return
    _AUTOSTART["session"] = session
    try:
        dw, dh = desktop_size()
        info = graphics_info()
        log("screen %dx%d, %s" % (dw, dh, "DreamOS, enigma2 %s" % DREAM.version() if DREAM is not None else
                                  "GLES renderer (hardware accelerated)" if info.get("hardware_accelerated")
                                  else "framebuffer renderer"))
    except Exception:
        pass
    if cfg.autostart.value:
        t = make_timer(_autostart_fire)
        _AUTOSTART["timer"] = t
        t.start(20000, True)


def Plugins(**kwargs):
    desc = "Live scores bar over TV, with goal animations  -  by reali22"
    return [
        PluginDescriptor(name="SimplySportsBar", description=desc, where=PluginDescriptor.WHERE_PLUGINMENU,
                         icon=plugin_icon(), fnc=main),
        PluginDescriptor(name="SimplySportsBar", description=desc, where=PluginDescriptor.WHERE_EXTENSIONSMENU,
                         fnc=main),
        PluginDescriptor(where=PluginDescriptor.WHERE_SESSIONSTART, fnc=sessionstart),
    ]
