"""What he could do when he was last kept, so that only the new Jarvis is tested and never the old one again (user, 1 January 2027: "create a file where you keep the results and the score ... just compare the new results with the file").

    .venv/bin/python test/kept.py                       the newest runs beside what is kept
    .venv/bin/python test/kept.py keep [open aside ...]  these results are the kept ones from now on. Only after they were looked at

SCORES.md is the table for people, kept.json holds every case. new.py, together.py and plans.py call `result` at the end of a run: it says what got better and what got worse.
He answers the same question differently now and then, so a case whose mark changed is asked twice more, and two of three count.
What the model answered is kept too (results/answers-*.jsonl): a question that is letter for letter the same is not asked again, so after most changes only a few sentences need the model. "fresh" behind a test = ask everything anew, for example after a change of the model's settings or to see his speed.
"""
import atexit
import collections
import contextlib
import copy
import datetime
import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.dirname(HERE)
sys.path[:0] = [p for p in (HOME, HERE) if p not in sys.path]
from body import common  # noqa: E402
from brain import llm, research  # noqa: E402
from workshop import model  # noqa: E402

KEPT, TABLE, RESULTS = f"{HERE}/kept.json", f"{HERE}/SCORES.md", f"{HERE}/results"
TESTS = {"open": "sentences he really heard", "aside": "the same, kept aside", "practice": "fresh wordings and whole talks", "check": "fresh wordings, kept aside", "thinks": "hard ones: if, later, not that one", "thinks_aside": "hard ones, kept aside",
         "parts": "several things in one sentence", "parts_aside": "several things, kept aside", "handover": "does the planner hear all he said?", "handover_aside": "the same, kept aside", "changes": "plans for a change in a project", "changes_aside": "the same, kept aside",
         "sites": "whole plans for a new site, out of a talk", "sites_aside": "the same, kept aside", "plans": "the long orders: clinic, school, rental", "once": "what can be taken only once", "once_aside": "the same, kept aside", "unclear": "hard, unclear wishes: does he recommend something?", "unclear_aside": "the same, kept aside", "wishes": "he wants to learn something and can't say what", "locks": "rules the database holds"}
DAY = datetime.datetime(2026, 12, 30, 15, 0)  # it is always this moment in these tests: his facts hold the hour, and with another one no question would be the same
fresh, _spent = False, [0.0]


