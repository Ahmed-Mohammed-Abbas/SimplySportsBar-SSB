# -*- coding: utf-8 -*-
"""SimplySportsBar data engine (no Enigma2 imports, so it can be tested anywhere).

Which leagues to show, fetching ESPN scoreboards in background threads,
turning them into small match records, choosing and ordering the matches
for the bar, and spotting goals between two refreshes.
"""
from __future__ import absolute_import, division, print_function

import os
import json
import time
import zlib
import threading

try:
    from urllib.request import Request, urlopen
except ImportError:  # Python 2
    from urllib2 import Request, urlopen
import ssl

try:
    from . import ssb_leagues
    from . import ssb_timeline as TL
except (ImportError, ValueError):  # run outside the package (tests)
    import ssb_leagues
    import ssb_timeline as TL

try:
    _SSL_CTX = ssl._create_unverified_context()
except Exception:
    _SSL_CTX = None

SS_CONFIG = "/etc/enigma2/simply_sports.json"
SS_DISCOVERED = "/etc/enigma2/simply_sports_discovered.json"
EGY_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/egy.1/scoreboard"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
NO_DATES = ("/tennis/", "/mma/", "/boxing/", "/racing/", "/golf/")
GOAL_SPORTS = ("soccer", "hockey")          # scores that change rarely enough to flash
DAY = 86400


# ---------------------------------------------------------------------------
# League catalog (same order as SimplySports, so its saved indices map 1:1)
# ---------------------------------------------------------------------------
def slug_of(url):
    if url.startswith("euroleague://"):
        return "euroleague"
    if url.startswith("epl://"):
        return "soccer/epl.1"
    parts = url.split("/sports/")
    if len(parts) > 1:
        return parts[1].split("/scoreboard")[0]
    return url


def sport_of(url_or_slug):
    s = url_or_slug
    if "/sports/" in s:
        s = s.split("/sports/")[1]
    return s.split("/")[0] if "/" in s else "soccer"


_CATALOG = None


def catalog():
    """[(name, url, slug)] in SimplySports order, plus leagues it discovered."""
    global _CATALOG
    if _CATALOG is None:
        items = list(ssb_leagues.DATA_SOURCES)
        seen = set(slug_of(u) for _n, u in items)
        try:
            if os.path.exists(SS_DISCOVERED):
                with open(SS_DISCOVERED) as f:
                    for e in json.load(f) or []:
                        n, u = e.get("name", ""), e.get("url", "")
                        if n and u and slug_of(u) not in seen:
                            items.append((n, u))
                            seen.add(slug_of(u))
        except Exception:
            pass
        _CATALOG = [(n, u, slug_of(u)) for n, u in items]
    return _CATALOG


def fetch_url_for(url):
    """The ESPN scoreboard to fetch for a catalog URL, or None if the bar can't show it."""
    if url.startswith("epl://"):
        return EGY_URL          # Egyptian league: ESPN's own feed
    if not url.startswith("http"):
        return None             # EuroLeague uses its own API
    return url


def bar_catalog():
    """Catalog entries the bar can show: [(name, fetch_url, slug)]."""
    out = []
    for n, u, s in catalog():
        fu = fetch_url_for(u)
        if fu:
            out.append((n, fu, s))
    return out


# ---------------------------------------------------------------------------
# SimplySports settings (read-only)
# ---------------------------------------------------------------------------
_SS_CACHE = {"mtime": None, "data": {}}


def read_simplysports(path=None):
    path = path or SS_CONFIG
    try:
        mt = os.stat(path).st_mtime
    except OSError:
        return {}
    if _SS_CACHE["mtime"] == (path, mt):
        return _SS_CACHE["data"]
    try:
        with open(path) as f:
            data = json.load(f) or {}
    except Exception:
        data = {}
    _SS_CACHE["mtime"] = (path, mt)
    _SS_CACHE["data"] = data
    return data


def simplysports_installed(path=None):
    return bool(read_simplysports(path))


def simplysports_slugs(path=None):
    """League slugs SimplySports is showing, or None when it isn't set up."""
    d = read_simplysports(path)
    if not d:
        return None
    cat = catalog()

    def idx2slug(i):
        try:
            i = int(i)
        except Exception:
            return None
        return cat[i][2] if 0 <= i < len(cat) else None

    if d.get("is_favorite_mode"):
        s = d.get("favorite_league_slugs")
        if s is None:
            s = [idx2slug(i) for i in d.get("favorite_league_indices", [])]
        s = [x for x in s if x]
        if s:
            return s
    if d.get("is_custom_mode"):
        s = d.get("custom_league_slugs")
        if s is None:
            s = [idx2slug(i) for i in d.get("custom_indices", [])]
        return [x for x in s if x]
    s = d.get("league_slug") or idx2slug(d.get("league_index", 0))
    return [s] if s else []


