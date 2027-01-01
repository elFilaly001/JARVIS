"""Lets the new brain answer the sentences. Its hands are made up here: nothing is done for real, the actions are only written down.

  python3 test/new.py            the open part
  python3 test/new.py aside      the 70 kept aside: only the numbers may be looked at, never the sentences
  python3 test/new.py practice   the fresh wordings of wordings.yaml that may be looked at; "check" = the other half, only the numbers
  python3 test/new.py open misheard steps      only these groups
  python3 test/new.py thinks     the weak spots of his thinking; "thinks_aside" = the same ones in other words, only the numbers
  python3 test/new.py parts      several things in one sentence, where one is a question, fails or gets a no; "parts_aside" likewise
  python3 test/new.py open 1/2   only every second sentence, "2/2" the others. run.py takes all parts of all tests at once

At the end it stands there what is better and what is worse than the results that are kept (kept.py). What he was asked before in just these words is not asked again; "fresh" = it is.

When a sentence is asked, its own example is hidden from him. He learns nothing during the test. The guard in workshop/model.py keeps the card cool.
"""
import json
import os
import re
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
import kept  # noqa: E402
import score  # noqa: E402
from body import clock, common  # noqa: E402
from brain import mind  # noqa: E402
from workshop import model  # noqa: E402

clock._FILE = os.path.join(tempfile.mkdtemp(prefix="jarvis-test-"), "reminders.json")  # never his own
PICK, common._pick = common._pick, lambda key, rows: rows[0]  # of his own short lines always the first: two runs must give the model the same talk
common.MANNER['answers_thanks'] = 0  # that one is left to chance
clock._TIMERS = clock._FILE + ".timers"
WINDOWS = {"chrome": "Chrome: New Tab", "code": "vscode: mailer.ts, project Dor", "taxi": "vscode: app.ts, project Taxi", "spotify": "spotify", "claude": "claude", "steam": "steam", "discord": "discord"}
SAYS = {"endpoint.test": "200 in 21 milliseconds. Three tickets came back, two of them are waiting.", "flaws.find": "I found 3 flaws in Dor, 1 of them serious. The first: a ticket of another shop can be read.", "focus.is": "No, focus mode is off.", "terminal.error": "The back end can't reach the database: the column prefix does not exist, in queues.service.ts line 42.", "pc.health": "The processor is at 57 degrees and 17 percent busy, the graphics card at 49.", "remind.list": "You have no reminders.", "music.now": "Draganov - Lonely Days (paused)", "project.list": "Your projects are: 3totem, AJFL-Portfolio, Dor, Taxi, test-project, time.",
        "news.list": "One: Opus 5.6 is out. Two: a new version of React. Three: Half-Life 3 rumours.", "terminal.count": "VS Code has 4 terminals.", "file.explain": "It waits a moment before doing something.", "file.read": "Line 12 uses a name that is not defined.",
        "docker.status": "Docker is not running.", "chrome.profile": "Your Chrome profiles are: Home and Work.", "chess.review": "You lost with white. Your worst move was move 23.", "pc.disk": "Your home folder takes 312 gigabytes, most of it in Games."}
CODE = {"controller": "vscode: tickets.controller.ts, project Dor"}
THERE = {"youtube": "Chrome: lofi hip hop - YouTube", "chesscom": "Chrome: Play Chess Online - Chess.com"}
WINDOWS |= THERE | CODE
NAMES = {"apps": mind.SETTINGS["apps"], "sites": mind.SETTINGS["sites"], "projects": ["3totem", "AJFL-Portfolio", "Dor", "Taxi", "test-project", "time"], "windows": [],
         "games": ["Counter-Strike 2", "Red Dead Redemption 2", "Hollow Knight", "Assassin's Creed Syndicate", "Stardew Valley", "Wallpaper Engine", "Dragon Ball FighterZ"]}
SAME = {"music.louder": "music.volume", "music.quieter": "music.volume", "self.status": "jarvis.status", "vscode": "code", "counter-strike 2": "cs 2", "stardew valley": "stardew"}  # his words -> those of the test


