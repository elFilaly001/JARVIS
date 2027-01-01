"""The sentences with words of their own: orders.yaml, and how its lines are read. No sentence stands in the code.

    short(text)        the sentence without the words that change nothing
    at_once(text)      (action, name) of an order he does without a thought, or None
    hears_of(text)     which kinds of actions he speaks of: the model is told only of these
"""
import difflib
import os
import re

import yaml

from .examples import plain

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "orders.yaml"), encoding="utf-8") as _f:
    LINES = yaml.safe_load(_f)
_ROMAN = {"ii": "2", "iii": "3", "iv": "4", "two": "2", "three": "3", "four": "4"}
_ONE = {"backend": r"back ?end", "frontend": r"front ?end", "database": r"data ?base", "databases": r"data ?bases", "playlist": r"play ?list", "playlists": r"play ?lists", "reset": r"re ?set"}  # one word or two: his ears write both


_WHERE = {"in", "on", "with", "from", "at", "about", "of", "like", "no", "not", "except"}  # "in VS Code" is where, not what
_ALWAYS = {"time", "work"}  # projects called like a word of every sentence: "make the login work" was sent back, because he had "said Work" (30 December)
_EVERYDAY = {"code", "files", "terminal", "chest", "door", "maps", "cs"} | _ALWAYS  # names that are words too


def _words(part):
    return "|".join(_ONE.get(w, re.escape(w)) for w in part.split("|"))


def _pattern(line):
    """A line of at_once as a pattern for a whole sentence."""
    out = ""
    for part in re.findall(r"\[[^\]]*\]|\S+", line):
        if part[0] == "[":
            out += "(?:(?:{}) )?".format("|".join(" ".join(_words(w) for w in p.split()) for p in part[1:-1].split("|")))
        elif part[0] == "{":
            out += rf"(?P<{part[1:-1].rstrip('~')}{'_near' if '~' in part else ''}>.+?) "
        else:
            out += f"(?:{_words(part)}) "
    return re.compile(out)


ORDERS = [(action, _pattern(line)) for action, lines in LINES["at_once"].items() for line in lines]
_FIRST = {w for lines in LINES["at_once"].values() for line in lines for w in re.sub(r"[\[\]]", "", line).split()[0].split("|") if "{" not in w}
_HEARD = [(re.compile(rf"\b{o}\b"), real) for real, others in LINES["heard_as"].items() for o in others]


def verb(word):
    """With his accent "open" is written down as "opened", "skip" as "skipped"."""
    for end in ("", "s", "es", "d", "ed"):
        stem = word.removesuffix(end)
        for one in (stem, stem[:-1] if len(stem) > 3 and stem[-2:-1] == stem[-1:] else stem):
            if one in _FIRST and word.endswith(end):
                return one
    return word


def _begun(text):
    """"O open CS2, please" took 13.7 s, because he had begun the first word twice (30 December)."""
    return re.sub(r"^(\w{1,3}) (?=\1\w)", "", text.strip())


def short(text):
    """What is left of a sentence without the words that change nothing."""
    text = f" {_begun(plain(text))} "
    for pattern, real in _HEARD:
        text = pattern.sub(real, text)
    for word in LINES["left_out"]:
        text = re.sub(rf" (?:{word} )+", " ", text)
    first, _, rest = _begun(text).partition(" ")
    return f"{verb(first)} {rest}".strip()


def begins(text):
    """Does this sentence begin like one of the instant orders? "Open the taxi project." """
    first = short(text).split()[:1]
    return bool(first) and first[0] in _FIRST and not text.rstrip().endswith("?")


