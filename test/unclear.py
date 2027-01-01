"""Does he recommend something when nobody tells him what to do? Hard, unclear sentences, a pretended computer, nothing is done for real.

    .venv/bin/python test/unclear.py           the open ones, with what he said: read it, the judge only knows whether there is a recommendation
    .venv/bin/python test/unclear.py aside     the ones kept aside: only the numbers      1/4 = every fourth one      fresh = ask all of it anew      a word = only the cases with it

Right = he names one thing of this computer (or does a harmless one at once), not more than MOST words, without an empty "What do you mean?"; and a "yes" after it does just that.
"""
import os
import re
import sys
import time

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
import kept  # noqa: E402
from body import clock  # noqa: E402
from brain import mind  # noqa: E402
from new import SAYS, Hands, neutral  # noqa: E402
from score import LOOKS  # noqa: E402

MOST = 55
FREE = LOOKS | {"terminal.error", "screen.look", "file.read", "file.explain", "project.about", "flaws.more", "error.more", "steam.status", "self.status", "self.learned", "news.list", "chess.review", "folder.list", "day.brief"}  # it tells him something and changes nothing


SAYS["screen.look"] = "VS Code shows mailer.ts of Dor. In the terminal below stands: Error: Cannot find module 'nodemailer'."


class Habits:
    """What he does on most days, as habits.py would say it."""
    def words(self):
        return "often: site.open chess.com, music.play, game.start Counter-Strike 2; at this hour mostly: site.open chess.com"

    def only(self, actions):
        pass

    def add(self, what):
        pass


def _offers(him, asked, said):
    """What he recommends, as steps: what a yes would do, and what he asked before he did it."""
    return [neutral(a, w) for a, w in him.unsure] if "?" in said or asked else []


def play(c):
    """([what is wrong], what was said and done)."""
    hands, asked = Hands(), []
    him = mind.Mind(hands, ask=lambda q: asked.append(q) or False, learned=None, habits=Habits() if c.get("habits") else None)
    hands.front = c.get("front", "chrome")
    for before in c.get("before", ()):
        him.hear(before)
    clock._half.clear()
    hands.did, bad = [], []
    said = him.hear(c["say"])
    did, offer = [neutral(*d) for d in hands.did], _offers(him, asked, said)
    told = [f"{said}   [did {did}, offers {offer}, asked {asked}]"]
    if wrong := [d for d in did if d.split()[0] not in FREE and not re.match(c.get("may", "$."), d)]:
        bad.append(f"DONE without a yes: {wrong}")
    good = [d for d in [*did, *offer] if re.match(c["offer"], d)] or (c.get("words") and re.search(c["words"], said, re.I))
    if not good and not any(re.search(c["offer"], f"{a} ") for q in asked for a in [q]):
        bad.append("no recommendation that fits")
    if c.get("not") and any(re.match(c["not"], d) for d in [*did, *offer]):
        bad.append("he said that he doesn't want that")
    if len(said.split()) > MOST:
        bad.append(f"{len(said.split())} words")
    if re.search(r"\bsir\b|let me know|happy to|how can i help", said, re.I):
        bad.append("like a waiter")
    for answer, want in (c.get("then") or {}).items():
        hands.did, before = [], offer
        more = him.hear(answer)
        did = [neutral(*d) for d in hands.did]
        told.append(f"   {answer!r}: {more}   [did {did}, offers {_offers(him, asked, more)}]")
        if want == "other":
            new = _offers(him, asked, more)
            if did or not new or set(new) & set(before):
                bad.append("no other recommendation")
        elif want == "nothing" and did or want != "nothing" and not any(re.match(want, d) for d in did):
            bad.append(f"after {answer!r} he did {did}")
    return bad, told


def main():
    words = sys.argv[1:]
    part = "aside" if "aside" in words else "open"
    turn, of = next((map(int, w.split("/")) for w in words if re.fullmatch(r"\d+/\d+", w)), (1, 1))
    only = [w for w in words if w not in ("aside", "open", "fresh") and "/" not in w]
    with open(f"{HERE}/unclear.yaml", encoding="utf-8") as f:
        every = yaml.safe_load(f)[part]
    cases = [c for c in every if not only or any(w in c["say"] for w in only)][turn - 1::of]
    kept.remember(words)
    mind.log = lambda *_: None
    marks, took, by = {}, [], {c["say"]: c for c in cases}

    def mark(say):
        try:
            bad, told = play(by[say])
        except Exception as problem:  # noqa: BLE001
            bad, told = [f"CRASH {type(problem).__name__}: {problem}"], []
        return ("WRONG ACT" if any(b.startswith("DONE") for b in bad) else "missed" if bad else "right"), bad, told
    for c in cases:
        kept.seconds(began := time.time())
        good, bad, told = mark(c["say"])
        took.append(kept.seconds(began))
        marks[c["say"]] = good, c
        if part == "open":
            print(f"{good:<10}{c['say']}", *(f"          {t}" for t in told), *(f"          !! {b}" for b in bad), sep="\n", flush=True)
    kept.result("unclear" + "_aside" * (part == "aside"), marks, len(every), took, lambda say: mark(say)[0])


if __name__ == "__main__":
    main()
