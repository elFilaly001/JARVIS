"""What a project is for: read from its own documents and texts, not from the file that happens to be open.

First what a person wrote about it (*.md), then the words of its pages, then the names of its tables and folders. Every file goes through files.py: refused names stay closed, passwords are masked.
"""
import glob
import os
import re

from . import files, projects
from .common import No, does, read_json

MOST, EACH = 15_000, 4_500  # characters in all, and of one file: about four seconds of reading
_FIRST = ("readme", "brief", "claude", "project_map", "instructions", "agents")  # these say it soonest
_EMPTY = re.compile(r"nestjs\.com/img/logo|bootstrapped with \[?`?create-|This is a new \[\*\*React Native|This template provides a minimal setup", re.I)  # the README a tool wrote: it is about Nest or Next.js, not about his project
QUESTION = "What is the project {name} for, who uses it, and what can they do with it? Answer that, not how it is built and nothing about the quality of the code. One or two short sentences. Names of files and tables are hints: then say \"it looks like\". When nothing tells it, say only that, in one short sentence."


def _read(path):
    try:
        return files.mask(path, files.text_of(path)).strip()
    except (No, OSError):
        return ""


def _papers(folder):
    """What people wrote about it: the main folder first, then its docs and its parts."""
    found = [p for deep in ("*", "docs/*", "*/*", "*/docs/*") for p in glob.glob(f"{glob.escape(folder)}/{deep}") if p.lower().endswith(".md") and not files._SKIP & set(p.split("/"))]
    rank = lambda p: next((n for n, w in enumerate(_FIRST) if os.path.basename(p).lower().startswith(w)), len(_FIRST))
    return sorted(dict.fromkeys(found), key=lambda p: (p.count("/") - (os.path.basename(os.path.dirname(p)) == "docs"), rank(p)))


def _words(folder):
    """The texts a visitor sees: the English translations, else the first page."""
    for name in ("messages/en.json", "messages/en/*.json", "locales/en.json", "app/page.tsx", "app/*/page.tsx", "src/app/page.tsx", "src/app/*/page.tsx", "src/App.tsx", "App.tsx", "index.html"):
        if found := sorted(glob.glob(f"{glob.escape(folder)}/{name}")):
            return found[:3]
    return []


def material(folder):
    """[(name, text)] of what tells what it is for."""
    parts = list(dict.fromkeys([folder, *projects.parts(folder).values()]))
    out = [(os.path.relpath(p, folder), text) for p in _papers(folder) if (text := _read(p)) and not _EMPTY.search(text)]
    out += [(f"description of {os.path.basename(p)}", said) for p in parts if (said := str(read_json(f"{p}/package.json", {}).get("description") or ""))]
    out += [(os.path.relpath(w, folder), text) for p in parts for w in _words(p) if (text := _read(w))]
    tables = [m for p in parts if os.path.isfile(schema := f"{p}/prisma/schema.prisma") for m in re.findall(r"^model (\w+)", _read(schema), re.M)]
    out += [("tables of its database", ", ".join(tables))] if tables else []
    code = sorted({os.path.splitext(os.path.relpath(p, folder))[0] for p in files._walk(folder) if files._CODE.search(p) and not re.search(r"/ui/|config|\.(?:spec|test|d)\.", p)}, key=lambda p: (p.count("/"), p))
    out += [("names of its files", ", ".join(code)[:2500])] if code else []  # Taxi has no papers and one line on its first page: "ride-request" says more
    return out


@does("project.about")
def about(name):
    name, folder = projects.pick(name)
    left, rows = MOST, []
    for title, text in material(folder):
        if left < 200:
            break
        rows.append(f"## {title}\n{text[:min(EACH, left)]}")
        left -= len(rows[-1])
    if not rows:
        raise No(f"I found nothing in {name} that says what it is for, sir.")
    # what he said comes second: "yes, look at the code" alone got him a talk about the file that was open (28 December)
    return files._tell(f"{QUESTION.format(name=name)}\" He put it like this: \"{files.heard['text']}", f"The project {name}", "\n\n".join(rows)) or f"I can't make anything of {name}, sir."
