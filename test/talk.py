"""A whole conversation with him, as somebody else (user, 1 January 2027: "play the role and thats it", "DO NOT under any circumstance give him any hint").

    .venv/bin/python test/talk.py open NAME [folder]   he wakes up in a copy of himself (or of the version in that folder) and waits
    .venv/bin/python test/talk.py say NAME "..."       one sentence; prints what he says and what he looked up for it
    .venv/bin/python test/talk.py hear NAME            the last answer once more
    .venv/bin/python test/talk.py end NAME             he leaves; the talk stands in test/results/talks/NAME.md

It is the whole Jarvis, without ears and voice: jarvis.py, his brain, the real internet, the real looks at this computer. What would change something is only written down.
He has a state of his own, so nothing of it gets into his real memory, and his clock stands still while the next sentence is being written.
"""
import builtins
import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
HOME, TALKS = os.path.dirname(HERE), f"{HERE}/results/talks"
LOOKS = {"pc.parts", "pc.health", "pc.disk", "project.running", "docker.status", "steam.status", "time", "calc", "remind.list", "self.status"}  # done for real


def copy(source):
    at = tempfile.mkdtemp(prefix="jarvis-talk-")
    for name in ("brain", "body", "voice", "workshop", "test"):
        shutil.copytree(f"{source}/{name}", f"{at}/{name}", symlinks=True, ignore=shutil.ignore_patterns("node_modules", "results", "__pycache__", "bugs"))
    for name in ("jarvis.py", "popup.py", "panel.py"):
        shutil.copy(f"{source}/{name}", at)
    for name in ("models", "knowledge", ".venv"):
        os.symlink(f"{HOME}/{name}", f"{at}/{name}")
    shutil.copytree(f"{HOME}/state", f"{at}/state", ignore=shutil.ignore_patterns("model", "drafts", "jobs", "databases", "flaws", "undo", "first", "research", "jarvis.lock", "*.key", "talk.txt", "actions.log"))
    return at


def him(at, folder):
    """Runs in the copy: one conversation."""
    sys.path[:0] = [at]
    os.chdir(at)
    real, lost, turn, began = time.time, [0.0], [0], [time.time()]
    time.time = lambda: real() - lost[0]

    def heard(*_, **__):
        """The next sentence. While it is being written, no time passes for him."""
        with open(f"{folder}/out-{turn[0]}", "w", encoding="utf-8") as f:
            json.dump({"said": said, "did": did, "seconds": round(real() - began[0], 1)}, f)
        os.rename(f"{folder}/out-{turn[0]}", f"{folder}/done-{turn[0]}")
        turn[0], waits = turn[0] + 1, real()
        while not os.path.exists(path := f"{folder}/in-{turn[0]}"):
            if not mine():
                leave()
            time.sleep(0.1)
        lost[0] += max(0, real() - waits - 3)
        began[0] = real()
        said.clear(), did.clear()
        with open(path, encoding="utf-8") as f:
            text = f.read()
        if text == "/end":
            leave()
        return text

    def mine():
        """One copy a name. On 1 January 2027 twenty old ones still shared these folders, and some of the answers were theirs."""
        with contextlib.suppress(OSError), open(f"{folder}/who", encoding="utf-8") as f:
            return f.read() == at
        return False

    def leave():
        shutil.rmtree(at, ignore_errors=True)
        os._exit(0)
    said, did = [], []
    import jarvis  # noqa: PLC0415
    from body import common, hands  # noqa: PLC0415
    from brain import llm, mind  # noqa: PLC0415
    with contextlib.suppress(ImportError):  # a search is asked once for all talks, however many copies of him there are
        from workshop import web  # noqa: PLC0415
        web.KEPT, web.OWNERS = f"{TALKS}/.searches.json", f"{TALKS}/.owners.json"
    llm.PLACE, llm.FIRST = int(os.environ.get("PLACE", "1")), f"{HOME}/state/first"  # the sign of the real one: when he is spoken to, this one steps aside
    llm.he_first = contextlib.nullcontext  # and never puts up or takes away that sign
    for where in (jarvis, mind, *(m for n, m in sys.modules.items() if n.startswith(("brain.", "body.", "workshop.")) and getattr(m, "log", None) is common.log)):
        where.log = lambda line: did.append(line)
    does = hands.Hands.do

    def do(self, action, what):
        if action in LOOKS or action in ("self.guide", "self.learned"):
            well, words = does(self, action, what)
            did.append(f"DID {action} {what}: {words}"[:400])
            return well, words
        did.append(f"WOULD DO {action} {what}")
        self.recent.append((time.time(), action, what, True))
        return True, ""
    hands.Hands.do = do
    jarvis.print = lambda *a, **k: None
    builtins.input = heard
    one = jarvis.Jarvis(True)
    keep = one._keep
    one._keep = lambda who, text: (keep(who, text), said.append(text) if who == "Jarvis" else None)
    one.must_stop = lambda: False
    with open(f"{at}/voice/settings.yaml", encoding="utf-8") as f:
        one.settings = yaml.safe_load(f)
    one.ears = type("Ears", (), {"phrase": heard, "like_yes": lambda self: False, "words": lambda *_: ""})()
    while True:
        one.converse(heard())
        if os.environ.get("LEFT"):
            did.extend(f"REFUSED {x}" for x in one.mind.matter.left)
        did.append("(he stopped listening: the next sentence begins with his name)")


