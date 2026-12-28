"""The song that plays goes into one of his playlists, or out of it (his order of 28 December 2026), through Spotify's own menu "Add to playlist".

Spotify tells the names in that menu and which playlists have a tick (names.py); without that nothing is pressed. Nothing is typed, no playlist is made or deleted.
A song that is in none of his lists has another button there, which first puts it into the liked songs: that tick is taken off again in the same menu.
"""
import difflib
import re
import time

from . import keys, look, music, names, windows
from .common import No, SETTINGS, does, flat, until

LIKED = "Liked Songs"
_ROW = "check menu item"


def _things(window):
    return names.read("spotify", window["title"])


def _menu(things):
    """{playlist: its line} as far as the menu shows it, {} when it isn't open."""
    field = next((t for t in things if t[0] == "entry" and t[1] == "Find a playlist"), None)
    return {t[1]: t for t in things if t[0] == _ROW and t[1]} if field else {}


def _button(things, *called):
    return next((t for t in things if t[0] == "button" and t[1] in called), None)


def _named(what):
    """What he may mean: the name itself, and other names of the same playlist ("It Is What It Is" is Iris War Iris)."""
    said = flat(re.sub(r"\b(?:my|the|playlist)\b", " ", what, flags=re.I)) or flat(what)
    said = "likedsongs" if said in ("liked", "likes", "favorites", "favourites") else said
    saved = {flat(n): u for n, u in SETTINGS["music"].items()}
    known = said if said in saved else next(iter(difflib.get_close_matches(said, saved, 1, 0.8)), "")
    return [said, *(n for n, u in saved.items() if known and u == saved[known])]


def which(what, there):
    """The name in the menu that he means, or None."""
    called = {flat(n) or n: n for n in there}
    for way in _named(what):
        if way in called:
            return called[way]
    near = difflib.get_close_matches(_named(what)[0], called, 2, 0.8)
    return called[near[0]] if len(near) == 1 else None


def _press(window, thing):
    look.tap(window, look._pixels(window).shape[:2], thing[2] + thing[4] / 2, thing[3] + thing[5] / 2)


def _inside(row, things):
    """Can this line be pressed, or is it half under the edge of the list? The list ends above the button Cancel or Done."""
    end, top = _button(things, "Cancel", "Done"), next(t for t in things if t[1] == "Find a playlist")
    return bool(end) and top[3] + top[5] < row[3] + row[5] / 2 < end[3] - 20


def _wheel(window, row, steps):
    keys.scroll(window, *look.place(window, look._pixels(window).shape[:2], row[2] + row[4] / 2, row[3] + row[5] / 2), look.SETTINGS["screen"], steps)
    time.sleep(0.4)


def _look_for(window, what):
    """(the line of this playlist or None, all lines seen {name: line}). What doesn't stand there now is looked for from the top of the list to its end."""
    seen, up = {}, False
    for _ in range(20):
        things = _things(window)
        rows = _menu(things)
        name = which(what, rows) if what else None
        if name and _inside(rows[name], things):
            return rows[name], {**seen, **rows}
        middle = [r for r in rows.values() if _inside(r, things)]
        if not middle or up and not set(rows) - set(seen):
            break
        if up:
            seen.update(rows)
        _wheel(window, middle[-1], -2 if up else 60)
        up = True
    return None, seen


def _set(window, name, want):
    """Presses the line and looks whether the tick changed."""
    row, _ = _look_for(window, name)
    if not row:
        return False
    if (row[6] == "checked") != want:
        _press(window, row)
        return bool(until(lambda: (r := _menu(_things(window)).get(row[1])) and (r[6] == "checked") == want, 3, 0.2))
    return True


def _open(window, button):
    """Opens the menu. The button stands behind the title, so with a new song it moves: 28 December one click missed it."""
    for _ in range(2):
        _press(window, button)
        if until(lambda: _menu(_things(window)), 2.5, 0.3):
            return True
        button = _button([t for t in _things(window) if t[6].startswith("Now playing: ")], "Add to playlist") or button
    return False


def _change(what, want):
    song = music.playing()
    if not song:
        raise No("Nothing is playing in Spotify, sir.")
    was = windows.front()
    if not windows.bring(lambda w: windows.is_app(w, "spotify")):
        raise No("Spotify has no window open, sir.")
    time.sleep(0.5)
    window, open_ = windows.front(), False
    try:
        things = _things(window)
        bar = [t for t in things if t[0] == "button" and t[6].startswith("Now playing: ")]
        button = _button(bar, "Add to playlist", "Add to " + LIKED)
        if not button:
            raise No("I don't see the playlist button of Spotify, sir, so I changed nothing.")
        fresh = button[1] != "Add to playlist"  # it is in no list of his at all
        if fresh and not want:
            raise No(f"{song['title']} is in none of your playlists, sir.")
        if fresh:
            _press(window, button)
            button = until(lambda: _button([t for t in _things(window) if t[6].startswith("Now playing: ")], "Add to playlist"), 4, 0.3)
            if not button:
                raise No("Spotify didn't take it, sir.")
        if not (open_ := _open(window, button)):
            raise No("The list of your playlists didn't open, sir.")
        if (now := music.playing()) is None or now["id"] != song["id"]:
            raise No("The song changed just now, sir, so I changed nothing. Say it once more.")
        if not what:  # out of the one it is in
            _, seen = _look_for(window, "")
            ticked = [n for n, r in seen.items() if r[6] == "checked"]
            mine = [n for n in ticked if n != LIKED] or ticked
            if len(mine) != 1:
                raise No(f"Out of which one, sir? It is in {' and '.join(mine)}." if mine else f"{song['title']} is in none of your playlists, sir.")
            what = mine[0]
        row, _ = _look_for(window, what)
        if not row:
            raise No(f"I don't see a playlist of yours called {what}, sir.")
        name = row[1]
        if (row[6] == "checked") == want and not (fresh and name == LIKED) and (cancel := _button(_things(window), "Cancel")):
            _press(window, cancel)  # nothing to do? Look again in a new menu: right after a new song a tick was once an old one (28 December)
            time.sleep(0.4)
            if not (open_ := _open(window, button)) or not (row := _look_for(window, name)[0]):
                raise No("The list of your playlists didn't open, sir.")
        if (row[6] == "checked") == want and not (fresh and name == LIKED):
            return f"{song['title']} {'was in' if want else 'is not in'} {name}{' already' if want else ''}, sir."
        if not _set(window, name, want) or fresh and name != LIKED and not _set(window, LIKED, False):
            raise No("Spotify didn't take it, sir.")
        fresh = False
        if done := _button(_things(window), "Done"):
            _press(window, done)
            if not until(lambda: not _menu(_things(window)), 4, 0.3):
                raise No("Spotify didn't take it, sir.")
            open_ = False
        return f"{song['title']} is {'in' if want else 'out of'} {name} now, sir."
    finally:
        # Cancel takes back what was ticked in this menu. Only a song that went into the liked songs on the way has to come out again, and that needs Done.
        if open_:
            last = "Done" if fresh and _set(window, LIKED, False) else "Cancel"
            if end := _button(_things(window), last):
                _press(window, end)
            time.sleep(0.3)
        if was and not windows.is_app(was, "spotify"):
            windows.bring(lambda w: (w["app"], w["title"]) == (was["app"], was["title"]))


@does("music.add")
def add(what):
    if not what.strip():
        raise No("Into which playlist, sir?")
    return _change(what, True)


@does("music.remove")
def remove(what):
    return _change(what, False)