def simplysports_favourites(path=None):
    """(team ids, lower-case team names) of SimplySports' favourite teams."""
    ids, names = set(), set()
    for t in read_simplysports(path).get("favorite_teams", []) or []:
        try:
            if t.get("team_id"):
                ids.add(str(t["team_id"]))
            for k in ("team_name", "short_name"):
                if t.get(k):
                    names.add(t[k].strip().lower())
        except Exception:
            pass
    return ids, names


def simplysports_language(path=None):
    return read_simplysports(path).get("plugin_language", "")


def selected_leagues(source, own_csv, path=None):
    """[(name, fetch_url, slug)] to show. source: 'simplysports' or 'own'.
    Falls back to the bar's own list when SimplySports has nothing set."""
    by_slug = {}
    for n, u, s in catalog():
        by_slug.setdefault(s, (n, u))
    slugs = None
    if source == "simplysports":
        slugs = simplysports_slugs(path)
    if not slugs:
        slugs = [s.strip() for s in (own_csv or "").split(",") if s.strip()]
    out, seen = [], set()
    for s in slugs:
        if s in seen or s not in by_slug:
            continue
        name, url = by_slug[s]
        fu = fetch_url_for(url)
        if fu:
            out.append((name, fu, s))
            seen.add(s)
    return out


# ---------------------------------------------------------------------------
# Days to ask ESPN for
# ---------------------------------------------------------------------------
def window_bounds(mode, now=None):
    """(start, end) epoch seconds of the match window."""
    now = time.time() if now is None else now
    if mode == "12h":
        return now - 12 * 3600, now + 12 * 3600
    if mode == "24h":
        return now - DAY, now + DAY
    lt = time.localtime(now)
    start = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
    nx = time.localtime(start + 26 * 3600)
    end = time.mktime((nx.tm_year, nx.tm_mon, nx.tm_mday, 0, 0, 0, 0, 0, -1))
    return start, end


def espn_days(start, end):
    """ESPN 'dates=' days (YYYYMMDD) covering [start, end). ESPN's day is not the
    viewer's local day, so the UTC and US-Eastern days are both covered."""
    days = set()
    for off in (0, -4 * 3600, -5 * 3600):
        t = start
        while t < end:
            days.add(time.strftime("%Y%m%d", time.gmtime(t + off)))
            t += 6 * 3600
        days.add(time.strftime("%Y%m%d", time.gmtime(end - 1 + off)))
    return sorted(days)


def takes_dates(url):
    return not any(k in url for k in NO_DATES)


def dated_url(url, day):
    if not day or not takes_dates(url):
        return url
    return url + ("&" if "?" in url else "?") + "dates=" + day


# ---------------------------------------------------------------------------
# HTTP in background threads
# ---------------------------------------------------------------------------
def http_get(url, timeout=12, accept="application/json, text/plain, */*"):
    req = Request(url, headers={"User-Agent": UA, "Accept": accept,
                                "Accept-Encoding": "gzip"})
    try:
        resp = urlopen(req, timeout=timeout, context=_SSL_CTX) if _SSL_CTX else urlopen(req, timeout=timeout)
    except TypeError:  # very old Python without context=
        resp = urlopen(req, timeout=timeout)
    try:
        data = resp.read()
        try:
            enc = (resp.info().get("Content-Encoding") or "").lower()
        except Exception:
            enc = ""
    finally:
        try:
            resp.close()
        except Exception:
            pass
    if "gzip" in enc or data[:2] == b"\x1f\x8b":
        data = zlib.decompress(data, 16 + zlib.MAX_WBITS)
    return data


