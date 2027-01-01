"""The one door between the brain and the computer: what is there, what is going on, and doing one action.

Every action is written to state/actions.log, by name and outcome; what he dictates, copies or reads out never gets in there.
"""
import re
import time

from . import about, apps, chessgames, chessmove, chessplay, click, clock, day, disk, endpoints, faults, files, flaws, focus, look, memory, music, news, papers, pc, phone, playlists, projects, routines, steam, updates, vscode, windows  # noqa: F401  (each brings its own actions)
from .common import DO, NAMES, No, QUESTION, SETTINGS, ago, busy, log, making, no_sir, offers
from .common import projects as project_folders

_QUIET = {"memory.keep", "memory.forget", "remind.set", "search", "music.search", "file.edit", "screen.look", "routine.keep", "endpoint.test"}  # what stands in "what" is his own business


_READ_IT = re.compile(r"\W*(?:(?:yes|yeah|yep|okay|ok|sure|please|then|and|so|go ahead|well)\W+)*(?:read|look at|look into|check|open) (?:it|that|this|the (?:file|code|controller|service))(?:\W+(?:please|then|sir|jarvis|now|first))*\W*", re.I)


class Hands:
    question_at = 0.0, ""  # his last question, and when

    def __init__(self):
        self.recent = []  # (when, action, what, well?)
        self._names = {}

    # ---- what there is ----
    def names(self, what):
        kept = self._names.get(what)
        if kept and time.time() - kept[0] < (2 if what in ("windows", "projects") else 60):
            return kept[1]
        got = {"apps": lambda: NAMES["apps"], "sites": lambda: list(SETTINGS["sites"]), "projects": lambda: list(dict.fromkeys([*project_folders(), *making])), "games": lambda: sorted(steam.games()), "windows": windows.names}[what]()
        self._names[what] = (time.time(), got)
        return got

    def facts(self):
        """The computer now, in words for the model."""
        now = windows.every()
        front = next((w for w in now if w["active"]), None)
        song = music.playing()
        rows = [f"It is {time.strftime('%A %d %B %Y, %H:%M')}.",
                f"In front: {self._window(front) if front else 'nothing'}. Also open: {', '.join(dict.fromkeys(self._window(w) for w in now if w is not front)) or 'nothing'}.",
                f"Music: {song['title']} by {song['artist']}, {'playing' if song['on'] else 'paused'}." if song else ""]
        if running := projects.running():
            rows.append(f"Projects that run: {', '.join(running)}.")
        rows += [f"In the background you are {what}." for what in busy.values()] + [f"Timer: {t}." for t in clock.timers()]
        if titles := news.recent():
            rows.append("Headlines you just read to him: " + "; ".join(f"{n} {t}" for n, t in enumerate(titles, 1)))
        rows += [f"You offered this and he has not said yes yet: {text}" for text, _ in offers[-1:]]
        rows.append(chessgames.talk(now))
        if self.recent:
            rows.append("Last done: " + "; ".join(f"{a} {w} ({round((time.time() - at) / 60)} min ago{'' if well else ', did not work'})" for at, a, w, well in self.recent[-5:]))
        if own := routines.every():
            rows.append("His own short orders: " + "; ".join(f"{n} = {o}" for n, o in own.items()))
        if known := memory.facts():
            rows.append("What he told you about himself (all you know about him):\n" + "\n".join(f"- {f}" for f in known))
        return "\n".join(r for r in rows if r)

    @staticmethod
    def likes():
        """The same without when and how much. For advice about something else: from the days of his last commits he preached about what lies there unfinished, and out of the bare names he made up what the projects are (1 January 2027)."""
        rows = {"Games": list(steam.played())[:8], "Artists he hears most": [a for a, *_ in music.heard()][:6], "He builds software himself, with": list(dict.fromkeys(w for folder in projects.projects().values() for w in projects.made_with(folder)))}
        return "\n".join(f"{k}: {', '.join(v)}" for k, v in rows.items() if v)

    @staticmethod
    def has():
        """What he could play, hear or go on with: what Jarvis chooses from when he recommends something."""
        rows = ["Games, and when he last played them: " + "; ".join(f"{n}, {ago(at) if at else 'never or not known'}" for n, at in steam.played().items()),
                "Artists he hears most: " + "; ".join(f"{a}, {n} songs, last {ago(at)}" for a, n, at in music.heard()),
                "His projects: " + "; ".join(f"{p}, last commit {ago(at)} ({what})" * bool(at) + f"{p}, no commit yet" * (not at) + f", {n} files changed since" * bool(n) for p, at, what, n in projects.worked())]
        return "WHAT HE HAS\n" + "\n".join(r for r in rows if not r.endswith(": "))

    @staticmethod
    def _window(w):
        title = re.sub(r"(?: - (?:Google Chrome|Visual Studio Code))+$", "", w["title"])[:70]
        return f"{windows.called(w)}{f' ({title})' if title and windows.is_app(w, 'chrome') or windows.is_app(w, 'vscode') else ''}"

    # ---- doing ----
    def question(self, action, what):
        """A better question than the general one ("" = none), or (False, why it can't be done anyway)."""
        try:
            return no_sir(QUESTION[action](what) or "") if action in QUESTION else ""
        except No as why:
            log(f"NO {action}: {why}" if action not in _QUIET else f"NO {action}")
            return False, str(why)
        except Exception as problem:
            log(f"BROKEN question {action}: {type(problem).__name__}: {str(problem)[:200]}")
            return False, "Something went wrong there. It's in my log."

    def heard(self, text):
        if _READ_IT.fullmatch(text) and time.time() - self.question_at[0] < 120:  # "What is missing in the controller?" "I'd have to read it." "Yeah, read it.": the question is still the question
            text = self.question_at[1]
        elif text.rstrip().endswith("?"):
            self.question_at = time.time(), text
        files.heard["text"] = text

    @staticmethod
    def told(text):
        """His words for the step that comes now, when it is not the whole sentence: the workshop plans from them."""
        files.heard["text"] = text

    @staticmethod
    def routine(text):
        """The long sentence behind a short order of his own ("movie time"), or ""."""
        return routines.meant(text)

    @staticmethod
    def direct(text):
        """What code can tell for certain with Chess.com in front: a new game, or his move when the whole sentence is one."""
        if chessmove.fresh(text) and (now := windows.front()) and click._page(now) == "chess.com":
            return [("chess.play", "")]
        return [("chess.move", move)] if (move := chessmove.heard(text)) else []

    @staticmethod
    def artist(said):
        """The artist from the songs he has heard whose name sounds like this, or ""."""
        return music.artist(said)

    @staticmethod
    def timed(what, said):
        """A reminder with the time out of his own sentence, when the model left it out."""
        return clock.timed(what, said)

    @staticmethod
    def here():
        """The project of the VS Code window he looks at, or of the only one that is open."""
        return vscode.current()

    @staticmethod
    def there():
        return bool((now := windows.front()) and click._page(now))

    @staticmethod
    def busy_with():
        """What the two are at, whatever words he uses: an error he read just now, a controller in front of him or an endpoint tested a moment ago, flaws that were found, an unfinished website he was asked about."""
        from workshop import build  # noqa: PLC0415  (the workshop needs the body first)
        return ({"job"} if build.spoken_of() else set()) | ({"fault", "error"} if faults.fresh() else set()) | ({"api"} if endpoints.near() else set()) | ({"flaw", "flaws"} if flaws.fresh() else set())

    @staticmethod
    def notes(text):
        """What his docs and lessons say about a question."""
        from workshop import learn  # noqa: PLC0415  (the workshop needs the body first)
        return learn.notes(text)

    @staticmethod
    def answered(question, answer):
        """What he had no answer to is kept, for a quiet moment."""
        from workshop import alone  # noqa: PLC0415
        alone.answered(question, answer)

    @staticmethod
    def heard_text():
        return files.heard.get("text", "")

    def do(self, action, what):
        """(went well?, what to say)."""
        shown, began = "" if action in _QUIET else what, time.time()
        if action not in DO:
            log(f"MISSING {action}")
            return False, "I can't do that yet."
        try:
            said, well = no_sir(DO[action](what) or ""), True
        except No as why:
            said, well = str(why), False
        except Exception as problem:
            log(f"BROKEN {action} {shown}: {type(problem).__name__}: {str(problem)[:200]}")
            self.recent = [*self.recent, (time.time(), action, shown, False)][-10:]  # else he doesn't know that it went wrong, and says he did it
            return False, "Something went wrong there. It's in my log."
        log(f"{'DONE' if well else 'NO'} {action} {shown} ({time.time() - began:.1f} s){'' if well else ': ' + said}".rstrip())
        self.recent = (self.recent + [(time.time(), action, shown, well)])[-10:]
        return well, said
