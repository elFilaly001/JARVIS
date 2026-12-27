"""What he told Jarvis to remember: one plain text file, state/about_you.md, a line for each thing. He can read and change it with any editor.

Only his own words get in, and only when he says so. Nothing that looks like a password, a key or a card number.
"""
import re

from .common import No, STATE, does, listed, log, read, write

FILE, MOST = f"{STATE}/about_you.md", 60
TASTE = f"{STATE}/taste.md"
_HEAD = "# What Jarvis remembers about you\n\nOne line for each thing. Change or delete what you like, he reads it anew every time.\n\n"
_NEVER = re.compile(r"\b(?:passwords?|passcode|pin(?:\s?code)?|api\s?key|secret|token|cvv|iban|card\s+number|credit\s+card|social\s+security|passport)\b|\b(?:\d[ -]?){12,19}\b|\b(?=\w*\d)(?=\w*[A-Za-z])\w{20,}\b", re.I)


def facts():
    return [line[2:].strip() for line in read(FILE).splitlines() if line.startswith("- ") and line[2:].strip()]


def _save(rows):
    write(FILE, _HEAD + "".join(f"- {r}\n" for r in rows))


def _words(text):
    return set(re.findall(r"[a-z0-9]{3,}", text.lower())) - {"the", "that", "this", "his", "him", "you", "your", "and", "about", "what", "said", "told", "fact", "likes", "like"}


@does("memory.keep")
def keep(what):
    what = " ".join(what.split()).strip(" .")[:200]
    if not what:
        raise No("What shall I remember, sir?")
    if _NEVER.search(what):
        raise No("I don't keep passwords, keys or numbers like that, sir.")
    rows = facts()
    if len(rows) >= MOST:
        raise No("My notes about you are full, sir. Take something out of the file first.")
    if what.lower() not in (r.lower() for r in rows):
        _save([*rows, what])
    log("MEMORY one fact more")
    return "Noted, sir."


@does("memory.forget")
def forget(what):
    rows = facts()
    if not rows:
        raise No("I have no notes about you, sir.")
    if re.search(r"\b(?:all|everything)\b", what, re.I):
        _save([])
        return "I've forgotten all of it, sir."
    if not _words(what):  # "forget that": the last one
        gone = rows[-1:]
    else:
        best = max(len(_words(what) & _words(r)) for r in rows)
        gone = [r for r in rows if best and len(_words(what) & _words(r)) == best]
    if len(gone) != 1:
        raise No(f"Which one, sir: {listed(gone[:4])}?" if gone else "I have no note about that, sir.")
    _save([r for r in rows if r not in gone])
    return f"Forgotten, sir: {gone[0]}."


@does("memory.taste")
def taste(what):
    """His taste in websites: the designer and the coder of the workshop read it in every job."""
    what = " ".join(what.split()).strip(" .")[:200]
    if not what:
        raise No("What do you like, or not like, sir?")
    rows = [line for line in read(TASTE).splitlines() if line.startswith("- ")]
    if f"- {what}".lower() not in (r.lower() for r in rows):
        write(TASTE, "# What he likes and dislikes in websites, in his own words\n\nOne line for each thing. The workshop reads this in every job. Change or delete what you like.\n\n" + "\n".join([*rows, f"- {what}"]) + "\n")
    return f"I'll keep to that in every site, sir: {what}."
