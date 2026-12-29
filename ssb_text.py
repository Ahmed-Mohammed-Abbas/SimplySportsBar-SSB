# -*- coding: utf-8 -*-
"""SimplySportsBar: the words shown for a match (no Enigma2 imports).

slot_texts() picks team names that fit their space, the score or kick-off
time, and the status badge (67', HT, FT, Today ...) in English or Arabic.
"""
from __future__ import absolute_import, division, print_function

import time

try:
    from . import ssb_layout as LAY
    from .ssb_layout import text_width
except (ImportError, ValueError):
    import ssb_layout as LAY
    from ssb_layout import text_width

WEEKDAYS_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
WEEKDAYS_AR = [u"الاثنين", u"الثلاثاء", u"الأربعاء", u"الخميس", u"الجمعة", u"السبت", u"الأحد"]

_NAMES = None


def _names():
    """Arabic name tables, loaded only when Arabic is used."""
    global _NAMES
    if _NAMES is None:
        try:
            from . import ssb_names as n
        except (ImportError, ValueError):
            import ssb_names as n
        _NAMES = n
    return _NAMES


def has_arabic(text):
    return any(u"؀" <= ch <= u"ۿ" for ch in (text or u""))


def league_name(name, lang):
    if lang == "ar" and name:
        try:
            return _names().league_ar(name)
        except Exception:
            pass
    return name


def team_levels(side, lang):
    """[full, medium, short] names of a team (Arabic translation for full and medium)."""
    full, med, abbr = side.get("name") or u"", side.get("med") or u"", side.get("abbr") or u""
    if lang == "ar":
        ar = u""
        try:
            for cand in (full, med):
                t = _names().team_ar(cand) if cand else u""
                if t and has_arabic(t):
                    ar = t
                    break
        except Exception:
            ar = u""
        if ar:
            full = med = ar
    med = med or full
    return [full or med, med, abbr or med]


def team_candidates(side, lang, mode):
    """Names to try, longest first, for a names mode: auto/short/medium/full."""
    full, med, abbr = team_levels(side, lang)
    if mode == "short":
        return [abbr]
    if mode == "medium":
        return [med]
    if mode == "full":
        return [full]
    out = []
    for c in (full, med, abbr):
        if c and c not in out:
            out.append(c)
    return out


FITS = LAY.fits          # does a text fit? (text, width, px); on DreamOS plugin.py puts a test with the real font here


def fit_text(candidates, width, px):
    return LAY.fit_text(candidates, width, px, FITS)


def pair_names(h, a, lang, mode, width, px):
    """Home and away names at the same length (both full, both medium or both short)."""
    if mode != "auto":
        return (fit_text(team_candidates(h, lang, mode), width, px),
                fit_text(team_candidates(a, lang, mode), width, px))
    hl, al = team_levels(h, lang), team_levels(a, lang)
    for i in range(3):
        if FITS(hl[i], width, px) and FITS(al[i], width, px):
            return hl[i], al[i]
    return fit_text([hl[2]], width, px), fit_text([al[2]], width, px)


def kickoff_text(ko, clock, lang):
    if not ko:
        return u"--:--"
    lt = time.localtime(ko)
    if clock == "12":
        h = lt.tm_hour % 12 or 12
        if lang == "ar":
            return u"%d:%02d %s" % (h, lt.tm_min, u"ص" if lt.tm_hour < 12 else u"م")
        return u"%d:%02d %s" % (h, lt.tm_min, u"AM" if lt.tm_hour < 12 else u"PM")
    return u"%02d:%02d" % (lt.tm_hour, lt.tm_min)


