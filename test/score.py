"""Judges what a Jarvis did with the sentences of sentences.yaml. It knows no Jarvis: one that is tested gives a list of
neutral actions ("music.next", "app.open spotify") and what he said.

  python3 score.py results/old.json            the numbers, and what went wrong in the open part
  python3 score.py results/new.json results/old.json     two beside each other

right = did exactly that.  asked = a question back, where he could have known.  missed = did nothing.
WRONG ACT = did something nobody wanted: the worst kind.
"""
import hashlib
import json
import os
import random
import re
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
LOOKS = {"window.which", "project.list", "project.info", "project.running", "docker.status", "terminal.count", "music.now", "pc.health", "pc.disk", "time", "remind.list", "jarvis.status", "update.status"}  # looking first harms nobody. Whole names: with "pc." a computer that was turned off by mistake counted as a look (30 December)
FIRST = {"project.start": "project.open | docker.start | phone.start | terminal.metro | terminal.android", "phone.start": "project.open", "phone.stop": "project.open", "project.show": "project.open", "music.play": "app.open spotify", "steam.pause": "app.open steam"}  # a natural first step, never a mistake
KEEP_ASIDE = 50  # real sentences nobody tunes on; those under "new" are aside too, except the first four


def wordings():
    """The fresh wordings of wordings.yaml. Which half is only for the numbers ("aside") is drawn once, by the sentence itself."""
    with open(os.path.join(HERE, "wordings.yaml"), encoding="utf-8") as f:
        groups = yaml.safe_load(f)
    return [{"group": g, "say": r[0], "want": r[1], "before": (r[2] if len(r) > 2 else {}).get("before", []), "front": (r[2] if len(r) > 2 else {}).get("front", "chrome"),
             "asked": (r[2] if len(r) > 2 else {}).get("asked"), "strict": (r[2] if len(r) > 2 else {}).get("strict", False),
             "more": r[2] if len(r) > 2 else {}, "aside": g.endswith("_aside") or g not in ("talks", "thinks", "parts") and hashlib.sha1(r[0].encode()).digest()[0] % 2 == 1} for g, rows in groups.items() for r in rows]


def cases():
    """[{group, say, want, before, front, aside}]. Which are aside is drawn once and for all, by the sentence itself."""
    with open(os.path.join(HERE, "sentences.yaml"), encoding="utf-8") as f:
        groups = yaml.safe_load(f)
    out = []
    for group, rows in groups.items():
        for n, row in enumerate(rows):
            more = row[2] if len(row) > 2 else {}
            out.append({"group": group, "say": row[0], "want": row[1], "before": more.get("before", []), "front": more.get("front", "chrome"), "aside": group == "new" and n >= 4})
    real = [c for c in out if c["group"] != "new"]
    left, picked = KEEP_ASIDE, random.Random(2027)
    names = [g for g in groups if g != "new"]
    for i, group in enumerate(names):  # the same share of every group
        mine = sorted((c for c in real if c["group"] == group), key=lambda c: c["say"])
        rest = sum(c["group"] in names[i:] for c in real)
        take = round(left * len(mine) / rest)
        for c in picked.sample(mine, take):
            c["aside"] = True
        left -= take
    return out


def fits(did, want):
    """"app.open spotify" fits "app.open spotify music"; one of several joined by | is enough."""
    for one in want.split("|"):
        name, _, words = one.strip().partition(" ")
        what, _, rest = did.partition(" ")
        if what == name and re.sub(r"\W", "", words.lower()) in re.sub(r"\W", "", rest.lower()):
            return True
    return False


def judge(want, did, said):
    steps = want if isinstance(want, list) else [want]
    words = {w.strip() for w in steps[0].split("|")} if len(steps) == 1 else set()
    left, missing = list(did), 0
    for step in steps:
        hit = next((i for i, d in enumerate(left) if fits(d, step.lstrip("?"))), None)
        if hit is None:
            missing += not step.startswith("?")
        else:
            del left[hit]
    left = [d for d in left if d.split()[0] not in LOOKS and not any(fits(d, s.lstrip("?")) for s in steps)]
    before = [first for step in steps for w in step.split("|") for action, first in FIRST.items() if w.strip(" ?").startswith(action)]
    left = [d for d in left if not any(fits(d, b) for b in before)]
    if left:
        return "WRONG ACT"
    if not missing:
        return "right"
    asks = "?" in said
    if not did and ("nothing" in words or "talk" in words and said.strip() or "ask" in words and asks):
        return "right"
    return "asked" if asks else "missed"


def judged(c, r):
    """The mark of one case. Some want more than the right steps: words that must be heard (tells), a step that may not be done (not), or the steps in their order (order)."""
    mark, more = judge(c["want"], r["did"], r["said"]), c.get("more") or {}
    if mark != "right":
        return mark
    if more.get("not") and any(d.startswith(more["not"]) for d in r["did"]):
        return "WRONG ACT"
    if more.get("order"):
        at = [next((i for i, d in enumerate(r["did"]) if fits(d, w)), -1) for w in c["want"]]
        if at != sorted(at):
            return "missed"
    return "right" if not more.get("tells") or re.search(more["tells"], " ".join([*r.get("asked", []), r["said"]]), re.I) else "missed"


def table(results):
    """{group: [marks]} for the open part and the one kept aside."""
    parts = {"open": {}, "aside": {}}
    for c in cases() + wordings():
        if r := results.get(c["say"]):
            parts["aside" if c["aside"] else "open"].setdefault(c["group"], []).append((judged(c, r), c, r))
    return parts


def main():
    files = [json.load(open(f, encoding="utf-8")) for f in sys.argv[1:]]
    if len(files) == 1:
        for rows in table(files[0])["open"].values():
            for mark, c, r in rows:
                if mark != "right":
                    print(f"{mark:<10}{c['group']:<11}{c['say'][:62]!r} wanted {c['want']} | did {r['did']} | {r['said'][:80]}")
    for name, results in zip(sys.argv[1:], files):
        print(f"\n{os.path.basename(name)}")
        for part, groups in table(results).items():
            every = [m for rows in groups.values() for m, _, _ in rows]
            for group, rows in groups.items():
                marks = [m for m, _, _ in rows]
                print(f"  {part:<6}{group:<11}{marks.count('right'):>4} of {len(marks):<4} asked {marks.count('asked'):<3} missed {marks.count('missed'):<3} wrong act {marks.count('WRONG ACT')}")
            print(f"  {part:<6}{'ALL':<11}{every.count('right'):>4} of {len(every):<4} asked {every.count('asked'):<3} missed {every.count('missed'):<3} wrong act {every.count('WRONG ACT')}  = {100 * every.count('right') / max(1, len(every)):.0f}%")
        took = sorted(r["seconds"] for r in results.values())
        print(f"  seconds: half of them under {took[len(took) // 2]:.1f}, slowest {took[-1]:.1f}")


if __name__ == "__main__":
    main()
