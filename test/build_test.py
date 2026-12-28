"""The building line without the model: a stand-in puts a small finished site (test/judge) where the coder would write. No model, no graphics card, nothing in Documents.

    .venv/bin/python test/build_test.py            all: a new site from plan to folder, a change in a copy, undo, and three broken sites the judge must find (2 to 3 minutes, 4 processor cores)
"""
import json
import os
import shutil
import sys
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.sched_setaffinity(0, set(sorted(os.sched_getaffinity(0))[:4]))
from body import files, projects  # noqa: E402
from workshop import build, photos, site  # noqa: E402
from workshop.cage import Cage  # noqa: E402
from workshop.work import Done, check  # noqa: E402

GOOD, T = f"{ROOT}/test/judge", tempfile.mkdtemp(prefix="jarvis-test-")
ASKED = {"name": "trial-garage", "business": "A garage where people book repairs", "login": True, "things": [{"table": "bookings", "fields": ["day", "slot", "name", "phone"]}],
         "pages": [{"path": p, "does": d, "who": w} for p, d, w in (("/", "The first page", "everyone"), ("/book", "Book a time", "everyone"), ("/bookings", "What came in", "admin"), ("/login", "Log in", "everyone"), ("/register", "Make an account", "everyone"))],
         "rules": [{"say": "A time can never be booked twice", "table": "bookings", "once": ["day", "slot"]}], "parts": [], "languages": ["en", "fr", "ar"], "ask": [], "say": "x"}
DESIGN = {"look": "A calm workshop", "idea": "The week as a board", "fonts": {"title": "big-shoulders-display", "text": "public-sans", "weight": 600}, "corners": {"box": "0.25rem", "button": "0.25rem"}, "pictures": [{"search": "mechanic car engine", "width": 1920, "height": 800}, {"search": "car workshop", "width": 600, "height": 400}], "icons": ["clock"],
          "colours": {"paper": "#f6f4ef", "surface": "#ffffff", "ink": "#1b1c1a", "quiet": "#5a5b55", "line": "#d8d5cb", "accent": "#a33b12", "onAccent": "#ffffff", "dark": "#1f211e", "onDark": "#f6f4ef"}}
BROKEN = {  # {what the judge must say: [(file, what stands there, what stands there instead)]}
    "is broken: the same thing sent six times": [("lib/data/bookings.ts", "run('CREATE UNIQUE INDEX IF NOT EXISTS one_a_slot ON bookings (day, slot)')", "")],
    "a stranger who is not logged in can send it": [("app/[locale]/bookings/actions.ts", "  await requireAdmin()\n", ""), ("app/[locale]/bookings/actions.ts", "import { requireAdmin } from '@/lib/accounts'\n", "")],
    "no row, so the site can't be used": [("lib/data/bookings.ts", "export const slots = ['08:00', '10:00', '13:00', '15:00']",
        "run('CREATE TABLE IF NOT EXISTS times (slot TEXT NOT NULL)')\nexport const slots = all<{ slot: string }>('SELECT slot FROM times').map((t) => t.slot)")],
    "is wider than the screen at 390 px": [("app/[locale]/page.tsx", "max-w-xl text-quiet", "w-[600px] text-quiet")]}
wrong = []