def wait(folder, n, seconds=170):
    until = time.time() + seconds
    while time.time() < until:
        if os.path.exists(f"{folder}/done-{n}"):
            with open(f"{folder}/done-{n}", encoding="utf-8") as f:
                return json.load(f)
        if os.path.getsize(f"{folder}/log") and "Traceback" in open(f"{folder}/log").read():
            return None
        time.sleep(0.2)
    return None


def main():
    what, name = sys.argv[1:3]
    folder, file = f"{TALKS}/.{name}", f"{TALKS}/{name}.md"
    if what == "him":
        return him(sys.argv[3], folder)
    if what == "open":
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder)
        at = copy(os.path.abspath(sys.argv[3]) if len(sys.argv) > 3 else HOME)
        with open(f"{folder}/who", "w", encoding="utf-8") as f:
            f.write(at)
        with open(f"{folder}/log", "w") as out:
            subprocess.Popen([sys.executable, f"{HERE}/talk.py", "him", name, at], stdout=out, stderr=out, start_new_session=True)
        with open(file, "w", encoding="utf-8") as f:
            f.write(f"# {name}\n")
        print("he is awake" if wait(folder, 0, 40) else open(f"{folder}/log").read()[-1500:])
        return None
    n = max(int(f.split("-")[1]) for f in os.listdir(folder) if f.startswith("done-")) + 1
    if what != "hear":
        with open(f"{folder}/new", "w", encoding="utf-8") as f:
            f.write("/end" if what == "end" else sys.argv[3])
        os.rename(f"{folder}/new", f"{folder}/in-{n}")
    if what == "end":
        with open(f"{folder}/who", encoding="utf-8") as f:
            at = f.read()
        until = time.time() + 20
        while os.path.exists(at) and time.time() < until:
            time.sleep(0.1)
        return print(file, "" if not os.path.exists(at) else "but he is still there")
    if os.path.exists(f"{folder}/in-{n}"):
        with open(f"{folder}/in-{n}", encoding="utf-8") as f:
            line = f.read()
        if not (got := wait(folder, n, 110)):
            return print("not ready yet (hear NAME):", open(f"{folder}/log").read()[-1500:])
    else:  # he had it ready already: heard once more
        with open(f"{folder}/done-{n - 1}", encoding="utf-8") as f:
            got = json.load(f)
        return print(f"[{got['seconds']} s] {' '.join(got['said'])}", *(f"   . {d[:700]}" for d in got["did"]), sep="\n")
    answer = " ".join(got["said"]) or "(nothing)"
    with open(file, "a", encoding="utf-8") as f:
        f.write(f"\n**He/she:** {line}\n\n**Jarvis** ({got['seconds']} s): {answer}\n" + "".join(f"\n> {d}" for d in got["did"] if not d.startswith("TOOK")) + "\n")
    print(f"[{got['seconds']} s] {answer}", *(f"   . {d[:700]}" for d in got["did"] if not d.startswith("TOOK")), sep="\n")


if __name__ == "__main__":
    main()
