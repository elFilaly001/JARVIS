"""The windows of COSMIC: which there are, which is in front, and going to, closing or resizing one.

Titles and app ids only; what is IN a window is never read here. The terminal is never closed: he may run in it.
"""
import struct
import time

from .common import No, SETTINGS, does, flat, projects, until
from .wayland import Client, read_text, read_uint, uint

_LIST, _INFO, _MANAGER = "ext_foreign_toplevel_list_v1", "zcosmic_toplevel_info_v1", "zcosmic_toplevel_manager_v1"
_MAXIMIZED, _MINIMIZED, _ACTIVE = 0, 1, 2
CLOSE, ACTIVATE, MAXIMIZE, UNMAXIMIZE, MINIMIZE, UNMINIMIZE = 1, 2, 3, 4, 5, 6
_before = {}  # the window that was in front before he changed it


class _List:
    """The list of windows, put together from what the desktop answers."""

    def __init__(self, wl):
        self.wl = wl
        if wl.has("wl_output"):
            wl.bind("wl_output")  # without it no places are told
        self.list, self.info = wl.bind(_LIST), wl.bind(_INFO, 2)
        self.by_id, self.states, self.waiting, self.answered = {}, {}, set(), set()

    def read(self):
        self.wl.roundtrip(self._event)
        for window in list(self.by_id):
            state = self.wl.new_id()
            self.states[state] = window
            self.by_id[window]["cid"] = state
            self.wl.send(self.info, 1, uint(state, window))
        self.waiting = set(self.by_id)
        if self.waiting:
            self.wl.listen(self._state, lambda: not self.waiting)
        return list(self.by_id.values())

    def _event(self, obj, op, payload):
        if obj == self.list and op == 0:
            self.by_id[read_uint(payload)] = {"app": "", "title": "", "active": False, "minimized": False, "geom": None}
        elif obj in self.by_id:
            if op == 2:
                self.by_id[obj]["title"] = read_text(payload)[0]
            elif op == 3:
                self.by_id[obj]["app"] = read_text(payload)[0]
            elif op == 0:
                del self.by_id[obj]
        elif self.states.get(obj) in self.by_id:
            window = self.by_id[self.states[obj]]
            if op == 8:
                states = struct.unpack_from(f"<{read_uint(payload) // 4}I", payload, 4)
                window["active"], window["minimized"], window["maximized"] = _ACTIVE in states, _MINIMIZED in states, _MAXIMIZED in states
            elif op == 9:
                window["geom"] = struct.unpack_from("<4i", payload, 4)  # x, y, width, height

    def _state(self, obj, op, payload):
        if obj == self.info and op == 2:
            return self.waiting.clear()
        self._event(obj, op, payload)
        if obj in self.states and op == 8:
            self.answered.add(self.states[obj])
        elif op == 1 and obj in self.answered or op == 0:
            self.waiting.discard(obj)


def windows(manage=None):
    """[{"app", "title", "active", "minimized", "geom"}]. `manage(ask, items)` may ask for things: ask(CLOSE, window)."""
    with Client() as wl:
        if not wl.has(_LIST, _INFO):
            raise No("This desktop doesn't tell me its windows, sir.")
        found = _List(wl)
        if not manage:
            return found.read()
        manager, seat = wl.bind(_MANAGER), wl.bind("wl_seat")
        items = found.read()

        def ask(what, window):
            if what == ACTIVATE and not window["active"]:
                _before.update(next(({"app": w["app"], "title": w["title"]} for w in items if w["active"]), {}))
            wl.send(manager, what, uint(window["cid"], *([seat] if what == ACTIVATE else [])))
        manage(ask, items)
        wl.roundtrip()
        return items


def every():
    """The same, but [] when the desktop can't be asked."""
    try:
        return windows()
    except (OSError, RuntimeError, KeyError, struct.error, No):
        return []


def front():
    return next((w for w in every() if w["active"] and not w["minimized"]), None)


def bring(test):
    """The first window that fits comes to the front. That window, or None."""
    def act(ask, items):
        if w := next((w for w in sorted(items, key=lambda w: w["active"]) if test(w)), None):
            if w["minimized"]:
                ask(UNMINIMIZE, w)
            ask(ACTIVATE, w)
            found.append(w)
    found = []
    windows(act)
    return until(lambda: (now := front()) and test(now) and now, 1.5, 0.05) or None if found else None


def show(app, seconds=15):
    """A window of this app in front, waited for when it is still starting: what was sent to an app that is open stays behind the others. That window, or None."""
    return until(lambda: bring(lambda w: is_app(w, app)), seconds, 0.3)


