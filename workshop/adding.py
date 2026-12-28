"""What he can add to a site that is there: "add a chart", "add a table", "add a login" (user, 27 December: "rememmber the thing that i had in jarvis 1 ... but make it adjust with the design he made").

What must work the same everywhere (sorting, a calendar, passwords) is ready code in start/parts and start/next: it takes its colours, letters and corners from the site. Where it stands, what is around it and which data it shows is the work of the model.
    kinds(said)              the parts he named
    how(kinds, own)          what the coder must know about them
    prepare(job, kinds)      puts the ready files and packages into the copy
    settle(job, project)     takes out what was not used; gives back the packages the project itself needs
    install(project, needs)  after his yes
"""
import json
import os
import re

from body.common import read, read_json, write_json

from . import site
from .cage import SETTINGS

READY = f"{site.HERE}/start/parts"
_LOGIN = ("lib/accounts.ts", "lib/account-actions.ts", "lib/account-state.ts", "scripts/make-admin.mjs")
_DATA = "Numbers and rows come from lib/data (with a function that reads or counts them), never made up. With nothing to show yet, its own empty text is right."
PARTS = {  # {name: (how he says it, package of settings.yaml, ready file, what the coder must know)}
    "chart": (r"charts?|graphs?|diagrams?|donuts?|pie", "charts", "chart", f"""<Chart> from '@/components/site/chart' is ready, see its first lines for how to call it. bar = compare, line or area = over time, donut = parts of a whole, at most five. {_DATA}"""),
    "table": (r"(?:data ?)?tables?|spreadsheet", "tables", "data-table", f"""<DataTable> from '@/components/site/data-table' is ready with search, sorting and pages, see its first lines. Give it plain rows (strings and numbers) and only the columns somebody needs. {_DATA}"""),
    "calendar": (r"calendars?|agenda|schedule", "calendar", "calendar", f"""<Calendar> from '@/components/site/calendar' is ready, see its first lines. On a page everybody may open it never shows names or other private things: "taken" is enough. {_DATA}"""),
    "gallery": (r"galler(?:y|ies)|sliders?|carousels?|slideshows?", "gallery", "gallery", """<Gallery> from '@/components/site/gallery' is ready, its children are the slides. Its pictures are <Photo>."""),
    "photos": (r"photos?|pictures?|images?|icons?", "", "", """Real photos lie ready (see "Photos" above). A <Drawing> on the page is replaced by one of them, in the same place and size; its import goes. What stands on a photo must stay easy to read."""),
    "login": (r"log ?in|sign ?in|accounts?|regist\w+|sign ?up|members?", "", "", """The accounts are ready: login, register and logout from '@/lib/account-actions', noErrors from '@/lib/account-state', requireAccount() and currentAccount() from '@/lib/accounts', the texts in the group `account`. Never write a second login, never touch those files. The header shows "log in", or the name and a form with "log out"."""),
    "questions": (r"questions|faq", "", "", """Questions that open: <details> and <summary> with Tailwind classes, the mark of the browser taken away and one of lucide-react in its place. Only questions this business can answer; an answer nobody knows is a [gap]."""),
    "prices": (r"pric(?:e|es|ing)|plans|tarifs?", "", "", """Prices are never made up: a price he didn't say is a [gap]. Not three equal boxes: a list with lines, or a table to compare."""),
    "reviews": (r"reviews?|testimonials?", "", "", """Never make up a customer or what he said. Each text is a [gap] until he brings real ones."""),
    "search": (r"search(?: bar| box)?", "", "", """A form with method="get" and a labelled field `q`; the page reads searchParams and asks lib/data with LIKE and a value given as `?`. Nothing found: say so and show the way back."""),
}


def kinds(said):
    low = said.lower()
    if re.search(r"\b(?:photos?|pictures?|images?|icons?)\b", low) and re.search(r"\b(?:use|change|swap|find|look up|get|other|another|real)\b", low):
        return ["photos"]
    if not re.search(r"\b(?:add|put|insert|include|place|with|want|need|make|create|give|replace)\b", low):
        return []
    return [k for k, (words, *_) in PARTS.items() if re.search(rf"\b(?:{words})\b", low) and not re.search(rf"\b(?:to|on|in|under|below|above|of|from|remove)\s+(?:the |my |our )?(?:{words})\b(?!.*\b(?:{words})\b)", low)]


