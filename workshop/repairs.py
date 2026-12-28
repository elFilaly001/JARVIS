"""What he learned from his own mistakes: an error, and what made it go away. When the same error comes again, he sees it at once.

The file is state/repairs.json, 80 at most. `from` = where the idea came from, when he had to look it up (lookup.py). Only errors that were really gone after the next check are kept, never code of yours with a password in it.
"""
import re
import time

from body.common import STATE, read_json, write_json

FILE, MOST = f"{STATE}/repairs.json", 80
_SECRET = re.compile(r"password\s*[=:]|secret|token\s*[=:]|api[_-]?key|\b[\w-]{32,}\b", re.I)


def key(error):
    """The kind of an error: its message without files, lines and the names of this project."""
    lines = [x.strip() for x in str(error).splitlines() if re.search(r"error|problem|:\s", x, re.I)] or str(error).splitlines()
    text = lines[0] if lines else ""
    code = re.search(r"\bTS\d{4,5}\b", str(error))
    text = re.sub(r"[\w./\[\]()-]+\.(?:tsx?|json|md|mjs)(?:[(:]\d+[,:]?\d*\)?)?,?(?: line \d+)?", "FILE", text)
    return f"{code[0] if code else ''} {re.sub(r'\d+|[\"“”`][^\"“”`]{1,60}[\"“”`]', '~', text)}".strip()[:200]


def keep(error, said, who="coder", source=""):
    how = " ".join(str(said).split())[:500]
    if not how or _SECRET.search(how) or _SECRET.search(str(error)[:1500]):
        return
    rows, kind = read_json(FILE, []), key(error)
    times = next((r.get("times", 1) for r in rows if r["key"] == kind), 0) + 1
    rows = [r for r in rows if r["key"] != kind]
    write_json(FILE, [*rows, {"key": kind, "error": str(error).strip()[:400], "fix": how, "day": time.strftime("%Y-%m-%d"), "times": times, "who": who, **({"from": source} if source else {})}][-MOST:])


def known(error):
    row = next((r for r in read_json(FILE, []) if r["key"] == key(error)), None)
    return f"\n\nThe same kind of error came before ({row['day']}). This made it go away then: {row['fix']}" if row else ""


def before(who):
    """What he did wrong in earlier jobs, told BEFORE he starts: the most frequent and newest, five short lines."""
    rows = sorted((r for r in read_json(FILE, []) if r.get("who", "coder") == who), key=lambda r: (r.get("times", 1), r["day"]))[-5:]
    return "\n\nMistakes you made in earlier work and that had to be repaired. Don't make them again. They are done and over: never look for them in the files, never repair what your order doesn't name:\n" + "\n".join(f"- {' '.join(r['error'].split())[:220]}" for r in reversed(rows)) if rows else ""
