"""What stands where in Spotify and YouTube, told by the program itself as it tells a screen reader: names and places in half a second instead of nine of looking.

It only answers when it was started with --force-renderer-accessibility (settings.yaml has it). Without that, or in any doubt, the answer is None and click.py looks as before.
Read by the Python of the system, which has the library for it (gi):   /usr/bin/python3 body/names.py spotify "Title of the window"
"""
import difflib
import json
import os
import re
import sys
import time

SECONDS = 2.5  # longer than this is no quicker than looking
FLAG = "--force-renderer-accessibility"
_PRESS = {"button", "toggle button", "link", "entry", "combo box", "check box", "page tab", "menu item", "radio button", "list item"}
_ROWS = {"table row", "heading", "landmark", "check menu item"}  # the last: a playlist in the menu "Add to playlist"; its tick stands where the part of the page does


def same_window(name, title):
    """Chrome says more here than in the title of the window: "<page> - High memory usage - 857 MB - Google Chrome - <profile>"."""
    page, chrome, _ = title.rpartition(" - Google Chrome")
    return name == title or bool(chrome) and name.startswith(page + " - ") and chrome in name[len(page):]


# ---- in the Python of the system ----
def _tell(app, title):
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi
    clean = lambda text: re.sub("[\u200e\u200f\u061c\u202a-\u202e\u2066-\u2069]", "", text or "")
    end, out, desk = time.time() + SECONDS, [], Atspi.get_desktop(0)
    for i in range(desk.get_child_count()):
        program = desk.get_child_at_index(i)
        try:
            if not program or app not in os.path.realpath(f"/proc/{program.get_process_id()}/exe"):
                continue
            windows = [w for n in range(program.get_child_count()) if (w := program.get_child_at_index(n)) and same_window(clean(w.get_name()), title)]
        except Exception:  # noqa: BLE001  (a program that just closed)
            continue
        stack = [(w, False, "") for w in windows[:1]]
        while stack:
            if time.time() > end:
                return []
            thing, inside, part = stack.pop()
            try:
                role, name = thing.get_role_name(), clean(thing.get_name())
                inside = inside or role == "document web"
                if role == "landmark":
                    part = name
                if inside and name and role in _PRESS | _ROWS | {"static"} and thing.get_state_set().contains(Atspi.StateType.SHOWING):
                    if role != "static":
                        box = thing.get_component_iface().get_extents(Atspi.CoordType.WINDOW)
                        tick = role == "check menu item" and ("checked" if thing.get_state_set().contains(Atspi.StateType.CHECKED) else "not checked")
                        out.append([role, name[:200], box.x, box.y, box.width, box.height, tick or part])
                    elif name in ("Sponsored", "Ad"):
                        out.append(["advert", name, 0, 0, 0, 0, part])
                stack += [(child, inside, part) for n in reversed(range(thing.get_child_count())) if (child := thing.get_child_at_index(n))]
            except Exception:  # noqa: BLE001  (the page changed while it was read)
                continue
    return out


# ---- in Jarvis ----
def read(app, title):
    """[[role, name, left, top, width, height, part of the page]] in the pixels of the window, [] when it tells nothing."""
    from .common import run
    worked, said = run("/usr/bin/python3", os.path.abspath(__file__), app, title, seconds=SECONDS + 1.5)
    try:
        return json.loads(said) if worked else []
    except ValueError:
        return []


