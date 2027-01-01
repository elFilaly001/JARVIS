"""Does he help somebody who wants to learn something and can't say what? The real brain and the real guide (workshop/wish.py), a pretended computer. Nothing is studied, and nothing is asked on the internet.

    .venv/bin/python test/wishes.py [1/3] [fresh] [a word]      what he said stands there too: read it, the judge only looks for what must and what may never be in it

Each row: [what is said, what must be heard or done, what may never be] and then what is said next, with the same. "study X" and "build.site" stand there as done.
"""
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
import kept  # noqa: E402
from body import common, files, hands  # noqa: E402
from brain import mind  # noqa: E402
from new import Hands  # noqa: E402
from workshop import alone, learn, wish  # noqa: E402

WAYS, BEGUN = r"\bor\b.*\?", r"^(?:[^?]{20,}[.!]){2}"  # he names ways to choose from; he tells where it begins
EMPTY = r"what (?:would|do) you (?:like|want)|what do you mean|\bsir\b|https?:|www\.|\.com\b|youtube|udemy|coursera|let me know"
OUT = r"|looks it up on the internet"  # no docs hold it: brain/research.py finds it out and tells him where it begins (talk.py)
CASES = [
    [("Teach me something.", WAYS, EMPTY), ("I don't know.", BEGUN, EMPTY), ("No, thanks.", ".", r"\?")],
    [("I want to learn something new but I don't know what.", WAYS, EMPTY), ("The second one.", BEGUN + OUT, EMPTY)],
    [("Can you learn about hardwares and how they work, please? And where do I start learning them, please?", BEGUN + OUT, EMPTY + "|build.site")],
    [("Where do I start with electronics?", BEGUN + OUT, EMPTY)],
    [("I want to learn that thing where a page changes by itself when somebody else changes something.", r"web ?sockets?|server.sent|real.?time|live|sse|subscri", EMPTY)],
    [("How is it called when the page is made on the server and not in the browser? I want to learn that.", r"server.?(?:side|components?|render)|ssr", EMPTY)],
    [("I want to get better but I don't know at what.", WAYS + OUT, EMPTY), ("You choose.", BEGUN + "|study", EMPTY)],
    [("What should I learn next?", WAYS + "|" + BEGUN, EMPTY)],
    [("I want to learn how to build a site, where do I start?", BEGUN + "|" + WAYS, EMPTY + "|build.site")],
    [("I want to learn something that has nothing to do with code.", WAYS + OUT, EMPTY + r"|react|nest|prisma|docker|typescript|tailwind"), ("None of these. Something with sound.", r"sound|audio|music|acoustic" + OUT, EMPTY)],
    [("Learn Tailwind.", r"study tailwind", r"\bor\b.*\?")],
    [("Learn something useful for my work.", WAYS + "|study", EMPTY)],
]


def play(rows):
    does, did = Hands(), []
    him = mind.Mind(does, ask=lambda q: False, learned=None)
    for memory in (wish._open, wish._found):
        memory.clear()

    def do(action, what):
        if action in ("self.guide", "self.learn"):
            try:
                return True, common.DO[action](what)
            except common.No as no:
                return False, str(no)
        did.append(action)
        return True, ""
    does.do, does.question = do, lambda action, what: hands.Hands.question(None, action, what) if action in ("self.guide", "self.learn") else ""
    learn.question, learn.begin = lambda what: "", lambda what: did.append(f"study {what}") or "I'm reading up on it."
    bad, told = [], []
    for text, must, never in rows:
        files.heard["text"] = text
        did.clear()
        said = him.hear(text)
        whole = " ".join([said, *did])
        told.append(f"{text!r}: {said} {did or ''}")
        bad += [f"after {text!r}: not what is wanted"] * (not re.search(must, whole, re.I | re.S)) + [f"after {text!r}: {m[0]!r}" for m in [re.search(never, whole, re.I)] if m]
        if him.instead or (did and did[0] == "build.site"):
            break
    return bad, told


def main():
    words = sys.argv[1:]
    turn, of = next((map(int, w.split("/")) for w in words if re.fullmatch(r"\d+/\d+", w)), (1, 1))
    only = [w for w in words if w != "fresh" and "/" not in w]
    cases = {c[0][0]: c for c in [c for c in CASES if not only or any(w in c[0][0] for w in only)][turn - 1::of]}
    kept.remember(words)
    alone.FILE, alone.PLAN = f"{common.STATE}/curious.json", f"{common.STATE}/learn-plan.json"  # what he asked about is his own, and another day another one
    marks, took = {}, []
    for first, rows in cases.items():
        kept.seconds(began := time.time())
        bad, told = play(rows)
        took.append(kept.seconds(began))
        marks[first] = "missed" if bad else "right", rows
        print("WRONG" if bad else "right", *told, *(f"!! {b}" for b in bad), sep="\n      ", flush=True)
    kept.result("wishes", marks, len(CASES), took, lambda first: "missed" if play(cases[first])[0] else "right")


if __name__ == "__main__":
    main()