class Fetcher(object):
    """Runs a batch of GETs on a few worker threads and hands the results
    back on the main thread through `deliver` (reactor.callFromThread)."""

    def __init__(self, deliver, getter=None):
        self.deliver = deliver
        self.getter = getter or http_get
        self.busy = False
        self.gen = 0

    def run(self, jobs, on_done, workers=3):
        """jobs: [(key, url)]. on_done(results) with key -> bytes or Exception."""
        if self.busy:
            return False
        self.busy = True
        self.gen += 1
        gen = self.gen
        pending = list(jobs)
        results = {}
        lock = threading.Lock()

        def work():
            while True:
                with lock:
                    if not pending or gen != self.gen:
                        return
                    key, url = pending.pop(0)
                try:
                    res = self.getter(url)
                except Exception as e:
                    res = e
                with lock:
                    results[key] = res

        def boss():
            n = max(1, min(workers, len(jobs)))
            ts = [threading.Thread(target=work) for _ in range(n)]
            for t in ts:
                t.daemon = True
                t.start()
            for t in ts:
                t.join()
            self.deliver(lambda: self._finish(gen, results, on_done))

        t = threading.Thread(target=boss)
        t.daemon = True
        t.start()
        return True

    def _finish(self, gen, results, on_done):
        if gen != self.gen:
            return  # cancelled meanwhile
        self.busy = False
        on_done(results)

    def cancel(self):
        self.gen += 1
        self.busy = False


# ---------------------------------------------------------------------------
# Parsing ESPN scoreboards
# ---------------------------------------------------------------------------
def utc_epoch(date_str):
    """'2026-11-24T20:00Z' (offsets allowed) -> epoch seconds; 0 if unreadable."""
    import calendar
    import re
    try:
        s = str(date_str or "").strip()
        if not s:
            return 0
        dp, tp = (s.split("T", 1) if "T" in s else (s.split(" ", 1) if " " in s else (s, "00:00")))
        y, mo, d = [int(x) for x in dp.split("-")[:3]]
        tp = tp.strip()
        off = 0
        if tp[-1:] in ("Z", "z"):
            tp = tp[:-1]
        else:
            mt = re.search(r"([+-])(\d{2}):?(\d{2})?$", tp)
            if mt and len(tp[:mt.start()].split(":")) >= 2:
                off = (int(mt.group(2)) * 3600 + int(mt.group(3) or 0) * 60) * (1 if mt.group(1) == "+" else -1)
                tp = tp[:mt.start()]
        hms = tp.split(":")
        H = int(hms[0]) if hms and hms[0] else 0
        M = int(hms[1]) if len(hms) > 1 else 0
        S = int(float(hms[2])) if len(hms) > 2 else 0
        return int(calendar.timegm((y, mo, d, H, M, S, 0, 0, 0)) - off)
    except Exception:
        return 0


def _logo_of(obj):
    if not isinstance(obj, dict):
        return ""
    if obj.get("logo"):
        return obj["logo"]
    for lg in obj.get("logos") or []:
        if isinstance(lg, dict) and lg.get("href"):
            return lg["href"]
        if isinstance(lg, str):
            return lg
    return ""


def _score_str(v):
    if isinstance(v, dict):
        v = v.get("displayValue", v.get("value"))
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return "%s" % (v,)


def _side(c, sport):
    t = c.get("team") or {}
    ath = c.get("athlete") or {}
    if t:
        name = t.get("displayName") or t.get("name") or t.get("shortDisplayName") or ""
        med = t.get("shortDisplayName") or name
        abbr = t.get("abbreviation") or med[:3].upper()
        tid = "%s" % (t.get("id") or c.get("id") or "")
        logo = _logo_of(t)
        color, alt = t.get("color") or "", t.get("alternateColor") or ""
    elif ath:
        name = ath.get("displayName") or ath.get("shortName") or ""
        med = ath.get("shortName") or name
        last = ath.get("lastName") or (med.split(" ")[-1] if med else "")
        abbr = last[:3].upper()
        tid = "%s" % (ath.get("id") or c.get("id") or "")
        logo = (ath.get("flag") or {}).get("href", "") if isinstance(ath.get("flag"), dict) else ""
        color = alt = ""
    else:
        name = med = abbr = c.get("name") or "?"
        tid, logo, color, alt = "%s" % (c.get("id") or ""), "", "", ""
    return {
        "name": name, "med": med, "abbr": abbr, "id": tid,
        "logo": logo, "logo_id": (sport + "_" + tid) if tid else "",
        "color": color, "alt": alt,
        "score": _score_str(c.get("score")), "red": 0,
        "winner": bool(c.get("winner")),
    }


def _tennis_sets(c1, c2):
    a = [x.get("value") for x in c1.get("linescores") or []]
    b = [x.get("value") for x in c2.get("linescores") or []]
    w1 = w2 = 0
    for x, y in zip(a, b):
        try:
            x, y = int(x), int(y)
        except Exception:
            continue
        if max(x, y) >= 6 and abs(x - y) >= 2 or max(x, y) == 7:
            if x > y:
                w1 += 1
            elif y > x:
                w2 += 1
    return "%d" % w1, "%d" % w2


