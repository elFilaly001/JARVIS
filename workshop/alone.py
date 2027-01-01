"""Learning by himself, when nobody needs him.

He keeps what you asked about and what he had no answer to (state/curious.json: subjects, and at most 30 open questions; only on this PC). In a quiet moment he studies ONE
subject of these, or one your projects are built with, from pages of the official docs on this computer that he hasn't read yet, the same way as after "learn X".
He goes on the internet by himself only for the weekly look for new versions (newer.py, your order of 28 December): when he has no docs of something, he asks you, when you ask him what he learned.

What you want him to learn over some days stands in state/learn-plan.json and comes first: [{"learn": "prisma", "about": "cli migrate", "online": false}, ...]. "online": true only for what you said yes to.
"asked": true = you ordered it and something came in between; "now": true = it comes right after what he is learning at this moment.
A round is taken out when it is finished; one that was broken off (a game) comes again at the end, three times at most, and then he tells it. What you stop yourself counts as no try.

Two threads write into these two files (you ask something while he learns): only through _changed() and _plan(), else one of them takes back what the other wrote.
"""
import contextlib
import json
import os
import re
import threading
import time
from collections import Counter

from body import files
from body.common import STATE, No, behind, busy, does, later, listed, log, projects, read_json, write_json
from brain import llm

from . import model
from .cage import SETTINGS

_lock = threading.RLock()

FILE, PLAN = f"{STATE}/curious.json", f"{STATE}/learn-plan.json"
_NO_IDEA = re.compile(r"\bI(?: do not|'m not| don't| can't| am not) (?:really )?(?:know|sure|tell|find|have (?:any|that|notes))\b|\bno (?:idea|clue)\b|\bbeats me\b|\bthe foggiest\b", re.I)
_PRIVATE = re.compile(r"password|token|secret|\bkey\b|\b\d{6,}\b", re.I)
_USED = {"next": "nextjs", "react": "react", "@nestjs/core": "nestjs", "prisma": "prisma", "tailwindcss": "tailwind", "typescript": "typescript", "expo": "expo", "react-native": "react-native", "mongoose": "mongoose", "mongodb": "mongodb", "@nestjs/mongoose": "mongodb", "pg": "postgres"}


def _kept():
    return {"asked": {}, "words": {}, "open": [], "tried": {}, "offered": [], "offers": [], **read_json(FILE, {})}


@contextlib.contextmanager
def _changed():
    """What he keeps, to change something in it: read, changed and written in one go."""
    with _lock:
        kept = _kept()
        yield kept
        write_json(FILE, kept)


def _plan(change):
    """The plan after change(rows)."""
    with _lock:
        before = read_json(PLAN, [])
        if (rows := change(before)) != before:
            write_json(PLAN, rows)


def _others(rows, row):
    """The rows that are about something else."""
    what = lambda r: (r["learn"], r.get("about", ""), r.get("update"))  # noqa: E731
    return [r for r in rows if what(r) != what(row)]


def _bare(row):
    return {k: v for k, v in row.items() if k != "now"}


def first(row, waits=True):
    """He ordered it himself: it comes before all else, and with waits as soon as what he learns now is done."""
    def change(rows):
        rows, row_ = _others(rows, row), {**_bare(row), "asked": True, **({"now": True} if waits else {})}
        before = [r for r in rows if r.get("now")]
        return [*before, row_, *(r for r in rows if r not in before)]
    _plan(change)


def next_asked():
    """The next one that waits for its turn now, or None. It stays in the plan until it is finished."""
    with _lock:
        row = next((r for r in read_json(PLAN, []) if r.get("now")), None)
        if row:
            _plan(lambda rows: [_bare(r) if r == row else r for r in rows])
    return row and _bare(row)


def not_now():
    """He said stop: what was waiting behind it is for a quiet moment."""
    _plan(lambda rows: [_bare(r) for r in rows])


def finished(row):
    _plan(lambda rows: _others(rows, row))