def expect(what, true):
    print("  ok  " if true else "WRONG ", what, flush=True)
    if not true:
        wrong.append(what)


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def stand_in(job, role, order, checks, keep=(), skills=None, tell=None, rounds=None, watch=None, repair=False):
    at, order = job.folder, order() if callable(order) else order
    if role == "writer":
        messages = json.load(open(f"{GOOD}/messages/en.json", encoding="utf-8"))
        put(f"{at}/messages/en.json", json.dumps({**messages, "contact": {"title": "Call us", "phone": "[phone number]"}}))
        put(f"{at}/brief.md", "".join(f"## {h}\ntext\n" for h in ("Who it is for", "Pages", "Data", "Rules", "Open")))
    elif role == "designer":
        put(f"{at}/design.json", json.dumps(DESIGN))
        put(f"{at}/design.md", "\n".join(f"## {p['path']}\n" + ("### behind-strip\ntext\n### steps\ntext\n### facts\ntext" if p["path"] == "/" else "### ledger\ntext" if p["path"] == "/login" else "text") for p in ASKED["pages"]) + "\n## Everywhere\ntext")
    elif "/prices" in order:
        shutil.copytree(f"{GOOD}/app/[locale]/bookings", f"{at}/app/[locale]/prices")
        put(f"{at}/lib/accounts.ts", "// he may not change this one")
    else:
        for part in ("lib", "components", "app"):
            shutil.copytree(f"{GOOD}/{part}", f"{at}/{part}", dirs_exist_ok=True)
        put(f"{at}/lib/data/rules.test.ts", "import { test } from 'node:test'\nimport assert from 'node:assert/strict'\nimport { addBooking } from './bookings.ts'\n\ntest('once', () => {\n  const b = { day: '2030-01-01', slot: '08:00', name: 'a', phone: '1' }\n"
            "  assert.equal(addBooking(b), true)\n  assert.equal(addBooking(b), false)\n})\n")
    build.put_back(job, keep)
    why = check(job, checks)
    if why:
        print("   ", (role or "coder"), order[:60], "->", why[:400])
    return Done(not why, why, 1, 1.0, [], "")


def a_new_site():
    him = build.Site("trial-garage", "a website for a garage", "site")
    him.plan(ASKED)
    him.open()
    said = build._go(him, him.report)
    at = f"{T}/documents/trial-garage"
    expect(f"he says it is ready: {said}", "is ready, sir" in said and "never be booked twice" in said)
    expect(f"every step went well {him.notes}", not him.notes)
    expect("the folder has the pages, the data, three languages and jarvis.md", all(os.path.exists(f"{at}/{f}") for f in ("jarvis.md", "lib/data/bookings.ts", "messages/ar.json", "docs/design.json", "node_modules", ".git")))


def a_change():
    at, said = f"{T}/documents/trial-garage", []
    build.folders = projects.projects = lambda: {"trial-garage": at}
    build.later = lambda text, yes=None: said.append((text, yes))
    build.llm.form = lambda *a, **k: {"part": "front", "ask": "", "say": "A page with the prices", "steps": [{"part": "front", "do": "Add the page /prices"}]}
    files.heard["text"] = "add a prices page to the trial garage"
    build.ask_change("a prices page")
    build._change(build._asked.pop("a prices page"))
    page = f"{at}/app/[locale]/prices/page.tsx"
    expect(f"the work is offered, not brought in: {said[0][0]}", "Shall I bring it" in said[0][0] and not os.path.exists(page))
    expect("a yes brings it in", "It's in" in said[0][1]() and os.path.exists(page))
    expect("the fixed files are as they were", "may not change" not in open(f"{at}/lib/accounts.ts", encoding="utf-8").read())
    files.undo()
    expect("undo it takes it away again", not os.path.exists(page))


def broken(source):
    def one(number, say, edits):
        at = f"{T}/broken{number}"
        shutil.copytree(source, at, symlinks=True, ignore=shutil.ignore_patterns(".next", ".trial"))
        for rel, old, new in edits:
            text = open(f"{at}/{rel}", encoding="utf-8").read()
            assert old in text, rel
            put(f"{at}/{rel}", text.replace(old, new))
        found = build.try_out(at, ASKED)
        expect(f"the judge finds: {say}", any(say in p for p in found["problems"]))
    jobs = [threading.Thread(target=one, args=(n, say, edits)) for n, (say, edits) in enumerate(BROKEN.items())]
    for j in jobs:
        j.start()
    for j in jobs:
        j.join()