def _status(ev, comp):
    st = comp.get("status") or ev.get("status") or {}
    ty = st.get("type") or {}
    state = ty.get("state") or "pre"
    name = ty.get("name") or ""
    desc = (ty.get("description") or "").lower()
    short = ty.get("shortDetail") or ty.get("detail") or ty.get("description") or ""
    flag = ""
    if name in ("STATUS_CANCELED", "STATUS_CANCELLED", "STATUS_ABANDONED") or \
            any(k in desc for k in ("cancel", "abandon", "forfeit")):
        flag = "CAN"
    elif name == "STATUS_POSTPONED" or "postpon" in desc:
        flag = "PPD"
    elif name in ("STATUS_SUSPENDED", "STATUS_DELAYED") or "suspend" in desc or "delay" in desc:
        flag = "SUSP"
    elif name == "STATUS_HALFTIME" or short.strip().upper() in ("HT", "HALFTIME"):
        flag = "HT"
    sd = short.lower()
    pens = state == "in" and any(k in sd for k in ("penalt", "shootout", "pens"))
    return state, short, flag, st.get("displayClock") or "", st.get("period") or 0, pens


def _category(state, flag):
    if flag in ("CAN", "PPD"):
        return "post"
    if state == "in":
        return "live"
    if state == "post":
        return "post"
    return "pre"


def _match(ev, comp, league, slug, sport, l_logo, idx):
    state, short, flag, clock, period, pens = _status(ev, comp)
    comps = comp.get("competitors") or []
    m = {
        "id": "%s" % (comp.get("id") if comp is not ev and "groupings" in ev else ev.get("id") or comp.get("id") or ""),
        "league": league, "slug": slug, "sport": sport, "league_idx": idx,
        "l_logo": l_logo, "l_logo_id": ("league_" + slug.replace("/", "_")) if l_logo else "",
        "state": state, "cat": _category(state, flag), "flag": flag,
        "detail": short, "clock": clock, "period": period, "pens": pens,
        "ko": utc_epoch(comp.get("date") or ev.get("date")),
        "kind": "team", "title": "", "sub": "",
    }
    if len(comps) == 2:
        if sport == "tennis":
            c_h, c_a = comps[0], comps[1]
        else:
            c_h = next((c for c in comps if c.get("homeAway") == "home"), comps[0])
            c_a = next((c for c in comps if c.get("homeAway") == "away"), comps[1] if c_h is comps[0] else comps[0])
        h, a = _side(c_h, sport), _side(c_a, sport)
        if sport == "tennis":
            h["score"], a["score"] = _tennis_sets(c_h, c_a)
        goals, reds, tl = [], [], []
        tspec = TL.LEAGUES.get(slug) or TL.SPORTS.get(sport) or ("up", 2, 45.0, 15.0)
        for d in comp.get("details") or []:
            try:
                txt = ((d.get("type") or {}).get("text") or "").lower()
                tid = "%s" % ((d.get("team") or {}).get("id") or "")
                side = "h" if tid and tid == h["id"] else ("a" if tid and tid == a["id"] else "")
                ath = d.get("athletesInvolved") or []
                who = (ath[0].get("shortName") or ath[0].get("displayName") or "") if ath else ""
                clock = d.get("clock") or {}
                minute = (clock.get("displayValue") or "") if isinstance(clock, dict) else ""
                at = TL.detail_minute(minute, clock.get("value") if isinstance(clock, dict) else None,
                                      tspec[2], tspec[1], tspec[3]) if tspec[0] == "up" else None
                kind = None
                if d.get("redCard") or ("red" in txt and "card" in txt):
                    if side:
                        (h if side == "h" else a)["red"] += 1
                    reds.append((side, who, minute))
                    kind = "yellowred" if (d.get("yellowCard") or "yellow" in txt) else "red"
                elif d.get("yellowCard") or ("yellow" in txt and "card" in txt):
                    kind = "yellow"
                elif d.get("scoringPlay") or ("goal" in txt and "miss" not in txt and "saved" not in txt):
                    pen = bool(d.get("penaltyKick")) or "penalty" in txt
                    og = bool(d.get("ownGoal")) or "own goal" in txt
                    goals.append((side, who, minute, pen, og))
                    kind = "og" if og else ("pen" if pen else "goal")
                if kind and side and at is not None and not d.get("shootout"):
                    tl.append((kind, side, at))          # the match timeline
            except Exception:
                pass
        m["h"], m["a"] = h, a
        m["goals"], m["reds"], m["tl"] = goals, reds, tl
    else:
        m["kind"] = "event"
        m["title"] = ev.get("shortName") or ev.get("name") or league
        venue = comp.get("venue") or ev.get("venue") or {}
        m["sub"] = venue.get("fullName", "") if isinstance(venue, dict) else ""
        blank = {"name": "", "med": "", "abbr": "", "id": "", "logo": "", "logo_id": "",
                 "color": "", "alt": "", "score": "", "red": 0, "winner": False}
        m["h"], m["a"] = dict(blank), dict(blank)
    return m


