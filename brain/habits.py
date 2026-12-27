"""What he usually asks, and what usually comes after what: learned from the orders that worked.

Only the names of actions and of apps, sites, projects and games are kept (state/habits.json), never what he said or searched. It is a hint for the model
when a sentence was heard badly; nothing is ever done because of a habit alone.
"""
import json
import os
import time

MOST, SOON = 400, 900  # pairs that are kept; seconds in which two orders belong together


class Habits:
    def __init__(self, path):
        self.path, self.last, self.at = path, "", 0
        self.often, self.after = {}, {}
        try:
            with open(path, encoding="utf-8") as f:
                kept = json.load(f)
            self.often, self.after = dict(kept["often"]), dict(kept["after"])
        except (OSError, TypeError, ValueError, KeyError):
            pass  # none yet

    def add(self, step):
        """An order that worked."""
        now = time.time()
        when = f"{step} @{int(time.strftime('%H')) // 6}"  # night, morning, afternoon, evening
        for key in (step, when):
            self.often[key] = self.often.get(key, 0) + 1
        if self.last and now - self.at < SOON:
            pair = f"{self.last} > {step}"
            self.after[pair] = self.after.get(pair, 0) + 1
        self.last, self.at = step, now
        for kept in (self.often, self.after):
            for key in sorted(kept, key=kept.get)[:max(0, len(kept) - MOST)]:
                del kept[key]
        if self.path:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path + ".new", "w", encoding="utf-8") as f:
                json.dump({"often": self.often, "after": self.after}, f, indent=0)
            os.replace(self.path + ".new", self.path)

    def words(self):
        """For the model: at most two lines."""
        now = f" @{int(time.strftime('%H')) // 6}"
        best = lambda rows: [k for k, _ in sorted(rows, key=lambda r: -r[1])[:4]]
        often = best((k.removesuffix(now), n) for k, n in self.often.items() if k.endswith(now) and n >= 3)
        nxt = best((k.split(" > ", 1)[1], n) for k, n in self.after.items() if n >= 3 and self.last and time.time() - self.at < SOON and k.startswith(f"{self.last} > "))
        return "\n".join(filter(None, (f"At this time of day he often asks for: {', '.join(often)}." if often else "", f"After {self.last} he often asks for: {', '.join(nxt)}." if nxt else "")))
