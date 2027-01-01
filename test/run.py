"""All tests at once, as many beside each other as this PC takes (user, 1 January 2027: "double the test speed").

    .venv/bin/python test/run.py                     those that need no model
    .venv/bin/python test/run.py model [open ...]    those that do, or only the named ones; "fresh" = ask everything anew

While Jarvis is off, the tests start the model with PLACES places and work in all of them. While he runs they take only his second place, one after the other, and step aside when he is spoken to.
What each of them said stands in test/results/run/. At the end: what got better and what got worse than the results that are kept (kept.py).
"""
import concurrent.futures
import fcntl
import os
import queue
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
HOME, OUT = os.path.dirname(HERE), f"{HERE}/results/run"
PLACES, MODEL = 4, "{talks: 4}"
PLAIN = [*(f"brain_test.py {n}/4" for n in range(1, 5)), "ears_test.py", "cage_test.py", "build_test.py", "build_test.py mocked"]
ASKS = {  # test: (what to run, in how many pieces)
    "sites": ("together.py sites", 5), "plans": ("plans.py", ["clinic", "school", "rental", "small"]), "sites_aside": ("together.py sites aside", 4), "locks": ("plans.py locks", 1), "once": ("plans.py once", 1), "once_aside": ("plans.py once_aside", 1),
    "changes": ("together.py changes", 4), "changes_aside": ("together.py changes aside", 4), "unclear": ("unclear.py", 6), "unclear_aside": ("unclear.py aside", 4), "wishes": ("wishes.py", 4), "handover": ("together.py handover", 4), "handover_aside": ("together.py handover aside", 3),
    "thinks": ("new.py thinks", 8), "parts": ("new.py parts", 6), "parts_aside": ("new.py parts_aside", 5), "thinks_aside": ("new.py thinks_aside", 5), "open": ("new.py open", 12), "practice": ("new.py practice", 9), "check": ("new.py check", 6), "aside": ("new.py aside", 5)}


def his():
    """Is Jarvis running?"""
    try:
        with open(f"{HOME}/state/jarvis.lock", encoding="utf-8") as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return False
    except FileNotFoundError:
        return False
    except OSError:
        return True


def one(what, places=None):
    """(what, seconds, went well?) of one test in a program of its own."""
    place, began = places.get() if places else None, time.time()
    path = f"{OUT}/{re.sub(r'[^a-z0-9]+', '-', what.replace('.py', ''))}.txt"
    try:
        with open(path, "w", encoding="utf-8") as out:
            code = subprocess.run([sys.executable, f"{HERE}/{what.split()[0]}", *what.split()[1:]], cwd=HOME, stdout=out, stderr=subprocess.STDOUT, env=os.environ | ({"PLACE": str(place)} if places else {})).returncode
    finally:
        if places:
            places.put(place)
    return what, time.time() - began, code == 0, path


def main():
    words = sys.argv[1:]
    asks = "model" in words
    jobs, places, began = PLAIN, None, time.time()
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT)
    if asks:
        named = [w for w in words if w in ASKS] or list(ASKS)
        jobs = [f"{run} {part}" + " fresh" * ("fresh" in words) for name in named for run, parts in [ASKS[name]] for part in (parts if isinstance(parts, list) else [f"{n}/{parts}" for n in range(1, parts + 1)])]
        places = queue.Queue()
        if his():
            places.put(1)
        else:
            os.environ["JARVIS_MODEL"] = MODEL
            sys.path.insert(0, HOME)
            from workshop import model  # noqa: PLC0415  (only now: it reads these settings when it is loaded)
            model.stop()  # the one that runs may have fewer places
            model.ready(tell=print)
            for n in range(PLACES):
                places.put(n)
    wrong = []
    with concurrent.futures.ThreadPoolExecutor(places.qsize() if asks else len(jobs)) as many:
        for what, took, well, path in (f.result() for f in concurrent.futures.as_completed([many.submit(one, j, places) for j in jobs])):
            print(f"{'ok   ' if well else 'WRONG'} {what}  {took:.0f} s", flush=True)
            wrong += [path] * (not well)
    for path in wrong:
        with open(path, encoding="utf-8") as f:
            print(f"\n== {path}", f.read()[-2500:], sep="\n")
    if asks:
        subprocess.run([sys.executable, f"{HERE}/kept.py"], cwd=HOME)
    print(f"{len(jobs)} in {time.time() - began:.0f} s, {len(wrong)} wrong")
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
