"""Apps, websites, searches, Chrome's tabs and profiles. Only names from settings.yaml; an address is never made from what was said, but for a search."""
import re
import shlex
import threading
import time
import urllib.parse

from . import keys, vscode, windows
from .common import HOME, No, SETTINGS, does, flat, later, launch, number, listed, read_json, run, until

APPS = SETTINGS["apps"]


def _chrome(*what):
    """Opens it and looks: a new page can stay behind the window he looks at, and then "open Chess.com" was called done three times (30 December)."""
    mine = lambda w: windows.is_app(w, "chrome")
    before = {w["title"] for w in windows.every() if mine(w)}
    new = lambda w: mine(w) and w["title"] not in before
    launch(*shlex.split(APPS["chrome"]["open"]), *what)
    until(lambda: any(map(new, windows.every())), 4 if before else 15, 0.2)
    if not ((now := windows.front()) and new(now)) and not windows.bring(new) and not mine(windows.front()) and not windows.bring(mine):
        raise No("Chrome didn't come to the front, sir.")


_closed = {}  # {app: when he closed it}


@does("app.open")
def open_app(name):
    if windows.bring(lambda w: windows.is_app(w, name)):  # open already: that window
        return ""
    launch(*shlex.split(APPS[name]["open"]))
    threading.Thread(target=_came, args=(name,), daemon=True).start()
    return ""


def _came(name):
    """Looks whether its window came. In the background: most take a second or two, Steam half a minute."""
    if not until(lambda: any(windows.is_app(w, name) for w in windows.every()), 60, 1):
        later(f"No window of {SETTINGS['say'].get(name, name)} has come yet, sir.")


@does("window.new")
def new_window(name):
    """One more window, also when the app is open already. Done is only when it is there."""
    called = SETTINGS["say"].get(name, name)
    if not (new := APPS[name].get("new")):
        raise No(f"{called[0].upper()}{called[1:]} has only one window, sir.")
    count = lambda: sum(windows.is_app(w, name) for w in windows.every())
    before = count()
    launch(*shlex.split(new))
    if not until(lambda: count() > before, 12, 0.3):
        raise No(f"No new window of {called} came, sir.")
    return ""


@does("app.close")
def close_app(name):
    row = APPS[name]
    if not row.get("close"):
        raise No("I don't close the terminal, sir. I may be running in it.")
    if row.get("tray"):
        if not any(windows.is_app(w, name) for w in windows.every()):
            raise No(f"{SETTINGS['say'].get(name, name)} has no window open, sir.")
        return windows.close(name)
    if name == "vscode":  # its terminals go with it: that is no project that fell over
        vscode.ended["at"] = time.time()
    parts = shlex.split(row["close"])
    worked, _ = run(*parts)
    if not worked and time.time() - _closed.get(name, 0) < 60:
        return "It's closed already, sir."  # he said it twice because it took a while
    if not worked:
        raise No(f"{SETTINGS['say'].get(name, name)} wasn't running, sir.")
    if not until(lambda: not any(windows.is_app(w, name) for w in windows.every()), 5, 0.2):
        raise No(f"{SETTINGS['say'].get(name, name)} is still open, sir. It may be asking about something unsaved.")
    _closed[name] = time.time()
    return ""


@does("site.open")
def open_site(name):
    if not windows.bring(lambda w: is_site(w, name)):
        _chrome(SETTINGS["sites"][name])
    return ""


@does("search")
def search(what):
    if not what:
        raise No("What should I search for, sir?")
    _chrome("https://www.google.com/search?q=" + urllib.parse.quote_plus(what[:200]))
    return ""


# ---- tabs ----
_END = re.compile(r"\s+[-\u2013\u2014]\s+Google Chrome(?:\s+[-\u2013\u2014(].*)?$")
_TITLES = {"twitter": re.compile(r"(?:^|/ )X$"), "google": re.compile(r"^Google$"), "chess.com": keys.CHESS[1], "reddit": re.compile(r"(?:^|\W)reddit$|^reddit - |: r/\w+$", re.I)}  # sites whose title doesn't end with their name


def page(window):
    return _END.sub("", window["title"]).strip()


def is_site(window, name):
    """Is this a Chrome window with that site in front? The END of its title counts: a video about chess is not Chess.com."""
    return windows.is_app(window, "chrome") and bool((_TITLES.get(name) or re.compile(rf"(?:^|\W){re.escape(name)}$", re.I)).search(page(window)))


