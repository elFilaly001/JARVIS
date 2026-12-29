"""Lets the new brain answer the sentences. Its hands are made up here: nothing is done for real, the actions are only written down.

  python3 test/new.py            the open part
  python3 test/new.py aside      the 70 kept aside: only the numbers may be looked at, never the sentences
  python3 test/new.py practice   the fresh wordings of wordings.yaml that may be looked at; "check" = the other half, only the numbers
  python3 test/new.py open misheard steps      only these groups

When a sentence is asked, its own example is hidden from him. He learns nothing during the test. It rests between batches: the card stays cool.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
import score  # noqa: E402
from brain import mind  # noqa: E402
from workshop import model  # noqa: E402

WINDOWS = {"chrome": "Chrome: New Tab", "code": "vscode: mailer.ts, project Dor", "taxi": "vscode: app.ts, project Taxi", "spotify": "spotify", "claude": "claude", "steam": "steam", "discord": "discord"}
SAYS = {"focus.is": "No, sir, focus mode is off.", "terminal.error": "The back end can't reach the database: the column prefix does not exist, in queues.service.ts line 42.", "pc.health": "The processor is at 57 degrees and 17 percent busy, the graphics card at 49.", "remind.list": "You have no reminders.", "music.now": "Draganov - Lonely Days (paused)", "project.list": "Your projects are: 3totem, AJFL-Portfolio, Dor, Taxi, test-project, time.",
        "news.list": "One: Opus 5.6 is out. Two: a new version of React. Three: Half-Life 3 rumours.", "terminal.count": "VS Code has 4 terminals.", "file.explain": "It waits a moment before doing something.", "file.read": "Line 12 uses a name that is not defined.",
        "docker.status": "Docker is not running.", "chrome.profile": "Your Chrome profiles are: Home and Work.", "chess.review": "You lost with white. Your worst move was move 23.", "pc.disk": "Your home folder takes 312 gigabytes, most of it in Games."}
THERE = {"youtube": "Chrome: lofi hip hop - YouTube", "chesscom": "Chrome: Play Chess Online - Chess.com"}
WINDOWS |= THERE
NAMES = {"apps": mind.SETTINGS["apps"], "sites": mind.SETTINGS["sites"], "projects": ["3totem", "AJFL-Portfolio", "Dor", "Taxi", "test-project", "time"], "windows": [],
         "games": ["Counter-Strike 2", "Red Dead Redemption 2", "Hollow Knight", "Assassin's Creed Syndicate", "Stardew Valley", "Wallpaper Engine", "Dragon Ball FighterZ"]}
SAME = {"music.louder": "music.volume", "music.quieter": "music.volume", "self.status": "jarvis.status", "vscode": "code", "counter-strike 2": "cs 2", "stardew valley": "stardew"}  # his words -> those of the test


class Hands:
    def __init__(self):
        self.front, self.did, self.recent = "chrome", [], []

    def names(self, what):
        return NAMES[what]

    def facts(self):
        order = [WINDOWS[self.front]] + [t for w, t in WINDOWS.items() if w not in (self.front, "taxi", *THERE)]
        return (f"In front: {order[0]}\nAlso open: {'; '.join(order[1:])}\nMusic: Draganov - Lonely Days (paused)\nLast done: " + ("; ".join(self.recent[-4:]) or "nothing yet"))

    def answered(self, question, answer):
        pass

    def question(self, action, what):
        return ""

    def heard(self, text):
        pass

    def direct(self, text):
        return []

    def here(self):
        return {"code": "Dor", "taxi": "Taxi"}.get(self.front, "")

    def there(self):
        return self.front in THERE

    def fault(self):
        return any(r.startswith("terminal.error") for r in self.recent)

    def routine(self, text):
        return ""

    def notes(self, text):
        return ""

    def do(self, action, what):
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
    part = next((a for a in sys.argv[1:] if a in ("open", "aside", "practice", "check")), "open")
    groups = [a for a in sys.argv[1:] if a not in ("open", "aside", "practice", "check")]
    cases = [c for c in (score.wordings() if part in ("practice", "check") else score.cases()) if c["aside"] == (part in ("aside", "check")) and (not groups or c["group"] in groups)]
    path = os.path.join(HERE, "results", f"new-{part}.json")
    out = json.load(open(path, encoding="utf-8")) if groups and os.path.exists(path) else {}
    hands, hottest = Hands(), 0
    thoughts = []
    mind.log = thoughts.append  # not into his own log
    him = mind.Mind(hands, ask=lambda q: True, learned=None)
    for n, c in enumerate(cases):
        him.forget_talk()
        hands.front, hands.recent = c["front"], []
        him.never = (c["say"],)
        for before in c["before"]:
            him.hear(before)
        hands.did, him.form = [], None
        t = time.time()
        try:
            said = him.hear(c["say"])
        except Exception as exc:
            said = f"CRASH {type(exc).__name__}: {exc}"
        hottest = max(hottest, model.heat())
        out[c["say"]] = {"did": [neutral(*d) for d in hands.did], "said": said, "seconds": round(time.time() - t, 2), "form": him.form if part in ("open", "practice") else None}
        with open(path + ".part", "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        if n % 20 == 19:
            time.sleep(5)
    os.replace(path + ".part", path)
    print(f"{len(cases)} asked, thought about {len(thoughts)}, crashes {sum(r['said'].startswith('CRASH') for r in out.values())}, hottest {hottest} degrees")


if __name__ == "__main__":
    main()