_NTH = {w: n for n, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth".split(), 1)}
_COUNTED = re.compile(rf"^(?:the )?(?:({'|'.join(_NTH)})|(\d+)(?:st|nd|rd|th)) (song|track|video|movie)s?$|^(?:the )?(?:song|track|video) (?:number )?(\d+)$", re.I)
_SEARCH = re.compile(r"^(?:the )?search(?: (?:bar|field|box))?$", re.I)
_TAIL = re.compile(r"\s+(?:button|link|tab|icon|sign|playlist|artist|album|channel|song|track|video|page|picture|cover)$", re.I)
_PLACE = re.compile(r"\b(?:left|right|top|bottom|middle|last|next to|under|above|below|red|green|blue|big|small|one|other)\b", re.I)


def _words(text):
    return re.findall(r"\w+", re.sub(r"['\u2019]", "", text.lower()))


_IS_A = re.compile(r"^(.+?)(?: Pinned)? (?:Playlist|Album|Single|EP|Artist|Podcast|Radio|Audiobook)(?: \u2022.*)?$")  # "Adele Artist", "Liked Songs Pinned Playlist \u2022 ..."


def _rows(things):
    """The lines of a list of songs: wide and low. A card of an album is a "table row" too, but nearly square."""
    return [t for t in things if t[0] == "table row" and t[4] > 500 and t[5] < 90]


def _titles(thing, things):
    """What stands there to be read: Spotify calls a card "Currents Tame Impala", and its line "Currents"."""
    name = thing[1]
    out = [name, re.sub(r"\s*(?:\(.*|\[.*| [-|] .*)$", "", name)]
    if m := _IS_A.match(name):
        out.append(m[1])
    out += [t[1] for t in things if t[0] == "table row" and abs(t[2] - thing[2]) < 4 and abs(t[3] - thing[3]) < 4 and name.startswith(t[1])]
    return [_words(t) for t in out]


def _songs(things):
    """[(title, play button)] from top to bottom: the button of a row says "Play <song> by <artist>"."""
    rows = _rows(things)
    out = [(m[1], t) for t in things if t[0] == "button" and (m := re.match(r"(?:Play|Pause) (.+) by .+$", t[1])) and any(r[3] <= t[3] + t[5] / 2 <= r[3] + r[5] for r in rows)]
    return sorted(out, key=lambda x: x[1][3])


def song(ways, things, words, bare):
    """The play button of the song he named, or of the first one by the artist he named; None when none of them is it. `ways`: how it may be written (music._ways)."""
    seen = [t for t in things if not _hidden(t, things) and not _covered(t, things)]
    by_him = None
    for _, button in _songs(seen):
        title, artist = re.match(r"(?:Play|Pause) (.+) by (.+)$", button[1]).groups()
        for t in (words(title), bare(title)):
            if {t, f"{t} {words(artist)}", f"{t} by {words(artist)}"} & set(ways):
                return button
        if by_him is None and {words(artist), *(words(a) for a in artist.split(","))} & set(ways):
            by_him = button
    return by_him


def liked(things):
    """The first of his liked songs, when that page is there."""
    return choose("the first song", things, "spotify") if any(t[0] == "heading" and t[1] == "Liked Songs" for t in things) else None


def _covered(thing, things):
    """Does it lie under an open menu, or under the suggestions of the search field? The page still tells it, but a click would press what is on top."""
    x, y = thing[2] + thing[4] / 2, thing[3] + thing[5] / 2
    within = lambda b, more=0: b[0] - more <= x <= b[2] + more and b[1] - more <= y <= b[3] + more
    box = lambda t: (t[2], t[3], t[2] + t[4], t[3] + t[5])
    menu, lists = [box(t) for t in things if t[0] == "menu item"], []
    for field in (t for t in things if t[0] in ("entry", "combo box")):
        under = [box(t) for t in things if t[0] == "list item" and abs(t[2] - field[2]) < 60 and t[3] >= field[3] + field[5]]
        if under:
            lists.append((field[2], field[3] + field[5], field[2] + field[4], max(b[3] for b in under)))
            menu += under
    if thing[0] in ("menu item", "list item") or thing[0] == "button" and any(within(b) for b in menu):  # one of its own lines
        return False
    items = [box(t) for t in things if t[0] == "menu item"]
    if items:
        lists.append((min(b[0] for b in items), min(b[1] for b in items), max(b[2] for b in items), max(b[3] for b in items)))
    return any(within(b, 30) for b in lists) and thing[0] not in ("entry", "combo box")


def choose(what, things, page):
    """The one thing he means, or None in any doubt: then he looks, or asks."""
    thing = _choose(what, things, page)
    return None if thing and _covered(thing, things) else thing


def _hidden(t, things):
    """Behind the bar at the bottom, the view at the right, or scrolled up behind the search bar: it is in the list, but a click would hit something else."""
    x, y = t[2] + t[4] / 2, t[3] + t[5] / 2
    return y < (64 if t[6] else 0) or any(b[2] <= x <= b[2] + b[4] and b[3] <= y <= b[3] + b[5] and not t[6].startswith("Now playing")
                                          for b in things if b[0] == "landmark" and b[1] in ("Now playing bar", "Now playing view"))


def _choose(what, things, page):
    what = what.strip(" .!?")
    hidden = lambda t: _hidden(t, things)
    free = [t for t in things if t[0] in _PRESS and t[4] > 3 and t[5] > 3 and not hidden(t)]
    if _SEARCH.match(what):
        fields = [t for t in free if t[0] in ("entry", "combo box")]
        return fields[0] if len(fields) == 1 else None
    songs = _songs([t for t in things if not hidden(t)])
    if m := _COUNTED.match(what):
        n = _NTH.get((m[1] or "").lower()) or int(m[2] or m[4])
        if page == "spotify" and songs:
            return songs[n - 1][1] if 0 < n <= len(songs) and _first(things, songs) else None
        if page == "youtube" and not any(t[0] == "advert" for t in things):  # adverts don't count, and code can't tell which one it is
            heads = [t for t in things if t[0] == "heading"]
            videos = sorted((t for t in free if t[0] == "link" and t[3] > 150 and any(h[1] == t[1] and abs(h[3] - t[3]) < 15 for h in heads)), key=lambda t: (t[3] // 40, t[2]))
            return videos[n - 1] if 0 < n <= len(videos) else None
        return None
    asked = _words(_TAIL.sub("", re.sub(r"^(?:on )?(?:the |my )", "", what, flags=re.I)))
    if not asked or len("".join(asked)) < 3 or _PLACE.search(what):
        return None
    for title, button in songs:
        if _words(title) == asked:
            return button
    best, found = 0, []
    for t in free:
        titles = _titles(t, things)
        there = min(filter(None, titles), key=len, default=[]) if page == "spotify" else titles[0]  # not the description: "Travis Scott" is no Daily Mix 1 with him in it
        points = 4 if asked in titles else 3 if there[:len(asked)] == asked and len(asked) > 1 else 2 if len(asked) > 1 and set(asked) <= set(there) \
            else 1 if difflib.SequenceMatcher(None, "".join(asked), "".join(there)).ratio() > 0.85 else 0
        if points > best:
            best, found = points, []
        if points and points == best:
            found.append(t)
    if not found or best < 4 and len({" ".join(_words(t[1])) for t in found}) > 1:  # two different things fit
        return None
    return max(found, key=lambda t: t[4] * t[5])


def _first(things, songs):
    """Is the list at its beginning? Further down, the third song on the screen is not the third song."""
    top = [r for r in _rows(things) if any(r[3] <= b[3] + b[5] / 2 <= r[3] + r[5] for _, b in songs)]  # not the line "# Title Album"
    return bool(top) and any(t[0] in ("heading", "button") and t[3] + t[5] <= min(r[3] for r in top) and t[3] > 90 and (t[0] == "heading" or t[1] == "Play") for t in things) and songs[0][1][3] <= min(r[3] for r in top) + max(r[5] for r in top)


if __name__ == "__main__":
    print(json.dumps(_tell(sys.argv[1], sys.argv[2])))