def shows(window, name):
    """Is this a Chrome window with that page in front? For a tab: some words of its title are enough."""
    return is_site(window, name) if name in _TITLES else windows.is_app(window, "chrome") and flat(name) in flat(page(window))


def _chrome_front():
    now = windows.front()
    if not windows.is_app(now, "chrome") and not (now := windows.bring(lambda w: windows.is_app(w, "chrome"))):
        raise No("Chrome isn't open, sir.")
    return now


def _step(key, before, seconds=0.6):
    """Press a key that changes the tab; the title that is in front then."""
    keys.send(key)
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if (now := windows.front()) and now["title"] != before:
            break
        time.sleep(0.02)
    if not windows.is_app(now, "chrome"):
        raise No("Another window came to the front, sir.")
    return now["title"]


def walk(right):
    """Through the tabs of the Chrome in front until right(title); False after a whole round, and then the first one is in front again."""
    seen = [_chrome_front()["title"]]
    for _ in range(40):
        seen.append(_step("next_tab", seen[-1], 0.35))
        if right(seen[-1]):
            return True
        if len(seen) > 3 and seen[-2:] == seen[:2] and seen[0] != seen[1] or len(seen) > 7 and len(set(seen)) == 1:
            break
    return False


def _go(what):
    """To the tab with this number or these words in its title, and be sure of it. Chrome does nothing when there is no tab N: only a title that changes proves it."""
    n = number(what) if re.fullmatch(r"(?:the |tab |number )*\S+(?: tab| one)?", what.lower()) else None
    if n is None and what:
        if windows.bring(lambda w: shows(w, what)):
            return
        if walk(lambda title: flat(what) in flat(_END.sub("", title))):
            return
        raise No(f"I found no tab with {what} in its title, sir.")
    title = _chrome_front()["title"]
    n = 9 if n in (-1, 9) else n
    if not 1 <= (n or 0) <= 9:
        raise No("I can go to tab one to eight, or the last one, sir.")
    first = _step("tab_9" if n == 9 else "tab_1", title)
    if n in (1, 9):
        return
    time.sleep(0.15)
    if _step(f"tab_{n}", first) == first:
        raise No(f"I can't find a tab {n} for certain, sir.")


@does("tab.goto")
def goto_tab(what):
    if not what:
        raise No("Which tab, sir?")
    with keys.keyboard():
        _go(what)
    return ""


@does("tab.close")
def close_tab(what):
    with keys.keyboard():
        if what and what != "current":
            _go(what)
        else:
            _chrome_front()
        keys.send("close_tab")
    return ""


@does("tab.new")
def new_tab(_=""):
    if not any(windows.is_app(w, "chrome") for w in windows.every()):
        _chrome("chrome://newtab")
        return ""
    _chrome_front()
    keys.send("new_tab")
    return ""


def _plain_key(key, nothing):
    def do(_=""):
        with keys.keyboard():
            before = _chrome_front()["title"]
            if _step(key, before, 1.5) == before:
                raise No(nothing)
        return ""
    return do


does("tab.next")(_plain_key("next_tab", "I see no other tab, sir, or it has the same name."))
does("tab.previous")(_plain_key("previous_tab", "I see no other tab, sir, or it has the same name."))
does("tab.reopen")(_plain_key("reopen_tab", "No tab came back, sir."))


@does("chrome.profile")
def profile(what):
    """Names only, from Chrome's own list. "First" is the first one he made; the one Chrome began with comes last."""
    known = read_json(f"{HOME}/.config/google-chrome/Local State", {}).get("profile", {}).get("info_cache", {})
    rows = sorted(((d, str(v.get("name") or d)) for d, v in known.items()), key=lambda r: (r[0] == "Default", r[0]))
    if not rows:
        raise No("I can't read the profiles of Chrome, sir.")
    if not what:
        return f"You have {len(rows)} profiles, sir: {listed(n for _, n in rows)}."
    hit = next((r for r in rows if flat(what) in flat(r[1])), None)
    if not hit and (n := number(what)) and -1 <= n <= len(rows):
        hit = rows[n - 1 if n > 0 else -1]
    if not hit:
        raise No(f"There is no profile {what}, sir. You have {listed(n for _, n in rows)}.")
    _chrome(f"--profile-directory={hit[0]}", "chrome://newtab")
    return ""
