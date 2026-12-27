"""Sentences he needs no thought for: the same words did the same thing twice before, and nobody called it wrong.

state/known.json: {"open youtube": {"steps": [["site.open", "youtube"]], "times": 3}}. Take a line out and he thinks about it again.
Only orders that ask nothing, and never a sentence with "it" or "that" in it: what those mean is another thing every time.
"""
from body.common import read_json, write_json

ENOUGH, MOST = 2, 300


class Known:
    def __init__(self, path):
        self.path, self.rows = path, read_json(path, {}) if path else {}

    def steps(self, words):
        row = self.rows.get(words)
        return [tuple(s) for s in row["steps"]] if row and row["times"] >= ENOUGH else None

    def worked(self, words, steps):
        row, steps = self.rows.get(words), [list(s) for s in steps]
        times = row["times"] + 1 if row and row["steps"] == steps else 1
        self.rows.pop(words, None)
        self.rows[words] = {"steps": steps, "times": times}
        self._save()

    def wrong(self, words):
        if self.rows.pop(words, None):
            self._save()

    def _save(self):
        if self.path:
            self.rows = dict(list(self.rows.items())[-MOST:])
            write_json(self.path, self.rows)
