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

from . import mock, site
from .cage import SETTINGS

READY = f"{site.HERE}/start/parts"
_LOGIN = ("lib/accounts.ts", "lib/account-actions.ts", "lib/account-state.ts", "scripts/make-admin.mjs")
_DATA = "Numbers and rows come from lib/data (with a function that reads or counts them), never made up. With nothing to show yet, its own empty text is right."
PARTS = {  # {name: (how he says it, package of settings.yaml, ready file, what the coder must know)}
    "chart": (r"charts?|graphs?|diagrams?|donuts?|pie", "charts", "chart", f"""<Chart> from '@/components/site/chart' is ready, see its first lines for how to call it. bar = compare, line or area = over time, donut = parts of a whole, at most five. {_DATA}"""),
    "table": (r"(?:data ?)?tables?|spreadsheet", "tables", "data-table", f"""<DataTable> from '@/components/site/data-table' is ready with search, sorting and pages, see its first lines. Give it plain rows (strings and numbers) and only the columns somebody needs. {_DATA}"""),
    "calendar": (r"calendars?|agenda|schedule", "calendar", "calendar", f"""<Calendar> from '@/components/site/calendar' is ready, see its first lines. On a page everybody may open it never shows names or other private things: "taken" is enough. {_DATA}"""),
    "navbar": (r"nav ?bars?|navigation(?: bar)?|top bars?", "", "navbar", """<Navbar> from '@/components/site/navbar' is ready, see its first lines."""),
    "form": (r"(?<!log.in )(?<!login )forms?", "", "form", """<SendForm>, every kind of field, also in steps, from '@/components/site/form' is ready, see its first lines."""),
    "toast": (r"toasts?|snack ?bars?", "", "toast", """useSay() from '@/components/site/toast' is ready, see its first lines."""),
    "window": (r"drawers?|side panels?", "", "modal", """<Modal>, in the middle, from the side or from below, from '@/components/site/modal' is ready, see its first lines."""),
    "tabs": (r"tabs?", "", "tabs", """<Tabs> from '@/components/site/tabs' is ready, see its first lines."""),
    "menu of actions": (r"drop ?downs?|action menus?|context menus?", "", "action-menu", """<ActionMenu> from '@/components/site/action-menu' is ready, see its first lines."""),
    "breadcrumbs": (r"bread ?crumbs?", "", "trail", """<Trail> from '@/components/site/trail' is ready, see its first lines."""),
    "pages of a list": (r"paginations?|pagers?", "", "pager", f"""<Pager> from '@/components/site/pager' is ready, see its first lines. {_DATA}"""),
    "tooltip": (r"tool ?tips?", "", "hint", """<Hint> from '@/components/site/hint' is ready, see its first lines."""),
    "progress": (r"progress bars?", "", "progress", f"""<Progress> from '@/components/site/progress' is ready, see its first lines. {_DATA}"""),
    "loading": (r"skeletons?|loading(?: screens?| states?)?|spinners?", "", "loading", """<Loading> from '@/components/site/loading' is ready, see its first lines."""),
    "empty state": (r"empty (?:states?|screens?)", "", "empty", """<Empty> from '@/components/site/empty' is ready, see its first lines."""),
    "search choice": (r"combo ?box(?:es)?|auto ?completes?", "", "finder", """<Finder> from '@/components/site/finder' is ready, see its first lines."""),
    "numbers": (r"numbers|figures|kpis?|statistics|stats", "", "numbers", f"""<Numbers> from '@/components/site/numbers' is ready, see its first lines. {_DATA}"""),
    "list to manage": (r"crud|manage\w*|admin list", "", "manage-list", f"""<ManageList> from '@/components/site/manage-list' is ready: a list with add, change and remove in windows, see its first lines. {_DATA}"""),
    "form in a window": (r"pop-?ups?|modals?|dialogs?", "", "form-dialog", """<FormDialog> from '@/components/site/form-dialog' is ready: a button that opens a form over the page, see its first lines."""),
    "side menu": (r"side ?(?:bar|menu)s?", "", "workspace", """<Workspace> from '@/components/site/workspace' is ready: the pages of an area at the side, see its first lines."""),
    "gallery": (r"galler(?:y|ies)|sliders?|carousels?|slideshows?", "gallery", "gallery", """<Gallery> from '@/components/site/gallery' is ready, its children are the slides. Its pictures are <Photo>."""),
    "photos": (r"photos?|pictures?|images?|icons?", "", "", """Real photos lie ready (see "Photos" above). A <Drawing> on the page is replaced by one of them, in the same place and size; its import goes. What stands on a photo must stay easy to read."""),
    "login": (r"log ?in|sign ?in|accounts?|regist\w+|sign ?up|members?", "", "", """The accounts are ready: login, register and logout from '@/lib/account-actions', noErrors from '@/lib/account-state', requireAccount() and currentAccount() from '@/lib/accounts', the texts in the group `account`. Never write a second login, never touch those files. The header shows "log in", or the name and a form with "log out"."""),
    "questions": (r"questions|faq|accordions?", "", "questions", """<Questions> from '@/components/site/questions' is ready, see its first lines. Only questions this business can answer; an answer nobody knows is a [gap]."""),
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


def _of(sources):
    """The packages these ready files call, in the version the base of a site has."""
    text, base = "".join(read(p) for p in sources), read_json(f"{site.START}/package.json", {})["dependencies"]
    return {n: base[n] for n in ("@base-ui/react", "lucide-react") if f"from '{n}" in text}


def _needs(names):
    return {**{n: v for k in names if PARTS[k][1] for n, v in SETTINGS["packages"][PARTS[k][1]].items()}, **_of(p for k in names if PARTS[k][2] for p in site.behind(PARTS[k][2]).values())}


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
        for rel, source in (site.behind(PARTS[name][2]) if PARTS[name][2] else {}).items():
            if not os.path.exists(f"{job.folder}/{rel}"):
                job.place(rel, source)
                job.placed.append((rel, source))
            english["parts"] = {**read_json(f"{READY}/texts.json", {}), **english.get("parts", {})}
    asked = read_json(f"{job.folder}/docs/plan.json", {})
    if "login" in names and not asked.get("login"):
        for rel in _LOGIN:
            pretended = mock.of(job.folder)
            if pretended and rel == "scripts/make-admin.mjs":
                continue
            ready = f"{mock.START}/{rel}" if pretended and rel == "lib/accounts.ts" else f"{site.START}/{rel}"
            job.place(rel, ready)
            job.placed.append((rel, ready))
        english["account"] = {**read_json(f"{site.START}/messages/en.json", {})["account"], **english.get("account", {})}
        asked["login"] = True
        asked["pages"] += [{"path": p, "does": d, "who": "everyone"} for p, d in (("/login", "Log in"), ("/register", "Make an account")) if p not in [x["path"] for x in asked["pages"]]]
        write_json(f"{job.folder}/docs/plan.json", asked)
    write_json(f"{job.folder}/messages/en.json", english)


def settle(job):
    """The ready files as they were; one that nobody calls goes out again, and its package with it."""
    texts = {r: read(f"{job.folder}/{r}") for r in job.changes() if r.endswith((".tsx", ".ts")) and os.path.exists(f"{job.folder}/{r}")}
    left = dict(job.placed)
    def called(rel):
        name = os.path.splitext(os.path.basename(rel))[0]
        return any(f"/{name}'" in t or f'/{name}"' in t for r, t in texts.items() if r != rel)
    while out := [r for r in left if r.startswith("components/") and not called(r)]:  # a window nobody opens takes its form with it
        for rel in out:
            left.pop(rel), texts.pop(rel, None)
            if os.path.exists(f"{job.folder}/{rel}"):
                os.remove(f"{job.folder}/{rel}")
    for rel, source in left.items():
        job.place(rel, source)
    names = {os.path.splitext(os.path.basename(r))[0] for r in left}
    gone = [k for k, (_, _, ready, _) in PARTS.items() if ready and f"components/site/{ready}.tsx" in dict(job.placed) and ready not in names]
    job.needs = {n: v for n, v in job.needs.items() if n not in _needs(gone) or n in _of(left.values())}


def install(project, needs):
    """After his yes, in the project itself. {file: what it held before}, for "undo it"."""
    names = ("package.json", "pnpm-lock.yaml", "pnpm-workspace.yaml")
    old = {n: open(f"{project}/{n}", "rb").read() if os.path.exists(f"{project}/{n}") else None for n in names}
    return old if needs and _pack(project, needs) else {}
