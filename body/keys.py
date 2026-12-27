"""Key presses, one left click and the mouse wheel, through /dev/uinput.

Only the shortcuts in SHORTCUTS exist, there is no way to type a text. Before every press the window in front is looked at: a key goes to the app it is
meant for or nowhere, and never to a terminal window. A click is one left click inside a window of CLICKS.
"""
import contextlib
import fcntl
import os
import re
import struct
import time

from . import windows
from .common import No, flat, log

_KEYS = {"ctrl": 29, "shift": 42, "alt": 56, "tab": 15, "space": 57, "right": 106, "left": 105, "f": 33, "m": 50, "n": 49, "r": 19, "t": 20, "w": 17, "b": 48, "c": 46,
         **{str(n): n + 1 for n in range(1, 10)}, **{f"f{n}": 58 + n for n in range(1, 11)}, "f11": 87, "f12": 88}
_CHROME = {"close_tab": "ctrl w", "new_tab": "ctrl t", "reopen_tab": "ctrl shift t", "next_tab": "ctrl tab", "previous_tab": "ctrl shift tab", "reload_page": "ctrl r",
           **{f"tab_{n}": f"ctrl {n}" for n in range(1, 10)}, "video_next": "shift n", "video_full": "f", "video_mute": "m", "video_wide": "t", "video_text": "c"}  # Ctrl+9 is the LAST tab
_SPOTIFY = {"like": "alt shift b"}
# In VS Code only his own shortcuts, each bound to fixed commands by vscode.py.
_VSCODE = {name: f"ctrl alt shift {key}" for name, key in {"phone": "f1", "pick": "f2", "close_files": "f3", "close_file": "f4", "stop": "f5", "line": "f6", "go": "f8", "reload": "f10",
                                                         "terminals": "f11", "close_terminals": "f12"}.items()}
SHORTCUTS = {**{n: ("chrome", k.split()) for n, k in _CHROME.items()}, **{n: ("spotify", k.split()) for n, k in _SPOTIFY.items()}, **{n: ("vscode", k.split()) for n, k in _VSCODE.items()}}
# (app, how its title must look). The END of a title counts: "youtube - Google Search" is another page
YOUTUBE = ("chrome", re.compile(r"(?:^|\W)youtube(?: - google chrome)?$", re.I))
SPOTIFY = ("spotify", re.compile(""))
CHESS = ("chrome", re.compile(r"(?:^|\W)chess\.com(?: - google chrome)?$|(?:play chess online|checs en ligne).*chess\.com", re.I))
CLICKS = (SPOTIFY, ("steam", re.compile("")), YOUTUBE, CHESS)
_SET_EV, _SET_KEY, _SET_ABS, _CREATE, _DESTROY = 0x40045564, 0x40045565, 0x40045567, 0x5501, 0x5502
_LEFT, _SET_REL, _WHEEL = 0x110, 0x40045566, 8


class _Device:
    def __init__(self, name, keys, screen=None, wheel=False):
        try:
            self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        except OSError:
            raise No("I can't reach the keyboard device, sir.") from None
        fcntl.ioctl(self.fd, _SET_EV, 1)
        for code in keys:
            fcntl.ioctl(self.fd, _SET_KEY, code)
        most = [0] * 64
        if wheel:
            fcntl.ioctl(self.fd, _SET_EV, 2)
            fcntl.ioctl(self.fd, _SET_REL, _WHEEL)
        if screen:
            fcntl.ioctl(self.fd, _SET_EV, 3)
            for axis in (0, 1):
                fcntl.ioctl(self.fd, _SET_ABS, axis)
                most[axis] = screen[axis] - 1
        os.write(self.fd, struct.pack("80sHHHHi", name, 6, 1, 1, 1, 0) + struct.pack("64i", *most) + bytes(3 * 64 * 4))
        fcntl.ioctl(self.fd, _CREATE)
        self.ready = time.monotonic() + 0.4  # the desktop needs a moment to see it

    def emit(self, kind, code, value):
        os.write(self.fd, struct.pack("llHHi", 0, 0, kind, code, value))
        if kind != 3:
            os.write(self.fd, struct.pack("llHHi", 0, 0, 0, 0, 0))

    def wait(self):
        time.sleep(max(0.0, self.ready - time.monotonic()))

    def close(self):
        fcntl.ioctl(self.fd, _DESTROY)
        os.close(self.fd)


_shared = None


@contextlib.contextmanager
def keyboard():
    """One keyboard for several presses: a new one costs 0.4 s."""
    global _shared
    if _shared:
        yield _shared
        return
    _shared = _Device(b"jarvis-keys", _KEYS.values())
    try:
        yield _shared
    finally:
        _shared.close()
        _shared = None


def send(shortcut, title=""):
    """Press it in the app it belongs to. No when another window is in front."""
    app, names = SHORTCUTS[shortcut]
    with keyboard() as board:
        board.wait()
        now = windows.front()
        if not windows.is_app(now, app) or flat(title) not in flat(now["title"]):
            raise No(f"{app.capitalize() if app != 'vscode' else 'VS Code'} isn't in front, sir, so I pressed nothing.")
        codes = [_KEYS[n] for n in names]
        for value, order in ((1, codes), (0, codes[::-1])):
            for code in order:
                board.emit(1, code, value)
                time.sleep(0.02)


def _checked(window, x, y, screen):
    """The spot must lie inside `window`, one of CLICKS, still in front with the same title."""
    now = windows.front()
    if not now or (now["app"], now["title"]) != (window["app"], window["title"]):
        raise No("Another window came to the front, sir, so I pressed nothing.")
    if not any(windows.is_app(now, app) and title.search(now["title"]) for app, title in CLICKS):
        raise No("I only click in Spotify, Steam, YouTube and Chess.com, sir.")
    left, top, width, height = now["geom"] or (0, 0, *screen)
    if not (left <= x < left + width and top <= y < top + height and 0 <= x < screen[0] and 0 <= y < screen[1]):
        raise No("That spot is outside the window, sir.")
    return now


def click(window, x, y, screen, then=None):
    """One left click on the screen at (x, y); `then` = a second spot right after it, for a chess piece and its square."""
    now = _checked(window, x, y, screen)
    mouse = _Device(b"jarvis-pointer", [_LEFT], screen)
    try:
        mouse.wait()
        for n, (across, down) in enumerate([(x, y)] + [then] * bool(then)):
            if n:
                _checked(window, across, down, screen)
            mouse.emit(3, 0, int(across))
            mouse.emit(3, 1, int(down))
            mouse.emit(0, 0, 0)
            time.sleep(0.12 if n else 0.25)
            mouse.emit(1, _LEFT, 1)
            time.sleep(0.06)
            mouse.emit(1, _LEFT, 0)
            time.sleep(0.1)
    finally:
        mouse.close()
    log(f"CLICK in {now['app']} at {int(x)},{int(y)}")


def scroll(window, x, y, screen, steps):
    """The mouse wheel over the spot (x, y): below 0 is down."""
    _checked(window, x, y, screen)
    mouse = _Device(b"jarvis-pointer", [_LEFT], screen, wheel=True)
    try:
        mouse.wait()
        mouse.emit(3, 0, int(x))
        mouse.emit(3, 1, int(y))
        mouse.emit(0, 0, 0)
        for _ in range(abs(steps)):
            mouse.emit(2, _WHEEL, 1 if steps > 0 else -1)
            time.sleep(0.015)
        time.sleep(0.1)
    finally:
        mouse.close()
