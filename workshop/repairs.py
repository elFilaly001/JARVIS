"""What he learned from his own mistakes: an error, and what made it go away. When the same error comes again, he sees it at once.

The file is state/repairs.json, 80 at most. Only errors that were really gone after the next check are kept, never code of yours with a password in it.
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


def keep(error, said):
    how = " ".join(str(said).split())[:500]
    if not how or _SECRET.search(how) or _SECRET.search(str(error)[:1500]):
        return
    rows = [r for r in read_json(FILE, []) if r["key"] != key(error)]
    write_json(FILE, [*rows, {"key": key(error), "error": str(error).strip()[:400], "fix": how, "day": time.strftime("%Y-%m-%d")}][-MOST:])


def known(error):
    row = next((r for r in read_json(FILE, []) if r["key"] == key(error)), None)
    return f"\n\nThe same kind of error came before ({row['day']}). This made it go away then: {row['fix']}" if row else ""
