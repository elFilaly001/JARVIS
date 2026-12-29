"""His own short orders: "when I say movie time, set the volume to 40 and open Netflix". The idea is from OpenUltron.

They stand in state/routines.yaml, one line each: `movie time: set the volume to 40, then open netflix`. He can change that file with any editor.
Only the words are kept, never an action: when he says "movie time", the brain hears the long sentence. So every permission and every question stays.
"""
import difflib
import re

import yaml

from .common import No, STATE, does, listed, log, read, write
from .files import heard
from .memory import _NEVER

FILE, MOST = f"{STATE}/routines.yaml", 40
_HEAD = "# What you say: what Jarvis then does. Change or delete what you like, he reads it anew every time.\n"


def plain(text):
    return " ".join(re.findall(r"[a-z0-9]+", str(text).lower().replace("'", "")))


def every():
    try:
        rows = yaml.safe_load(read(FILE)) or {}
    except yaml.YAMLError:
        log("BROKEN state/routines.yaml can't be read")
        return {}
    return {plain(k): " ".join(str(v).split()) for k, v in rows.items() if plain(k) and v} if isinstance(rows, dict) else {}


def meant(text):
    """The long sentence behind a short one, or ""."""
    rows, said = every(), plain(text)
    if said in rows:
        return rows[said]
    near = difflib.get_close_matches(said, [n for n in rows if len(n) >= 8], 1, 0.88)  # heard a little wrong
    return rows[near[0]] if near else ""


def _save(rows):
    write(FILE, _HEAD + yaml.safe_dump(rows, allow_unicode=True, sort_keys=False, width=1000))


@does("routine.keep")
def keep(what):
    from brain import orders  # noqa: PLC0415  (the brain is loaded after the body)
    from voice import name  # noqa: PLC0415
    short, _, order = what.partition(":")
    short, order = plain(short), " ".join(order.split()).strip(" .")
    if not short or not order:
        raise No("Say it like this, sir: when I say movie time, open Netflix.")
    if not set(short.split()) <= set(plain(heard.get("text", "")).split()):
        raise No("I'm not sure about the short name, sir. Say it once more?")
    if len(short) < 4 or len(short.split()) > 6 or orders.fixed(short) or name.answer(short) in ("yes", "no", "nod") or name.BYE.match(short) or name.NOTHING.match(short):
        raise No(f"{short.capitalize()} means something else already, sir. Choose another name.")
    if _NEVER.search(order):
        raise No("I don't keep passwords, keys or numbers like that, sir.")
    rows = every()
    if len(rows) >= MOST and short not in rows:
        raise No("I have forty of those already, sir. Take one out first.")
    _save({**rows, short: order[:300]})
    return f"Noted, sir. When you say {short}, I'll {order}."


@does("routine.list")
def tell(_=""):
    rows = every()
    return " ".join(f"{n.capitalize()}: {o}." for n, o in list(rows.items())[:6]) if rows else "You haven't taught me any yet, sir."


@does("routine.forget")
def forget(what):
    rows = every()
    near = [n for n in rows if n == plain(what)] or difflib.get_close_matches(plain(what), list(rows), 1, 0.6)
    if not near:
        raise No(f"Which one, sir: {listed(list(rows)[:5])}?" if rows else "You haven't taught me any yet, sir.")
    _save({n: o for n, o in rows.items() if n != near[0]})
    return f"Forgotten, sir: {near[0]}."
