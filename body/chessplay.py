"""Starting a new game on Chess.com: his page for it comes to the front and the green start button is pressed, with the time he chose last.

The button is found by its colour, the model reads the words on it, and the list STARTS decides. The board is never looked at: help in a game that is going on would be cheating.
"""
import re
import time

import numpy as np

from brain import llm

from . import apps, keys, look, windows
from .common import No, SETTINGS, STATE, does, launch, until

PAGE = "https://www.chess.com/play/online"
KNOWN = f"{STATE}/buttons.npz"  # the buttons the model has read once, and their words
STARTS = re.compile(r"^\W*(?:start(?: game)?|play|new game|new \d+ min|jouer|commencer(?: la partie)?|nouvelle partie|nouvelle en \d+ min)\W*$", re.I)
TITLE = re.compile(r"(?:play chess online|checs en ligne).*chess\.com", re.I)  # the page in English and in French


def _here(window):
    return bool(window) and windows.is_app(window, "chrome") and bool(TITLE.search(window["title"]))


def _blocks(mask, least):
    """Every filled rectangle at least that wide with the height of a button: [(left, top, right, bottom)]."""
    found, before = [], []
    for y in np.flatnonzero(mask.sum(axis=1) >= least):
        edge = np.flatnonzero(np.diff(np.concatenate([[0], mask[y].astype(np.int8), [0]])))
        for x0, x1 in zip(edge[::2], edge[1::2], strict=True):
            if x1 - x0 < least or any(a <= x0 + 9 and x1 - 9 <= c and t <= y <= d for a, t, c, d in found):
                continue
            before = [b for b in before if y - b[2] <= 6]
            if sum(abs(b[0] - x0) < 12 and abs(b[1] - x1) < 12 for b in before) < 4:  # five rows of the same width, then it is one
                before.append((x0, x1, y))
                continue
            side, end = mask[:, x0 + 14:x0 + 24].mean(axis=1) > 0.8, y  # beside the words the button is filled all the way down
            while end + 1 < len(side) and side[end + 1]:
                end += 1
            if 28 <= end - y + 5 <= 130 and x1 - x0 > 2.5 * (end - y):
                found.append((int(x0), int(y) - 4, int(x1), int(end)))
    return found


def buttons(rgb):
    """The wide green buttons, then the grey ones: after a game the big green one is the review, and the new game is grey. The squares of a green board are never as wide."""
    r, g, b = (rgb[:, :, i].astype(np.int16) for i in range(3))
    green = (g > r + 25) & (g > b + 45) & (g > 110)
    grey = (abs(r - g) < 6) & (abs(g - b) < 9) & (g > 45) & (g < 75)
    dark = lambda x0, x1, y: 0 <= y < len(g) and np.median(g[y, x0:x1]) < 45  # noqa: E731
    return _blocks(green, 200) + [(x0, y0, x1, y1) for x0, y0, x1, y1 in _blocks(grey, 180) if dark(x0, x1, y0 - 8) and dark(x0, x1, y1 + 10)]  # a grey button lies on a darker panel


def _small(cut):
    """The words of a button (they are white) in one small size, to know it again."""
    n, m = (np.linspace(0, size - 1, to).astype(int) for size, to in zip(cut.shape[:2], (40, 160), strict=True))
    light = cut[np.ix_(n, m)].min(axis=2).astype(np.int16)
    return light > (int(light.max()) + int(np.median(light))) / 2


def _read(cut):
    """The words on a button. Each one is read by the model only once."""
    try:
        with np.load(KNOWN) as f:
            seen, words = list(f["seen"]), list(f["words"])
    except (OSError, ValueError, KeyError):
        seen, words = [], []
    small = _small(cut)
    for one, word in zip(seen, words, strict=True):
        if (one ^ small).sum() < 0.3 * max((one | small).sum(), 1):
            return str(word)
    word = llm.form(look.message("One button of a web page. Copy the words on it exactly, in their own language. No words: \"none\".", look.png(cut)),
                    {"type": "object", "required": ["words"], "properties": {"words": {"type": "string", "maxLength": 60}}}, 40)["words"].strip()
    np.savez(KNOWN, seen=np.array([*seen, small][-40:]), words=np.array([*words, word][-40:]))
    return word


def _start_button(window):
    """The one button that starts a game, or None. The model only reads; which words start a game is decided here ("Bilan" once was "starts a new game" for it)."""
    rgb = look._pixels(window)
    for x0, y0, x1, y1 in buttons(rgb)[:8]:
        if STARTS.match(_read(rgb[y0:y1, x0:x1])):
            return (x0, y0, x1, y1), rgb.shape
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