def games_called(names, other):
    """{how he may call it, without spaces: game}: the whole name, without its number or "Remastered", its first words, its first letters with the number ("rdr2"). What fits two games fits none."""
    out = {}
    for game in names:
        words = [w for w in plain(re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[a-z])(?=I{2,3}\b)", " ", game.replace("'", ""))).split() if w != "the"]
        words = [_ROMAN.get(w, w) for w in words]
        number = words[-1] if words and words[-1].isdigit() else ""
        ways = {said_so(words[:n]) for n in range(2, len(words) + 1)} | {said_so(words)} | ({"".join(w[0] for w in words[:-1]) + number} if number and len(words) > 2 else set())
        ways |= {said_so(plain(w).split()) for w in other.get(game.lower(), [])}
        for way in ways:
            out[way] = game if out.get(way, game) == game else ""
    return out


def said_so(words):
    return "".join(_ROMAN.get(w, w) for w in words)


def fixed(text):
    """Is this one of the sentences without a name, like "skip"? Then it can't be a short order of his own."""
    return any(not pattern.groupindex and pattern.fullmatch(short(text) + " ") for _, pattern in ORDERS)


class Orders:
    """names(kind) -> the real names of "apps", "sites", "games", "projects"; other = {name: what he also calls it}."""

    def __init__(self, names, other, music):
        self.names, self.other, self.music = names, other, music

    def _called(self, kind):
        if kind == "focus":
            return {plain(n): "" for n in ("focus mode", *self.other["focus mode"])}
        names = self.music if kind == "music" else self.names(f"{kind}s")
        return {plain(o): n for n in names for o in (n, *self.other.get(n.lower(), []))}

    def _name(self, kind, said):
        """The real name behind what he said, None = there is none."""
        kind, near = kind.removesuffix("_near"), kind.endswith("_near")
        if kind == "game":
            return games_called(self.names("games"), self.other).get(said_so(said.split())) or None
        called = self._called(kind)
        if not near:
            return called.get(said)
        best = difflib.get_close_matches(said, [n for n in called if abs(len(n.split()) - len(said.split())) < (kind != "focus") + 1], 1, 0.85)
        return called[best[0]] if best else None

    def named(self, text, kind):
        """The real names of this kind that stand in his sentence, word for word."""
        said, kinds = f" {plain(text)} ", ("app", "project") if kind == "app or window" else (kind,)
        return {real for k in kinds for called, real in self._called(k).items() if f" {called} " in said}

    def left_out(self, text, whats, about="", thought=False):
        """A name in his sentence that stands in none of the steps, or "". about = what these actions do: an app or a site that is named there is not missing. thought = also the names that are words too: "Quit uh the door" was VS Code and not Dor."""
        said, has, about = f" {plain(text)} ", " ".join(plain(w) for w in whats), f" {plain(about.replace('.', ' '))} "
        for kind in ("app", "site", "project", "music"):
            for called, real in self._called(kind).items():
                if (thought and kind == "project" and called not in _ALWAYS or called not in _EVERYDAY) and (m := re.search(rf" (?:(\w+) )?(?:the |my )?{re.escape(called)} ", said)) and m[1] not in _WHERE and plain(real) not in has and called not in has and not (kind in ("app", "site") and f" {called} " in about):
                    return real
        return ""

    def at_once(self, text):
        said = plain(text)
        if re.search(r"\b(?:not|don|did|why)\b", said):
            return None
        corrects = re.search(r"\bno\b|\bi said\b", said)  # a name after it is a lesson: he looks at what went wrong before
        bare = short(text) + " "
        for action, pattern in ORDERS:
            if m := pattern.fullmatch(bare):
                if not m.groupdict():
                    return action, ""
                if corrects:
                    return None
                (kind, heard), = m.groupdict().items()
                if heard in LINES["think_about"] and action != "window.new":
                    return None
                if (name := self._name(kind, heard)) is not None:
                    return action, name
        return None

    def hears_of(self, text):
        text = f" {plain(text)} "
        return {kind for kind, lines in LINES["hears_of"].items() if any(all(self._there(part, text) for part in line.split()) for line in lines)}

    def _there(self, part, text):
        if part[0] == "-":
            return not re.search(rf" (?:{_words(part[1:])}) ", text)
        for one in part.split("|"):
            if one[0] != "{":
                if re.search(rf" (?:{_ONE.get(one, re.escape(one))}) ", text):
                    return True
            elif one == "{focus~}":
                words = text.split()
                if any(self._name("focus_near", " ".join(pair)) is not None for pair in zip(words, words[1:])):
                    return True
            elif any(f" {n} " in text for n in self._called(one[1:-1]) if n not in _ALWAYS):
                return True
        return False
