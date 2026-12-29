# -*- coding: utf-8 -*-
"""This receiver's identity, shared with SimplySports (no Enigma2 imports, so it can be
tested anywhere).

* Receiver ID: the same 16-character code SimplySports uses (get_device_id: a SHA-256
  hash of the network (MAC) address; the address itself is never sent). It is worked
  out on the receiver, so it is the same whether or not SimplySports is installed.
* Firebase account: SimplySports signs each receiver in anonymously and keeps the
  account in AUTH_FILE. When SimplySports is loaded the bar uses SimplySports' own
  sign-in (one account, one user id). Without SimplySports the bar signs in itself and
  keeps the account in the same file, so SimplySports carries on with the same
  account if it is installed later.
* Once a day the bar writes ssb_installs/<user id> = {version, first_seen, last_seen,
  device, ss} (setting "Register this receiver"). Network calls block: worker threads only."""
from __future__ import absolute_import, division, print_function

import hashlib
import json
import os
import sys
import threading
import time
import uuid

try:
    from urllib.request import Request, urlopen
    from urllib.parse import urlencode
except ImportError:  # Python 2
    from urllib2 import Request, urlopen
    from urllib import urlencode
import ssl

try:
    _SSL_CTX = ssl._create_unverified_context()
except Exception:
    _SSL_CTX = None

SS_MODULE = "Plugins.Extensions.SimplySports.plugin"
SS_DIR = "/usr/lib/enigma2/python/Plugins/Extensions/SimplySports"
AUTH_FILE = "/etc/enigma2/simplysports_auth.json"       # SimplySports' file, shared on purpose
DB_URL = "https://simplysports-votes-default-rtdb.europe-west1.firebasedatabase.app"
API_KEY = "AIzaSyDTo90doEeXZvHcyB2w71cAKo92Eiq7HZs"     # SimplySports' project (simplysports-votes)
SIGNUP_URL = "https://identitytoolkit.googleapis.com/v1/accounts:signUp?key="
REFRESH_URL = "https://securetoken.googleapis.com/v1/token?key="
NODE = "ssb_installs"
RETRY_S = 300
SYS_NET = "/sys/class/net"

_DEVICE = {}


def ss_module():
    return sys.modules.get(SS_MODULE)


def ss_installed(mod=None):
    mod = mod if mod is not None else ss_module()
    return mod is not None or os.path.isdir(SS_DIR)


def _hash(node):
    """SimplySports' formula: get_device_id() = sha256(str(uuid.getnode()))[:16]."""
    return hashlib.sha256(str(node).encode("utf-8")).hexdigest()[:16]


def _node():
    """uuid.getnode(), or None when it is a random number (multicast bit set): Python could
    not read a network address, and the number would change at every restart."""
    try:
        n = uuid.getnode()
    except Exception:
        return None
    return None if (n >> 40) & 1 else n


def sys_mac():
    """The network address from the kernel (eth0 first), as the number uuid.getnode() gives."""
    try:
        names = sorted(os.listdir(SYS_NET), key=lambda n: (n != "eth0", n))
    except OSError:
        return None
    for name in names:
        if name == "lo":
            continue
        try:
            with open(os.path.join(SYS_NET, name, "address")) as f:
                mac = f.read().strip().replace(":", "")
            n = int(mac, 16)
        except Exception:
            continue
        if n and not (n >> 40) & 1:
            return n
    return None


def device_id(mod=None):
    """The receiver ID, exactly as SimplySports makes it. When Python cannot read the
    network address (SimplySports' ID would then change at every restart), the address is
    read from the kernel and hashed the same way: the ID SimplySports gets on a receiver
    where Python can read it."""
    if "id" in _DEVICE:
        return _DEVICE["id"]
    node = _node()
    if node is not None:
        mod = mod if mod is not None else ss_module()
        fn = getattr(mod, "get_device_id", None) if mod is not None else None
        v = None
        if fn is not None:
            try:
                v = fn()
            except Exception:
                v = None
        _DEVICE["id"] = str(v) if v else _hash(node)
        _DEVICE["stable"] = True
        return _DEVICE["id"]
    mac = sys_mac()
    _DEVICE["stable"] = mac is not None
    _DEVICE["id"] = _hash(mac if mac is not None else uuid.getnode())
    return _DEVICE["id"]


def device_id_stable():
    """True when the ID is the same after a restart."""
    device_id()
    return bool(_DEVICE.get("stable"))


def _ss_value(name, default, mod=None):
    mod = mod if mod is not None else ss_module()
    v = getattr(mod, name, None) if mod is not None else None
    return v if v else default


