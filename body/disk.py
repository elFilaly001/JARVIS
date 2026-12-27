"""What takes the space on the disk: everything, inside one folder, or what could go. It only measures and tells; nothing is ever deleted here.

Measured once, at the lowest priority and as he himself (a minute), and kept in memory for half an hour, so follow-ups come at once.
"""
import os
import re
import shutil
import subprocess
import time

from . import files
from .common import HOME, No, behind, does, flat, listed, size

_seen = {"at": 0, "sizes": {}, "told": []}
_SHARE = f"{HOME}/.local/share"
_CALLED = {f"{_SHARE}/Steam": "Steam and its games", f"{_SHARE}/Steam/steamapps/common": "your Steam games", f"{_SHARE}/Steam/steamapps/compatdata": "the Windows parts of your games", f"{_SHARE}/Steam/steamapps/shadercache": "Steam's shader cache",
           f"{_SHARE}/Trash": "the trash", f"{HOME}/.cache": "caches of your programs", "/var/cache/apt/archives": "old installation packages", f"{_SHARE}/flatpak": "the Flatpak apps", "/usr": "the system itself", f"{HOME}/.config": "settings and data of your programs",
           f"{HOME}/Models": "my language model", "/var": "the system's own data", f"{HOME}/Android": "the Android tools", f"{_SHARE}/pnpm": "the pnpm store"}
_MAY_GO = (f"{_SHARE}/Trash", "/var/cache/apt/archives", f"{HOME}/.cache", f"{_SHARE}/Steam/steamapps/shadercache")  # programs make or fetch these again


def _name(path):
    return _CALLED.get(path) or re.sub(r"[-_]+", " ", os.path.basename(path)).strip()[:50]


def _measure():
    sizes = {}
    with subprocess.Popen(["nice", "-n", "15", "ionice", "-c3", "du", "-xak", "--threshold=100M", "/"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace") as du:
        for line in du.stdout:
            kb, _, path = line.rstrip("\n").partition("\t")
            if kb.isdigit():
                sizes[path] = int(kb) * 1024
    if not sizes:
        raise No("I couldn't measure the disk, sir.")
    _seen.update(at=time.time(), sizes=sizes)


def _inside(folder):
    return sorted(((n, p) for p, n in _seen["sizes"].items() if os.path.dirname(p) == folder and p != folder), reverse=True)


def _say(rows):
    _seen["told"] = [p for _, p in rows]
    return listed(f"{_name(p)} with {size(n)}" for n, p in rows)


def _whole():
    """The big ones, each once: his home is opened up, everything else stays whole."""
    rows = [(n, p) for here in ("/", HOME, _SHARE) for n, p in _inside(here) if not HOME.startswith(p) and p not in (f"{HOME}/.local", _SHARE)]
    top = sorted(rows, reverse=True)[:5]
    disk = shutil.disk_usage("/")
    first = _inside(f"{_SHARE}/Steam/steamapps/common")[:1] if top and top[0][1] == f"{_SHARE}/Steam" else _inside(top[0][1])[:1] if top else []
    return f"{size(disk.used)} of {size(disk.total)} are used, sir. The most: {_say(top)}." + (f" In the first one, {_name(first[0][1])} alone takes {size(first[0][0])}." if first else "")


def _find(what):
    """The measured folder he means: by its name or what it is called; the biggest when several fit."""
    words = [flat(w) for w in re.findall(r"\w+", what) if w.lower() not in ("the", "my", "your", "folder", "in", "of", "and", "its", "a")]
    if not words:
        return ""
    if flat(what) in ("games", "steamgames", "steam", "mygames"):
        return f"{_SHARE}/Steam/steamapps/common"
    fits = [(n, p) for p, n in _seen["sizes"].items() if all(w in flat(_name(p) + os.path.basename(p)) for w in words)]
    return max(fits)[1] if fits else ""


def meant(name):
    """For "open that folder": one of the report, or ""."""
    if not _seen["sizes"]:
        return ""
    path = _find(name) if name else next(iter(_seen["told"]), "")
    return path if os.path.isdir(path) else os.path.dirname(path)


def _answer(what, asked):
    if re.search(r"\b(?:delete|clean|remove|free up|make (?:some )?(?:room|space)|get rid|can go|safe)\b", asked):
        rows = [(n, p) for p in _MAY_GO if (n := _seen["sizes"].get(p, 0)) > 500_000_000]
        big = [(n, p) for n, p in _inside(f"{_SHARE}/Steam/steamapps/common")[:2]]
        return ("Nothing big can simply go, sir." if not rows else f"These can go without harm, sir: {listed(f'{_name(p)} with {size(n)}' for n, p in sorted(rows, reverse=True))}." + (" The trash I can empty when you say so." if any(p.endswith("Trash") for _, p in rows) else "")) + (f" And a game you don't play any more: {_say(big)}." if big else "")
    if not what:
        return _whole()
    if not (path := _find(what)):
        raise No(f"I see nothing big called {what}, sir. I only count what is over a hundred megabytes.")
    rows = _inside(path)[:4]
    return f"{_name(path)[:1].upper()}{_name(path)[1:]} {'take' if _name(path).endswith('s') and path in _CALLED else 'takes'} {size(_seen['sizes'][path])}, sir" + (f". The most: {_say(rows)}." if rows else ", in many small files." if os.path.isdir(path) else ".")


@does("pc.disk")
def disk(what):
    asked = files.heard["text"].lower()
    if time.time() - _seen["at"] < 1800:
        return _answer(what, asked)

    def work():
        _measure()
        try:
            return _answer(what, asked)
        except No as why:
            return str(why)
    behind("disk", "measuring the disk", work)
    return "I'm measuring it, sir. That takes a minute."