class Hands:
    def __init__(self):
        self.front, self.did, self.recent = "chrome", [], []
        self.fails, self.cant, self.asks = {}, {}, {}  # {step: what he says when it fails}, {action: why it can't be}, {action: his question}

    def names(self, what):
        return NAMES[what]

    def facts(self):
        order = [WINDOWS[self.front]] + [t for w, t in WINDOWS.items() if w not in (self.front, "taxi", *THERE, *CODE)]
        return (f"In front: {order[0]}\nAlso open: {'; '.join(order[1:])}\nMusic: Draganov - Lonely Days (paused)\nLast done: " + ("; ".join(self.recent[-4:]) or "nothing yet"))

    def likes(self):
        return "\n".join(line.split(";")[0] for line in self.has().splitlines()[1:])

    def has(self):
        return ("WHAT HE HAS\nGames, and when he last played them: Stardew Valley, today; Red Dead Redemption 2, yesterday; Counter-Strike 2, 3 days ago; Assassin's Creed Syndicate, 31 days ago; Hollow Knight, 33 days ago; Dragon Ball FighterZ, never or not known\n"
                "Artists he hears most: Draganov, 13 songs, last today; Drake, 11 songs, last 2 days ago; Travis Scott, 10 songs, last yesterday; Tame Impala, 4 songs, last 6 days ago\n"
                "His projects: Dor, last commit yesterday (add the mailer service), 6 files changed since; Taxi, last commit 12 days ago (fix the map on Android); AJFL-Portfolio, last commit 16 days ago (add French translations), 13 files changed since; 3totem, last commit 4 months ago (slugs of articles)")

    def answered(self, question, answer):
        pass

    def question(self, action, what):
        return (False, self.cant[action]) if action in self.cant else self.asks.get(action, "")

    def heard(self, text):
        pass

    def told(self, text):
        pass

    def direct(self, text):
        return []

    def artist(self, said):
        return ""

    def timed(self, what, said):
        return clock.timed(what, said)

    def here(self):
        return {"code": "Dor", "controller": "Dor", "taxi": "Taxi"}.get(self.front, "")

    def there(self):
        return self.front in THERE

    def busy_with(self):
        return ({"fault", "error"} if any(r.startswith("terminal.error") for r in self.recent) else set()) | ({"api"} if self.front == "controller" or any(r.startswith("endpoint.test") for r in self.recent) else set()) \
            | ({"flaw", "flaws"} if any(r.startswith("flaws.") for r in self.recent) else set())

    def routine(self, text):
        return ""

    def notes(self, text):
        return ""

    def do(self, action, what):
        if bad := self.fails.get(f"{action} {what}".strip().lower()) or self.fails.get(f"{action} *"):
            return False, bad
        if action == "remind.set":  # read by the real reader, into a file of its own: "go to the gym" without its hour counted as right here, and he had to say it three times (30 December)
            try:
                clock.remind(what)
            except common.No as no:
                return False, str(no)
        words = SAYS.get(action, "")
        self.did.append((action, what))
        self.recent.append(f"{action} {what}".strip() + (f" ({words})" if words else ""))
        return True, words


def neutral(action, what):
    text = f"{action} {what}".strip().lower()
    for own, one in SAME.items():
        text = text.replace(own, one)
    return text


def main():
    words = sys.argv[1:]
    part = next((a for a in words if a in ("open", "aside", "practice", "check", "thinks", "thinks_aside", "parts", "parts_aside")), "open")
    turn, of = next((map(int, a.split("/")) for a in words if re.fullmatch(r"\d+/\d+", a)), (1, 1))
    groups = [part] if part.startswith(("thinks", "parts")) else [a for a in words if a not in (part, "fresh") and "/" not in a]
    mine = score.wordings() if part not in ("open", "aside") else score.cases()
    every = [c for c in mine if c["aside"] == (part.endswith("aside") or part == "check") and (c["group"] == part if part.startswith(("thinks", "parts")) else not c["group"].startswith(("thinks", "parts")))]
    cases = [c for c in every if not groups or c["group"] in groups][turn - 1::of]
    kept.remember(words)
    path = os.path.join(HERE, "results", f"new-{part}{f'-{turn}' if of > 1 else ''}.json")
    out = json.load(open(path, encoding="utf-8")) if groups and os.path.exists(path) else {}
    hands, thoughts, answers, asked = Hands(), [], [], []
    mind.log = thoughts.append  # not into his own log
    him = mind.Mind(hands, ask=lambda q: asked.append(q) or (answers.pop(0) if answers else True), learned=None)

    def one(c):
        """What he does with one sentence."""
        him.forget_talk()
        clock._half.clear()
        hands.front, hands.recent = c["front"], []
        him.never = (c["say"],)
        for before in c["before"]:
            him.hear(before)
        if c.get("asked"):  # he had just asked: "Do you want me to ...?"
            him.unsure, him.unsure_at, him.unsure_said = [tuple((s.split(" ", 1) + [""])[:2]) for s in c["asked"][0]], time.time(), c["asked"][1]
        more = c.get("more") or {}
        hands.did, him.form, him.strict = [], None, c.get("strict", False)
        hands.fails, hands.cant, hands.asks = ({k.lower(): v for k, v in more.get(name, {}).items()} for name in ("fails", "cant", "asks"))
        answers[:], asked[:] = more.get("answers", []), []
        kept.seconds(t := time.time())
        try:
            said = him.hear(c["say"])
        except Exception as exc:
            said = f"CRASH {type(exc).__name__}: {exc}"
        him.strict, hands.fails, hands.cant, hands.asks = False, {}, {}, {}
        return {"did": [neutral(*d) for d in hands.did], "said": said, "asked": list(asked), "seconds": kept.seconds(t), "form": him.form if part in ("open", "practice", "thinks", "parts") else None}

    hottest = 0
    for c in cases:
        out[c["say"]] = one(c)
        hottest = max(hottest, model.heat())
        with open(path + ".part", "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
    os.replace(path + ".part", path)
    print(f"{len(cases)} asked, thought about {len(thoughts)}, crashes {sum(r['said'].startswith('CRASH') for r in out.values())}, hottest {hottest} degrees")
    by = {c["say"]: c for c in cases}
    kept.result(part, {say: (score.judged(c, out[say]), {**c, "group": ""}) for say, c in by.items()}, len({c["say"] for c in every}), [out[say]["seconds"] for say in by], lambda say: score.judged(by[say], one(by[say])))


if __name__ == "__main__":
    main()