def is_app(window, app):
    """Is this a window of that app of his (a name from the settings)?"""
    row = SETTINGS["apps"].get(app) or {}
    return bool(window) and flat(row.get("window", app)) in flat(window["app"])


def in_title(window, name):
    """The names in a VS Code title, without the open file: "main.ts - Dor (Workspace) - Visual Studio Code" -> Dor. The WHOLE name counts."""
    parts = [flat(p.replace("(Workspace)", "")) for p in window["title"].split(" - ")]
    parts = parts[:-1] if parts[-1] == "visualstudiocode" else parts
    return is_app(window, "vscode") and flat(name) in (parts[1:] if len(parts) > 1 else parts)


def called(window):
    """What he calls a window: its app, and for VS Code the project."""
    app = next((a for a in SETTINGS["apps"] if is_app(window, a)), window["app"].split(".")[-1])
    title = window["title"].split(" - ")
    return title[1].replace(" (Workspace)", "") if app == "vscode" and len(title) > 2 else app


def test_for(name):
    """How the window he named is recognised."""
    if name == "current":
        now = front()
        return lambda w: now and (w["app"], w["title"]) == (now["app"], now["title"])
    if name in SETTINGS["apps"]:
        return lambda w: is_app(w, name)
    if name in projects():
        from .vscode import names_of
        names = names_of(name)
        return lambda w: any(in_title(w, n) for n in names)
    return lambda w: flat(name) in flat(w["title"]) or flat(name) in flat(w["app"])


@does("window.focus")
def focus(name):
    if not bring(test_for(name)):
        raise No(f"{name} isn't open, sir.")
    return ""


@does("window.close")
def close(name="current"):
    test = test_for(name or "current")
    fits = [w for w in windows() if test(w)]
    if not fits:
        raise No(f"{name} isn't open, sir.")
    w = next((w for w in fits if w["active"]), fits[0])
    if is_app(w, "terminal"):
        raise No("I don't close the terminal, sir. I may be running in it.")
    if len(fits) > 1 and not w["active"] and name not in SETTINGS["apps"]:
        raise No(f"{name} is open in {len(fits)} windows, sir. Go to the one you mean, then say close this window.")

    if is_app(w, "vscode"):  # its terminals go with it: that is no project that fell over
        from . import vscode
        vscode.ended["at"] = time.time()

    def act(ask, items):
        for item in items:
            if (item["app"], item["title"]) == (w["app"], w["title"]):
                return ask(CLOSE, item)
    windows(act)
    if not until(lambda: sum(map(test, every())) < len(fits), 3, 0.2):
        raise No("It's still open, sir. It may be asking about something unsaved.")
    return ""


def _resize(what, name):
    test, found = test_for(name or "current"), []

    def act(ask, items):
        if w := next((w for w in items if test(w)), None):
            ask(what, w)
            found.append(w)
    windows(act)
    if not found:
        raise No(f"{name or 'That window'} isn't open, sir.")
    state = "minimized" if what == MINIMIZE else "maximized"

    def done():
        mine = [w for w in every() if w["app"] == found[0]["app"]]
        return any(w.get(state) for w in mine if len(mine) == 1 or w["title"] == found[0]["title"])  # a title can change meanwhile
    if not until(done, 2):
        raise No("The window stayed as it is, sir.")
    return ""


@does("window.minimize")
def minimize(name):
    return _resize(MINIMIZE, name)


@does("window.maximize")
def maximize(name):
    return _resize(MAXIMIZE, name)


@does("window.previous")
def previous(_=""):
    want = dict(_before)
    if not want:
        others = [w for w in windows() if not w["active"]]
        if len(others) != 1:
            raise No("I haven't switched windows yet, sir, so I don't know which one was before.")
        want = others[0]
    if not bring(lambda w: (w["app"], w["title"]) == (want["app"], want["title"])) and not bring(lambda w: w["app"] == want["app"]):
        raise No("The window from before is closed, sir.")
    return ""


@does("window.which")
def which(_=""):
    w = front()
    if not w:
        raise No("No window is in front, sir.")
    title = w["title"].split(" - ")[0][:60]
    return f"{SETTINGS['say'].get(called(w), called(w))}, sir{f': {title}' if title and flat(title) != flat(called(w)) else ''}."


@does("window.reload")
def reload(_=""):
    w = front()
    if is_app(w, "chrome"):
        from .keys import send
        send("reload_page")
    elif is_app(w, "vscode"):
        from .vscode import press
        press("reload", ["workbench.action.reloadWindow"])
    else:
        raise No("I can refresh VS Code or a page in Chrome, sir, and neither is in front.")
    return ""


def names():
    """The windows that are open, as he calls them."""
    return list(dict.fromkeys(called(w) for w in every()))