class _Still(datetime.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(DAY.year, DAY.month, DAY.day, DAY.hour, tzinfo=tz)


def remember(words=()):
    """From here on a question he knows gets the answer he gave. Before the first Mind is made."""
    global fresh
    fresh, datetime.datetime = "fresh" in words, _Still
    llm.PLACE = int(os.environ.get("PLACE", 1))  # PLACE=0 in front of a test: it takes his own place in the model. Two at a time then, but only while he is switched off
    brain = hashlib.sha1("".join(os.path.basename(str(model.SETTINGS[k])) for k in ("file", "table", "keeps_as")).encode()).hexdigest()[:8]
    os.makedirs(RESULTS, exist_ok=True)
    research.Matter._turn = lambda *_, **__: "(he looks it up on the internet)"  # whether he wants to is seen here; what he finds changes every day (talk.py)
    common.STATE = tempfile.mkdtemp(prefix="jarvis-test-")  # what is only made up here doesn't belong in his real log
    atexit.register(shutil.rmtree, common.STATE, True)
    path, known = f"{RESULTS}/answers-{brain}.jsonl", {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            known = {k: rest for k, *rest in map(json.loads, f)}
    form, said = llm.form, llm.words

    def ask(asked, answer, more=None):
        key = hashlib.sha1(json.dumps([asked, more or {}], ensure_ascii=False, default=str).encode()).hexdigest()
        if fresh or key not in known:
            began = time.time()
            for last in (False, False, True):
                try:
                    known[key] = [answer(), round(time.time() - began, 2)]
                    break
                except (RuntimeError, OSError) as problem:  # a game took the model away in the middle of an answer: asked again, and that waits until it is over
                    if last or isinstance(problem, RuntimeError) and "503" not in str(problem):
                        raise
                    time.sleep(10)
            with open(path, "ab", buffering=0) as f:  # in one piece: two tests may write at the same moment
                f.write((json.dumps([key, *known[key]], ensure_ascii=False) + "\n").encode())
        else:
            _spent[0] += (known[key] + [0])[1]
        return copy.deepcopy(known[key][0])

    def words_(messages, *a, **k):
        yield ask(["words", messages, *(x for x in a if not callable(x))], lambda: "".join(said(messages, *a, **k)), {n: x for n, x in k.items() if not callable(x)})
    llm.form = lambda messages, schema, tokens=500, tell=lambda what: None, certain=False, think=0: ask(["form", messages, schema, tokens, certain, think], lambda: form(messages, schema, tokens, tell, certain, think))
    llm.words = words_


@contextlib.contextmanager
def _anew():
    global fresh
    before, fresh = fresh, True
    try:
        yield
    finally:
        fresh = before


def seconds(began):
    """How long he took since `began`, with the time the kept answers had taken."""
    took, _spent[0] = time.time() - began + _spent[0], 0.0
    return round(took, 2)


def _code():
    """A sign for him as he is now: the code that decides what he understands and plans."""
    one = hashlib.sha1()
    for folder in ("brain", "body", "workshop"):
        for name in sorted(os.listdir(f"{HOME}/{folder}")):
            if name.endswith((".py", ".yaml")):
                with open(f"{HOME}/{folder}/{name}", "rb") as f:
                    one.update(f.read())
    return one.hexdigest()[:8]


@contextlib.contextmanager
def _file(path):
    """The results, for one program at a time: two halves of a test run beside each other."""
    with open(path, "a+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        held = json.loads(f.read() or "{}")
        yield held
        f.seek(0)
        f.truncate()
        json.dump(held, f, ensure_ascii=False, indent=1)


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.loads(f.read() or "{}")
    except OSError:
        return {}


def _sign(wanted):
    return hashlib.sha1(json.dumps(wanted, ensure_ascii=False, default=str, sort_keys=True).encode()).hexdigest()[:6]


def _name(test, case):
    return hashlib.sha1(case.encode()).hexdigest()[:10] if test.endswith("aside") or test == "check" else case  # nobody reads which sentence kept aside went wrong


def result(test, cases, whole, took=(), again=None):
    """The end of a run. cases = {case: (mark, all that is wanted of it)}, whole = how many cases the test has, again(case) = its mark once more."""
    before, marks, unsteady = _read(KEPT).get(test, {}).get("cases", {}), {}, 0
    for case, (mark, wanted) in cases.items():
        name, sign = _name(test, case), _sign(wanted)
        old = before.get(name, "")
        if old[:6] == sign and (old[7:] == "right") != (mark == "right") and again:
            with _anew():
                three = [mark, again(case), again(case)]
            mark, unsteady = "right" if three.count("right") > 1 else next(m for m in three if m != "right"), unsteady + (len({m == "right" for m in three}) > 1)
        marks[name] = f"{sign} {mark}"
    with _file(f"{RESULTS}/last.json") as last:
        if last.get(test, {}).get("code") != _code():
            last[test] = {"code": _code(), "cases": {}, "took": []}
        last[test]["cases"] |= marks
        last[test]["took"] = (last[test]["took"] + list(took))[-whole:]
        last[test] |= {"on": time.strftime("%Y-%m-%d"), "whole": whole}
    print(*_beside(test, marks, before), *[f"{unsteady} of them went this way and that in three runs"] * bool(unsteady), sep="\n", flush=True)


def _count(cases):
    got = collections.Counter(m[7:] for m in cases.values())
    return f"{got['right']} of {len(cases)} right" + f", {got['WRONG ACT']} wrong things done" * bool(got["WRONG ACT"])


def _beside(test, marks, before):
    """A run beside what is kept, in words."""
    both = [c for c, m in marks.items() if before.get(c, "")[:6] == m[:6]]
    if not both:
        return [f"{test}: {_count(marks)}. Nothing is kept of these yet"]
    worse = [c for c in both if before[c][7:] == "right" != marks[c][7:] or marks[c][7:] == "WRONG ACT" != before[c][7:]]
    better = [c for c in both if marks[c][7:] == "right" != before[c][7:]]
    lines = [f"{test}: {_count({c: marks[c] for c in both})}, kept {_count({c: before[c] for c in both})}: {len(better)} better, {len(worse)} worse" + f", {len(marks) - len(both)} new ones: {_count({c: m for c, m in marks.items() if c not in both})}" * (len(both) < len(marks))]
    if not (test.endswith("aside") or test == "check"):
        lines += [f"  {word}: {c[:110]} ({before[c][7:]} -> {marks[c][7:]})" for word, some in (("WORSE", worse), ("better", better)) for c in some]
    return lines


def keep(tests):
    """The newest runs become the kept ones."""
    last, line = _read(f"{RESULTS}/last.json"), []
    version = subprocess.run(["git", "-C", HOME, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    with _file(KEPT) as kept:
        for test in tests or [t for t in TESTS if last.get(t, {}).get("code") == _code()]:
            run = last.get(test)
            if not run or run["code"] != _code() or len(run["cases"]) < run["whole"]:
                print(f"{test}: not kept, {'it is a run of another Jarvis' if run and run['code'] != _code() else 'not all of it was asked'}")
                continue
            if test in kept and kept[test]["cases"] == run["cases"]:
                continue
            took = sorted(t for t in run["took"] if t)
            kept[test] = {"on": run["on"], "version": version, "before": _count(kept[test]["cases"]).replace(" right", "") if test in kept else "", "half": took[len(took) // 2] if len(took) * 2 >= len(run["cases"]) else 0, "slowest": took[-1] if took else 0, "cases": run["cases"]}
            line.append(f"{test} {_count(run['cases'])}")
        kept["history"] = [*kept.get("history", []), *[f"{time.strftime('%Y-%m-%d')}, {version}: {'; '.join(line)}"] * bool(line)]
        _write(kept)
    print("kept:", "; ".join(line) or "nothing")


def _write(kept):
    """The table for people."""
    rows = [f"| `{t}` | {TESTS[t]} | **{got.count('right')} of {len(got)}** | {got.count('WRONG ACT')} | {k['before'] or '-'} | {f"{k['half']:.0f} s, {k['slowest']:.0f} s" if k['half'] else '-'} | {k['on']}, {k['version']} |"
            for t in TESTS if (k := kept.get(t)) for got in [[m[7:] for m in k["cases"].values()]]]
    with open(TABLE, "w", encoding="utf-8") as f:
        f.write("\n".join(["# His scores", "", "Written by `test/kept.py`, don't change it by hand. Every new version of Jarvis is compared with this, sentence by sentence; the old one is not tested again. What was asked is made up or typed, and nothing was done for real.", "",
                           "| Test | What it asks | Right | Did something wrong | Kept before | Half within, slowest | Kept on, after version |", "|---|---|---|---|---|---|---|", *rows, "", "## Every time something was kept", "", *(f"- {x}" for x in reversed(kept["history"])), ""]))


if __name__ == "__main__":
    if sys.argv[1:2] == ["keep"]:
        keep(sys.argv[2:])
    else:
        for name, run in _read(f"{RESULTS}/last.json").items():
            print(*([f"{name}: a run of another Jarvis, ask it again"] if run["code"] != _code() else _beside(name, run["cases"], _read(KEPT).get(name, {}).get("cases", {}))), sep="\n")
