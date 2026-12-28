"""Learning by himself, when nobody needs him.

He keeps what you asked about and what he had no answer to (state/curious.json: subjects, and at most 30 open questions; only on this PC). In a quiet moment he studies ONE
subject of these, or one your projects are built with, from pages of the official docs on this computer that he hasn't read yet, the same way as after "learn X".
He never goes on the internet by himself: when he has no docs of something, he asks you.
"""
import json
import os
import re
import time

from body.common import STATE, behind, busy, does, later, listed, log, projects, read_json, write_json
from brain import llm

from . import model
from .cage import SETTINGS

FILE = f"{STATE}/curious.json"
_NO_IDEA = re.compile(r"\bI(?: do not|'m not| don't| can't| am not) (?:really )?(?:know|sure|tell|find|have (?:any|that|notes))\b", re.I)
_PRIVATE = re.compile(r"password|token|secret|\bkey\b|\b\d{6,}\b", re.I)
_USED = {"next": "nextjs", "react": "react", "@nestjs/core": "nestjs", "prisma": "prisma", "tailwindcss": "tailwind", "typescript": "typescript", "expo": "expo", "react-native": "react-native", "mongoose": "mongoose", "mongodb": "mongodb", "@nestjs/mongoose": "mongodb", "pg": "postgres"}


def _kept():
    return {"asked": {}, "words": {}, "open": [], "tried": {}, "offered": [], **read_json(FILE, {})}


def asked_about(text, tag):
    """He asked something about this subject."""
    if tag:
        kept = _kept()
        kept["asked"][tag] = kept["asked"].get(tag, 0) + 1
        if len(text) < 200 and not _PRIVATE.search(text):
            kept["words"][tag] = [*(w for w in kept["words"].get(tag, []) if w != text), text][-8:]  # so the pages he studies are about this
        write_json(FILE, kept)


def answered(question, answer):
    """A question he had no answer to is kept: that is what he looks at in a quiet moment."""
    if _NO_IDEA.search(answer) and 3 <= len(question.split()) <= 40 and not _PRIVATE.search(question):
        kept = _kept()
        kept["open"] = [*(q for q in kept["open"] if q != question), question][-30:]
        write_json(FILE, kept)


def next_subject():
    """What is asked most and what the projects are built with, but every round studied makes a subject less urgent. "" = nothing left."""
    from . import learn, packages
    have, kept = learn.subjects(), _kept()
    used = []
    for folder in projects().values():
        for here in [folder, *(f"{folder}/{d}" for d in os.listdir(folder) if d[0] != "." and d != "node_modules")]:
            pack = read_json(f"{here}/package.json", {})
            used += [tag for lib, tag in _USED.items() if lib in {**pack.get("dependencies", {}), **pack.get("devDependencies", {})}]
    rank = {t: 10 * kept["asked"].get(t, 0) + used.count(t) for t in {*kept["asked"], *used} if t in have}
    done, tried = read_json(learn.KNOWN, {}), {}
    for tag in rank:
        row = done.get(tag, {})
        rounds = row.get("rounds", 0)  # what he "studied" before 28 December has none: that exam was too easy to find anything
        if row.get("empty", 0) < 2 or kept["tried"].get(tag, 0) < time.time() - 30 * 86400:  # twice nothing to learn: not again for a month
            tried[tag] = rank[tag] / (1 + rounds) ** 2
    ready = learn.read_json(learn.KNOWN, {})
    tried |= {t: p for t, p in packages.worth(ready).items() if t not in tried and kept["tried"].get(t, 0) < time.time() - 86400}
    return max(tried, key=tried.get, default="")


def _offer():
    """Of the questions he had no answer to: a subject whose docs he could read, when you say yes. At most one offer a day."""
    kept = _kept()
    if not kept["open"] or time.time() - kept.get("offer at", 0) < 86400:
        return
    kept["offer at"] = time.time()
    got = llm.form([{"role": "system", "content": "These questions had no answer. Is one of them about a programming language, library or tool whose official docs would answer it? subject = its plain name, one to three words. Empty when none is: "
                                                  "never a person, a private matter, news, or something on his computer."}, {"role": "user", "content": json.dumps(kept["open"], ensure_ascii=False)}],
                   {"type": "object", "additionalProperties": False, "required": ["subject"], "properties": {"subject": {"type": "string", "maxLength": 40}}}, 40)["subject"].strip()
    kept["open"] = []
    if got and got.lower() not in kept["offered"]:
        from . import learn
        kept["offered"] = [*kept["offered"], got.lower()][-60:]
        later(f"You asked me about {got} and I had no answer, sir. Shall I read its docs on GitHub?", lambda: learn.learn(got))
    write_json(FILE, kept)


def study():
    """One quiet lesson. Said only when you next talk to him."""
    from . import learn
    tag = next_subject()
    if not tag:
        return _offer()
    kept = _kept()
    kept["tried"][tag] = time.time()
    write_json(FILE, kept)
    said = learn.study(tag, tag, "")
    if said.startswith("I found nothing"):  # every page of it is read
        done = read_json(learn.KNOWN, {})
        done[tag] = {**done.get(tag, {}), "empty": 2}
        write_json(learn.KNOWN, done)
    if said.startswith("I've learned"):
        kept = _kept()
        kept["news"] = [*kept.get("news", []), f"While you were away I practised {tag}, sir, and learned {read_json(learn.KNOWN, {})[tag]['last']['kept']} things I did wrong before."][-3:]
        write_json(FILE, kept)
    return None


def news():
    """What he learned since you last talked, once."""
    kept = _kept()
    said = kept.pop("news", [])
    if said:
        write_json(FILE, kept)
    return " ".join(said[-2:])


def watch(quiet_for, free):
    """In the background: quiet_for() = seconds since you last talked, free() = no game, no call, not asleep."""
    began = []
    while True:
        time.sleep(60)
        began = [t for t in began if time.time() - t < 86400]
        if SETTINGS["learn_alone"] and len(began) < SETTINGS["lessons_a_day"] and quiet_for() > SETTINGS["quiet_minutes"] * 60 and not busy and free() and model.heat() < SETTINGS["go_on_at"]:
            began.append(time.time())
            log("ALONE a quiet moment")
            behind("alone", "learning something by myself", study)


@does("self.learned")
def learned(_=""):
    from . import learn
    rows = read_json(learn.KNOWN, {})
    good = [n.replace("-", " ") for n in rows if os.path.exists(f"{learn.SKILLS}/{n}/SKILL.md")]
    nxt = next_subject()
    return (f"I've studied {listed(good)}, sir." if good else "I haven't kept a lesson yet, sir.") + (f" Next, when it's quiet: {nxt}." if nxt and SETTINGS["learn_alone"] else "")