def how(names, own):
    """For the order of the coder. In a project that isn't his own the ready part is only a sample."""
    rows = []
    for name in names:
        _, _, ready, know = PARTS[name]
        if own:
            rows.append(f"- {name}: {know}")
        elif ready:
            rows.append(f"- {name}: build it as a component of THIS project, with its own colours, letters, corners and folders, and with the way it does its texts. A sample from another project, for how the library is used, not for its classes:\n{read(f'{READY}/{ready}.tsx')[:7000]}")
    return "What he wants to add:\n" + "\n".join(rows) + "\nIt must look as if it had always been there: the same titles, space, lines and buttons as its neighbours. Give it a heading and only as many words as it needs.\n\n" if rows else ""


def _needs(names):
    return {n: v for k in names if PARTS[k][1] for n, v in SETTINGS["packages"][PARTS[k][1]].items()}


def _pack(folder, needs):
    """Writes the packages into package.json and gets them from this computer. False: all of them were there."""
    path = f"{folder}/package.json"
    pack = read_json(path, {})
    have = {**pack.get("dependencies", {}), **pack.get("devDependencies", {})}
    if not (missing := {n: v for n, v in needs.items() if n not in have}):
        return False
    old = read(path)
    pack["dependencies"] = dict(sorted({**pack.get("dependencies", {}), **missing}.items()))
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(pack, ensure_ascii=False, indent=2) + "\n")  # as the tools of Node write it
    try:
        site.install(folder)
    except Exception:
        with open(path, "w", encoding="utf-8") as f:
            f.write(old)
        raise
    return True


def prepare(job, names, own):
    """The copy gets everything he may call. What the project itself will need is written down in `job.needs`."""
    job.needs, job.placed = _needs(names), []
    if _pack(job.folder, job.needs):
        for rel in ("package.json", "pnpm-lock.yaml", "pnpm-workspace.yaml"):  # Jarvis changed these, not the coder: they don't count as his work
            job.accept(rel)
    if not own:
        return
    english = read_json(f"{job.folder}/messages/en.json", {})
    for name in names:
        if (ready := PARTS[name][2]) and not os.path.exists(f"{job.folder}/components/site/{ready}.tsx"):
            job.place(f"components/site/{ready}.tsx", f"{READY}/{ready}.tsx")
            job.placed.append((f"components/site/{ready}.tsx", f"{READY}/{ready}.tsx"))
            english["parts"] = {**read_json(f"{READY}/texts.json", {}), **english.get("parts", {})}
    asked = read_json(f"{job.folder}/docs/plan.json", {})
    if "login" in names and not asked.get("login"):
        for rel in _LOGIN:
            job.place(rel, f"{site.START}/{rel}")
            job.placed.append((rel, f"{site.START}/{rel}"))
        english["account"] = {**read_json(f"{site.START}/messages/en.json", {})["account"], **english.get("account", {})}
        asked["login"] = True
        asked["pages"] += [{"path": p, "does": d, "who": "everyone"} for p, d in (("/login", "Log in"), ("/register", "Make an account")) if p not in [x["path"] for x in asked["pages"]]]
        write_json(f"{job.folder}/docs/plan.json", asked)
    write_json(f"{job.folder}/messages/en.json", english)


def settle(job):
    """The ready files as they were; one that nobody calls goes out again, and its package with it."""
    texts = {r: read(f"{job.folder}/{r}") for r in job.changes() if r.endswith((".tsx", ".ts")) and os.path.exists(f"{job.folder}/{r}")}
    for rel, source in job.placed:
        name = os.path.splitext(os.path.basename(rel))[0]
        if rel.startswith("components/") and not any(f"/{name}'" in t or f'/{name}"' in t for r, t in texts.items() if r != rel):
            if os.path.exists(f"{job.folder}/{rel}"):
                os.remove(f"{job.folder}/{rel}")
            for k, (_, _, ready, _) in PARTS.items():
                if ready == name:
                    job.needs = {n: v for n, v in job.needs.items() if n not in _needs([k])}
        else:
            job.place(rel, source)


def install(project, needs):
    """After his yes, in the project itself. {file: what it held before}, for "undo it"."""
    names = ("package.json", "pnpm-lock.yaml", "pnpm-workspace.yaml")
    old = {n: open(f"{project}/{n}", "rb").read() if os.path.exists(f"{project}/{n}") else None for n in names}
    return old if needs and _pack(project, needs) else {}
