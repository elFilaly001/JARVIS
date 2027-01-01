"""Two small measurements of brain/research.py, with the model and without the internet.

    .venv/bin/python test/matter.py held     does the second look find what isn't so, and leave alone what is? (about a minute)
    .venv/bin/python test/matter.py stays    does he take every answer for one, however short, and let go at an order? (three minutes)

PLACE=0..3 in front says which place of the model it takes. After every change to UNDERSTAND, HOLD or `_held`; the sentences stand in test/matter.yaml.
"""
import os
import random
import sys
import tempfile
import time

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from body import common  # noqa: E402

common.STATE = tempfile.mkdtemp()
from brain import llm, research  # noqa: E402

research.log = lambda *_: None
llm.PLACE = int(os.environ.get("PLACE", "1"))


class _Hands:
    def likes(self):
        return "Games: Stardew Valley\nHe builds software himself, with: Next.js"


class _Mind:
    hands, tell, said, speak = _Hands(), None, [], None


def _matter(case):
    one = research.Matter()
    one.goal, one.him, one.said, one.owner = case["goal"], list(case["him"]), list(case.get("said", [])), False
    return one


def held(cases):
    missed, touched, wrong, fine = 0, 0, 0, 0
    for case in cases:
        rows = [(line, True) for line in case["fine"]] + [(line, False) for line in case["wrong"]]
        random.Random(7).shuffle(rows)
        now = f"\n\nHE SAYS NOW\n\"{case['asked']}\"\nYou take it like this: {case['asked']}\nWhat he knows and can do: a beginner"
        for n in range(0, len(rows), 5):  # as many as he says at once
            one, odd = _matter(case), []
            one.notes = [{"says": s, "words": s, "who": "x", "date": "2026-11-02", "official": False, "sides": 1, "url": ""} for s in case["notes"]]
            one._held(_Mind, [(line, "") for line, _ in rows[n:n + 5]], now, one._about(_Mind) + now, odd)
            for line, right in rows[n:n + 5]:
                hit = next((o for o in odd if o.startswith(f'"{line}"')), "")
                wrong, fine, missed, touched = wrong + (not right), fine + right, missed + (not right and not hit), touched + bool(right and hit)
                if right == bool(hit):
                    print("  TOUCHED" if right else "  MISSED ", hit or line)
    print(f"{missed} of {wrong} wrong ones missed, {touched} of {fine} right ones touched")
    return missed


def stays(cases):
    lost, stuck = 0, 0
    for case in cases:
        for line, here in [(x, True) for x in case["stays"]] + [(x, False) for x in case["leaves"]]:
            got = _matter(case)._understand(_Mind, line, False)["elsewhere"]
            if here == bool(got):
                lost, stuck = lost + here, stuck + (not here)
                print("  LOST " if here else "  STUCK", line, "->", got or "an answer")
    print(f"{lost} of {sum(len(c['stays']) for c in cases)} answers lost, {stuck} of {sum(len(c['leaves']) for c in cases)} orders and goodbyes taken for an answer")
    return lost


if __name__ == "__main__":
    what, began = sys.argv[1] if sys.argv[1:] else "held", time.time()
    with open(f"{HERE}/matter.yaml", encoding="utf-8") as f:
        cases_ = yaml.safe_load(f)
    bad = held(cases_["held"]) if what == "held" else stays(cases_["talks"])
    print(f"{time.time() - began:.0f} s")
    sys.exit(bool(bad))
