# -*- coding: utf-8 -*-
"""Scores shared with SimplySports (no Enigma2 imports, so it can be tested anywhere).

SimplySports and the bar run in the same Enigma2 process. SimplySports keeps a
background monitor (global_sports_monitor) that checks ESPN while its Goal Alert
is on or one of its screens is open. When it holds fresh scores for a league the
bar shows, the bar takes them from memory instead of asking ESPN again.

Nothing here changes SimplySports: its data is only read, and anything missing
or unexpected simply means "not available" (the bar then fetches as before)."""
from __future__ import absolute_import, division, print_function

import calendar
import sys
import time

SS_MODULE = "Plugins.Extensions.SimplySports.plugin"
LIVE_MAX_AGE = 90          # seconds: SimplySports checks live leagues every 30 s
QUIET_MAX_AGE = 330        # seconds: and quiet ones every 5 minutes
FROZEN_S = 240             # a live league that has not changed for this long: its feed may be failing
SOON_S = 20 * 60


def ss_module():
    """SimplySports' plugin module when Enigma2 has loaded it, else None (never imports it)."""
    return sys.modules.get(SS_MODULE)


def ss_monitor(mod=None):
    mod = mod if mod is not None else ss_module()
    return getattr(mod, "global_sports_monitor", None) if mod is not None else None


def _state(ev):
    try:
        return ((ev.get("status") or {}).get("type") or {}).get("state") or "pre"
    except Exception:
        return "pre"


def _ko(ev):
    try:
        d = ev.get("date") or ""
        return calendar.timegm(time.strptime(d[:16], "%Y-%m-%dT%H:%M"))
    except Exception:
        return 0


def _busy(evs, now):
    """Live, or starting within 20 minutes."""
    for ev in evs:
        st = _state(ev)
        if st == "in":
            return True
        if st == "pre" and 0 <= _ko(ev) - now <= SOON_S:
            return True
    return False


def _fingerprint(evs):
    out = []
    for ev in evs:
        try:
            status = ev.get("status") or {}
            comps = ((ev.get("competitions") or [{}])[0] or {}).get("competitors") or []
            out.append((str(ev.get("id")), _state(ev), status.get("displayClock"), status.get("period"),
                        tuple(str(c.get("score")) for c in comps)))
        except Exception:
            out.append((str(ev.get("id")), None))
    return tuple(sorted(out, key=lambda t: t[0]))


class Share(object):
    """Which of the bar's leagues SimplySports has fresh scores for, and those scores."""

    def __init__(self, slug_of):
        self.slug_of = slug_of
        self.marks = {}        # slug -> (fingerprint, time it last changed)
        self.status = "off"    # what the last check found (for the log)

    def covered(self, mon, mod):
        """{base url: slug} of the leagues SimplySports is checking now, or {}."""
        sources = getattr(mod, "DATA_SOURCES", None) or []
        if getattr(mon, "is_custom_mode", False):
            idxs = list(getattr(mon, "custom_league_indices", None) or [])
        else:
            idxs = [getattr(mon, "current_league_index", 0)]
        out = {}
        for i in idxs:
            try:
                url = sources[int(i)][1]
            except Exception:
                continue
            if not hasattr(url, "startswith") or not url.startswith("http"):
                continue                       # EuroLeague / Egyptian portal feeds: not ESPN
            if "/tennis/" in url:
                continue                       # SimplySports reshapes tennis events
            out[url] = self.slug_of(url)
        return out

    def scoreboards(self, wanted, now=None, mod=None):
        """{slug: (time of SimplySports' data, [ESPN events])} for the slugs in `wanted`
        that SimplySports holds fresh data for. {} when it has nothing usable."""
        now = time.time() if now is None else now
        mod = mod if mod is not None else ss_module()
        mon = ss_monitor(mod)
        if mon is None:
            self.status = "not installed" if mod is None else "no monitor"
            return {}
        try:
            if getattr(mon, "in_standby", False):
                self.status = "standby"
                return {}
            if getattr(mon, "ch_day_offset", 0) or getattr(mon, "is_all_matches_mode", False):
                self.status = "other day or all matches"
                return {}
            ts = float(getattr(mon, "last_update", 0) or 0)
            if ts <= 0:
                self.status = "no data yet"
                return {}
            urls = self.covered(mon, mod)
            by_slug = dict((s, u) for u, s in urls.items() if s in wanted)
            if not by_slug:
                self.status = "no shared leagues"
                return {}
            groups = dict((s, []) for s in by_slug)
            want_urls = dict((u, s) for s, u in by_slug.items())
            for ev in list(getattr(mon, "cached_events", None) or []):
                if not isinstance(ev, dict):
                    continue
                s = want_urls.get(ev.get("league_url"))
                if s is not None:
                    groups[s].append(ev)
            age = now - ts
            out = {}
            for s, evs in groups.items():
                busy = _busy(evs, now)
                if age > (LIVE_MAX_AGE if busy else QUIET_MAX_AGE):
                    continue
                fp = _fingerprint(evs)
                old = self.marks.get(s)
                if old is None or old[0] != fp:
                    self.marks[s] = (fp, now)
                elif busy and any(_state(e) == "in" for e in evs) and now - old[1] > FROZEN_S:
                    continue               # live but unchanged for minutes: let the bar check itself
                out[s] = (ts, evs)
            self.status = "%d of %d leagues" % (len(out), len(wanted))
            return out
        except Exception as e:
            self.status = "error: %s" % e
            return {}


def scoreboard_of(events, league_logo=""):
    """Wrap SimplySports' events as an ESPN scoreboard reply for parse_scoreboard."""
    lg = {"logos": [{"href": league_logo}]} if league_logo else {}
    return {"leagues": [lg], "events": list(events)}