def step_aside():
    """What he learns by himself makes room for what you ask for. It is no try, and comes again."""
    from . import learn
    while "alone" in busy:
        learn._stop["now"] = True
        time.sleep(0.3)


def enough():
    """"Stop learning": this round ends, and no other one begins by itself today. What you ask for he still learns."""
    from . import learn
    learn._stop["now"] = True
    if "alone" in busy:
        with _changed() as kept:
            kept["enough"] = time.strftime("%Y-%m-%d")


def lately():
    """What he asked about and had no answer to, in his words: for finding out what he would like to learn (wish.py)."""
    kept = _kept()
    return list(dict.fromkeys([*kept["offers"], *(words[-1] for words in kept["words"].values() if words)]))[-12:]


def asked_about(text, tag):
    """He asked something about this subject."""
    if tag:
        with _changed() as kept:
            kept["asked"][tag] = kept["asked"].get(tag, 0) + 1
            if len(text) < 200 and not _PRIVATE.search(text):
                kept["words"][tag] = [*(w for w in kept["words"].get(tag, []) if w != text), text][-8:]  # so the pages he studies are about this


def answered(question, answer):
    """A question he had no answer to is kept: that is what he looks at in a quiet moment."""
    if _NO_IDEA.search(answer) and 3 <= len(question.split()) <= 40 and not _PRIVATE.search(question):
        with _changed() as kept:
            kept["open"] = [*(q for q in kept["open"] if q != question), question][-30:]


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


def _sift():
    """Goes through the questions he had no answer to, once a day: which subjects would answer them? What he has docs of goes into his plan, the rest he names when you ask what he learned.
    Until 1 January this came only after everything else was learned, so never."""
    from . import learn
    kept = _kept()
    asked = list(kept["open"])
    if not asked or time.time() - kept.get("offer at", 0) < 86400:
        return
    got = llm.patient([{"role": "system", "content": "These questions of one man had no answer. Which of them are about a programming language, library or tool whose official docs would answer it? subject = its plain name, one to three words. An empty list when none is: "
                                                     "never a person, a private matter, news, music, a game, or something on his computer, and never words that make no sense."}, {"role": "user", "content": json.dumps(asked, ensure_ascii=False)}],
                      {"type": "object", "additionalProperties": False, "required": ["subjects"], "properties": {"subjects": {"type": "array", "maxItems": 3, "items": {"type": "string", "maxLength": 40}}}}, 80)["subjects"]
    found = [s for s in dict.fromkeys(x.strip().lower() for x in got) if s and s not in kept["offered"]]
    here = [s for s in found if learn._subject(s)[1] and not learn.question(s)]
    for subject in here:
        _, tag, focus, _ = learn._subject(subject)
        _plan(lambda rows, row={"learn": tag, "about": focus}: [*rows, row] if len(_others(rows, row)) == len(rows) else rows)
    with _changed() as kept:
        kept["offer at"] = time.time()
        kept["open"] = [q for q in kept["open"] if q not in asked]
        kept["offered"] = [*kept["offered"], *found][-60:]
        kept["offers"] = [*kept["offers"], *(s for s in found if s not in here)][-5:]


def _offer():
    """When you ask what he learned: one subject he had no answer about and has no docs of. He asks before he looks for them."""
    from . import learn
    if not _kept()["offers"]:
        return
    with _changed() as kept:
        subject = kept["offers"].pop(0)
    later(f"You asked me about {subject} and I had no answer. Should I read its docs on GitHub?", lambda: learn.begin(subject))


def _saying(subject):
    """"What are you learning?" got "Nothing at the moment", and then "something by myself" (31 December)."""
    if "alone" in busy:
        busy["alone"] = f"learning {subject} by myself"


