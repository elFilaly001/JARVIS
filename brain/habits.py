"""What he usually asks, and what usually comes after what: learned from the orders that worked.

Every habit has a score. Doing it adds 1; the score halves every `habit_days` days (settings.yaml) in which it isn't done. So a new habit overtakes an old one
by itself, and one that stopped fades away. Only the names of actions and of apps, sites, projects and games are kept (state/habits.json), never what he said
or searched. It is a hint for the model when a sentence was heard badly; nothing is ever done because of a habit alone.
"""
import json
import os
import time

MOST, SOON = 400, 900  # habits that are kept of each kind; seconds in which two orders belong together
LEAST = 2  # a score under this is no habit (yet, or any more)
SHARE = 0.25  # "after this he asks for that": at least so much of all that came after it


class Habits:
    def __init__(self, path, days=10):
        self.path, self.days, self.last, self.at = path, days, "", 0
        self.often, self.after = {}, {}  # {habit: [score, the day it was last done]}
        try:
            with open(path, encoding="utf-8") as f:
                kept = json.load(f)
            self.often, self.after = ({k: [float(v["score"]), str(v["last"])] for k, v in kept[kind].items()} for kind in ("often", "after"))
        except (OSError, TypeError, ValueError, KeyError, AttributeError):
            pass  # none yet

    def only(self, actions):
        """What he can't do any more is no habit: "chess.mode @3", "chess.mode > chess.play"."""
        for kept in (self.often, self.after):
            for key in [k for k in kept if any(part.split()[0] not in actions for part in k.split(" > "))]:
                del kept[key]

    def score(self, habit):
        """What a [score, day] is worth today."""
        away = (time.time() - time.mktime(time.strptime(habit[1], "%Y-%m-%d"))) // 86400
        return habit[0] * 0.5 ** (max(0, away) / self.days)

    def _more(self, kept, key):
        kept[key] = [round((self.score(kept[key]) if key in kept else 0) + 1, 2), time.strftime("%Y-%m-%d")]
        for weak in sorted(kept, key=lambda k: self.score(kept[k]))[:max(0, len(kept) - MOST)]:
            if weak != key:
                del kept[weak]

    def add(self, step):
        """An order that worked."""
        now = time.time()
        self._more(self.often, step)
        self._more(self.often, f"{step} @{int(time.strftime('%H')) // 6}")  # night, morning, afternoon, evening
        if self.last and now - self.at < SOON:
            self._more(self.after, f"{self.last} > {step}")
        self.last, self.at = step, now
        if self.path:
            keep = {kind: {k: {"score": v[0], "last": v[1]} for k, v in sorted(kept.items(), key=lambda r: -self.score(r[1]))} for kind, kept in (("often", self.often), ("after", self.after))}
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path + ".new", "w", encoding="utf-8") as f:
                json.dump(keep, f, indent=1)
            os.replace(self.path + ".new", self.path)

    def _best(self, rows):
        rows = sorted(((self.score(v), k) for k, v in rows), reverse=True)
        return [k for n, k in rows if n >= LEAST][:4]

    def words(self):
        """For the model: at most two lines, the strongest first."""
        now, after = f" @{int(time.strftime('%H')) // 6}", f"{self.last} > "
        often = self._best((k.removesuffix(now), v) for k, v in self.often.items() if k.endswith(now))
        follows = {k.removeprefix(after): v for k, v in self.after.items() if k.startswith(after)} if self.last and time.time() - self.at < SOON else {}
        least = SHARE * sum(map(self.score, follows.values()))
        nxt = self._best((k, v) for k, v in follows.items() if self.score(v) >= least)
        return "\n".join(filter(None, (f"At this time of day he often asks for: {', '.join(often)}." if often else "", f"After {self.last} he often asks for: {', '.join(nxt)}." if nxt else "")))
