# -*- coding: utf-8 -*-
"""SimplySportsBar updates from GitHub (by reali22).

The repository keeps the plugin's files at its top level, like SimplySports:

    version.txt   the version on its first line, e.g. 1.2.0
    files.txt     the plugin files, one per line (written by the build script)
    plugin.py, ssb_*.py, plugin.png, splash.jpg, ...

An update reads version.txt; when it is newer it downloads every file in
files.txt from raw.githubusercontent.com and replaces the ones that changed.
Nothing here touches Enigma2: the plugin runs these in a thread.
"""
from __future__ import absolute_import, division, print_function

import os
import re

try:
    from . import ssb_config as C
    from . import ssb_data as DATA
except (ImportError, ValueError):
    import ssb_config as C
    import ssb_data as DATA

PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
ALLOWED = (".py", ".png", ".jpg", ".json", ".txt")


class NotReady(Exception):
    """GitHub still serves files of the previous version (its raw-file cache
    takes a few minutes to catch up after an upload)."""


def declared_version(data):
    """VERSION = "x.y.z" as written in a downloaded ssb_config.py (or None)."""
    if isinstance(data, bytes):
        data = data.decode("utf-8", "ignore")
    m = re.search(r'^VERSION\s*=\s*["\']([0-9.]+)["\']', data or "", re.M)
    return m.group(1) if m else None


def raw_url(name, repo=None, branch=None):
    return "https://raw.githubusercontent.com/%s/%s/%s" % (repo or C.REPO, branch or C.BRANCH, name)


def parse_version(text):
    """(1, 2, 0) from '1.2.0' (first line; anything but digits and dots is ignored)."""
    if isinstance(text, bytes):
        text = text.decode("utf-8", "ignore")
    line = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    line = re.sub(r"[^0-9.]", "", line)
    parts = [int(p) for p in line.split(".") if p.isdigit()]
    return tuple(parts)


def newer(remote, local):
    r, l = parse_version(remote), parse_version(local)
    return bool(r) and r > l


def remote_version(get=None):
    """The version on GitHub ('1.3.0'), or None."""
    get = get or DATA.http_get
    data = get(raw_url("version.txt"), accept="text/plain, */*")
    v = parse_version(data)
    return ".".join("%d" % p for p in v) if v else None


def file_list(get=None):
    """Plugin files named in files.txt (only plain names with known endings)."""
    get = get or DATA.http_get
    data = get(raw_url("files.txt"), accept="text/plain, */*")
    if isinstance(data, bytes):
        data = data.decode("utf-8", "ignore")
    names = []
    for line in data.splitlines():
        name = line.strip()
        if not name or name.startswith("#"):
            continue
        if "/" in name or "\\" in name or name.startswith(".") or not name.endswith(ALLOWED):
            continue                 # only files that belong in the plugin folder
        if name not in names:
            names.append(name)
    return names


def install(get=None, plugin_dir=None, progress=None, expect=None):
    """Download the files of the GitHub version and replace the changed ones.
    Returns the number of files written. Raises on failure (nothing is half-written:
    every file is downloaded first, then all are put in place). With `expect`
    (the version in version.txt), files of another version are refused (NotReady)."""
    get = get or DATA.http_get
    plugin_dir = plugin_dir or PLUGIN_DIR
    names = file_list(get)
    if "plugin.py" not in names:
        raise ValueError("files.txt does not list plugin.py")
    fresh = {}
    for i, name in enumerate(names):
        if progress:
            progress(i + 1, len(names))
        data = get(raw_url(name), accept="*/*")
        if data is None or (not data and name != "__init__.py"):
            raise ValueError("empty file: %s" % name)
        fresh[name] = data
    if expect and "ssb_config.py" in fresh:
        got = declared_version(fresh["ssb_config.py"])
        if got and parse_version(got) != parse_version(expect):
            raise NotReady(got)
    written = 0
    for name, data in fresh.items():
        path = os.path.join(plugin_dir, name)
        try:
            with open(path, "rb") as f:
                if f.read() == data:
                    continue
        except (IOError, OSError):
            pass
        tmp = path + ".new"
        with open(tmp, "wb") as f:
            f.write(data)
        os.rename(tmp, path)
        if name.endswith(".py"):
            _drop_compiled(plugin_dir, name[:-3])
        written += 1
    return written


def _drop_compiled(plugin_dir, module):
    """Remove the old compiled copies of a module, so the new code is what runs after the restart."""
    olds = [os.path.join(plugin_dir, module + ext) for ext in (".pyc", ".pyo")]
    cache = os.path.join(plugin_dir, "__pycache__")
    if os.path.isdir(cache):
        olds += [os.path.join(cache, f) for f in os.listdir(cache) if f.split(".")[0] == module]
    for f in olds:
        try:
            os.remove(f)
        except OSError:
            pass