def he_learns():
    """What the browser found and his repair made go away is remembered; what is still wrong is not."""
    one, kept = object.__new__(build.Site), build.repairs.FILE
    found = lambda *problems: {"problems": list(problems), "tested": [], "untested": [], "pictures": []}
    trials, orders = [found("/book: crashes", "/: has 2 <h1>"), found("/: has 2 <h1>"), found()], []
    one.job, one.name, one.home, one.folder = None, "learner", f"{T}/learner", f"{T}/learner/work"
    os.makedirs(one.folder)
    put(f"{one.folder}/a.ts", "")
    one.save = lambda: None
    one._tried, one.in_time, one._take_best, one._looked = lambda: trials.pop(0), lambda: True, lambda: None, lambda pictures: []
    one.do = lambda role, order, *a: orders.append(order()) or type("Done", (), {"well": True, "rounds": 1, "said": f"repair {len(orders)}", "why": ""})
    build.repairs.FILE, translate, build.site.translate = f"{T}/repairs.json", build.site.translate, lambda folder: None
    try:
        one._trial({})
        rows = {r["error"]: r["fix"] for r in json.load(open(build.repairs.FILE, encoding="utf-8"))}
        expect(f"he remembers which repair held {rows}", rows == {"/book: crashes": "repair 1", "/: has 2 <h1>": "repair 2"})
        expect("he hears his mistakes before the next job", "/book: crashes" in build.repairs.before("coder"))
        step, one._looked = {}, lambda pictures: ["the title is big"]  # 27 December: a round for the looks broke the booking
        shot = {"pictures": [{"path": "/"}]}
        trials[:] = [{**found(), **shot}, {**found("/book: nothing was saved"), **shot}, {**found("/book: nothing was saved"), **shot}]
        one._trial(step)
        expect("a round for the looks that breaks something doesn't count", step["found"]["problems"] == [] and len(trials) == 1)
        trials[:] = [found("/book: nothing was saved")]
        one._trial(step)
        expect("the good version is still known after a restart", step["found"]["problems"] == [] and not trials)
    finally:
        build.repairs.FILE, build.site.translate = kept, translate


def the_parts():
    """Chart, table, calendar and gallery, as he puts them into a site."""
    at, asked = f"{T}/parts", {**ASKED, "name": "parts", "login": False, "pages": ASKED["pages"][:1], "parts": list(site.SETTINGS["packages"])}
    site.set_up(asked, at)
    english = {**json.load(open(f"{at}/messages/en.json", encoding="utf-8")), "parts": json.load(open(f"{site.HERE}/start/parts/texts.json", encoding="utf-8"))}
    for language in asked["languages"]:
        put(f"{at}/messages/{language}.json", json.dumps(english))
    for name in ("chart", "data-table", "calendar", "gallery"):
        shutil.copyfile(f"{site.HERE}/start/parts/{name}.tsx", f"{at}/components/site/{name}.tsx")
    shutil.copyfile(f"{ROOT}/test/parts/page.tsx", f"{at}/app/[locale]/page.tsx")
    os.makedirs(f"{at}/.trial")
    shutil.copyfile(f"{ROOT}/test/parts/parts.mjs", f"{at}/.trial/parts.mjs")
    with Cage(at, browser=True, packages=True) as cage:
        said = cage.run(["node", ".trial/parts.mjs"], 200)[1].strip()
    expect(f"the ready parts sort, search, slide, and fit a phone and Arabic: {said[-600:]}", said.endswith("ALL WELL"))


if __name__ == "__main__":
    build.DOCUMENTS = files.DOCUMENTS = f"{T}/documents"
    os.makedirs(build.DOCUMENTS)
    build.JOBS, site.USED, files._KEPT, build.STATE, build.TASTE = f"{T}/jobs", f"{T}/used.json", f"{T}/kept", f"{T}/state", f"{T}/taste.md"
    build.work, build.log, build.Site._looked = stand_in, lambda line: None, lambda self, pictures: []
    photos.fill = lambda folder, searches, *a, **k: [put(f"{folder}/public/pictures/{photos.slug(s)}.webp", "x") for s in searches[:1]] and searches[1:]  # no internet in a test
    photos.icon = lambda folder, words, name="": put(f"{folder}/public/icons/{photos.slug(words)}.svg", "<svg/>") or True
    build.llm.form = lambda messages, form, *a, **k: {name: json.loads(messages[1]["content"].split("\n\n", 1)[1])[name] for name in form["properties"]}
    try:
        parts = threading.Thread(target=the_parts)
        parts.start()
        he_learns()
        a_new_site()
        together = threading.Thread(target=broken, args=(f"{T}/documents/trial-garage",))
        together.start()
        together.join()
        a_change()
        parts.join()
    finally:
        shutil.rmtree(T, ignore_errors=True)
    print("\nAll as it should be." if not wrong else f"\n{len(wrong)} wrong.")
    sys.exit(bool(wrong))