def _planned():
    """The next round of your plan. True when there was one."""
    from . import build, learn, newer
    with _lock:
        plan = read_json(PLAN, [])
        if not plan:
            return False
        row = _bare(plan[0])
        tries = row.get("tried", 0) + 1
        write_json(PLAN, [*plan[1:], *([{**row, "tried": tries}] if tries < 3 else [])])  # before he begins: whatever happens to him, it comes again
    tag = row["learn"]
    back = lambda: _plan(lambda rows: [row, *_others(rows, row)])  # noqa: E731
    _saying(f"{'what is new in ' if row.get('update') else ''}{learn.called(row)}")
    try:
        if row.get("update"):  # a new version: newer.py
            learn._stop["now"] = False
            told = newer.study(row, learn._stop_here)
            finished(row)
            _tell(told)
            return True
        said = learn.study(tag, row.get("tag", tag), row.get("about", ""), row.get("version"), bool(row.get("online")), *([row["repo"]] if row.get("repo") else []))
    except build.Stopped:
        back()  # you stopped it, or asked for something else: that was no try of his
        return True
    except learn.Later:  # GitHub wants a pause: that was no try either
        _plan(lambda rows: [*_others(rows, row), row])
        log(f"ALONE {tag} waits for GitHub")
        return True
    except (No, *learn.BROKE) as problem:  # a game took the card, or no internet: nothing you need to hear
        log(f"ALONE broke off {tag}: {str(problem)[:150]}")
        if tries >= 3:
            _tell(f"I tried three times to learn {learn.called(row)}, and it broke off each time. So I took it out of my plan.")
        return True
    if said.startswith("I've stopped"):
        back()
        return True
    finished(row)
    _news(tag, said)
    return True


def _tell(line):
    """Said when you ask what he learned, or for the day."""
    if line:
        with _changed() as kept:
            kept["news"] = [*kept.get("news", []), line][-20:]


def _look():
    """The weekly look for new versions."""
    from . import newer
    try:
        said = newer.check()
    except No as why:  # no internet: nobody asked, so nobody needs to hear it
        return log(f"ALONE {why}")
    if "up to date" not in said:
        _tell(said)


def _news(tag, said):
    from . import learn
    if said.startswith("I've learned"):
        _tell([tag.replace("-", " "), read_json(learn.KNOWN, {})[tag]["last"]["kept"]])


def study():
    """One quiet lesson. Said only when you ask."""
    from . import learn
    try:
        _sift()
        if not _planned() and (tag := next_subject()):
            _chosen(tag)
    except (No, *learn.BROKE) as problem:  # until 1 January a game in the middle of it was told as "Something went wrong"
        log(f"ALONE broke off: {type(problem).__name__}: {str(problem)[:150]}")


def _chosen(tag):
    """A round about a subject he chose himself."""
    from . import learn
    before = _kept()["tried"].get(tag, 0)
    with _changed() as kept:
        kept["tried"][tag] = time.time()
    _saying(tag.replace("-", " "))
    done = False
    try:
        said = learn.study(tag, tag, "")
        done = not said.startswith("I've stopped")
    finally:
        if not done:  # broken off: it may be chosen again today
            with _changed() as kept:
                kept["tried"][tag] = before
    if said.startswith("I found nothing"):  # every page of it is read
        rows = read_json(learn.KNOWN, {})
        rows[tag] = {**rows.get(tag, {}), "empty": 2}
        write_json(learn.KNOWN, rows)
    _news(tag, said)


def news():
    """What he learned since you last asked, once, in one sentence. Never by himself: it came behind "Shutting down, sir." and into a game (30 December)."""
    if not _kept().get("news"):
        return ""
    with _changed() as kept:
        said = kept.pop("news", [])
    learned_, told = Counter(), []
    for one in said:
        if isinstance(one, str):
            told.append(one)
        else:
            learned_[one[0]] += one[1]
    if learned_:
        rows = learned_.most_common()
        about = [f"{n} about {tag}" for tag, n in rows[:4]] + ([f"{sum(n for _, n in rows[4:])} about {len(rows) - 4} other subject{'s' * (len(rows) > 5)}"] if len(rows) > 4 else [])
        many, _, rest = about[0].partition(" ")
        told.insert(0, f"While you were away I learned {listed([f'{many} thing{"s" * (many != "1")} {rest}', *about[1:]])}.")
    return " ".join([*told[:1], *told[1:][-2:]])


