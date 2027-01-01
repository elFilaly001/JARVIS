"""The building line without the model: a stand-in puts a small finished site (test/judge) where the coder would write. No model, no graphics card, nothing in Documents.

    .venv/bin/python test/build_test.py mocked     only the front end, with mocked data and no database (about a minute; may run beside the other)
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
MOCK = "mocked" in sys.argv
os.sched_setaffinity(0, set(sorted(os.sched_getaffinity(0))[4 * MOCK:4 + 4 * MOCK]) or os.sched_getaffinity(0))  # both at once don't get in each other's way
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
        if os.path.exists(f"{at}/lib/mock.ts"):
            shutil.copytree(f"{ROOT}/test/judge-mock", at, dirs_exist_ok=True)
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


MOCKED = {**ASKED, "name": "trial-mocked", "mock": True}
MOCK_BROKEN = {
    "the same thing sent six times": [("lib/data/bookings.ts", ", [['day', 'slot']])", ")")],
    "a stranger who is not logged in can send it": BROKEN["a stranger who is not logged in can send it"]}


def a_mocked_site():
    """Only the front end (user, 29 December): no database anywhere, and the judge looks at the mocked rows as hard as at real ones."""
    him = build.Site("trial-mocked", "a website for a garage, just the front end, mocked data, no database", "site")
    him.plan(MOCKED)
    him.open()
    orders, do = [], him.do
    him.do = lambda role, order, *a, **k: orders.append(order() if callable(order) else order) or do(role, order, *a, **k)
    said = build._go(him, him.report)
    at = f"{T}/documents/trial-mocked"
    expect(f"mocked: he says it is ready: {said}", "is ready, sir" in said and "never be booked twice" in said)
    expect(f"mocked: every step went well {him.notes}", not him.notes)
    code = "".join(open(os.path.join(b, n), encoding="utf-8").read() for b, d, names in os.walk(at) if "node_modules" not in b and "/.git" not in b for n in names if n.endswith((".ts", ".tsx", ".mjs")))
    expect("mocked: no database is in it", "node:sqlite" not in code and not os.path.exists(f"{at}/lib/db.ts") and "mocked-1234" in open(f"{at}/jarvis.md", encoding="utf-8").read())
    expect("mocked: the coder is told in every order", all("HAS NO DATABASE" in o for o in orders if "Your order: " in o))
    expect("mocked: empty rows and missing fields are seen", "no first rows" in _mock_says("[]") and "field phone" in _mock_says("[{ day: '', slot: '', name: '' }]"))
    broken(at, MOCK_BROKEN, MOCKED, "mocked")
    who_works_there(at, "mocked:")


def _mock_says(rows):
    at = tempfile.mkdtemp(dir=T)
    put(f"{at}/lib/data/bookings.ts", f"const b = mock<Booking>('bookings', {rows}, [['day', 'slot']]) // name")
    return build.mock.problem(at, ASKED["things"])


def a_change():
    at, said = f"{T}/documents/trial-garage", []
    build.folders = projects.projects = lambda: {"trial-garage": at}
    build.later = lambda text, yes=None: said.append((text, yes))
    build.llm.form = lambda *a, **k: {"part": "front", "ask": "", "say": "A page with the prices", "restyle": "", "onto": "",
                                     "wishes": [{"wish": "a prices page", "page": "/prices", "does": "shows what is kept"}], "steps": [{"part": "front", "wishes": [1], "do": "Add the page /prices"}]}
    files.heard["text"] = "add a prices page to the trial garage"
    build.ask_change("a prices page")
    build._change(build._asked.pop("a prices page"))
    page = f"{at}/app/[locale]/prices/page.tsx"
    expect(f"the work is offered, not brought in: {said[0][0]}", "Shall I bring it" in said[0][0] and not os.path.exists(page))
    expect("a yes brings it in", "It's in" in said[0][1]() and os.path.exists(page))
    expect("the fixed files are as they were", "may not change" not in open(f"{at}/lib/accounts.ts", encoding="utf-8").read())
    files.undo()
    expect("undo it takes it away again", not os.path.exists(page))


def broken(source, mistakes=BROKEN, asked=ASKED, kind=""):
    def one(number, say, edits):
        at = f"{T}/broken{kind}{number}"
        shutil.copytree(source, at, symlinks=True, ignore=shutil.ignore_patterns(".next", ".trial"))
        for rel, old, new in edits:
            text = open(f"{at}/{rel}", encoding="utf-8").read()
            assert old in text, rel
            put(f"{at}/{rel}", text.replace(old, new))
        found = build.try_out(at, asked)
        expect(f"the judge finds: {say}", any(say in p for p in found["problems"]))
    jobs = [threading.Thread(target=one, args=(n, say, edits)) for n, (say, edits) in enumerate(mistakes.items())]
    for j in jobs:
        j.start()
    for j in jobs:
        j.join()


WINDOW = {
    "app/[locale]/book/form.tsx": """import { useTranslations } from 'next-intl'