def countdown(m, now, lang, tr, clock="24"):
    """When an upcoming match starts: "Starts in 25 min", "Starts in 2 h 10 min", or its day and time."""
    ko = m.get("ko") or 0
    if not ko:
        return u""
    secs = ko - now
    if secs <= 60:
        return tr("Starting soon")
    mins = int(-(-secs // 60))
    if mins < 60:
        return tr("Starts in %s") % (tr("%d min") % mins)
    if mins < 24 * 60:
        h, mm = divmod(mins, 60)
        return tr("Starts in %s") % ((tr("%d h %d min") % (h, mm)) if mm else (tr("%d h") % h))
    return u"%s  %s" % (day_label(ko, now, lang, tr), kickoff_text(ko, clock, lang))


def day_label(ko, now, lang, tr):
    a = time.localtime(ko)
    b = time.localtime(now)
    da = time.mktime((a.tm_year, a.tm_mon, a.tm_mday, 12, 0, 0, 0, 0, -1))
    db = time.mktime((b.tm_year, b.tm_mon, b.tm_mday, 12, 0, 0, 0, 0, -1))
    diff = int(round((da - db) / 86400.0))
    if diff == 0:
        return tr("Today")
    if diff == 1:
        return tr("Tomorrow")
    if diff == -1:
        return tr("Yesterday")
    return (WEEKDAYS_AR if lang == "ar" else WEEKDAYS_EN)[a.tm_wday]


def badge(m, now, lang, tr, goal=False):
    """(text, state) for the status badge; state picks its colour: live/pre/post/goal."""
    if goal:
        return tr("GOAL"), "goal"
    cat, flag, det = m.get("cat"), m.get("flag"), (m.get("detail") or u"").strip()
    if flag in ("PPD", "CAN"):
        return tr(flag), "post"
    if cat == "live":
        if flag in ("HT", "SUSP"):
            return tr(flag), "live"
        if m.get("pens"):
            return tr("PENS"), "live"
        if m.get("sport") == "soccer":
            clock = det if (u"'" in det or det[:1].isdigit()) else (m.get("clock") or det)
            return clock or tr("LIVE"), "live"
        return det or m.get("clock") or tr("LIVE"), "live"
    if cat == "post":
        up = det.upper()
        if u"PEN" in up:
            return tr("PENS"), "post"
        if up.startswith(u"AET"):
            return tr("AET"), "post"
        if up.startswith(u"FT") or up.startswith(u"FINAL") or up in (u"", u"FULL TIME"):
            return (tr("FT") + (u" OT" if u"/OT" in up else u"")), "post"
        return det, "post"
    return day_label(m.get("ko") or now, now, lang, tr), "pre"


def slot_texts(m, slot, opts, lang, tr, now=None, goal=False):
    """Everything a slot shows for match m."""
    now = time.time() if now is None else now
    mode = opts.get("names", "auto")
    w, px = slot.get("name_w", 200), slot.get("name_px", 24)
    out = {"kind": m.get("kind", "team")}
    if m.get("kind") == "event":
        out["home"] = fit_text([m.get("title") or u""], w, px)
        out["away"] = fit_text([m.get("sub") or u""], w, px)
    else:
        out["home"], out["away"] = pair_names(m["h"], m["a"], lang, mode, w, px)
    show_scores = (m.get("cat") in ("live", "post") and m.get("flag") not in ("PPD", "CAN")
                   and m.get("kind") != "event" and (m["h"].get("score") != u"" or m["a"].get("score") != u""))
    out["scores"] = show_scores
    out["hs"] = m["h"].get("score") or u"0"
    out["as"] = m["a"].get("score") or u"0"
    if m.get("flag") in ("PPD", "CAN"):
        out["mid"] = u"-"
    elif m.get("kind") == "event" and m.get("cat") != "pre":
        out["mid"] = tr("LIVE") if m.get("cat") == "live" else tr("FT")
    else:
        out["mid"] = kickoff_text(m.get("ko"), opts.get("clock", "24"), lang)
    out["badge"], out["state"] = badge(m, now, lang, tr, goal)
    out["league"] = league_name(m.get("league") or u"", lang)
    if slot.get("league_w"):
        out["league"] = fit_text([out["league"]], slot["league_w"], slot.get("league_px", 18))
    bw, bpx = slot.get("badge_w"), slot.get("badge_px", 18)
    out["badge_px"] = bpx
    if bw:
        p = bpx
        while p > max(10, int(bpx * 0.7)) and text_width(out["badge"], p) > bw * 0.88:
            p -= 1
        out["badge_px"] = p
        out["badge"] = fit_text([out["badge"]], bw * 0.92, p)
    out["hred"] = int(m["h"].get("red") or 0)
    out["ared"] = int(m["a"].get("red") or 0)
    return out


# ---------------------------------------------------------------------------
# animation captions
# ---------------------------------------------------------------------------
def _join(*parts):
    return u"  ".join(p for p in parts if p)


def fx_texts(ev, m, lang, tr):
    """Captions for an animation, longest first (the animation uses the first that fits)."""
    kind = ev.get("kind")
    side = ev.get("side")
    who = (ev.get("player") or u"").strip()
    minute = (ev.get("minute") or u"").strip()
    team = u""
    if side in ("h", "a") and m and m.get(side):
        lv = team_levels(m[side], lang)
        team = lv[1] or lv[0]
    score = u""
    try:
        if m and m["h"].get("score") != "" and m["a"].get("score") != "":
            score = u"%s-%s" % (m["h"]["score"], m["a"]["score"])
    except Exception:
        score = u""

    if minute and lang == "ar":
        # "55'" would lose its mark to the right-to-left text: write "الدقيقة 55" instead
        minute = u"الدقيقة %s" % minute.replace(u"'", u"").replace(u"’", u"").strip()

    def person(base):
        out = []
        cands = [_join(base, who, minute), _join(base, who)] if who else []
        for c in cands + [_join(base, team), base]:
            if c and c not in out:
                out.append(c)
        return out
    if kind == "goal":
        base = tr("OWN GOAL!") if ev.get("og") else (tr("PENALTY GOAL!") if ev.get("pen") else tr("GOAL!"))
        return person(base)
    if kind == "red":
        return person(tr("RED CARD"))
    if kind == "var":
        return [tr("NO GOAL - VAR"), u"VAR"]
    if kind == "kickoff":
        return [tr("KICK-OFF")]
    if kind == "second":
        return [tr("SECOND HALF")]
    if kind in ("halftime", "fulltime"):
        base = tr("HALF-TIME") if kind == "halftime" else tr("FULL-TIME")
        return [_join(base, score), base] if score else [base]
    return [u""]
