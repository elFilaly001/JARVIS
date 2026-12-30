"""His own sentences with what was right. The most similar ones go with every request: this is how he gets better without training.

examples.yaml        written by hand from real sentences:  - [sentence, what is right, {before: what was said just before}]
state/examples.yaml  learned from corrections ("no, I meant ..."); a file to read and to edit

"What is right" is a list of steps ("music.next", "app.open claude"), or one of: talk, question, unclear, noise.
Similar is measured in groups of three letters, so a misheard word still finds its brother ("skilled this music").
"""
import difflib
import json
import math
import os
import re
from collections import Counter

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
LEARNED = os.path.join(os.path.dirname(HERE), "state", "examples.yaml")
KINDS = ("talk", "question", "unclear", "noise")
MOST = 500  # learned ones kept


def plain(text):
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())


def _parts(text):
    text = f"  {plain(text)}  "
    return Counter(text[i:i + 3] for i in range(len(text) - 2)) + Counter({w: 2 for w in text.split()})


def _read(path):
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [{"say": r[0], "right": r[1] if isinstance(r[1], list) else [r[1]], "before": (r[2] if len(r) > 2 else {}).get("before", "")} for r in yaml.safe_load(f) or []]


class Examples:
    def __init__(self, learned=LEARNED):
        self.learned, self.rows = learned, _read(os.path.join(HERE, "examples.yaml")) + (_read(learned) if learned else [])
        self._weigh()

    def _weigh(self):
        self.bags = [_parts(r["say"]) for r in self.rows]
        seen = Counter(k for b in self.bags for k in b)
        self.rare = {k: math.log(1 + len(self.bags) / n) for k, n in seen.items()}
        self.long = [self._length(b) for b in self.bags]

    def _length(self, bag):
        return math.sqrt(sum((n * self.rare.get(k, 1)) ** 2 for k, n in bag.items())) or 1

    def like(self, text, most, never=()):
        """The most similar ones, the best last. `never`: sentences left out (the test leaves out the one it asks)."""
        bag, never = _parts(text), {plain(n) for n in never}
        size = self._length(bag)
        marks = [(sum(n * b[k] * self.rare.get(k, 1) ** 2 for k, n in bag.items() if k in b) / size / long, i) for i, (b, long) in enumerate(zip(self.bags, self.long)) if plain(self.rows[i]["say"]) not in never]
        return [self.rows[i] for mark, i in sorted(marks, reverse=True)[:most] if mark > 0.05][::-1]

    def same(self, text, never=()):
        """[the row of nearly this sentence], or []."""
        rows = self.like(text, 1, never)
        return rows if rows and difflib.SequenceMatcher(None, plain(text), plain(rows[0]["say"])).ratio() > 0.8 else []

    def knows(self, text, action, never=()):
        """Has he said nearly this before, and was this action right then?"""
        return any(s.split()[0] == action for r in self.same(text, never) for s in r["right"])

    def add(self, say, right, before=""):
        """A correction becomes an example. The same sentence again takes the place of the old one."""
        if not self.learned:
            return
        rows = [r for r in _read(self.learned) if plain(r["say"]) != plain(say)][-MOST + 1:] + [{"say": say, "right": right, "before": before}]
        os.makedirs(os.path.dirname(self.learned), exist_ok=True)
        with open(self.learned + ".new", "w", encoding="utf-8") as f:
            f.write("# Learned from corrections. Take a line out and he forgets it.\n")
            f.writelines(f"- {json.dumps([r['say'], r['right'], {'before': r['before']}], ensure_ascii=False)}\n" for r in rows)
        os.replace(self.learned + ".new", self.learned)
        self.__init__(self.learned)


def shown(row):
    """An example as the model sees it."""
    right = row["right"]
    if right[0] in KINDS:
        what = f'kind "{right[0]}", no steps'
    else:
        what = "steps " + json.dumps([dict(zip(("do", "what"), (s.split(" ", 1) + [""])[:2])) for s in right], ensure_ascii=False)
    return (f'(before: "{row["before"]}") ' if row["before"] else "") + f'"{row["say"]}" -> {what}'
