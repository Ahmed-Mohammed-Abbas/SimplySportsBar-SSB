# -*- coding: utf-8 -*-
"""SimplySportsBar on DreamOS: Dreambox One, Two, DM900, DM920 and similar (by reali22).

plugin.py is ONE file for every receiver, written for the Enigma2 of OpenATV / OpenPLi /
OpenViX. Dreambox's own system (Python 2.7, enigma2 4.x and 5.0) behaves differently in a
few places. This file gives the names plugin.py uses the behaviour it expects:

  1. timers      a signal is connected, not appended to; a fault is logged, it never ends the GUI
  2. screens     a picture that is missing is left out (DreamOS ends the GUI for it); the
                 display on the front gets the screen's title; short messages are DreamOS's
                 own notes (toasts), which leave the remote alone
  3. pictures    no cross-fade between two animation frames
  4. lists       font and row height belong to the bar's own lists (on DreamOS the plain lists
                 of the whole GUI share one font), with values, headings and CH+ / CH- by section
  5. keys        a held arrow key repeats; a key the bar does not use is passed on silently
  6. Arabic      enigma2 5.0 (the "AIO" image of the One and Two) neither joins the letters nor
                 writes them from right to left; there the bar does both (as SimplySports 7.8)

plugin.py loads it only on Python 2, and importing it fails on any other image, so nothing
here is ever used on OpenATV, OpenPLi or OpenViX."""
from __future__ import absolute_import, division, print_function

import os
import re
import traceback
import _strptime                # noqa: F401  (Python 2.7: the first strptime() must not happen in two threads at once)

import enigma as _e

if not hasattr(_e.eTimer().timeout, "connect"):      # Python 2.7, but not DreamOS: an older OpenATV / OpenPLi
    raise ImportError("not DreamOS")

from Components.ActionMap import ActionMap as _ActionMap
from Components.ConfigList import ConfigList as _ConfigList, ConfigListScreen as _ConfigListScreen
from Components.Label import Label as _Label
from Components.MenuList import MenuList as _MenuList
from Components.Pixmap import Pixmap as _Pixmap
from Components.config import ConfigNothing
from Screens.MessageBox import MessageBox as _MessageBox
from Screens.Screen import Screen as _Screen
from Tools.LoadPixmap import LoadPixmap as _LoadPixmap


def u8(text):
    """Text for enigma2: DreamOS takes UTF-8 byte strings only."""
    return text.encode("utf-8") if isinstance(text, unicode) else text              # noqa: F821


def uni(text):
    return text.decode("utf-8", "replace") if isinstance(text, str) else text


def version():
    try:
        return _e.getEnigmaVersionString()
    except Exception:
        return "?"


def _oops(where):
    """An error in the bar must not take the GUI with it: DreamOS ends it for any error in a callback."""
    print("[SimplySportsBar] %s:" % (where,))
    traceback.print_exc()


def _guard(fn, where="callback"):
    if fn is None:
        return None

    def call(*args, **kw):
        try:
            return fn(*args, **kw)
        except Exception:
            _oops(where)
    return call


# ---------------------------------------------------------------------------
# timers
# ---------------------------------------------------------------------------
class _Calls(list):
    """timer.callback.append(function) on top of DreamOS's timer.timeout.connect(function)."""

    def attach(self, signal):
        self._signal = signal                        # both must live as long as this list
        self._link = signal.connect(self._fire)
        return self

    def _fire(self, *args):
        for fn in self[:]:
            try:
                fn(*args)
            except Exception:
                _oops("timer")


class eTimer(_e.eTimer):
    def __init__(self):
        _e.eTimer.__init__(self)
        self.callback = _Calls().attach(self.timeout)

    def start(self, msec, single=False):
        return _e.eTimer.start(self, int(msec), bool(single))