def parse_scoreboard(data, league, slug, idx=0):
    """ESPN scoreboard JSON (dict, bytes or text) -> [match]. Bad events are skipped."""
    if isinstance(data, bytes):
        data = data.decode("utf-8", "ignore")
    if not isinstance(data, dict):
        data = json.loads(data)
    sport = sport_of(slug)
    lg = (data.get("leagues") or [{}])[0] or {}
    l_logo = _logo_of(lg)
    out = []
    for ev in data.get("events") or []:
        try:
            comps = []
            if ev.get("groupings"):
                for g in ev.get("groupings") or []:
                    comps.extend(g.get("competitions") or [])
            else:
                comps = (ev.get("competitions") or [ev])[:1]
            for comp in comps:
                try:
                    out.append(_match(ev, comp, league, slug, sport, l_logo, idx))
                except Exception:
                    pass
        except Exception:
            pass
    return out


# ---------------------------------------------------------------------------
# Choosing and ordering
# ---------------------------------------------------------------------------
def is_favourite(m, favs):
    ids, names = favs
    for side in ("h", "a"):
        t = m.get(side) or {}
        if t.get("id") and t["id"] in ids:
            return True
        for k in ("name", "med"):
            if t.get(k) and t[k].strip().lower() in names:
                return True
    return False


def select_matches(matches, opts, now=None, favs=(set(), set())):
    """Matches for the bar. opts keys: show_live, show_upcoming, show_finished,
    window, favourites ('all'|'first'|'only'), order ('status'|'time'|'league'), max."""
    now = time.time() if now is None else now
    start, end = window_bounds(opts.get("window", "today"), now)
    seen, out = set(), []
    for m in matches:
        if m["id"] in seen:
            continue
        cat = m["cat"]
        ko = m.get("ko") or 0
        if cat == "live":
            if not opts.get("show_live", True):
                continue
        elif cat == "pre":
            if not opts.get("show_upcoming", True) or not (start <= ko < end) or ko < now - 4 * 3600:
                continue
        else:
            if not opts.get("show_finished", True) or not (start <= ko < end):
                continue
        seen.add(m["id"])
        m["fav"] = is_favourite(m, favs)
        out.append(m)
    fav_mode = opts.get("favourites", "all")
    if fav_mode == "only":
        out = [m for m in out if m["fav"]]
    order = opts.get("order", "status")
    rank = {"live": 0, "pre": 1, "post": 2}
    if order == "time":
        out.sort(key=lambda m: (m["ko"], m["league_idx"]))
    elif order == "league":
        out.sort(key=lambda m: (m["league_idx"], m["ko"]))
    else:
        out.sort(key=lambda m: (rank[m["cat"]], -m["ko"] if m["cat"] == "post" else m["ko"], m["league_idx"]))
    if fav_mode == "first":
        out.sort(key=lambda m: 0 if m["fav"] else 1)   # stable: keeps the order above
    return out[:max(1, int(opts.get("max", 30)))]


def detect_goals(prev, matches):
    """([(match id, 'h'|'a')], new_prev). Only live soccer/hockey goals count."""
    events, new_prev = detect_events(prev, matches)
    return [(e["mid"], e["side"]) for e in events if e["kind"] == "goal"], new_prev


def _int(v):
    try:
        return int(v)
    except Exception:
        return None


def _last_goal(m, side):
    """(player, minute, penalty, own goal) of the latest goal credited to `side`."""
    for g in reversed(m.get("goals") or []):
        if g[4] or g[0] == side:          # feeds differ on which team an own goal is listed under
            return g[1], g[2], bool(g[3] and not g[4]), bool(g[4])
    return "", "", False, False


def _last_red(m, side):
    for r in reversed(m.get("reds") or []):
        if r[0] == side:
            return r[1], r[2]
    return "", ""