import { FormDialog } from '@/components/site/form-dialog'
import { book } from './actions'

export function BookForm({ day, slots }: { day: string; slots: string[] }) {
  const t = useTranslations('book')
  return <FormDialog open={t('time')} title={t('title')} hidden={{ day }} send={book} label={t('send')} steps={[{ title: t('time'), fields: ['slot'] }, { title: t('name'), fields: ['name', 'phone'] }]}
    fields={[{ name: 'slot', label: t('time'), kind: 'choice', options: slots.map((slot) => ({ value: slot, label: slot })) }, { name: 'name', label: t('name'), required: true }, { name: 'phone', label: t('phone'), kind: 'tel', required: true }]} />
}
""",
    "app/[locale]/book/actions.ts": """'use server'

import { getTranslations } from 'next-intl/server'
import { revalidatePath } from 'next/cache'
import type { Sent } from '@/components/site/form'
import { addBooking, slots } from '@/lib/data/bookings'

export async function book(_: Sent, form: FormData): Promise<Sent> {
  const t = await getTranslations('book')
  const value = (key: string) => String(form.get(key) ?? '').trim()
  const [day, slot, name, phone] = [value('day'), value('slot'), value('name').slice(0, 100), value('phone').slice(0, 40)]
  if (!/^\\d{4}-\\d{2}-\\d{2}$/.test(day) || !slots.includes(slot) || !name || !phone) return { error: t('wrong') }
  if (!addBooking({ day, slot, name, phone })) return { errors: { slot: t('taken') } }
  revalidatePath('/', 'layout')
  return { done: t('done') }
}
"""}


def in_a_window(source):
    """The same booking in a window, in two steps, made of the ready parts: the judge must reach it, find nothing wrong, and still find the planted mistake."""
    at = f"{T}/window"
    shutil.copytree(source, at, symlinks=True, ignore=shutil.ignore_patterns(".next", ".trial"))
    for rel, text in WINDOW.items():
        put(f"{at}/{rel}", text)
    for rel, ready in site.behind("form-dialog").items():
        shutil.copyfile(ready, f"{at}/{rel}")
    for language in ASKED["languages"]:
        path = f"{at}/messages/{language}.json"
        put(path, json.dumps({**json.load(open(path, encoding="utf-8")), "parts": json.load(open(f"{site.READY}/texts.json", encoding="utf-8"))}))
    planted = "is broken: the same thing sent six times"
    second = threading.Thread(target=broken, args=(at, {planted: BROKEN[planted]}, ASKED, "window"))
    second.start()
    copy = f"{T}/window-good"
    shutil.copytree(at, copy, symlinks=True)
    found = build.try_out(copy, ASKED)
    expect(f"a form in a window and in steps is tried and nothing is wrong: {found['problems']} {found.get('untested')}", not found["problems"] and not found.get("untested"))
    second.join()


def who_works_there(source, kind=""):
    """A page for staff: they get in, and the judge sees when every visitor with an account does too (29 December: patients could have opened the page of the doctor)."""
    asked = {**(MOCKED if kind else ASKED), "pages": [{**p, "who": "staff"} if p["path"] == "/bookings" else p for p in ASKED["pages"]]}
    def one(guard):
        at = f"{T}/{guard}{kind}"
        shutil.copytree(source, at, symlinks=True, ignore=shutil.ignore_patterns(".next", ".trial"))
        for rel in ("app/[locale]/bookings/page.tsx", "app/[locale]/bookings/actions.ts"):
            put(f"{at}/{rel}", open(f"{at}/{rel}", encoding="utf-8").read().replace("requireAdmin", guard))
        found = build.try_out(at, asked)["problems"]
        if guard == "requireStaff":
            expect(f"{kind} a page for who works there is tried and nothing is wrong: {found}", not found)
        else:
            expect(f"{kind} the judge finds: visitors on a page for staff", any("every account can open it" in p for p in found) and any("every visitor with an account can send it" in p for p in found))
    jobs = [threading.Thread(target=one, args=(guard,)) for guard in ("requireStaff", "requireAccount")]
    for j in jobs:
        j.start()
    for j in jobs:
        j.join()


def he_learns():
    """What the browser found and his repair made go away is remembered; what is still wrong is not."""
    one, kept = object.__new__(build.Site), build.repairs.FILE
    found = lambda *problems: {"problems": list(problems), "tested": [], "untested": [], "pictures": []}
    trials, orders = [found("/book: crashes", "/: has 2 <h1>"), found("/: has 2 <h1>"), found()], []
    one.asked = {}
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
    for name in site.KIT:
        shutil.copyfile(f"{site.HERE}/start/parts/{name}.tsx", f"{at}/components/site/{name}.tsx")
    shutil.copyfile(f"{ROOT}/test/parts/page.tsx", f"{at}/app/[locale]/page.tsx")
    shutil.copyfile(f"{ROOT}/test/parts/actions.ts", f"{at}/app/[locale]/actions.ts")
    os.makedirs(f"{at}/.trial"), os.makedirs(f"{at}/app/[locale]/more")
    shutil.copyfile(f"{ROOT}/test/parts/more.tsx", f"{at}/app/[locale]/more/page.tsx")
    for what, script in (("sort, search, slide, and fit a phone and Arabic", "parts"), ("with forms, windows, menus and bars do what they should", "more")):
        shutil.copyfile(f"{ROOT}/test/parts/{script}.mjs", f"{at}/.trial/{script}.mjs")
        with Cage(at, browser=True, packages=True) as cage:
            said = cage.run(["node", f".trial/{script}.mjs"], 200)[1].strip()
        expect(f"the ready parts {what}: {said[-1500:]}", said.endswith("ALL WELL"))


if __name__ == "__main__":
    build.DOCUMENTS = files.DOCUMENTS = f"{T}/documents"
    os.makedirs(build.DOCUMENTS)
    build.JOBS, site.USED, files._KEPT, build.STATE, build.TASTE = f"{T}/jobs", f"{T}/used.json", f"{T}/kept", f"{T}/state", f"{T}/taste.md"
    build.work, build.log, build.Site._looked = stand_in, lambda line: None, lambda self, pictures: []
    photos.fill = lambda folder, searches, *a, **k: [put(f"{folder}/public/pictures/{photos.slug(s)}.webp", "x") for s in searches[:1]] and searches[1:]  # no internet in a test
    photos.icon = lambda folder, words, name="": put(f"{folder}/public/icons/{photos.slug(words)}.svg", "<svg/>") or True
    build.llm.form = lambda messages, form, *a, **k: {name: json.loads(messages[1]["content"].split("\n\n", 1)[1])[name] for name in form["properties"]}
    try:
        if MOCK:
            a_mocked_site()
        else:
            parts = threading.Thread(target=the_parts)
            parts.start()
            he_learns()
            a_new_site()
            together = threading.Thread(target=broken, args=(f"{T}/documents/trial-garage",))
            together.start()
            in_a_window(f"{T}/documents/trial-garage")
            together.join()
            who_works_there(f"{T}/documents/trial-garage")
            a_change()
            parts.join()
    finally:
        shutil.rmtree(T, ignore_errors=True)
    print("\nAll as it should be." if not wrong else f"\n{len(wrong)} wrong.")
    sys.exit(bool(wrong))
