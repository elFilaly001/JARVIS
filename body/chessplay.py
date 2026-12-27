"""Starting a new game on Chess.com: his page for it comes to the front and the green start button is pressed, with the time he chose last.

The button is found by its colour, and the model only reads the words on it. The board is never looked at: help in a game that is going on would be cheating.
"""
import re
import time

import numpy as np

from brain import llm

from . import apps, keys, look, windows
from .common import No, SETTINGS, STATE, does, launch, until

PAGE = "https://www.chess.com/play/online"
KNOWN = f"{STATE}/start-buttons.npz"  # the start buttons the model has read once
TITLE = re.compile(r"(?:play chess online|checs en ligne).*chess\.com", re.I)  # the page in English and in French


def _here(window):
    return bool(window) and windows.is_app(window, "chrome") and bool(TITLE.search(window["title"]))


def buttons(rgb):
    """Every wide green button: [(left, top, right, bottom)]. The squares of a green board are never as wide as this."""
    r, g, b = (rgb[:, :, i].astype(np.int16) for i in range(3))
    green, found, rows = (g > r + 25) & (g > b + 45) & (g > 110), [], {}
    for y in np.flatnonzero(green.sum(axis=1) > 200):
        edge = np.flatnonzero(np.diff(np.concatenate([[0], green[y].astype(np.int8), [0]])))
        x0, x1 = max(zip(edge[::2], edge[1::2], strict=True), key=lambda e: e[1] - e[0])
        if x1 - x0 >= 200:
            rows[int(y)] = (int(x0), int(x1))
    for y, (x0, x1) in rows.items():
        if any(a <= x0 + 9 and x1 - 9 <= c and t <= y <= d for a, t, c, d in found) or not all(abs(rows.get(y + i, (0, 0))[0] - x0) < 12 for i in range(5)):
            continue
        side, end = green[:, x0 + 14:x0 + 34].mean(axis=1) > 0.8, y  # beside the words the button is green all the way down
        while end + 1 < len(side) and side[end + 1]:
            end += 1
        if 28 <= end - y <= 130 and (x1 - x0) > 2.5 * (end - y):
            found.append((x0, y, x1, end))
    return found


def _small(cut):
    """A button in one small size, to know it again."""
    n, m = (np.linspace(0, size - 1, to).astype(int) for size, to in zip(cut.shape[:2], (40, 160), strict=True))
    return cut[np.ix_(n, m)].mean(axis=2)


def _known(cut):
    try:
        with np.load(KNOWN) as f:
            return any(abs(one - _small(cut)).mean() < 5 for one in f["starts"])
    except (OSError, ValueError, KeyError):
        return False


def _keep(cut):
    try:
        with np.load(KNOWN) as f:
            old = list(f["starts"])
    except (OSError, ValueError, KeyError):
        old = []
    np.savez(KNOWN, starts=np.array([*old, _small(cut)][-12:]))


def _start_button(window):
    """The one button that starts a game, or None."""
    rgb = look._pixels(window)
    schema = {"type": "object", "required": ["it"], "properties": {"it": {"type": "string", "enum": ["starts a new game", "something else"]}}}
    for box in buttons(rgb):
        x0, y0, x1, y1 = box
        if _known(rgb[y0:y1, x0:x1]):  # the model reads each button only once
            return box, rgb.shape
        words = "One button of Chess.com. What does it do? \"Start Game\", \"Play\", \"Commencer la partie\", \"Nouvelle en 5 min\" and \"Jouer\" start a new game. A free trial, a purchase, a message or anything else is something else."
        if llm.form(look.message(words, look.png(rgb[y0:y1, x0:x1])), schema, 20)["it"] == "starts a new game":
            _keep(rgb[y0:y1, x0:x1])
            return box, rgb.shape
    return None


def _behind():
    """The page may be open in a tab that is not in front: that one, not one more."""
    if not any(windows.is_app(w, "chrome") for w in windows.every()):
        return False
    with keys.keyboard():
        return apps.walk(lambda title: bool(TITLE.search(title)))


@does("chess.play")
def start(_=""):
    if not windows.bring(_here) and not _behind():
        launch(*SETTINGS["apps"]["chrome"]["open"].split(), PAGE)
        if not until(lambda: _here(windows.front()), 12, 0.3):
            raise No("The page of Chess.com didn't open, sir.")
        time.sleep(2)  # the panel with the button comes a moment after the page
    window, spot = windows.front(), None
    for _i in range(3):
        if not _here(window) or (spot := _start_button(window)):
            break
        time.sleep(1.5)
        window = windows.front()
    if not spot:
        raise No("The page is open, sir, but I see no start button. Is a game running already?")
    (x0, y0, x1, y1), shape = spot
    look.tap(window, shape, (x0 + x1) / 2, (y0 + y1) / 2)
    gone = lambda: not _here(now := windows.front()) or not any(abs(b[0] - x0) < 9 and abs(b[1] - y0) < 9 for b in buttons(look._pixels(now)))
    if not until(gone, 3, 0.5):
        return "I pressed it, sir. It may still look for an opponent."
    return ""
