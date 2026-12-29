"""Focus mode (user, 29 December: "he keeps listening for orders without the wake up call and watching the terminals in case the project is down").

    focus.on, focus.off    "focus mode", "stop focus mode"; it survives a restart of Jarvis, not one of the computer
    watch(free)            in the background: tells once when a back end, a front end or a database that ran is gone

Which sentences count without his name is decided in jarvis.py (`Jarvis.focused`) and mind.py (`Mind.strict`).
"""
import time

from . import faults, files, projects, vscode
from .common import STATE, does, later, listed, log, read, read_json, write_json

FILE = f"{STATE}/focus.json"
EVERY = 4  # seconds between two looks
GONE = {"back": 3, "front": 3, "database": 2}  # so many looks in a row without it: a back end that starts anew after a saved file is away for a few seconds. The database is only looked at every fifth time
OWN = 90  # seconds after he stopped something himself in which nothing is reported
_CALLED = {"back": "back end", "front": "front end", "database": "database"}


def on():
    return read_json(FILE, {}).get("boot") == read("/proc/sys/kernel/random/boot_id").strip()


@does("focus.on")
def start(_=""):
    was = on()
    write_json(FILE, {"boot": read("/proc/sys/kernel/random/boot_id").strip()})
    runs = list(projects.running())
    return ("Focus mode is on already, sir. " if was else "Focus mode, sir. You don't need my name now. ") + (f"I'm watching {listed(runs)}." if runs else "Nothing runs yet; I'll watch what you start.")


@does("focus.is")
def is_on(_=""):
    if not on():
        return "No, sir, focus mode is off."
    runs = list(projects.running())
    return "Yes, sir. You don't need my name for an order" + (f", and I'm watching {listed(runs)}." if runs else ".")


@does("focus.off")
def stop(_=""):
    was = on()
    write_json(FILE, {})
    return "Focus mode is off, sir." if was else "It was off already, sir."


class Eye:
    """What ran and is gone. It gets {(project, part): is it up?} and answers with what went down just now."""

    def __init__(self):
        self.up, self.away = {}, {}

    def look(self, now, own=False):
        down = []
        for part, there in now.items():
            if there:
                self.up[part], self.away[part] = self.up.get(part, 0) + 1, 0
            elif own:  # he stopped it himself
                self.up[part] = 0
            elif self.up.get(part, 0) >= 2:
                self.away[part] = self.away.get(part, 0) + 1
                if self.away[part] >= GONE[part[1]]:
                    self.up[part] = 0  # said once; again only after it ran again
                    down.append(part)
        return down


def _now(known, with_database):
    """{(project, part): is it up?}"""
    listening, out = projects.listeners(), {}
    for name, folder in projects.projects().items():
        if name not in known or time.time() - known[name][0] > 60:
            there = projects.parts(folder)
            known[name] = time.time(), there, projects.docker_of(folder, there)
        _, there, base = known[name]
        for kind, at in there.items():
            if kind == "back" or at != there.get("back"):
                out[name, kind] = bool(projects.ports_of(at, listening))
        if with_database and base:
            out[name, "database"] = bool(projects._of(base))
    return out


def report(down):
    for name in dict.fromkeys(n for n, _ in down):
        gone = [part for n, part in down if n == name]
        log(f"DOWN {name}: {', '.join(gone)}")
        said = f"The {listed([_CALLED[p] for p in gone])} of {name} {'is' if len(gone) == 1 else 'are'} down, sir."
        if gone == ["database"]:
            later(f"{said} Shall I start it again?", lambda name=name: projects.docker_start(name))
        else:
            later(f"{said} Shall I look why?", lambda name=name, kind="back" if "back" in gone else "front": why(name, kind))


def why(name, kind):
    files.heard["text"] = f"Why did the {kind} end go down?"
    vscode.open_project(name, wait=10)
    return faults.terminal_error(f"{kind} end")


def watch(free):
    eye, known, n = Eye(), {}, 0
    while True:
        time.sleep(EVERY)
        if not on() or not free():
            eye, n = Eye(), 0
            continue
        try:
            report(eye.look(_now(known, n % 5 == 0), own=time.time() - vscode.ended["at"] < OWN))
        except OSError as problem:
            log(f"BROKEN focus: {type(problem).__name__}: {str(problem)[:200]}")
        n += 1
