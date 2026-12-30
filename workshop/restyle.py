"""A new design for ONE page that is there: "change the design of the login page".

The first try (27 December) took more than ten minutes, drew a box around the form and rebuilt three other pages on the way. So here code does the planning: it collects the files of that page,
the model writes them anew in one answer, and only those files can change. The compiler and the real browser (in the cage) look at the result, then the model looks at the picture.
"""
import base64
import json
import os
import re

from body.common import read, read_json
from body.memory import TASTE
from brain import llm

from . import job as jobs
from . import photos, site
from .work import check

TRIES = 4  # answers of the model for one page, repairs included
_IMPORT = re.compile(r"from ['\"](?:@/|(\.\.?/))([\w./\[\]-]+)['\"]")
_SHARED = re.compile(r"(?:^|/)(?:ui|header|footer|menu|languages|drawing|photo|icon|reveal|layout)\.tsx$|^components/ui/")  # a change here is a change on every page

_RULES = """You are a designer who writes code: Next.js, React, TypeScript, Tailwind classes. You give ONE page of a finished site a new design.
- It must be another page at first sight: another LAYOUT, not the same one with a box, a line or another colour. Use the whole width on a wide screen. Decide first in `idea` what stands where on a wide screen and on a phone.
- It must clearly belong to this site: its colours, letters, buttons and fields, and its picture where that helps.
- What the page DOES stays exactly the same: every field with its name, id, label, error text and default value, every action, link and check.
- Everything written as before: texts only through t('...') from messages/en.json, never a word in the code. Try to do with the texts that are there. A new one goes into `texts`, in the group the page uses already; promise nothing the business didn't say.
- Exactly one <h1>. Only the theme's colours (bg-paper bg-surface bg-accent bg-dark text-ink text-quiet text-on-accent text-on-dark border-line). start/end, ms-/me-, ps-/pe-, never left/right: Arabic runs the other way. Phone first, then md: and lg:.
- Never a <select>, <option> or anything else the browser draws by itself. Only Tailwind classes, never style={{}} or CSS. No colour that isn't in the theme.
- The design follows the purpose of the site: a company is calm, high class and square.
- Words over a picture need a calm, nearly closed ground under them.
- Never: everything in the centre, glows, blobs, frosted glass, purple or two-colour fades, pills above titles, icons in circles, shadows, three equal boxes.
files = every file you change, WHOLE, from its first to its last line. Leave out what stays as it is."""

_ADD = """You are a designer who writes code: Next.js, React, TypeScript, Tailwind classes. You add something to ONE page of a finished site.
- What is on the page stays as it is and where it is, unless he says otherwise. The new part gets the place he named; else the place where a visitor needs it. Decide first in `idea` where it stands on a wide screen and on a phone.
- It must look as if it had always been there: the titles, space, widths, lines, corners and buttons of its neighbours, and the parts of components/ui.tsx.
- A part of some size is a file of its own from the list of paths; the page only calls it.
- Numbers and rows that no function of lib/data gives yet: a new function in the new file lib/data/... of the list. It begins like the others there: import { all } from '../db.ts', and import './<table>.ts' so that the table exists. Values always as `?`. Counting and adding up is done in SQL.
- Server components read lib/data directly, after requireAdmin(), requireStaff() or requireAccount() when the page has it; what belongs to one visitor only with his account_id. Only plain values go to a client component, never a function.
- Texts only through t('...') from messages/en.json, never a word in the code: new ones go into `texts`, in the group the page uses already. Promise nothing and claim nothing the business didn't say; what nobody knows is a gap in [square brackets].
- Exactly one <h1> on the page. Only the theme's colours (bg-paper bg-surface bg-accent bg-dark text-ink text-quiet text-on-accent text-on-dark border-line). start/end, ms-/me-, ps-/pe-, never left/right. Phone first, then md: and lg:.
- Never a <select>, style={{}}, CSS, glows, pills, icons in circles, shadows, three equal boxes.
files = every file you change or make, WHOLE, from its first to its last line. Leave out what stays as it is."""


def _find(folder, path):
    """An import as a file of the project, or ""."""
    return next((f"{path}{end}" for end in ("", ".tsx", ".ts", "/index.tsx") if os.path.isfile(f"{folder}/{path}{end}")), "")


def parts_of(folder, page):
    """(the files that make up this page and may change, what they use and may only be read)."""
    roots = [r for r in jobs.files(folder) if r.endswith("/page.tsx") and re.sub(r"/\([^/]+\)|/\[locale\]", "", os.path.dirname(r).removeprefix("src/").removeprefix("app")) == page.rstrip("/")]
    if not roots:
        return [], []
    mine, used, left = [], [], [roots[0]]
    while left:
        rel = left.pop(0)
        mine.append(rel)
        for near, name in _IMPORT.findall(read(f"{folder}/{rel}")):
            found = _find(folder, os.path.normpath(f"{os.path.dirname(rel)}/{near}{name}") if near else name)
            if not found or found in mine + used + left:
                continue
            (left if found.endswith(".tsx") and not _SHARED.search(found) else used).append(found)
    return mine, used


