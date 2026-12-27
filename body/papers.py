"""Everything he may read that is no code: PDF, Word and text in Documents, Downloads and on the Desktop, and what lies in a folder.

Nothing is changed or sent anywhere. Files that may hold passwords or keys are refused by their name, and passwords inside others are masked, as for code (files.py).
"""
import os
import re
import subprocess
import time
import xml.etree.ElementTree as xml
import zipfile

from brain import llm

from . import files
from .common import HOME, No, does, flat, launch, listed, projects, size

PLACES = {n: f"{HOME}/{n.capitalize()}" for n in ("documents", "downloads", "desktop", "pictures", "music", "videos")}
_READ = ("documents", "downloads", "desktop")
_KINDS = re.compile(r"\.(?:pdf|docx|odt|txt|md|csv|rtf)$", re.I)
_SMALL = {"the", "a", "an", "my", "this", "that", "file", "document", "paper", "pdf", "word", "in", "of", "on", "from", "folder", "read", "me", "downloads", "documents", "desktop", "one"}
MOST = 36_000  # characters he reads at once; of a longer one the parts that fit the question
_last = {"path": "", "at": 0}


def _papers():
    """Every paper, three folders deep, but not those inside his code projects: these are files.py's."""
    code = {f for f in projects().values() if os.path.isfile(f"{f}/package.json") or os.path.isdir(f"{f}/.git")}
    for place in _READ:
        for here, dirs, names in os.walk(PLACES[place]):
            deep = here.count(os.sep) - PLACES[place].count(os.sep)
            dirs[:] = [d for d in sorted(dirs) if deep < 3 and d[0] != "." and d not in files._SKIP and f"{here}/{d}" not in code and os.path.realpath(f"{here}/{d}") not in files.MINE]
            yield from (f"{here}/{n}" for n in names if n[0] != "." and _KINDS.search(n))


def _refused(path):
    if files._PRIVATE.search(path) or re.search(r"secret|password|credential|token|recovery.?code", os.path.basename(path), re.I):
        return "That file can hold passwords or keys, so I won't read it, sir."
    return "" if any(os.path.realpath(path).startswith(PLACES[p] + "/") for p in _READ) else "That file is outside what I may read, sir."


def find(what):
    """The paper he means, or "". By the words of its name; when they don't fit ("my CV"), the model looks through the names."""
    words = [flat(w) for w in re.findall(r"\w+", what) if w.lower() not in _SMALL]
    if not words:
        return _last["path"] if time.time() - _last["at"] < 900 and os.path.exists(_last["path"]) else ""
    all_ = sorted(_papers(), key=os.path.getmtime, reverse=True)
    if fits := [p for p in all_ if all(w in flat(os.path.basename(p)) for w in words)]:
        return fits[0]  # the newest
    some = all_[:120]
    if not some:
        return ""
    got = llm.form([{"role": "system", "content": "Which of these files does he mean? Give its number. -1 when none of them clearly is it; never guess."},
                    {"role": "user", "content": f"He says: \"{files.heard['text'] or what}\" ({what})\n" + "\n".join(f"{n} {os.path.relpath(p, HOME)}" for n, p in enumerate(some))}],
                   {"type": "object", "additionalProperties": False, "required": ["file"], "properties": {"file": {"type": "integer", "minimum": -1, "maximum": len(some) - 1}}}, 20)["file"]
    return some[got] if got >= 0 else ""


def text_of(path):
    if why := _refused(path):
        raise No(why)
    try:
        if path.lower().endswith(".pdf"):
            text = subprocess.run(["pdftotext", "-l", "80", path, "-"], capture_output=True, timeout=40).stdout.decode("utf-8", "replace")
        elif path.lower().endswith((".docx", ".odt")):
            with zipfile.ZipFile(path) as z:
                part = "word/document.xml" if path.lower().endswith(".docx") else "content.xml"
                if z.getinfo(part).file_size > 30_000_000:
                    raise No("That file is too big for me, sir.")
                text = "\n".join("".join(p.itertext()) for p in xml.fromstring(z.read(part)).iter() if p.tag.endswith(("}p", "}h")))
        else:
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read(3_000_000)
    except (OSError, KeyError, zipfile.BadZipFile, xml.ParseError, subprocess.SubprocessError):
        raise No(f"I can't open {os.path.basename(path)}, sir.") from None
    if not re.search(r"\w{3}", text):
        raise No("There's no text in that file, sir, only pictures of it.")
    if "PRIVATE KEY-----" in text:
        raise No("There's a private key in that file, sir, so I won't read it.")
    return files.mask(path, re.sub(r"\n{3,}", "\n\n", text))


def excerpt(text, question):
    """(what fits into his head, is it all?): the beginning, and the parts that hold the words of the question."""
    if len(text) <= MOST:
        return text, True
    words = {w for w in re.findall(r"\w{4,}", question.lower())} - {"what", "does", "file", "about", "read", "tell", "says"}
    parts = [text[i:i + 2000] for i in range(0, len(text), 2000)]
    best = sorted(range(2, len(parts)), key=lambda n: -sum(parts[n].lower().count(w) for w in words))[:MOST // 2000 - 2]
    return "\n[...]\n".join(parts[n] for n in [0, 1, *sorted(best)]), False


def read(path):
    question = files.heard["text"] or "What is in it?"
    text, whole = excerpt(text_of(path), question)
    _last.update(path=path, at=time.time())
    note = "" if whole else "\n(This is a long file: only the parts that fit the question are here. Say so when it matters.)"
    return files._tell(question + note, os.path.basename(path), text) or "I can't make anything of it, sir."


# ---- folders ----
def folder(name):
    low = flat(name)
    real = next((p for n, p in PLACES.items() if low and (low in n or n in low)), "") or next((f for n, f in projects().items() if flat(n) == low), "") or (HOME if low in ("home", "homefolder") else "")
    if not real or not os.path.isdir(real):
        raise No("Which folder, sir: Documents, Downloads, Desktop, Pictures, Music, Videos, or one of your projects?")
    return real


@does("folder.list")
def contents(name):
    here = folder(name)
    rows = [e for e in os.scandir(here) if e.name[0] != "."]
    if not rows:
        return f"{os.path.basename(here)} is empty, sir."
    own = [e for e in rows if e.is_file(follow_symlinks=False)]
    newest = sorted(rows, key=lambda e: -e.stat(follow_symlinks=False).st_mtime)[:4]
    real = lambda e: e.stat().st_blocks * 512  # a download that is not finished says it is bigger
    big = max(own, key=real, default=None)
    say = lambda n: re.sub(r"[-_.]+", " ", n).strip()[:60]
    return (f"{len(own)} files and {len(rows) - len(own)} folders, sir. The newest: {listed(say(e.name) for e in newest)}."
            + (f" The biggest file is {say(big.name)} with {size(real(big))}." if big and real(big) > 100_000_000 else ""))


@does("folder.open")
def show(name):
    from . import disk  # noqa: PLC0415  (a folder of the last storage report: "open that")
    launch("xdg-open", disk.meant(name) or folder(name))
    return ""