# ---------------------------------------------------------------------------
# Arabic on enigma2 5.0: its text engine puts the letters where they come, not joined and from
# left to right. Older versions of DreamOS, and images whose engine was repaired, get the text
# as it is (see _needs). Joining and ordering as in SimplySports 7.8.
# ---------------------------------------------------------------------------
_TYPED = re.compile(u"[\u05d0-\u05f2\u0621-\u064a\u066e-\u06d5\u06fa-\u06ff\u0750-\u077f]")     # letters as they are typed
_DONE = re.compile(u"[\ufb50-\ufbff\ufe70-\ufefc]")                  # joined letters: somebody was here before
_UNIT = re.compile(u"(?:[\ud800-\udbff][\udc00-\udfff]|.)[\u0300-\u036f\u200d\ufe0e\ufe0f\u20e3]*", re.S)
_MARKS = re.compile(u"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06dc\u06df-\u06e8\u06ea-\u06ed]")
_CODES = re.compile(u"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
_MIRROR = dict(zip(u"()[]{}<>\xab\xbb\u2039\u203a\u2264\u2265", u")(][}{><\xbb\xab\u203a\u2039\u2265\u2264"))


def _letter_forms():
    """letter -> its forms: alone, at the end[, at the start, in the middle]"""
    forms, at = {}, 0xFE80
    for first, counts in ((0x621, "12222424244444222244444444"), (0x641, "4444444224")):
        for i, n in enumerate(counts):
            forms[unichr(first + i)] = u"".join([unichr(at + k) for k in range(int(n))])                     # noqa: F821
            at += int(n)
    forms[u"\u0621"] = u"\u0621"
    for code, at, n in ((0x671, 0xFB50, 2), (0x67E, 0xFB56, 4), (0x686, 0xFB7A, 4), (0x698, 0xFB8A, 2), (0x6A4, 0xFB6A, 4),
                        (0x6A9, 0xFB8E, 4), (0x6AF, 0xFB92, 4), (0x6BE, 0xFBAA, 4), (0x6C1, 0xFBA6, 4), (0x6CC, 0xFBFC, 4),
                        (0x6D2, 0xFBAE, 2)):
        forms[unichr(code)] = u"".join([unichr(at + k) for k in range(n)])                                   # noqa: F821
    return forms


_FORMS = _letter_forms()
_LAM_ALEF = {u"\u0622": 0xFEF5, u"\u0623": 0xFEF7, u"\u0625": 0xFEF9, u"\u0627": 0xFEFB}


def _join(text):
    """Arabic letters in the form their neighbours ask for; vowel marks are left out."""
    text = _MARKS.sub(u"", text)
    out, i, n = [], 0, len(text)
    held = False                                     # the letter before reaches out to this one
    while i < n:
        c = text[i]
        after = text[i + 1:i + 2]
        forms = _FORMS.get(c)
        if forms is None:
            out.append(c)
            held = c in u"\u0640\u200d"
        elif c == u"\u0644" and after in _LAM_ALEF:
            out.append(unichr(_LAM_ALEF[after] + (1 if held else 0)))                                        # noqa: F821
            held = False
            i += 1
        else:
            reach = len(forms) == 4 and (len(_FORMS.get(after, u"")) > 1 or (after != u"" and after in u"\u0640\u200d"))
            held = held and len(forms) > 1
            out.append(forms[(3 if held else 2) if reach else (1 if held else 0)])
            held = reach
        i += 1
    return u"".join(out)


def _levels(units):
    """Unicode's bidirectional algorithm (UAX 9) for a paragraph without embedding codes; its first letter gives the
    direction. Returns (direction: 1 = right to left, kinds of the characters, their levels)."""
    import unicodedata
    kind = [u"ON" if len(u) > 1 and u[0] >= u"\ud800" and u[0] < u"\udc00" else unicodedata.bidirectional(u[0]) or u"ON"
            for u in units]
    n = len(units)
    base = 0
    for t in kind:
        if t in ("L", "R", "AL"):
            base = 0 if t == "L" else 1
            break
    edge = "R" if base else "L"
    was = kind[:]
    strong = before = edge
    for i in range(n):                               # W1-W3
        t = kind[i]
        if t == "NSM":
            t = before
        if t in ("L", "R", "AL"):
            strong = t
        elif t == "EN" and strong == "AL":
            t = "AN"
        before = t
        kind[i] = "R" if t == "AL" else t
    for i in range(1, n - 1):                        # W4
        a, t, b = kind[i - 1:i + 2]
        if a == b and ((t in ("ES", "CS") and a == "EN") or (t == "CS" and a == "AN")):
            kind[i] = a

    def runs(names):
        i = 0
        while i < n:
            j = i
            while j < n and kind[j] in names:
                j += 1
            if j > i:
                yield i, j
            i = j + 1
    for i, j in list(runs(("ET",))):                 # W5
        if (i and kind[i - 1] == "EN") or (j < n and kind[j] == "EN"):
            kind[i:j] = ["EN"] * (j - i)
    strong = edge
    for i in range(n):                               # W6, W7
        if kind[i] in ("L", "R"):
            strong = kind[i]
        elif kind[i] == "EN":
            if strong == "L":
                kind[i] = "L"
        elif kind[i] != "AN":
            kind[i] = "ON"
    opened, pairs = [], []                           # N0: brackets go with what they enclose
    for i in range(n):
        if kind[i] == "ON" and units[i] in u"([{":
            opened.append(i)
        elif kind[i] == "ON" and units[i] in u")]}":
            for k in range(len(opened) - 1, -1, -1):
                if units[opened[k]] == _MIRROR[units[i]]:
                    pairs.append((opened[k], i))
                    del opened[k:]
                    break
    for i, j in sorted(pairs):
        inside = set(["L" if t == "L" else "R" for t in kind[i + 1:j] if t != "ON"])
        if inside:
            side = edge
            if edge not in inside:
                k = i - 1
                while k >= 0 and kind[k] == "ON":
                    k -= 1
                if k >= 0 and (kind[k] == "L") != (edge == "L"):
                    side = "R" if edge == "L" else "L"
            kind[i] = kind[j] = side
    for i, j in list(runs(("ON",))):                 # N1, N2
        a = edge if i == 0 else ("L" if kind[i - 1] == "L" else "R")
        b = edge if j == n else ("L" if kind[j] == "L" else "R")
        kind[i:j] = [a if a == b else edge] * (j - i)
    if base:                                         # I1, I2
        level = [1 if t == "R" else 2 for t in kind]
    else:
        level = [{"L": 0, "R": 1}.get(t, 2) for t in kind]
    return base, was, level


def _turn(units, was, level, base):
    """One line in the order its letters stand on the screen."""
    n = i = len(units)
    level = level[:]
    while i and was[i - 1] in ("WS", "S", "B", "BN"):                # L1
        i -= 1
        level[i] = base
    units = [_MIRROR.get(u, u) if v & 1 else u for u, v in zip(units, level)]
    for v in range(max(level or [0]), 0, -1):                        # L2
        i = 0
        while i < n:
            j = i
            while j < n and level[j] >= v:
                j += 1
            if j > i:
                units[i:j] = units[i:j][::-1]
                level[i:j] = level[i:j][::-1]
            i = j + 1
    return _CODES.sub(u"", u"".join(units))


def _order(text):
    units = _UNIT.findall(text)
    base, was, level = _levels(units)
    return _turn(units, was, level, base)


def _broken_lines(text, fits):
    """The lines of a text: broken in reading order at the spaces, then turned. fits(line) measures."""
    lines = []
    for part in text.split(u"\n"):
        units = _UNIT.findall(_join(part))
        base, was, level = _levels(units)

        def line(a, b):
            return _turn(units[a:b], was[a:b], level[a:b], base)
        ends = [i for i, u in enumerate(units) if u == u" "] + [len(units)]
        start = 0
        while ends:
            low, high = 0, len(ends) - 1             # the last end that fits
            if not fits(line(start, ends[high])):
                high = max(0, high - 1)
                while low < high:
                    mid = (low + high + 1) // 2
                    if fits(line(start, ends[mid])):
                        low = mid
                    else:
                        high = mid - 1
            else:
                low = high
            lines.append(line(start, ends[low]))
            start = ends[low] + 1
            del ends[:low + 1]
    return u"\n".join(lines)


def _rtl(text):
    return _TYPED.search(text) is not None and _DONE.search(text) is None


_seen = {}


def _visual(text):
    """Text (unicode) as an engine without Arabic has to get it."""
    out = _seen.get(text)
    if out is None:
        out = u"\n".join([_order(_join(line)) for line in text.split(u"\n")])
        if len(_seen) > 1500:
            _seen.clear()
        _seen[text] = out
    return out


_raw = getattr(_e, "_enigma", None)


def _own(cls, name):
    """enigma2's own function, without anything a text fixer of another plugin put in between."""
    return getattr(_raw, "%s_%s" % (cls.__name__, name), None) or getattr(cls, name)


_put_text = _own(_e.eLabel, "setText")
_broken = []                                         # [True / False] once measured


def _needs():
    """True if Arabic has to be joined and ordered here: eight joined letters are much narrower than eight single ones."""
    if not _broken:
        _broken.append(False)
        try:
            window = _e.eWindow(_e.getDesktop(0), 0)                 # never shown
            label = _e.eLabel(window)
            label.setFont(_e.gFont("Regular", 40))
            label.setNoWrap(1)
            width = []
            for n in (1, 8):
                _put_text(label, u8(u"\u064a" * n))
                width.append(label.calculateSize().width())
            _broken[0] = width[0] > 3 and width[1] > 5.5 * width[0]
            label = None                                             # before its window, as in every screen
            print("[SimplySportsBar] Arabic is joined by %s (%d, %d)" % ("the bar" if _broken[0] else "enigma2",
                                                                         width[0], width[1]))
        except Exception as err:
            print("[SimplySportsBar] Arabic test: %s" % err)
    return _broken[0]


def drawn(text):
    """Text for a widget or list row, as a UTF-8 byte string in the order the text engine needs."""
    if text and _broken != [False]:
        text = uni(text)
        if _rtl(text) and _needs():
            text = _visual(text)
    return u8(text)


_widths = {}


def fits(text, width, px, family="Regular"):
    """Is there room for a team name? Measured with the real font: elsewhere the bar goes by an
    estimate, but the usual font of DreamOS's skins is a wide one and the last letter was cut."""
    from .ssb_layout import text_width
    guess = text_width(text, px)
    if guess < 0.75 * width or guess > 1.5 * width:
        return guess < width                                         # no doubt about it
    key = (family, px, text)
    if key not in _widths:
        try:
            if len(_widths) > 600:
                _widths.clear()
            window = _e.eWindow(_e.getDesktop(0), 0)                 # never shown
            label = _e.eLabel(window)
            label.setFont(_e.gFont(family, px))
            label.setNoWrap(1)
            _put_text(label, drawn(text))
            _widths[key] = label.calculateSize().width() + 1
            label = None                                             # before its window
        except Exception as err:
            print("[SimplySportsBar] text width: %s" % err)
            _widths[key] = guess
    room = width * 1.08 if len(text) < 5 else width                  # "MUN" is better than "M..."
    return _widths[key] <= room


# ---------------------------------------------------------------------------
# widgets
# ---------------------------------------------------------------------------
class eLabel(_e.eLabel):
    _ssb_text = None                                 # Arabic that is broken into lines here
    _ssb_one = False                                 # one line only

    def setText(self, text):
        if self._ssb_text is not None:
            self._ssb_text = None
            _e.eLabel.setNoWrap(self, 1 if self._ssb_one else 0)
        if text and _broken != [False]:
            text = uni(text)
            if _rtl(text) and _needs():
                self._ssb_text = text
                return self._ssb_lay()
        return _put_text(self, u8(text or ""))

    def _ssb_lay(self):
        """Lines are broken in reading order and then turned: enigma2 would start with the end of the text."""
        room = self.size().width()
        _e.eLabel.setNoWrap(self, 1)
        if self._ssb_one or room < 20:
            return _put_text(self, u8(_visual(self._ssb_text)))

        def fits(line):
            _put_text(self, u8(line))
            return self.calculateSize().width() <= room
        return _put_text(self, u8(_broken_lines(self._ssb_text, fits)))

    def setNoWrap(self, one):
        self._ssb_one = bool(one)
        if self._ssb_text is None:
            return _e.eLabel.setNoWrap(self, one)
        self._ssb_lay()

    def setFont(self, font):
        out = _e.eLabel.setFont(self, font)
        if self._ssb_text is not None and not self._ssb_one:
            self._ssb_lay()
        return out

    def resize(self, size):
        out = _e.eLabel.resize(self, size)
        if self._ssb_text is not None and not self._ssb_one:
            self._ssb_lay()
        return out


def _no_fade(instance):
    """DreamOS can cross-fade every new text and picture; the bar's own frames must not."""
    try:
        instance.setDefaultAnimationEnabled(False)
    except Exception:
        pass


class Label(_Label):
    GUI_WIDGET = eLabel

    def postWidgetCreate(self, instance):
        _Label.postWidgetCreate(self, instance)
        _no_fade(instance)


class Pixmap(_Pixmap):
    def postWidgetCreate(self, instance):
        _Pixmap.postWidgetCreate(self, instance)
        _no_fade(instance)


def LoadPixmap(path=None, desktop=None, cached=False, **more):
    """Logos are loaded as they are: their widgets scale them (scale="1" in the bar's skin)."""
    path = u8(path)
    if not path or not os.path.isfile(path):
        return None
    return _LoadPixmap(path, desktop, cached)


# ---------------------------------------------------------------------------
# lists
# ---------------------------------------------------------------------------
_MC = _e.eListboxPythonMultiContent
_LEFT = _e.RT_HALIGN_LEFT | _e.RT_VALIGN_CENTER
_RIGHT = _e.RT_HALIGN_RIGHT | _e.RT_VALIGN_CENTER
# the bar's panels are dark whatever the skin is: white rows, a blue bar for the selected one
_COLOURS = (("foregroundColor", "#00FFFFFF"), ("foregroundColorSelected", "#00FFFFFF"),
            ("backgroundColorSelected", "#001E4FA3"))
_HEADING = 0xAEAEB2


class _OwnList(object):
    """A list with the font and the row height of the bar's own skin. The rows are drawn from
    cells: the plain lists of DreamOS have one font and one height for the whole GUI."""

    def _ssb_content(self):
        rows = _MC()
        rows.setFont(0, _e.gFont("Regular", 26))
        rows.setFont(1, _e.gFont("Regular", 21))
        rows.setItemHeight(46)
        _own(_MC, "setBuildFunc")(rows, self._ssb_row)
        return rows

    def _ssb_skin(self):
        """Take font and itemHeight out of the skin attributes: DreamOS's list has no setFont()."""
        keep = []
        for name, value in self.skinAttributes or ():
            if name == "font":
                family, _sep, size = value.partition(";")
                self._ssb_font = (family, int(size))
            elif name == "itemHeight":
                self._ssb_height = int(value)
            elif name not in [n for n, _v in _COLOURS]:
                keep.append((name, value))
        family, size = getattr(self, "_ssb_font", ("Regular", 26))
        self.l.setFont(0, _e.gFont(family, size))
        self.l.setFont(1, _e.gFont(family, max(10, int(size * 0.80))))
        self.l.setItemHeight(getattr(self, "_ssb_height", 46))
        self.skinAttributes = keep + list(_COLOURS)

    def _ssb_row(self, *entry):
        try:
            size = self.l.getItemSize()
            return [None] + self._ssb_cells(entry, size.width(), size.height())
        except Exception:
            _oops("list row")
            return [None]


_LEAD = re.compile(u"^(\\d+|\\[x\\]|\\[  \\])\\s+(.*)$", re.S)               # "1   Simple settings", "[x]  La Liga"


class MenuList(_OwnList, _MenuList):
    def __init__(self, list, enableWrapAround=False):
        _MenuList.__init__(self, [], enableWrapAround, self._ssb_content)
        self.setList(list)

    def setList(self, list):
        self.list = list
        _own(_MC, "setList")(self.l, [(u8(text),) for text in list])

    def getCurrent(self):
        row = self.l.getCurrentSelection()
        return row[0] if row else None

    def applySkin(self, desktop, parent):
        self._ssb_skin()
        return _MenuList.applySkin(self, desktop, parent)

    def _ssb_cells(self, entry, w, h):
        """The number or the tick of a row stands in a column of its own, so that all texts begin
        at the same place (in Arabic too)."""
        pad = max(4, h // 4)
        text = uni(entry[0])
        m = _LEAD.match(text)
        if m is None:
            return [(_MC.TYPE_TEXT, pad, 0, w - 2 * pad, h, 0, _LEFT, drawn(text))]
        col = h if len(m.group(1)) < 3 else int(h * 1.2)
        return [(_MC.TYPE_TEXT, pad, 0, col, h, 0, _LEFT, u8(m.group(1))),
                (_MC.TYPE_TEXT, pad + col, 0, w - 2 * pad - col, h, 0, _LEFT, drawn(m.group(2)))]


def _is_heading(row):
    return len(row) > 1 and isinstance(row[1], ConfigNothing) and u8(row[0]).startswith("\xe2\x80\x94")


class ConfigList(_OwnList, _ConfigList):
    """Settings: the name on the left, the value on the right; headings are passed over."""

    def __init__(self, list, session=None):
        _ConfigList.__init__(self, [], session)
        self.l = self._ssb_content()
        self.l.setSelectableFunc(self._ssb_selectable)
        self.setList(list)

    def setList(self, list):
        _ConfigList.setList(self, list)
        # CH+ and CH- jump from heading to heading (DreamOS: "previousSection", "nextSection")
        self._headers = [i for i, row in enumerate(list or ()) if len(row) < 2 or _is_heading(row)]

    list = property(_ConfigList.getList, setList)

    def applySkin(self, desktop, parent):
        self._ssb_skin()
        return _ConfigList.applySkin(self, desktop, parent)

    def _ssb_selectable(self, *entry):
        return not _is_heading(entry)

    def _ssb_cells(self, entry, w, h):
        pad = max(4, h // 4)
        label = u8(entry[0])
        if _is_heading(entry):
            text = uni(label).strip(u"\u2014 ")
            return [(_MC.TYPE_TEXT, pad, 0, w - 2 * pad, h, 1, _LEFT, drawn(text), _HEADING, _HEADING)]
        value = ""
        if len(entry) > 1 and not isinstance(entry[1], ConfigNothing):
            value = u8(entry[1].getText())
        cells = []
        vw = 0
        if value:
            vw = min(int(w * 0.62), int(self._ssb_width(value)) + pad)
            cells.append((_MC.TYPE_TEXT, w - pad - vw, 0, vw, h, 0, _RIGHT, drawn(value)))
        cells.append((_MC.TYPE_TEXT, pad, 0, w - 3 * pad - vw if vw else w - 2 * pad, h, 0, _LEFT, drawn(label)))
        return cells

    def _ssb_width(self, text):
        """About as wide as the text will be (a little more, so that it is never cut)."""
        from .ssb_layout import text_width
        _family, size = getattr(self, "_ssb_font", ("Regular", 26))
        return text_width(uni(text), size) * 1.12 + 6


class ConfigListScreen(_ConfigListScreen):
    def __init__(self, list, session=None, on_change=None):
        _ConfigListScreen.__init__(self, [], session, on_change)
        self["config"] = ConfigList(list, session)
        self["config"].onSelectionChanged.append(self.handleInputHelpers)

    def handleInputHelpers(self):
        # TEXT would open the on-screen keyboard for a setting that is not a text
        self["VirtualKB"].setEnabled(False)


# ---------------------------------------------------------------------------
# keys
# ---------------------------------------------------------------------------
class ActionMap(_ActionMap):
    def action(self, context, action):
        """DreamOS calls a held key "downRepeated" (elsewhere "down" comes again) and a released one "downUp"."""
        if action not in self.actions and action.endswith("Repeated"):
            action = action[:-8]
        if action not in self.actions:
            return 0
        try:
            return _ActionMap.action(self, context, action)
        except Exception:
            _oops("key %s" % action)
            return 0


# ---------------------------------------------------------------------------
# screens
# ---------------------------------------------------------------------------
def _parse_skin(xml):
    """The screen's own skin -> XML element, without pictures that do not exist (e.g. /tmp is full)."""
    from xml.etree import cElementTree
    root = cElementTree.fromstring(u8(xml))
    for el in root.getiterator():
        picture = el.attrib.get("pixmap")
        if picture is not None and not os.path.isfile(picture):
            del el.attrib["pixmap"]
    return root


def _close_soon(screen):
    """A screen that cannot be used closes itself as soon as it has the keys."""
    timer = eTimer()
    timer.callback.append(lambda: screen.execing and screen.close(None))
    screen._ssb_timer = timer
    screen.onShown.append(lambda: timer.start(20, True))


class _Nothing(_Screen):
    """In the place of a screen that could not be created. session.open() must get a screen: enigma2 4.3
    has taken the keys from the one before by then, and would leave the receiver without any."""

    skin = '<screen position="0,0" size="1,1" flags="wfNoBorder" backgroundColor="#ff000000"></screen>'

    def __init__(self, session):
        _Screen.__init__(self, session)
        self.skinName = "SimplySportsBarNothing"
        _close_soon(self)


class _Safe(type):
    """DreamOS ends the GUI when a screen cannot be created: log the error and put _Nothing there."""

    def __call__(cls, *args, **kw):
        try:
            return type.__call__(cls, *args, **kw)
        except Exception:
            _oops("screen %s" % cls.__name__)
            return _Nothing(args[0])


class _Callback(object):
    """What a screen calls when it is closed (session.openWithCallback), guarded."""

    def _ssb_del(self):
        self.__dict__.pop("_ssb_callback", None)

    callback = property(lambda self: self.__dict__.get("_ssb_callback"),
                        lambda self, fn: self.__dict__.__setitem__("_ssb_callback", _guard(fn)), _ssb_del)


class Screen(_Callback, _Screen):
    __metaclass__ = _Safe

    def _ssb_get_skin(self):
        d = self.__dict__
        if d.get("_ssb_parsed") is None:
            xml = getattr(self, "skin", None)
            if not xml:
                raise AttributeError("parsedSkin")
            d["_ssb_parsed"] = _parse_skin(xml)
        return d["_ssb_parsed"]

    parsedSkin = property(_ssb_get_skin, lambda self, v: self.__dict__.__setitem__("_ssb_parsed", v))

    def applySkin(self):
        if not self.getTitle():                      # shown on the display at the front
            self.setTitle(drawn(self["ssb_title"].getText() if "ssb_title" in self else "SimplySportsBar"))
        try:
            return _Screen.applySkin(self)
        except Exception:
            if self.session.in_exec or self.session.current_dialog is None:
                raise                                # nothing has changed yet: plugin.py sees the error
            _oops("skin of %s" % self.__class__.__name__)
            if self.instance is None:
                self.instance = _e.eWindow(self.desktop, 0)
            for name in list(self.keys()):           # parts that were not built cannot be taken down either
                if getattr(self[name], "instance", self) is None:
                    del self[name]
            _close_soon(self)                        # enigma2 4.3, see _Nothing


class MessageBox(_Callback, _MessageBox):
    def __init__(self, session, text, *args, **kw):
        _MessageBox.__init__(self, session, u8(text), *args, **kw)
        self["text"].GUI_WIDGET = eLabel
        if "Text" in self:
            self["Text"].text = drawn(text)


def popup(session, text, kind, timeout, ident, bar=None):
    """A message from the bar while TV is on: DreamOS's own short note (toast), which leaves the
    remote alone and does not cover the bar (bar: its place on the screen, x, y, w, h). In standby,
    or where there are no notes, a message box that waits for its turn."""
    from Screens import Standby
    notes = getattr(session, "toastManager", None)
    if notes is not None and not Standby.inStandby:
        try:
            note = session.instantiateDialog(_note_class(), u8(text), timeout, zPosition=9999)
            note.setShowHideAnimation("simple_fade")
            if bar is not None:
                _beside(note.instance, bar)
            notes.show(note)
            return
        except Exception:
            _oops("note")
    from Tools import Notifications
    Notifications.AddPopup(u8(text), kind, timeout, ident, screen=MessageBox)


def _beside(window, bar):
    """Move a note that covers the bar below it (above it when the bar is in the lower half)."""
    at, size, (x, y, w, h) = window.position(), window.size(), bar
    if at.x() < x + w and at.x() + size.width() > x and at.y() < y + h and at.y() + size.height() > y:
        full = _e.getDesktop(0).size().height()
        below = y + h + 12
        window.move(_e.ePoint(at.x(), below if y + h // 2 < full // 2 else max(0, y - size.height() - 12)))


def _note_class():
    from Screens.Toast import Toast

    class Note(Toast):
        def __init__(self, session, text, duration):
            Toast.__init__(self, session, text, duration)
            self.skinName = "Toast"                  # the look the receiver's skin gives to notes
            self["text"].GUI_WIDGET = eLabel
    return Note