def _told(folder, project, page, said, mine, used):
    show = dict.fromkeys([*mine, *used, "app/globals.css", "app/[locale]/page.tsx"])
    texts = read_json(f"{folder}/messages/en.json", {})
    groups = {g for rel in mine for g in re.findall(r"(?:useTranslations|getTranslations)\(['\"]([\w.]+)", read(f"{folder}/{rel}"))}
    return (f"He said: \"{said}\"\nThe page: {page}\nThe site: {project}\n\n{read(f'{folder}/docs/design.json')[:1500]}\n\nWhat the owner likes and hates (this wins):\n{read(TASTE)[:3000]}\n\n"
            + photos.there(folder)
            + "Texts that are there: " + str({g: texts.get(g) for g in sorted(groups)})[:3000] + "\n\n"
            + "\n\n".join(f"===== {rel}{' (YOU MAY CHANGE THIS)' if rel in mine else ' (only to read)'}\n{read(f'{folder}/{rel}')[:9000]}" for rel in show if os.path.isfile(f"{folder}/{rel}")))


def _room(folder, page, kinds):
    """(the new files an addition may make, the data files, only to read). He once had to write a data file anew to add one function, and it came back broken."""
    if kinds == ["photos"]:
        return [], []  # another picture needs no new file: he made two for nothing
    slug = page.strip("/").replace("/", "-") or "home"
    data = [r for r in jobs.files(folder) if r.startswith("lib/data/") and r.endswith(".ts") and not r.endswith(".test.ts")]
    return [f"components/{slug}/{kind}.tsx" for kind in kinds or ["part"]] + ([f"lib/data/{slug}-numbers.ts"] if data else []), data[:6]


def _form(mine, layouts=()):
    text = {"type": "string", "maxLength": 200}
    return {"type": "object", "additionalProperties": False, "required": [*(["layout"] if layouts else []), "idea", "files", "texts"], "properties": {
        **({"layout": {"enum": list(layouts)}} if layouts else {}),
        "idea": {"type": "string", "maxLength": 400},
        "files": {"type": "array", "minItems": 1, "maxItems": len(mine), "items": {"type": "object", "additionalProperties": False, "required": ["path", "content"], "properties": {"path": {"enum": mine}, "content": {"type": "string"}}}},
        "texts": {"type": "array", "maxItems": 12, "items": {"type": "object", "additionalProperties": False, "required": ["group", "name", "text"], "properties": {"group": text, "name": text, "text": text}}}}}


def held(old, new):
    """What the page did before and doesn't any more: "" = nothing. A lost field or action is no design."""
    old, new = (re.sub(r"<(?:Drawing|Photo|Icon)\b[^>]*>", "", text) for text in (old, new))  # a picture may change, and its name is no field
    for what, find in (("name", r"\bname=\"([\w-]+)\""), ("the action", r"\baction=\{(\w+)\}"), ("the link", r"\bhref=\"([^\"]+)\""), ("the text", r"\bt\('([\w.]+)'\)"), ("the check", r"\b(require(?:Account|Admin)|setRequestLocale)\(")):
        if lost := sorted(set(re.findall(find, old)) - set(re.findall(find, new))):
            return f"The page lost {what} {', '.join(lost)}. The design changes, what the page does stays."
    return ""


def _write(job, made, mine, before, said=""):
    """Puts one answer into the copy. What is wrong with it, or ""."""
    for one in made["files"]:
        os.makedirs(os.path.dirname(f"{job.folder}/{one['path']}"), exist_ok=True)
        with open(f"{job.folder}/{one['path']}", "w", encoding="utf-8") as f:
            f.write(one["content"].rstrip() + "\n")
    path = f"{job.folder}/messages/en.json"
    texts = read_json(path, {})
    if made_up := next((f"The text {t['name']} holds {what}. Write a gap in [square brackets]" for t in made["texts"] if (what := site.invented(t["text"], (said + read(path) + read(f"{job.folder}/jarvis.md")).lower()))), ""):
        return made_up
    for t in made["texts"]:
        if isinstance(texts.get(t["group"]), dict) and re.fullmatch(r"[a-z]\w*", t["name"]) and t["name"] not in texts[t["group"]]:
            texts[t["group"]][t["name"]] = t["text"]
    if made["texts"]:
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps(texts, ensure_ascii=False, indent=2) + "\n")
    return held(before, "\n".join(read(f"{job.folder}/{r}") for r in mine))


_LOOK = """This is a picture of a page after its new design ({what}). The order was: "{said}". The idea: {idea}
Judge it like a strict art director. good = false when: a big part of it is an empty hole, words can't be read or lie over each other, something is cut off (on a photo: the head of a person or half of the main thing), parts touch or stand crooked, or it looks like a plain form with nothing designed.
what = the ONE most important thing to change, concretely: where, and what it should be instead. Empty when it is good."""