def http_post(url, payload, form=False, method=None, timeout=10):
    """POST JSON (or a form) and return the JSON reply. method: sent as
    X-HTTP-Method-Override (Firebase PATCH through a plain POST, as SimplySports does)."""
    data = urlencode(payload) if form else json.dumps(payload)
    if not isinstance(url, str):
        url = url.encode("utf-8")        # Python 2: SimplySports 7.8 (DreamOS) hands out unicode text
    req = Request(url, data=data.encode("utf-8"))
    req.add_header("Content-Type", "application/x-www-form-urlencoded" if form else "application/json")
    if method:
        req.add_header("X-HTTP-Method-Override", method)
    try:
        resp = urlopen(req, timeout=timeout, context=_SSL_CTX) if _SSL_CTX else urlopen(req, timeout=timeout)
    except TypeError:
        resp = urlopen(req, timeout=timeout)
    body = resp.read()
    try:
        return json.loads(body.decode("utf-8") if isinstance(body, bytes) else body)
    except Exception:
        return None


def _write_json(path, data):
    tmp = path + ".ssb.tmp"
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.rename(tmp, path)


class Auth(object):
    """The receiver's Firebase account: SimplySports' sign-in when it is loaded, else our own,
    kept in SimplySports' file."""

    def __init__(self, path=None, post=None, mod=None):
        self._path = path                # None: AUTH_FILE (looked up when used)
        self.post = post
        self._mod = mod                  # tests: a stand-in SimplySports module (False: none)
        self._lock = threading.Lock()
        self.fail_until = 0

    @property
    def path(self):
        return self._path or AUTH_FILE

    def _post(self, *a, **kw):
        return (self.post or http_post)(*a, **kw)

    def _ss(self):
        if self._mod is False:
            return None
        return self._mod if self._mod is not None else ss_module()

    def _read(self):
        try:
            with open(self.path) as f:
                st = json.load(f)
            if isinstance(st, dict) and st.get("uid") and st.get("refresh_token"):
                return st
        except Exception:
            pass
        return None

    def uid(self):
        """The account's user id when signed in before (no network), else None."""
        mod = self._ss()
        fa = getattr(mod, "FIREBASE_AUTH", None) if mod is not None else None
        if fa is not None:
            try:
                u = fa.cached_uid()
                if u:
                    return u
            except Exception:
                pass
        st = self._read()
        return st.get("uid") if st else None

    def token(self, now=None):
        """(ID token, user id), signing in or refreshing when needed, or (None, None)."""
        mod = self._ss()
        fa = getattr(mod, "FIREBASE_AUTH", None) if mod is not None else None
        if fa is not None:
            # SimplySports is loaded and signs in: never make a second account beside it
            try:
                tok = fa.token()
                u = fa.cached_uid()
                if tok and u:
                    return tok, u
            except Exception:
                pass
            return None, None
        key = _ss_value("FIREBASE_WEB_API_KEY", API_KEY, mod)
        with self._lock:
            now = time.time() if now is None else now
            st = self._read()
            if st and st.get("id_token") and now < float(st.get("expires_at", 0) or 0) - 300:
                return st["id_token"], st["uid"]
            if now < self.fail_until:
                return None, None
            new = None
            if st:
                try:
                    r = self._post(REFRESH_URL + key, {"grant_type": "refresh_token",
                                                      "refresh_token": st["refresh_token"]}, form=True)
                    new = {"uid": r.get("user_id") or st["uid"], "id_token": r["id_token"],
                           "refresh_token": r.get("refresh_token") or st["refresh_token"],
                           "expires_at": now + int(r.get("expires_in", 3600))}
                except Exception as e:
                    if getattr(e, "code", None) not in (400, 401, 403):
                        self.fail_until = now + RETRY_S
                        return None, None
                    # the account was removed: sign up again below
            if new is None:
                try:
                    r = self._post(SIGNUP_URL + key, {"returnSecureToken": True})
                    new = {"uid": r["localId"], "id_token": r["idToken"], "refresh_token": r["refreshToken"],
                           "expires_at": now + int(r.get("expiresIn", 3600))}
                except Exception:
                    self.fail_until = now + RETRY_S
                    return None, None
            try:
                _write_json(self.path, new)
            except Exception:
                pass
            return new["id_token"], new["uid"]


def register(version, known_uid, auth, post=None, now=None):
    """Write ssb_installs/<user id> for this receiver. first_seen is written when the account
    is new to the bar (user id != known_uid). Returns the user id, or None. Blocks."""
    now = int(time.time() if now is None else now)
    tok, uid = auth.token()
    if not tok or not uid:
        return None
    mod = ss_module()
    payload = {"version": str(version)[:16], "last_seen": now, "device": device_id(mod)[:32],
               "ss": bool(ss_installed(mod))}
    if uid != known_uid:
        payload["first_seen"] = now
    url = "%s/%s/%s.json?auth=%s" % (_ss_value("FIREBASE_URL", DB_URL, mod).rstrip("/"), NODE, uid, tok)
    (post or http_post)(url, payload, method="PATCH")
    return uid