def winner_of(m):
    hs, as_ = _int(m["h"].get("score")), _int(m["a"].get("score"))
    if hs is not None and as_ is not None and hs != as_:
        return "h" if hs > as_ else "a"
    if m["h"].get("winner"):
        return "h"
    if m["a"].get("winner"):
        return "a"
    return None


def detect_events(prev, matches):
    """What happened since the last check: ([event], new_prev).

    Events (dicts with kind, mid, side, sport ...): goal (soccer and hockey,
    with player, minute, pen, og), var (a goal taken back), red, kickoff,
    halftime, second, fulltime (with winner). Soccer only, except goals.
    A match seen for the first time gives no events."""
    events, new_prev = [], {}
    for m in matches:
        if m.get("kind") != "team":
            continue
        hs, as_ = _int(m["h"].get("score")), _int(m["a"].get("score"))
        st = (hs, as_, m.get("cat"), m.get("flag") or "", m.get("period") or 0,
              m["h"].get("red", 0), m["a"].get("red", 0))
        p = prev.get(m["id"])
        new_prev[m["id"]] = st
        if p is None or len(p) < 7:
            continue
        cat, was = m.get("cat"), p[2]
        live, was_live = cat == "live", was == "live"
        soccer = m.get("sport") == "soccer"

        def ev(kind, side=None, **kw):
            e = {"kind": kind, "mid": m["id"], "side": side, "sport": m.get("sport")}
            e.update(kw)
            events.append(e)
        if soccer and was == "pre" and live and st[4] <= 1 and st[3] != "HT":
            ev("kickoff")
        if m.get("sport") in GOAL_SPORTS and hs is not None and as_ is not None and \
                p[0] is not None and p[1] is not None and (live or (was_live and cat == "post")):
            for side, new, old in (("h", hs, p[0]), ("a", as_, p[1])):
                if new > old:
                    who, minute, pen, og = _last_goal(m, side) if soccer else ("", "", False, False)
                    ev("goal", side, player=who, minute=minute, pen=pen, og=og, count=new - old)
                elif new < old and live:
                    ev("var", side)
        if soccer and (live or was_live):
            for side, new, old in (("h", st[5], p[5]), ("a", st[6], p[6])):
                if new > old:
                    who, minute = _last_red(m, side)
                    ev("red", side, player=who, minute=minute)
        if soccer and live and st[3] == "HT" and p[3] != "HT":
            ev("halftime")
        if soccer and live and p[3] == "HT" and st[3] != "HT":
            ev("second")
        if soccer and was_live and cat == "post" and st[3] not in ("CAN", "PPD"):
            ev("fulltime", winner=winner_of(m))
    return events, new_prev


def next_refresh(matches, live_s, now=None):
    """Seconds until the next refresh: the live interval while anything is live
    or about to start, otherwise slower."""
    now = time.time() if now is None else now
    for m in matches:
        if m["cat"] == "live":
            return live_s
        if m["cat"] == "pre" and 0 <= (m.get("ko") or 0) - now <= 20 * 60:
            return live_s
        if m["cat"] == "pre" and -4 * 3600 <= (m.get("ko") or 0) - now < 0:
            return live_s          # should have started: keep checking
    return max(live_s, 300)


# ---------------------------------------------------------------------------
# Small logos
# ---------------------------------------------------------------------------
def small_logo_url(url, px):
    """ESPN resized logo (much smaller to download and decode); None if not ESPN."""
    for host in ("https://a.espncdn.com", "http://a.espncdn.com"):
        if url.startswith(host + "/i/"):
            return "https://a.espncdn.com/combiner/i?img=%s&w=%d&h=%d" % (url[len(host):].split("?")[0], px, px)
    return None


def download_logo(url, path, px=96, getter=None):
    """Download a logo PNG to `path` (resized copy first, full size if that fails).
    Returns True when a PNG is saved."""
    getter = getter or (lambda u: http_get(u, timeout=10, accept="image/png,image/*;q=0.8"))
    for u in [x for x in (small_logo_url(url, px), url) if x]:
        try:
            data = getter(u)
        except Exception:
            continue
        if data and len(data) > 100 and data[:4] == b"\x89PNG":
            d = os.path.dirname(path)
            if d and not os.path.isdir(d):
                try:
                    os.makedirs(d)
                except OSError:
                    pass
            tmp = path + ".part"
            with open(tmp, "wb") as f:
                f.write(data)
            os.rename(tmp, path)
            return True
    return False