_LOOK_ADD = """This is a picture of a page after something was added to it ({what}). The order was: "{said}". The idea: {idea}
good = false when: the new part isn't there, it looks like a stranger beside the rest (other letters, space, lines or widths), words can't be read or lie over each other, something is cut off (on a photo: the head of a person or half of the main thing), or parts touch. An empty chart, table or calendar is fine: there is no data yet. The rest of the page is not your subject.
what = the ONE most important thing to change on the NEW part, concretely. Empty when it is good."""


def look(folder, picture, said, idea, add=False):
    """What the picture shows that must change, or ""."""
    try:
        with open(f"{folder}/{picture['file']}", "rb") as f:
            shot = base64.b64encode(f.read()).decode()
    except OSError:
        return ""
    got = llm.form([{"role": "user", "content": [{"type": "text", "text": (_LOOK_ADD if add else _LOOK).format(what=f"{picture['width']} px wide", said=said, idea=idea)}, {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{shot}"}}]}],
                   {"type": "object", "additionalProperties": False, "required": ["good", "what"], "properties": {"good": {"type": "boolean"}, "what": {"type": "string", "maxLength": 300}}}, 200)
    return "" if got["good"] else got["what"]


def page(job, name, path, said, checks, trial, step, tell, add=None, layouts=None, flaws=""):
    """Writes the page anew, or adds to it: `add` = (the parts, what he must know about them). `layouts` = {name: what it is}, one of which it gets. (what is still wrong, or "", the idea, the layout). `trial(folder)` opens it in the browser; `step(text)` says where he is and raises when he shall stop."""
    mine, used = parts_of(job.folder, path)
    if not mine:
        raise jobs.Refused(f"I don't find the page {path}")
    before = "\n".join(read(f"{job.folder}/{r}") for r in mine)
    pages, told = mine, ""
    if add:
        new, data = _room(job.folder, path, add[0])
        used = [*used, *(r for r in data if r not in used)] + [r for r in jobs.files(job.folder) if r in ("components/ui.tsx",) and r not in used]
        ready = [r for r in jobs.files(job.folder) if r.startswith("components/site/") and re.search(r"/(?:chart|data-table|calendar|gallery|choice)\.tsx$", r) and r not in used]
        mine, told = [*mine, *new], f"\n\n{add[1]}New files you may make: {', '.join(new)}\n" + "".join(f"\n===== {r} (ready, only its first lines)\n{read(f'{job.folder}/{r}').split('  const ')[0][:2500]}\n" for r in ready)
    elif layouts:
        told = "\n\nThe layout: choose the one that fits what the visitor comes to do, and build it as it is described. Give its name in `layout`.\n" + "\n".join(f"- {n}: {what}" for n, what in layouts.items())
    talk = [{"role": "system", "content": _ADD if add else _RULES}, {"role": "user", "content": _told(job.folder, name, path, said, mine, used) + told + (f"\n\nThis stands in the files already and is not allowed any more. Put it right on the way, what it does stays:\n{flaws}" if flaws else "")}]
    wrong, idea, best, looked, chosen = "", "", None, 0, ""
    for number in range(1, TRIES + 1):
        step(f"{'adding to' if add else 'designing'} {path}" if number == 1 else f"improving {path}")
        made = llm.form(talk, _form(mine, layouts or ()), 9000)
        idea, chosen = made["idea"], made.get("layout", "")
        wrong = _write(job, made, pages, before, said)
        wrong = "" if add and re.search(r"\b(?:remove|delete|replace|instead|take out)\b", said, re.I) else wrong  # then something has to go
        wrong = wrong or check(job, checks)
        tell(f"RESTYLE {path} {number}: {idea[:200]} | {' '.join(wrong.split())[:300] or 'compiles'}")
        if not wrong:
            step(f"trying {path} in a browser")
            site.translate(job.folder)
            found = trial(job.folder)
            wrong = "\n".join(p for p in found["problems"] if p.startswith((f"{path}:", f"{path},", "next build", "the header")))[:3000]
            tell(f"RESTYLE trial: {' '.join(wrong.split())[:300] or 'works'}")
            if not wrong:
                best = {r: read(f"{job.folder}/{r}") for r in (*mine, "messages/en.json") if os.path.exists(f"{job.folder}/{r}")}
                shots = [p for p in found["pictures"] if p["path"] == path and p["language"] == "en"]
                ugly = next((f"{p['width']} px wide: {w}" for p in shots if (w := look(job.folder, p, said, idea, bool(add)))), "") if looked < 2 else ""
                looked += 1
                tell(f"RESTYLE look: {ugly or ('good' if looked < 3 else 'not judged again')}")
                if not ugly:
                    return "", idea, chosen
                wrong = f"It works, but this was seen on the picture: {ugly}"
        talk = [*talk[:2], {"role": "assistant", "content": "\n\n".join(f"===== {f['path']}\n{f['content']}" for f in made["files"])}, {"role": "user", "content": f"Not good yet:\n{wrong[:3000]}\n\nGive the whole answer once more, with that put right."}]
    if best:  # the last one that worked
        for rel, text in best.items():
            with open(f"{job.folder}/{rel}", "w", encoding="utf-8") as f:
                f.write(text)
        site.translate(job.folder)
        return "", idea, chosen
    return wrong, idea, chosen