def _today():
    """[the day, seconds he learned by himself on it, when the last round ended]. Kept in the file: a restart is no new day."""
    was = _kept().get("today", [])
    return was if was and was[0] == time.strftime("%Y-%m-%d") else [time.strftime("%Y-%m-%d"), 0, was[2] if was else 0]


def _timed():
    began, (day, spent, _) = time.time(), _today()
    llm.waited["seconds"] = 0.0
    try:
        return study()
    finally:
        took = max(0, time.time() - began - llm.waited["seconds"])  # an evening of playing in the middle of a round was counted as learning
        with _changed() as kept:
            kept["today"] = [day, round(spent + took), time.time()]


def watch(quiet_for, free):
    """In the background: quiet_for() = seconds since you last talked, free() = no game, no call, not asleep."""
    from . import newer
    looked = 0
    while True:
        time.sleep(60)
        try:
            _, spent, ended = _today()
            quiet = quiet_for() > SETTINGS["quiet_minutes"] * 60 and not busy and free()
            if quiet and newer.due() and time.time() - looked > 6 * 3600:  # no internet: again in six hours
                looked = time.time()
                log("ALONE looks for new versions")
                behind("alone", "looking for new versions", _look)
            elif quiet and SETTINGS["learn_alone"] and _kept().get("enough") != time.strftime("%Y-%m-%d") and spent < SETTINGS["learn_minutes_a_day"] * 60 and time.time() - ended > SETTINGS["lesson_pause"] * 60 and model.heat() < SETTINGS["go_on_at"]:
                log("ALONE a quiet moment")
                behind("alone", "learning something by myself", _timed)
        except Exception as problem:  # one bad minute must not end his learning until the next restart
            log(f"ALONE could not look for a quiet moment: {type(problem).__name__}: {str(problem)[:150]}")


def _about(asked):
    """What he learned about the one subject you name: a few of his lessons, in words. "" when you name none or he has none of it."""
    from . import learn, practice
    for tag in learn.skills_for(asked):
        rows = read_json(f"{learn.SKILLS}/{tag}/lessons.json", [])
        if rows and (some := practice._best(rows, asked) or rows[-4:]):
            return files._tell(asked, f"What you, Jarvis, did wrong before with {tag.replace('-', ' ')} and can do now: a few of your {len(rows)} lessons. Name two of them, in plain words, each with how it is done right", practice.told(some)[:6000])
    return ""


@does("self.learned")
def learned(_=""):
    from . import learn
    asked = files.heard["text"]
    if not re.search(r"\b(?:next|now|currently|will)\b", asked, re.I) and (told := _about(asked)):
        return told
    rows = read_json(learn.KNOWN, {})
    good = sorted((n for n in rows if os.path.exists(f"{learn.SKILLS}/{n}/SKILL.md")), key=lambda n: (rows[n].get("day", ""), rows[n].get("at", 0)))
    names = [n.replace("-", " ") for n in good]
    now = [busy[n] for n in ("learn", "alone") if n in busy]
    plan = [r for r in read_json(PLAN, []) if not any(learn.called(r) in saying for saying in now)]
    nxt = f"{learn.called(plan[0])}, and {len(plan) - 1} more in my plan" if len(plan) > 1 else learn.called(plan[0]) if plan else "" if now else next_subject().replace("-", " ")
    told = [f"I'm {listed(now)}."] if now else []
    told.append(news())
    told.append("I haven't kept a lesson yet." if not names else f"I've studied {listed(names)}." if len(names) < 4 else f"I've studied {len(names)} subjects, the last ones were {listed(names[-3:])}.")
    told.append(f"Next, when it's quiet: {nxt}." if nxt and SETTINGS["learn_alone"] else "")
    _offer()
    return " ".join(filter(None, told))
