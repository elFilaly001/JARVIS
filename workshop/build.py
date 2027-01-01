"""Building by voice: a new site, a back end, or a change in a project that is there. One job at a time, in the background.

A new site          plan (he says yes) -> fixed base -> writer -> designer -> coder, one part at a time -> trial in a real browser -> pictures looked at -> his folder
A project of his    worked on in a COPY, checked, and only his yes brings it over; "undo it" works for both

What is done and what is next stands in state/jobs/<name>/steps.json, so a job goes on after a restart.
"""
import base64
import contextlib
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time

from body import files, flaws, projects
from body.common import BEFORE, DO, QUESTION, STATE, No, asks, behind, busy, does, later, launch, listed, log, making, offers, read, read_json, run, same_sound, write, write_json
from body.common import projects as folders
from body.memory import TASTE
from brain import llm

from . import job as jobs
from . import adding, logo, mock, photos, repairs, restyle, site
from .cage import SETTINGS, Cage
from .job import Job, Refused
from .work import check, put_back, work

HERE = os.path.dirname(os.path.abspath(__file__))
JOBS, DOCUMENTS = f"{STATE}/jobs", os.path.expanduser("~/Documents")
_END = "\n\nWhen it is written, run `tsc --noEmit` once. When it says nothing, stop: don't open again what you just wrote (it is tried in a real browser after you), and answer with one or two sentences: what you did."
CODER = ["coder", "nextjs", "react", "tailwind", "typescript"]
_now = {"step": None, "held": 0, "stopped": False, "at": "", "left": 0, "spoke": 0}
_asked = {}  # what was asked for: {the sentence: its plan}, from the question to the yes


class Stopped(Exception):
    pass


# ---- he goes first, and he can stop it ----
@contextlib.contextmanager
def paused():
    """While Jarvis answers, the workshop leaves him the model."""
    step, _now["held"], _now["spoke"] = _now["step"], _now["held"] + 1, time.time()
    if step and step.cage.gate:
        step.cage.gate.hold()
    try:
        yield
    finally:
        _now["held"] -= 1
        if not _now["held"] and (step := _now["step"]) and step.cage.gate:
            step.cage.gate.release()


def _watch(step):
    _now["step"] = step
    if _now["held"]:
        step.cage.gate.hold()
    if _now["stopped"]:
        step.stop()


def progress():
    if not _now["at"]:
        return ""
    return f"Now: {_now['at']}." + (f" {_now['left']} steps to go." if _now["left"] > 1 else "")


@does("build.stop")
def stop(_=""):
    if "flaws" in busy and "build" not in busy:
        return flaws.stop()
    learning = any(n in busy for n in ("learn", "alone"))
    if not learning and "build" not in busy:
        raise No("I'm not building or learning anything, sir.")
    if learning and ("build" not in busy or re.search(r"\b(?:learn|study)", files.heard["text"], re.I)):  # until 1 January what he learned by himself could not be stopped at all
        from . import alone  # noqa: PLC0415  (it needs this file first)
        alone.enough()
        return "I'll stop there, sir."
    _now["stopped"] = True
    if _now["step"]:
        _now["step"].stop()
    return "I'll stop there, sir."


class Work:
    """One job on disk: base/ (what may not change), work/ (where it is made), steps.json (what is done and what is next)."""

    def __init__(self, name, said, kind):
        self.name, self.said, self.kind = name, said, kind
        self.home = f"{JOBS}/{name}"
        self.base, self.folder, self.list = f"{self.home}/base", f"{self.home}/work", f"{self.home}/steps.json"
        self.steps, self.began, self.notes, self.job = [], time.time(), [], None

    def save(self):
        write_json(self.list, {"said": self.said, "kind": self.kind, "steps": self.steps, "notes": self.notes, "spent": round(time.time() - self.began)})

    def load(self):
        was = read_json(self.list, {})
        self.steps, self.notes, self.began = was.get("steps", []), was.get("notes", []), time.time() - was.get("spent", 0)

    def in_time(self):
        return time.time() - self.began < SETTINGS["hours"] * 3600

    def do(self, role, order, checks, skills=None, rounds=None, repair=False):
        """One order for one role. The files that are fixed are put back after it, whatever he did to them."""
        if _now["stopped"]:
            raise Stopped
        done = work(self.job, role, order, checks, keep=self.keep(), skills=skills, rounds=rounds, watch=_watch, tell=self.trace, repair=repair)
        _now["step"] = None
        log(f"WORKSHOP {self.name}: {role} {'done' if done.well else 'NOT done'} in {done.rounds} rounds, {done.seconds:.0f} s{'' if done.well else ': ' + ' '.join(done.why.split())[:300]}")
        if _now["stopped"] or done.why == "you said stop":
            raise Stopped
        return done

    def trace(self, what):
        """Everything he tries, beside the job: without it nobody can see why a step fails."""
        with open(f"{self.home}/trace.txt", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {what}\n")

    def keep(self):
        return [r for r in jobs.files(self.base) if r in self.fixed]

    fixed = ()

    def share(self, *names):
        """These files are agreed from here on: nobody changes them any more."""
        for rel in names:
            os.makedirs(os.path.dirname(f"{self.base}/{rel}"), exist_ok=True)
            shutil.copyfile(f"{self.folder}/{rel}", f"{self.base}/{rel}")
        self.fixed = (*self.fixed, *names)

    def run(self):
        """Every step that is not done yet. A step that fails is noted, and the next one goes on: the trial at the end tells what it broke."""
        for number, step in enumerate(self.steps):
            if step.get("done"):
                continue
            if not self.in_time() and step["do"] not in ("trial", "hand over"):
                self.notes.append(f"no time left for: {step['say']}")
                step["done"] = "no time"
                continue
            _now.update(at=step["say"], left=len(self.steps) - number)
            began = time.time()
            why = getattr(self, "_" + step["do"].replace(" ", "_"))(step)
            step.update(done="well" if not why else "not right", seconds=round(time.time() - began))
            if why:
                self.notes.append(f"{step['say']}: {' '.join(str(why).split())[:200]}")
            self.save()


def try_out(folder, asked):
    """Opens the site in a real browser, inside the cage. What was found: {"problems", "tested", "untested", "pictures"}."""
    shutil.rmtree(f"{folder}/.trial", ignore_errors=True)
    write(f"{folder}/.trial/plan.json", json.dumps({"login": asked["login"], "pages": asked["pages"], "languages": asked["languages"], "rules": [{"say": r["say"], "table": r["table"], "fields": r["once"]} for r in asked["rules"]], "mock": bool(asked.get("mock"))}))
    with Cage(folder, browser=True, packages=True) as cage:
        well, out = cage.run(["node", "/opt/trial/trial.mjs"], 900)
    return read_json(f"{folder}/.trial/found.json", {}) or {"problems": [f"the trial broke off: {out.strip()[-600:]}"], "tested": [], "untested": [], "pictures": []}


def _testable(rules):
    """What a test of lib/data can show. Who may open a page is tried in the browser, and what happens with passwords and links belongs to the accounts."""
    return [r["say"] for r in rules if not r["once"] and r.get("held", "data") == "data"]


# ---- a new site ----
class Site(Work):
    fixed = tuple(site.fixed())

    def plan(self, asked):
        parts = [p for p in asked["pages"] if p["path"] not in ("/", "/login", "/register")]
        self.steps = [{"do": "set up", "say": "setting up the project"}, {"do": "brief", "say": "writing the texts"}, {"do": "design", "say": "designing the pages"},
                      *([{"do": "data", "say": "making the mocked data" if asked.get("mock") else "making the database"}] if asked["things"] else []), *([{"do": "rules", "say": "testing the rules"}] if asked["things"] and _testable(asked["rules"]) else []), {"do": "frame", "say": "building the home page"},
                      *([{"do": "accounts", "say": "building the login"}] if asked["login"] else []), *({"do": "page", "say": f"building the page {p['path']}", "path": p["path"]} for p in parts),
                      {"do": "words", "say": "translating"}, {"do": "trial", "say": "trying every page and form"}, {"do": "hand over", "say": "bringing it to your projects"}]
        shutil.rmtree(self.home, ignore_errors=True)
        os.makedirs(self.home)
        write_json(f"{self.home}/plan.json", asked)
        self.save()

    def open(self):
        self.asked = read_json(f"{self.home}/plan.json", {})
        if os.path.isdir(self.base):
            self.job = Job(self.base, self.folder)
            self.fixed = (*self.fixed, "app/globals.css", "app/fonts.ts", *(r for r in ("plan.json", "taste.md", "brief.md", "design.md", "design.json") if os.path.exists(f"{self.base}/{r}")))

    def _set_up(self, step):
        shutil.rmtree(self.base, ignore_errors=True)
        shutil.rmtree(self.folder, ignore_errors=True)
        site.set_up(self.asked, self.base)
        taste = read(TASTE)
        if mark := self.asked.get("logo file"):
            os.makedirs(f"{self.base}/public", exist_ok=True)
            shutil.copyfile(mark, f"{self.base}/public/logo{os.path.splitext(mark)[1].lower()}")
            taste += f"\n## The logo\n\n- public/logo{os.path.splitext(mark)[1].lower()}: the header and the footer show it with an <img>, its alt is the name of the site\n- its colours: {', '.join(self.asked['logo']) or 'only black, white and grey'}. The accent is one of them\n"
        with open(f"{self.base}/taste.md", "w", encoding="utf-8") as f:
            f.write((taste or "# What the owner likes and hates\n\nNothing special said yet.\n") + "\n## Used already, take something else\n" + site.used(self.asked) + "\n")
        self.job = Job(self.base, self.folder)
        self.job.packages()
        self.fixed = (*self.fixed, "app/globals.css", "app/fonts.ts", "plan.json", "taste.md")

    def _brief(self, step):
        done = self.do("writer", "Read plan.json. Write brief.md, then all texts of the site into messages/en.json (it holds some already: keep those, change site.name and site.description). Touch no other file.",
                       [site.keep_texts, lambda folder: site.brief_problem(folder, self.said)])
        self.share("brief.md")
        return "" if done.well else done.why

    def _design(self, step):
        done = self.do("designer", site.kit(self.folder, whole=False) + "Read plan.json, brief.md, messages/en.json and taste.md. Write design.json and design.md; say there which page uses which ready part. Touch no other file.", [site.design_problem])
        if site.design_problem(self.folder, taste=False):
            raise Refused(f"the design did not work out: {done.why[:200]}")  # without colours nothing can be built
        self.share("design.md", "design.json")
        site.dress(self.folder)
        for rel in ("app/globals.css", "app/fonts.ts"):
            shutil.copyfile(f"{self.folder}/{rel}", f"{self.base}/{rel}")
        if missing := site.pictures(self.folder, self.trace):
            self.trace(f"PHOTOS not found: {', '.join(missing)}")
        self.share("design.md")
        return "" if done.well else done.why

    _code = [site.keep_texts, ["tsc", "--noEmit"], site.code_problem]
    _rule_tests = ["bash", "-c", "DATABASE_FILE=:memory: node --test lib/data/*.test.ts"]  # an empty database every time

    def _given(self, more=()):
        """The files every step needs, handed over with the order. Opening them one by one cost more time than writing the page (50 answers for /book)."""
        ready = site.kit(self.folder)
        always = ["plan.json", "brief.md", "design.md", "app/globals.css", "i18n/navigation.ts", "lib/mock.ts" if self.asked.get("mock") else "lib/db.ts", "lib/accounts.ts", "components/site/menu.tsx", "app/[locale]/layout.tsx", "components/ui.tsx", "components/site/header.tsx", "app/[locale]/page.tsx"]
        data = sorted(r for r in jobs.files(self.folder) if r.startswith("lib/data/") and not r.endswith(".test.ts"))
        names, text = dict.fromkeys([*always, *data, *more, "messages/en.json"]), "The files you need, as they are now:\n\n"
        for rel in names:  # what never changes stands first: the model remembers a beginning it has read before
            if os.path.isfile(f"{self.folder}/{rel}") and len(text) + len(one := read(f"{self.folder}/{rel}")) < 60000:
                text += f"===== {rel}\n{one.rstrip()}\n\n"
        others = [r for r in jobs.files(self.folder) if r not in names and not r.startswith((".trial", "data/", "app/fonts/"))]
        return text + f"===== end of the files\nAlso there: {', '.join(others)}\nDon't open the files above again, open only what isn't here.\n\n{ready}Your order: "

    def _coder(self, order, checks=None, rounds=None, repair=False, more=()):
        done = self.do("coder", lambda: self._given(more() if callable(more) else more) + (mock.HOW if self.asked.get("mock") else "") + order + _END, checks or self._tests(), CODER, rounds, repair)
        self.said = done.said
        with open(f"{self.home}/said.txt", "a", encoding="utf-8") as f:  # what he thinks he did: only to look back at
            f.write(f"--- {time.strftime('%H:%M')} {'well' if done.well else 'NOT well'}, round {done.rounds}\n{done.said[:3000]}\n{done.why[:1500]}\n")
        return "" if done.well else done.why

    def _tests(self):
        return [*self._code, *([self._rule_tests] if self.job and any(n.endswith(".test.ts") for n in jobs.files(self.folder)) else [])]

    def _data(self, step):
        if self.asked.get("mock"):
            return self._coder("Build only the mocked data of this site: one file lib/data/<table>.ts for every entry of `things` in plan.json, with exactly those fields, and the functions the pages of brief.md will need. "
                               "Every rule of plan.json with `once` stands in the last part of mock(); the other rules are looked at in the function that saves. No pages yet, no tests, and nothing tried out by hand: when `tsc --noEmit` says nothing, you are done.",
                               [*self._code, lambda folder: mock.problem(folder, self.asked["things"])])
        return self._coder("Build only the data of this site: one file lib/data/<table>.ts for every entry of `things` in plan.json, with exactly those tables and columns, and the functions the pages of brief.md will need "
                           "(add, list, change, remove, and which choices are still free). Every rule of plan.json with `once` is held by a UNIQUE index on exactly those columns; the other rules are looked at in the function that saves. "
                           "account_id is a plain INTEGER NOT NULL, without REFERENCES: the table of the accounts belongs to lib/accounts.ts. "
                           "A table the visitors only choose from (services, rooms, kinds), which no page of the plan lets the owner fill, puts its first rows in by itself when it is empty: a new site must work at once. "
                           "The pages read such a list from there, also the home page, so that it stands in one place. No pages yet, no tests, and nothing tried out by hand: when the files are written, run `tsc --noEmit` and `node /opt/trial/data.mjs` (it looks at your tables and says what is missing). When both say nothing, you are done.",
                           [*self._code, ["node", "/opt/trial/data.mjs"]])

    def _rules(self, step):
        """Only for what code can't see. "Never twice" is held by the database (data.mjs looks), and the trial sends it six times at once."""
        rules = _testable(self.asked["rules"])
        if not rules:
            return ""
        return self._coder("Write lib/data/rules.test.ts, with node:test and node:assert/strict: one short test for each rule below, and nothing else. It saves one value the rule allows and one it forbids. "
                           "The tests run with DATABASE_FILE=:memory:, so nothing has to be prepared or cleaned up; any number will do as account_id. Import the functions from './<table>.ts'. "
                           "Dates are worked out from today (new Date()), never written down.\n" + "\n".join(f"- {r}" for r in rules) +
                           "\nWhen the code breaks a rule, repair the code in lib/data, never bend the rule. Touch nothing else.",
                           [*self._code, self._rule_tests])

    def _frame(self, step):
        return self._coder("Build the frame and the first page, exactly as design.md says: components/ui.tsx (the buttons, fields and headings every page will use), components/site/header.tsx (<Navbar> in the kind that suits the design, or your own bar with <Menu>: the name, the links to the pages everyone may see, <Languages>"
                           + (", and at the end log in, or the name and log out from currentAccount(), and by currentAccount()'s role the pages for who works there ('staff') and for the owner ('admin'), where the plan has them" if self.asked["login"] else "") + "), components/site/footer.tsx, and app/[locale]/page.tsx. " + self._wished("/") + "Links to pages that come later are fine. Touch no other page.",
                           more=[r for r in jobs.files(self.folder) if r.startswith("components/site/")],
                           checks=[*self._tests(), lambda folder: "" if not self.asked["login"] or "logout" in read(f"{folder}/components/site/header.tsx") else "components/site/header.tsx: who is logged in can't log out. Beside the name: <form action={logout}> with a button, logout from '@/lib/account-actions'"])

    def _wished(self, *paths):
        """What he asked for on these pages, in the words of the plan."""
        wishes = [w for p in self.asked["pages"] if p["path"] in paths for w in p.get("how") or p.get("wishes", ())]
        return "All of this must really work there:\n" + "\n".join(f"- {w}" for w in wishes) + "\n" if wishes else ""

    def _accounts(self, step):
        return self._coder("Build app/[locale]/login/page.tsx and app/[locale]/register/page.tsx with their forms in components/site/account-forms.tsx, as design.md says and in the same look as the rest. "
                           "The actions are ready: login, register and logout from '@/lib/account-actions', noErrors from '@/lib/account-state', texts in the group `account`. " + self._wished("/login", "/register") + "Touch no other page.", more=("lib/account-actions.ts", "lib/account-state.ts"))

    def _page(self, step):
        page = next(p for p in self.asked["pages"] if p["path"] == step["path"])
        who = {"everyone": "Everybody may open it.", "staff": "Only who works there: requireStaff() first, in the page and in every action. They work together, so everybody there sees the same rows.", "account": "Only who is logged in: requireAccount() first, in the page and in every action, and only his own rows.", "admin": "Only the owner of the site: requireAdmin() first, in the page and in every action."}[page["who"]]
        return self._coder(f"Build the page {page['path']}: app/[locale]{page['path']}/page.tsx with what belongs to it (actions.ts, its form), as brief.md and design.md say. {page['does'].rstrip('. ')}. {who} "
                           + self._wished(page["path"]) +
                           "Use the functions of lib/data and the parts of components/ui.tsx. Leave the other pages as they are." + _lessons(self.folder, f"form action {page['does']}"), more=lambda: self._about_pages([page["path"]]))

    def _words(self, step):
        left = site.translate(self.folder, lambda what: None)
        return f"these texts stayed in English: {', '.join(left[:5])}" if left else ""

    # ---- trying it ----
    def _tried(self):
        shutil.rmtree(f"{self.folder}/.next", ignore_errors=True)
        put_back(self.job, self.keep())
        return try_out(self.folder, self.asked)

    def _looked(self, pictures):
        """The designer looks at the pictures of his pages."""
        design, found = read(f"{self.folder}/design.md"), []
        form = {"type": "object", "additionalProperties": False, "required": ["problems"], "properties": {"problems": {"type": "array", "maxItems": 1, "items": {"type": "object", "additionalProperties": False, "required": ["where", "what"], "properties": {
            "where": {"type": "string", "maxLength": 120}, "what": {"type": "string", "maxLength": 300}}}}}}
        for shots in [[p] for p in pictures]:  # one at a time: a picture can't be cut off, and he waits that long when he says something
            parts = [{"type": "text", "text": f"This is a picture of the page {shots[0]['path']} of a website, just built: " + ", ".join(f"{p['width']} px wide in {site.NAMES[p['language']]}" for p in shots) + f".\n\nWhat was designed:\n{design[:6000]}\n\n{read(TASTE)[:3000]}\n\n"
                      "Most pages are good: then give an empty list. Name one thing only when a visitor would call the page broken at first sight: words over each other or cut off, words that can't be read on what is behind them, a big empty hole, parts that touch, something far too big or small. "
                      "Say where it is and what must change. Never ask for a new part, another text or another place. A page with nothing in it yet is fine. Names in [square brackets] are gaps on purpose."}]
            try:
                with open(f"{self.folder}/{shots[0]['file']}", "rb") as f:
                    parts.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()}})
            except OSError:
                continue  # asked without a picture he makes a fault up
            while time.time() - _now["spoke"] < 40 and not _now["stopped"]:
                time.sleep(0.5)  # a picture takes seconds and can't be cut off, so none while he talks with me
            if _now["stopped"]:
                raise Stopped
            found += [f"{shots[0]['path']}, {p['where']}: {p['what']}" for p in llm.form([{"role": "user", "content": parts}], form, 700)["problems"]]
        self.trace("LOOK " + (" | ".join(found) or "good"))
        return found

    def _trial(self, step):
        best, was = tuple(step["best"]) if step.get("best") and os.path.isdir(f"{self.home}/best") else None, {}  # after a restart the good one still counts
        problems = list(best[2]) if best else []
        for number in range(1, SETTINGS["looks"] + 1):
            found = self._tried()
            left = {repairs.key(p) for p in found["problems"]}
            for problem, said in was.items():
                if repairs.key(problem) not in left:  # really gone in the browser: that is worth remembering
                    repairs.keep(problem, said)
            was = {}
            again = [p for p in found["pictures"] if not problems or any(r.startswith((f"{p['path']}, ", f"{p['path']}: ")) for r in problems)]  # after a repair only the pages that had a remark
            looks = self._looked(again) if again and self.in_time() and number < SETTINGS["looks"] else []
            log(f"TRIAL {self.name} {number}: {len(found['problems'])} problems, {len(looks)} of the look, {len(found['tested'])} things tested. " + " | ".join(" ".join(p.split())[:160] for p in found["problems"][:6]))
            score = len(found["problems"])
            if best is None or score <= best[0]:
                best = step["best"] = (score, found, looks)
                shutil.rmtree(f"{self.home}/best", ignore_errors=True)
                for rel in jobs.files(self.folder):
                    if not rel.startswith((".trial", "data/")):
                        write(f"{self.home}/best/{rel}", "")
                        shutil.copyfile(f"{self.folder}/{rel}", f"{self.home}/best/{rel}")
                shutil.rmtree(f"{self.home}/pictures", ignore_errors=True)
                if os.path.isdir(f"{self.folder}/.trial/pictures"):
                    shutil.copytree(f"{self.folder}/.trial/pictures", f"{self.home}/pictures")
                self.save()
            if best[0] == 0 and score:  # everything worked, and a repair of the looks broke it: the one before is the better site
                break
            if not found["problems"] and not looks or number == SETTINGS["looks"] or not self.in_time():
                break
            problems = found["problems"] + looks
            for i in range(0, min(len(problems), 16), 8):  # a few at a time
                self._coder("The finished site was opened in a real browser, every form was sent, and the designer looked at the pages. Repair the cause of each of these, and nothing else:\n" + "\n".join(f"{n}. {p}" for n, p in enumerate(problems[i:i + 8], 1)) + "".join(dict.fromkeys(filter(None, map(repairs.known, problems[i:i + 8])))), rounds=2, repair=True, more=lambda some=problems[i:i + 8]: self._about_pages(some))
                was.update({p: self.said for p in problems[i:i + 8] if p in found["problems"]})
            site.translate(self.folder)
        self._take_best()
        step["found"] = {"problems": best[1]["problems"], "tested": best[1]["tested"], "untested": best[1]["untested"]}
        return "; ".join(best[1]["problems"][:3])

    def _about_pages(self, problems):
        """The files of the pages these remarks are about."""
        paths = {m[1].rstrip("/") for p in problems if (m := re.match(r"(/[\w/\[\]-]*)", p))}
        return [r for r in jobs.files(self.folder) if any(os.path.dirname(r) == f"app/[locale]{path}" for path in paths) or r.startswith("components/site/") and "the header" in " ".join(problems)]

    def _take_best(self):
        """A repair that made it worse doesn't count."""
        for rel in jobs.files(self.folder):
            if not rel.startswith((".trial", "data/")):
                os.remove(f"{self.folder}/{rel}")
        for rel in jobs.files(f"{self.home}/best"):
            os.makedirs(os.path.dirname(f"{self.folder}/{rel}"), exist_ok=True)
            shutil.copyfile(f"{self.home}/best/{rel}", f"{self.folder}/{rel}")

    # ---- into his folder ----
    def _hand_over(self, step):
        target = f"{DOCUMENTS}/{self.asked['name']}"
        if os.path.lexists(target):
            raise Refused(f"there is a folder {self.asked['name']} already")
        found = next((s.setdefault("found", {"problems": ["it was not tried"], "tested": [], "untested": []}) for s in self.steps if s["do"] == "trial"))
        put_back(self.job, self.keep())
        if wrong := check(self.job, self._tests()):  # the very files he gets
            found["problems"].append(f"the finished site does not compile: {' '.join(wrong.split())[:300]}")
        made = [r for r in jobs.files(self.folder) if not r.startswith((".trial/", "data/", "taste.md")) and not jobs.SECRET.search(r) and (not jobs.UNTOUCHED.search(r) or os.path.exists(f"{self.base}/{r}"))]
        spare = site.unused(self.folder)
        made = [r for r in made if r not in spare]
        aside = {"brief.md", "design.md", "design.json", "plan.json"}
        for rel in made:
            to = f"{target}/{'docs/' if rel in aside else ''}{rel}"
            os.makedirs(os.path.dirname(to), exist_ok=True)
            shutil.copyfile(f"{self.folder}/{rel}", to)
        with open(f"{target}/jarvis.md", "x", encoding="utf-8") as f:
            f.write(self.about(found))
        site.install(target)
        subprocess.run(["git", "init", "-q"], cwd=target, capture_output=True, timeout=20)
        files.keep(f"the new project {self.asked['name']}", target, {}, new_folder=True)
        done = subprocess.run(["pnpm", "exec", "tsc", "--noEmit"], cwd=target, capture_output=True, text=True, timeout=120)  # his own copy, with its own packages
        if done.returncode and not wrong:
            found["problems"].append(f"the finished folder does not compile: {done.stdout.strip()[:300]}")
        site.remember(self.folder)

    def about(self, found):
        """jarvis.md: the memory of the project, one screen, in plain words."""
        a, design = self.asked, read_json(f"{self.folder}/design.json", {})
        who = {"everyone": "", "account": " (only who is logged in)", "staff": " (only who works there)", "admin": " (only you)"}
        gaps = sorted(set(re.findall(r"\[[^\]\n]{3,60}\]", read(f"{self.folder}/messages/en.json").split("{", 1)[-1])))[:12]
        brief_open = re.search(r"## Open\b[^\n]*\n(.*?)(?=\n#|\Z)", read(f"{self.folder}/brief.md"), re.S)
        rows = [f"# {a['name']}", "", a["business"], "", "## Pages", *(f"- `{p['path']}` {p['does']}{who[p['who']]}" for p in a["pages"]), "",
                *(["## What it keeps", *(f"- {t['table']}: {', '.join(t['fields'])}" for t in a["things"]), ""] if a["things"] else []),
                *(["## Rules", *(f"- {r['say']}" + (f" (held by the {'mocked data' if a.get('mock') else 'database'}: {', '.join(r['once'])} only once)" if r["once"] else "") for r in a["rules"]), ""] if a["rules"] else []),
                "## Design", f"- {design.get('look', '')}", f"- The idea: {design.get('idea', '')}", "- Colours and letters: `docs/design.json`. Pages: `docs/design.md`.", "",
                "## How to start", "- `pnpm dev`, then http://localhost:3000. " + ("There is no database: the data is mocked in `lib/data`, and after a restart the first rows are back." if a.get("mock") else "The database is the file `data/app.db`, it makes itself."),
                *(["- The accounts are pretended: user@example.com, staff@example.com and admin@example.com, password mocked-1234. Never put this online."] if a["login"] and a.get("mock") else ["- To see what comes in, you must be the owner: register on the site, then `node scripts/make-admin.mjs your@email`", *(["- Who works there registers too, then `node scripts/make-admin.mjs their@email staff`"] if any(p["who"] == "staff" for p in a["pages"]) else [])] if a["login"] else []), "",
                "## How it is built", "- Next.js, Tailwind classes, " + ("mocked data (`lib/mock.ts`), no database: a real back end takes over in `lib/data`" if a.get("mock") else "SQLite of Node") + ". Texts in `messages/en.json`; the other languages are made from it.", "- Fixed code, not to be changed: `lib/mock.ts`" if a.get("mock") else "- Fixed code, not to be changed: `lib/db.ts`" + (", `lib/accounts.ts`" if a["login"] else "") + ", `components/site/menu.tsx`.", "",
                "## Still open", *(f"- Fill in: {g}" for g in gaps), *(line for line in (brief_open[1].strip().splitlines() if brief_open else []) if line.startswith("- ")),
                *(f"- Not right yet: {' '.join(p.split())[:220]}" for p in found["problems"][:6]), *(f"- Not tried: {u}" for u in found["untested"])]
        return "\n".join(rows) + "\n"

    def report(self):
        found = next((s.get("found") for s in self.steps if s["do"] == "trial"), None) or {"problems": ["it was not tried"], "tested": [], "untested": []}
        name = self.asked["name"].replace("-", " ")
        if found["problems"]:
            n = len(found["problems"])
            return f"The {name} website is there, sir, but {'one thing is' if n == 1 else f'{n} things are'} not right yet. {'' if n == 1 else 'The first: '}{_plain(found['problems'][0])}. {'' if n == 1 else 'The rest is in its jarvis.md. '}Shall I start it?"
        if found["untested"]:  # opened well, but what it is made for was never seen to work: that is not "ready"
            return f"The {name} website is there, sir, and its pages open. But I couldn't try this rule: {found['untested'][0].rstrip('.')}. So look at that yourself first. Shall I start it?"
        rule = next((r["say"] for r in self.asked["rules"] if any(t.startswith(r["say"]) for t in found["tested"])), "")
        return f"The {name} website is ready, sir. Every page opens and every form saves{f'; {rule[0].lower() + rule[1:].rstrip(".")}' if rule else ''}. Shall I start it?"


def _plain(problem):
    problem = problem.removeprefix("the database: ")
    return re.sub(r"\s+", " ", re.sub(r"\(.*?\)|\{.*?\}|[\"`]", "", problem)).split(". ")[0][:160].strip(" .:")


def _spoken(why):
    """Why it stopped, for his ear. On 31 December he read a stack trace aloud; all of it stands in the log and in the trace.txt of the job."""
    return re.split(r"[({\[<`]|\bat async\b|\w+://|\s/\w|\bnode:|\b\w*Error\b", " ".join(str(why).split()))[0][:160].strip(" :;,.-") or "something in it broke"


def _go(work_, done):
    """The background part of every job."""
    _now.update(stopped=False, step=None)
    try:
        work_.run()
        return done()
    except Stopped:
        work_.save()
        return f"I've stopped working on {work_.name.replace('-', ' ')}, sir. What is done so far is kept."
    except Refused as why:
        work_.save()
        log(f"WORKSHOP {work_.name} refused: {why}")
        return f"I had to stop with {work_.name.replace('-', ' ')}, sir: {_spoken(why)}. The rest is in my log."
    finally:
        making.clear()
        _now.update(at="", left=0, step=None)


# ---- the orders ----
_after = []  # what he asked for while a job was going on


def _free(again=None):
    """One job at a time. again = (action, what): it is kept, and he is asked about it when the job is done."""
    if "build" in busy:
        if again:
            _after[:] = [x for x in _after if x[1:] != again] + [(files.heard["text"] or again[1], *again)]  # until 30 December the second one threw the first away
        raise No(f"I'm still {busy['build']}, sir. {'I will come back to this when that is done.' if again else 'One thing at a time.'}")


def _sure(plan):
    """The question before a job. An order is an order: only "can you build ...?" may have been a mere question."""
    return f"{plan} Shall I, sir?" if files.heard["text"].partition(BEFORE)[0].rstrip().endswith("?") else ""


def _begun(plan):
    """What he says when he begins. Without a question before it, he tells what he understood: "stop building" is still possible."""
    return "I'm on it, sir." if _sure(plan) else f"{plan} I'm on it, sir."


def next_order():
    """Said by the main loop when nothing is being built any more: what he had asked for in the meantime."""
    if not _after or "build" in busy:
        return
    said, action, what = _after.pop(0)
    files.heard["text"] = said
    try:
        question = QUESTION[action](what)
    except No as why:
        later(str(why))
        return
    if question:
        later(f"You asked for one more thing, sir. {question}", lambda: DO[action](what))
        return
    try:
        later(f"Now the other thing you asked for, sir. {DO[action](what)}")
    except No as why:
        later(str(why))


_back = {}  # what he was asked about a new site, and the whole order it belongs to


def _ask_back(said, question):
    _back.update(said=said, heard=files.heard["text"], question=question, at=time.time())
    raise No(question)


meanwhile = lambda text: None  # noqa: E731  (jarvis.py puts his voice here: a plan takes a minute, and nobody likes a minute of silence)


def _planned(what):
    heard, _, before = files.heard["text"].partition(BEFORE)
    said = ("\n" if "\n" in heard else " / ").join(dict.fromkeys(filter(None, (heard, what)))) + (BEFORE + before if before else "")
    if _back and time.time() - _back["at"] < 600 and files.heard["text"] != _back["heard"] and _back["heard"] not in heard:  # his answer alone ("Yes, with accounts.") would be a new order, and the first one forgotten. When it comes at once, the brain puts them together itself
        said = f"{_back['said']}\nYou asked him: {_back['question']}\nHe answered: {said}\n(If that is no answer but another website, only the last one counts.)"
    if said not in _asked:
        _asked.clear()
        meanwhile("Let me plan the website first, sir. That takes about a minute.")
        _asked[said] = site.plan(said)
    return said, _asked[said]


@asks("build.site")
def ask_site(what):
    _free(("build.site", what))
    said, asked = _planned(what)
    if asked["ask"] and "\nYou asked him: " not in said:
        _ask_back(said, " ".join(asked["ask"]))
    if os.path.lexists(f"{DOCUMENTS}/{asked['name']}"):
        _ask_back(said, f"There is a project called {asked['name']} already, sir. What shall I call the new one?")
    return _sure(_site_said(asked))


def _site_said(asked):
    return f"{asked['say'].rstrip(' .')}. It takes me up to {SETTINGS['hours']} hours."


@does("build.site")
def build_site(what):
    _free(("build.site", what))
    said, asked = _planned(what)
    _back.clear()
    him = Site(asked["name"], said, "site")
    if "logo" in said.lower() and (mark := logo.find(asked["name"])):  # he spoke of it, and there is one with the name of the site
        asked.update({"logo file": mark, "logo": logo.colours(mark)})
    asked["like"] = site.like(said)
    him.plan(asked)
    _start(him)
    return _begun(_site_said(asked))


def _start(him):
    him.open()
    making[:] = [him.asked["name"]]

    def finished():
        text = him.report()
        later(text, lambda: projects.start(him.asked["name"]))
    behind("build", f"building the {him.name.replace('-', ' ')} website", lambda: _go(him, finished))
    return "I'm on it, sir."


GO_ON = f"{STATE}/go_on"  # he restarted himself while he was building: then nobody has to say yes once more


def _how_far(steps):
    """How far a job really is (29 December: "why does he tell me the dor copy website is half done ?????", and there was no page yet)."""
    pages = [s for s in steps if s["do"] in ("frame", "page", "accounts")]
    ready = sum(bool(s.get("done")) for s in pages)
    return f"{ready} of {len(pages)} parts with pages are built" if ready else "there is no page yet"


_asked_of = {"name": "", "at": 0.0}  # the unfinished website he was asked about, and when: "just delete it" means that one


def _half():
    """The websites that were never finished, the newest first."""
    rows = [(os.path.getmtime(f"{JOBS}/{n}/steps.json"), n) for n in (os.listdir(JOBS) if os.path.isdir(JOBS) else ()) if (was := read_json(f"{JOBS}/{n}/steps.json", {})).get("kind") == "site" and any(not s.get("done") for s in was["steps"])]
    return [n for _, n in sorted(rows, reverse=True)]


def spoken_of():
    """Was he asked about an unfinished website just now?"""
    return time.time() - _asked_of["at"] < 600


def _which_half(what):
    """The unfinished website he means. One with another name is never taken for it: "delete the garage website" is about a project that is done."""
    there = _half()
    name = " ".join(w for w in _words(what).split() if w not in ("the", "my", "a", "it", "that", "this", "one", "website", "site", "job", "project", "unfinished", "current"))
    said = f" {_words(what if name else files.heard['text'])} "  # the name that belongs to this order; in the whole sentence others can stand: "delete the rose hotel and go on with the bakery"
    if named := next((n for n in there if f" {_words(n)} " in said), ""):
        return named
    if other := next((n for n in folders() if n != "time" and f" {_words(n)} " in said), ""):  # "this time" is no project
        raise No(f"{other} isn't an unfinished website, sir.")
    if name:
        part = [n for n in there if set(name.split()) <= set(_words(n).split())]  # "the hotel"
        named = part[0] if len(part) == 1 else max(there, key=lambda n: same_sound(name, n), default="")
        if not named or len(part) != 1 and not same_sound(name, named):
            raise No(f"I have no unfinished website called {name}, sir.")
        return named
    if spoken_of() and _asked_of["name"] in there:
        return _asked_of["name"]
    if len(there) != 1:
        raise No(f"Which one, sir: {listed(n.replace('-', ' ') for n in there)}?" if there else "No website is half done, sir.")
    return there[0]


def _kept(name):
    him = Site(name, read_json(f"{JOBS}/{name}/steps.json", {})["said"], "site")
    him.load()
    return him


def _leave(name):
    """He said no: it stays where it is, and he isn't asked about it again (31 December: the same question at nine starts, and nine times no)."""
    write_json(f"{JOBS}/{name}/steps.json", {**read_json(f"{JOBS}/{name}/steps.json", {}), "left": True})
    log(f"WORKSHOP {name} is left alone after his no")


@does("build.continue")
def go_on(what):
    _free()
    return _start(_kept(_which_half(what)))


@does("build.drop")
def drop(what):
    """Into the trash, so that it can be taken back."""
    name = _which_half(what)
    if _words(name) in map(_words, making):
        raise No("I'm building that one right now, sir. Say stop building first.")
    called = name.replace("-", " ")
    if not run("gio", "trash", f"{JOBS}/{name}", seconds=60)[0]:
        raise No(f"I couldn't put the {called} website in the trash, sir.")
    offers[:] = [o for o in offers if f"The {called} website isn't finished" not in o[0]]
    return f"The unfinished {called} website is in the trash, sir."


def unfinished():
    """After a restart: a job that was in the middle. He is asked whether it shall go on, until he says no."""
    asked_already = os.path.exists(GO_ON) and time.time() - os.path.getmtime(GO_ON) < 600
    if os.path.exists(GO_ON):
        os.remove(GO_ON)
    for name in _half():
        was = read_json(f"{JOBS}/{name}/steps.json", {})
        if time.time() - os.path.getmtime(f"{JOBS}/{name}/steps.json") < 3 * 86400 and not was.get("left"):
            if asked_already:
                _start(_kept(name))
                return

            def question():
                _asked_of.update(name=name, at=time.time())
                return f"The {name.replace('-', ' ')} website isn't finished, sir: {_how_far(was['steps'])}. Shall I go on with it?"
            later(question, lambda: _start(_kept(name)), lambda: _leave(name))
            return


# ---- a project that is there ----
_PAGE = {"type": "string", "maxLength": 80}
_CHANGE = site._object(wishes=site._list(12, site._object(wish={"type": "string", "maxLength": 200}, page=_PAGE, does={"enum": ["looks different", "shows what is kept", "keeps or changes something", "repairs something"]}), 1), restyle=_PAGE, onto=_PAGE, part={"type": "string"},
                       steps=site._list(6, site._object(part={"type": "string"}, wishes=site._list(12, {"type": "integer", "minimum": 1, "maximum": 12}, 1), do={"type": "string", "maxLength": 700}), 1), say={"type": "string", "maxLength": 330}, ask={"type": "string", "maxLength": 160})
_ORDER = """You plan a change in a project that is there. Fill in the form; a coder who knows nothing of this talk does each step.
wishes = first write down everything he asks for, one by one, in his words and with every detail he gave: a number, a colour, who may do it, until when. "Add, change and delete a book" is one wish. Nothing he did not say. page = the address of the page where it is seen or done, one that is there or a new one; empty when it is on no page. does = "looks different" when only the look changes, "shows what is kept" when it only reads, "keeps or changes something" when something new is saved, checked or forbidden, "repairs something" when it is there and wrong.
restyle = the address of the page ("/login", "/" for the home page) when he ONLY wants ONE page that is there to look different: another design, layout or look. "Change the layout" or "change it" without a page = "/". Else empty: also when something new is added, something is repaired, or more pages are meant.
onto = the address of the page when ALL he wants is something ADDED to ONE page that is there (a chart, a table, a calendar, a gallery, photos, questions, prices), or its pictures changed. Without a page in his words: the page where it is needed most. Else empty: for a new page, a login, a new kind of thing to keep, or wishes for more than one page.
part = the part of the project it is mostly about.
steps = what has to be made, in order, at most six and as few as possible, each complete by itself: what, where, with which fields, who may use it, and what the page says when something isn't allowed. wishes = the numbers of the wishes it is for. Every wish is in a step. Has the project two parts, what is saved in the back end and seen on a page is in a step of both, the back end before the front end. Has it only one, what is saved and the page for it are ONE step. One page with all that belongs to it (its form, its texts, the link to it) is ONE step. When something is to be repaired, say what goes wrong and that he has to find the cause first. No step only to install something, to run a command or a migration.
Only what he asked for: no rule of your own beside it, no deadline, no limit, no fee. A route or page is only for who is logged in, unless he says that everybody may use it. Never payments.
say = for his ear, one or two short sentences, at most 40 words: what you will make, and who can see it. No names of files, tables or fields. ask = one question, only when it can't be done without the answer ("add a field": which one?); else empty. Never ask about taste, colours or the kind of look: you choose. Never ask for facts like a price, a text or a phone number: the page says that it isn't set yet, and he fills it in. For a number he left open (how many days, how many places) take what is usual and name it in say. A chart or a table shows what the project keeps already: choose the most useful of it, don't ask."""


def _lacks(got, parts):
    """What a plan for a change forgets, for him to put right. Code counts, he decides: of three wishes one was in no step, and of a thing to keep only the page was made (30 December)."""
    if got["restyle"] or got["onto"]:
        return []  # one page, made in one go from his own words
    found, count = [], len(got["wishes"])
    for n, wish in enumerate(got["wishes"], 1):
        where = {s["part"] for s in got["steps"] if n in s["wishes"]}
        if not where:
            found.append(f'No step is for wish {n}: "{wish["wish"]}"')
        elif {"back", "front"} <= set(parts) and wish["does"] == "keeps or changes something" and (gone := {"back", "front"} - where) and (wish["page"] or gone == {"back"}):
            found.append(f'Wish {n} ("{wish["wish"]}") is saved in the back end and done on a page, and no step for it is in the part {gone.pop()}. Add that step, or say in "does" that it only shows what is kept')
    found += [f"Step {n} is for none of his wishes: leave it out, or put it into the step it belongs to" for n, s in enumerate(got["steps"], 1) if not any(0 < w <= count for w in s["wishes"])]
    return found


def _words(text):
    return " ".join(re.findall(r"[a-z0-9]+", str(text).lower()))


def _his(said):
    """Only his own words, without what he was asked and what was said before."""
    return "\n".join(line.removeprefix("He answered: ") for line in said.partition(BEFORE)[0].splitlines() if not line.startswith(("You asked him: ", "(If that is no answer")))


def _project(what):
    """The project he means: named in the order, or open in VS Code. What the brain made of it comes first: "close Taxi and add a form to the garage" was planned for Taxi. A folder may be called like a word ("make the login work"), so one with "in" or "to" before it wins."""
    for text in (what, _his(files.heard["text"]), files.heard["text"]):
        if named := [n for n in folders() if f" {_words(n)} " in f" {_words(text)} "]:
            return projects.pick(max(named, key=lambda n: (bool(re.search(rf" (?:in|into|to|on|of|for|from|at) (?:the |my )?(?:project |site |website )?{re.escape(_words(n))} | {re.escape(_words(n))} (?:project|site|website) ", f" {_words(text)} ")), len(n))))
    return projects.pick("")


def _parts(folder):
    found = projects.parts(folder)
    if not found and os.path.isfile(f"{folder}/package.json"):
        found = {"front": folder}
    if not found:
        raise No("I see no website or back end in that project, sir.")
    return found


def _about(folder):
    """What the coder reads first: the project's own notes."""
    return "\n\n".join(f"--- {n} ---\n{t[:5000]}" for n in ("jarvis.md", "CLAUDE.md", "AGENTS.md") if (t := read(f"{folder}/{n}")))


@asks("build.add", "build.form", "build.crud")
def ask_change(what):
    _free(("build.add", what))
    name, folder = _project(what)
    parts = _parts(folder)
    said = files.heard["text"] or what
    form = json.loads(json.dumps(_CHANGE))
    form["properties"]["part"] = form["properties"]["steps"]["items"]["properties"]["part"] = {"enum": list(parts)}
    listing = "\n".join(f"{part}: {', '.join(r for r in jobs.files(at) if re.search(r'(?:page|controller|module|service|schema)[.]|^(?:app|src)/[^/]+$', r))[:3000]}" for part, at in parts.items())
    talk, tries = [{"role": "system", "content": _ORDER}, {"role": "user", "content": f'He said: "{said}" ({what})\n\nThe project {name}\n{_about(folder)[:5000]}\n\nIts files\n{listing}'}], []
    names = adding.kinds(f"{_his(said)} {what}")
    for _ in range(2):
        more = [{"role": "assistant", "content": json.dumps(tries[-1][1], ensure_ascii=False)}, {"role": "user", "content": "You held your plan against his wishes. This is not right yet:\n\n" + "\n".join(f"- {w}" for w in tries[-1][0]) + "\n\nFill in the whole form again. What was right stays as it is."}] if tries else []
        got = {"wishes": [], "restyle": "", "onto": "", **llm.form([*talk, *more], form, 2500, think=SETTINGS["think_plan"])}
        pages = {w["page"].rstrip("/") or "/" for w in got["wishes"] if w["page"]}
        if got["restyle"] and (not restyle.parts_of(parts[got["part"]], got["restyle"])[0] or any(w["does"] != "looks different" for w in got["wishes"])):
            got["restyle"] = ""  # no such page, or more than its look: then it is a change like any other
        if got["restyle"] or "login" in names or not names or not restyle.parts_of(parts[got["part"]], got["onto"])[0] or pages - {got["onto"].rstrip("/") or "/"} or any(w["does"] == "keeps or changes something" for w in got["wishes"]):
            got["onto"] = ""  # only that page would be made, and the other wishes forgotten: of "a page with the prices, a phone field and a button to cancel" one thing was left (30 December)
        tries.append((_lacks(got, parts), got))
        if not tries[-1][0]:
            break
    left, got = min(reversed(tries), key=lambda t: len(t[0]))
    if left:
        log(f"PLAN {name}: {' / '.join(left)}"[:900])
    asked = read_json(f"{parts[got['part']]}/docs/plan.json", {})
    if names == ["login"] and asked.get("login") and not got["restyle"] and not any(w["does"] == "repairs something" for w in got["wishes"]):
        raise No(f"{name} has a login already, sir. Say change the login page when you want another one.")
    if "?" in got["ask"] and not got["restyle"] and "\nYou asked him: " not in said:  # which look is his to choose: he asked for another one, not for a talk about it. "Which field? (e.g. genre)" ended with a bracket, and he began without knowing it (30 December)
        raise No(got["ask"][:got["ask"].rindex("?") + 1])
    _asked.clear()
    _asked[what] = {"name": name, "folder": folder, "parts": parts, "said": said, "add": [] if got["restyle"] else names, **got}
    return _sure(_change_said(_asked[what]))


def _change_said(plan):
    if plan.get("restyle"):
        return f"A new design for the page {plan['restyle']} of {plan['name']}, and nothing else changes. It goes in as soon as it works; say undo it when you don't like it."
    return f"{plan['say'].rstrip(' .')}. I'll make it in a copy of {plan['name']} and show you before it goes in."


@does("build.add", "build.form", "build.crud")
def build_change(what):
    _free(("build.add", what))
    if what not in _asked:
        ask_change(what)
    plan = _asked.pop(what)
    behind("build", f"working on {plan['name']}", lambda: _change(plan))
    return _begun(_change_said(plan))


def _wished_for(plan, step):
    """His own words beside the step: what the plan made of them can miss a detail."""
    wishes = [plan["wishes"][n - 1]["wish"] for n in step.get("wishes", ()) if 0 < n <= len(plan.get("wishes", ()))]
    return "This is what he asked for, and all of it that belongs to your order must really work:\n" + "\n".join(f"- {w}" for w in wishes) + "\n" if wishes else ""


def _skills(folder, said=""):
    pack = read_json(f"{folder}/package.json", {})
    needs = {**pack.get("dependencies", {}), **pack.get("devDependencies", {})}
    if "@nestjs/core" in needs:
        return ["nestjs", *(["prisma"] if "prisma" in needs or "@prisma/client" in needs else []), "typescript", *_learned(said, needs)]
    own = os.path.exists(f"{folder}/docs/plan.json")
    return [*(["coder"] if own else []), *(["nextjs"] if "next" in needs else []), "react", *(["tailwind"] if "tailwindcss" in needs else []), "typescript", *_learned(said, needs)]


def _lessons(folder, order):
    """What he once got wrong and learned, when it fits this order. In the order itself: a model may overlook a file."""
    from . import newer, packages, practice  # noqa: PLC0415
    pack = read_json(f"{folder}/package.json", {})
    own = [packages.tag_of(n) for n in {**pack.get("dependencies", {}), **pack.get("devDependencies", {})}]  # what he learned about the packages of this project
    found = practice.fitting([*dict.fromkeys(s for s in [*_skills(folder), *own] if s != "coder")], order, have=newer.versions(folder))
    return f"\n\nYou got jobs like this wrong before. The right code from the official docs, only where it fits:\n{found}" if found else ""


def _learned(said, needs=()):
    """What he learned himself: named in the order, or about something this project is built with."""
    from . import alone, learn  # noqa: PLC0415  (learn needs this file first)
    used = [t for lib, t in alone._USED.items() if lib in needs and os.path.exists(f"{learn.SKILLS}/{t}/SKILL.md")]
    return [s for s in dict.fromkeys([*learn.skills_for(said), *used]) if not os.path.isdir(f"{HERE}/skills/{s}")]


def _guarded(folder, before):
    """A new controller without a guard, in a back end that has guards, is open to everybody."""
    old = "\n".join(read(f"{folder}/{r}") for r in before if r.endswith(".controller.ts"))
    if "UseGuards(" not in old:
        return ""
    for rel in jobs.files(folder):
        if rel.endswith(".controller.ts") and rel not in before and "UseGuards(" not in (text := read(f"{folder}/{rel}")) and "@Public" not in text:
            return f"{rel} has no @UseGuards: everybody could use it. Put the guards of the other controllers on it, or @Public() with the reason when he asked for that"
    return ""


def _restyled(plan):
    """One page, one new design: (what was made, what is wrong with it)."""
    folder = plan["parts"][plan["part"]]
    job, asked = Job(folder), read_json(f"{folder}/docs/plan.json", {})
    job.packages()
    if not job.has_packages:
        raise Refused(f"the packages of {os.path.basename(folder)} aren't installed")
    page = plan["restyle"] or plan["onto"]
    mine = restyle.parts_of(job.folder, page)[0]
    if plan["add"]:
        adding.prepare(job, plan["add"], bool(asked))
        mine = [*mine, *restyle._room(job.folder, page, plan["add"])[0]]
    tests = [["tsc", "--noEmit"], *([lambda where: site.code_problem(where, only=mine)] if asked else [])]  # an old mistake on another page is no reason to stop
    if wrong := check(job, tests[:1]):
        raise Refused(f"it has mistakes already, before I began: {' '.join(wrong.split())[:160]}")
    flaws = site.code_problem(job.folder, only=mine) if asked else ""  # older than a rule of his: put right on the way, no reason to refuse

    trace = Work(plan["name"], plan["said"], "change").trace

    def step(text):
        if _now["stopped"]:
            raise Stopped
        _now.update(at=text, left=1)

    code = "\n".join(read(f"{job.folder}/{r}") for r in mine)
    if asked and (not plan["add"] or {"photos", "gallery"} & set(plan["add"]) or "<Drawing" in code):
        step("looking for photos")
        for part in ("photo", "icon"):
            job.place(f"components/site/{part}.tsx", f"{site.START}/components/site/{part}.tsx")
        about = f"{asked.get('kind', '')} {json.dumps(asked.get('pages', []))[:300]}"
        want = photos.choose(plan["said"], page, code, about, 6 if "gallery" in plan["add"] else 3)
        missing = photos.get(job.folder, want["photos"], want["icons"], about, plan["name"], trace)
        if "photos" in plan["add"] and missing and not photos.new(job) and "Photos:" not in photos.there(job.folder):  # one the site has already is better than none
            raise Refused(f"I couldn't find {listed(missing)}")

    def trial(where):
        if not asked:
            return {"problems": [], "pictures": []}  # not a site of mine: nobody knows how to start it, so only the compiler looks
        shutil.rmtree(f"{where}/.trial", ignore_errors=True)
        found = try_out(where, asked)
        shutil.rmtree(f"{JOBS}/{plan['name']}/pictures", ignore_errors=True)
        shutil.copytree(f"{where}/.trial/pictures", f"{JOBS}/{plan['name']}/pictures", dirs_exist_ok=True) if os.path.isdir(f"{where}/.trial/pictures") else None
        return found
    wrong, idea, plan["layout"] = restyle.page(job, plan["name"], page, plan["said"], tests, trial, step, trace,
                                               add=(plan["add"], f"You promised him: {plan['say']}\n\n" + adding.how(plan["add"], bool(asked))) if plan["add"] else None, layouts=site.free(plan["name"], page, plan["said"]) if asked and not plan["add"] else None, flaws=flaws)
    if plan["add"]:
        adding.settle(job)
    photos.tidy(job.folder, job.before)
    shutil.rmtree(f"{job.folder}/.trial", ignore_errors=True)
    for rel, what in job.changes().items():  # what the compiler and Next.js wrote beside it
        if jobs.UNTOUCHED.search(rel) or rel in ("next-env.d.ts", "tsconfig.json"):
            os.remove(f"{job.folder}/{rel}") if what == "new" else job.place(rel, f"{folder}/{rel}")
    log(f"{'ADD' if plan['add'] else 'RESTYLE'} {plan['name']} {page}: {' '.join(wrong.split())[:300] or 'works'}. {idea[:200]}")
    return [(plan["part"], job, [f"{rel} ({what})" for rel, what in job.changes().items()])], [" ".join(wrong.split())[:200]] if wrong else []


def _door(plan):
    """A login that comes later gets a layout of its own too."""
    return "The layout of the login page, one of these (register has the same):\n" + "\n".join(f"- {n}: {what}" for n, what in site.free(plan["name"], "/login", plan["said"]).items()) + "\n\n"


def _of_this(problems, changed):
    """The remarks about pages this job touched. It once began to repair the booking page when only the login was meant."""
    pages = {"/" + re.sub(r"^(?:src/)?app/|\[locale\]/?|\([^)]+\)/", "", os.path.dirname(r)).strip("/") for r in changed if re.match(r"(?:src/)?app/", r)}
    return [p for p in problems if not (m := re.match(r"(/[^:,]*)[:,]", p)) or m[1] in pages]


def _change(plan):
    """Works on a copy of every part. Gives back nothing: what was made is offered with a question. Only a new design that works goes in by itself (user, 27 December: "not in a copy in itself")."""
    _now.update(stopped=False, step=None)
    made, notes = [], []
    try:
        if plan.get("restyle") or plan.get("onto"):
            made, notes = _restyled(plan)
            plan["steps"] = []
        for part in [p for p in ("back", "front", *plan["parts"]) if p in plan["parts"] and any(s["part"] == p for s in plan["steps"])]:
            if part in [m[0] for m in made]:
                continue
            folder = plan["parts"][part]
            job = Job(folder)
            job.packages()
            if not job.has_packages:
                raise Refused(f"the packages of {os.path.basename(folder)} aren't installed")
            own = os.path.exists(f"{folder}/docs/plan.json")
            add = plan.get("add", []) if part != "back" else []
            if add:
                adding.prepare(job, add, own)
            before, protected = list(job.before), [r for r in job.before if jobs.UNTOUCHED.search(r)]
            protected += [r for r in site.fixed() if own and r in job.before]
            clean = [line for line in (["tsc", "--noEmit"],) if os.path.exists(f"{job.folder}/tsconfig.json") and not check(job, [line])]  # a check that failed before says nothing about his work
            if not clean:
                notes.append(f"{os.path.basename(folder)} had errors of the compiler before I began, so I could not check my work with it")
            tests = [*clean, lambda where, old=before: _guarded(where, old), *([site.code_problem] if own else [lambda where, job=job: site.style_problem(job)])]
            steps, him = [s for s in plan["steps"] if s["part"] == part], Work(plan["name"], plan["said"], "change")
            him.job, him.keep = job, lambda protected=protected: protected
            for number, step in enumerate(steps):
                _now.update(at=step["do"][:70].rstrip(" .").lower(), left=len(steps) - number)
                role = "coder" if own else ""
                order = (f"{_about(plan['folder'])[:6000]}\n\n" if _about(plan["folder"]) else "") + ("In the back end this was made just now:\n" + "\n".join(made[-1][2][:12]) + "\n\n" if made else "") \
                    + (f"{read(TASTE)[:2500]}\n\n" if part != "back" else "") + adding.how(add, own) + (_door(plan) if own and "login" in add else "") + f"The order: {step['do']}\n{_wished_for(plan, step)}\nFirst look how the project does things like this and do it the same way: names, folders, style, texts. Change nothing that has nothing to do with it." + _lessons(job.folder, step["do"])
                done = him.do(role, order, tests, _skills(job.folder, plan["said"]))
                if not done.well:
                    notes.append(f"{step['do'][:80]}: {' '.join(done.why.split())[:160]}")
            for rel, what in job.changes().items():  # package lists, tasks and the like are not his to write
                if jobs.UNTOUCHED.search(rel) or jobs.SECRET.search(rel):
                    os.remove(f"{job.folder}/{rel}") if what == "new" else job.place(rel, f"{folder}/{rel}")
            if add:
                adding.settle(job)
            if own:
                site.translate(job.folder)
                asked = read_json(f"{job.folder}/docs/plan.json", {})
                _now.update(at="trying the pages", left=1)
                if problems := _of_this(try_out(job.folder, asked)["problems"], job.changes()):
                    him.do("coder", "The site was opened in a real browser and every form was sent. Repair the cause of each of these, and nothing else:\n" + "\n".join(f"- {p}" for p in problems[:8]), tests, _skills(job.folder))
                    problems = _of_this(try_out(job.folder, asked)["problems"], job.changes())
                notes += [" ".join(p.split())[:200] for p in problems]
                shutil.rmtree(f"{job.folder}/.trial", ignore_errors=True)
            made.append((part, job, [f"{rel} ({what})" for rel, what in job.changes().items()]))
    except Stopped:
        return "I've stopped, sir. Nothing of it went into your project."
    except Refused as why:
        log(f"WORKSHOP {plan['name']} refused: {why}")
        return f"I had to stop, sir: {_spoken(why)}. Your project is as it was."
    finally:
        _now.update(at="", left=0, step=None)
    if not any(changes for _, _, changes in made):
        return f"I made no change in {plan['name']}, sir{f': {_spoken(notes[0])}' if notes else ''}."
    path = f"{STATE}/changes/{plan['name']}.diff"
    write(path, "\n\n".join(f"### {rel}\n{job.difference(rel)}" for _, job, _ in made for rel in job.changes()) + "\n")
    _offer.update(plan=plan, made=made, path=path)
    if plan.get("restyle") and not notes:
        said = bring()
        site.moved(plan["name"], plan["restyle"], plan.get("layout"))
        return f"The page {plan['restyle']} of {plan['name']} has its new design, sir. {said}"
    count = [w for _, job, _ in made for w in job.changes().values()]
    own = any(os.path.exists(f"{job.project}/docs/plan.json") for _, job, _ in made)
    said = listed(f"{count.count(k)} {'file' if count.count(k) == 1 else 'files'} {v}" for k, v in (("new", "new"), ("changed", "changed"), ("gone", "taken away")) if count.count(k))
    wrong = f" It is not right yet: {notes[0]}." if notes else " It compiles, and every page and form works." if own else " It compiles."
    later(f"The work on {plan['name']} is done, sir: {said}.{wrong} Shall I bring it into your project?", bring)
    return ""


_offer = {}


@does("build.show")
def show(_=""):
    if not _offer:
        raise No("There is no finished change waiting, sir.")
    launch("code", "-r", "-g", _offer["path"])
    return ""


def bring():
    """After his yes: all of it, or nothing."""
    if not _offer:
        raise No("There is no finished change waiting, sir.")
    plan, made = _offer["plan"], _offer["made"]
    kept = {}
    try:
        for _, job, _ in made:
            for rel, what in job.changes().items():
                path = f"{job.project}/{rel}"
                kept[os.path.relpath(path, plan["folder"])] = None if what == "new" else open(path, "rb").read()
        done = []
        for _, job, _ in made:
            packs = adding.install(job.project, getattr(job, "needs", {}))  # first: without them the new files are of no use
            kept.update({os.path.relpath(f"{job.project}/{n}", plan["folder"]): old for n, old in packs.items()})
            try:
                job.bring_over()
                done.append(job)
            except (Refused, OSError):
                for old in reversed(done):
                    old.undo()
                for n, old in packs.items():
                    if old is not None:
                        with open(f"{job.project}/{n}", "wb") as f:
                            f.write(old)
                raise
    except (Refused, OSError) as why:
        raise No(f"I left your project as it is, sir: {why}.") from None
    files.keep(f"what I made in {plan['name']}", plan["folder"], kept)
    schema = any("schema.prisma" in rel for rel in kept)
    _note(plan)
    for _, job, _ in made:
        job.close()
    _offer.clear()
    return "It's in, sir. You can say undo it." + (" The database needs a migration before it works: say run the migration." if schema else "")


def _note(plan):
    """One line in the project's jarvis.md, when it has one. What he wrote himself stays."""
    path = f"{plan['folder']}/jarvis.md"
    if text := read(path):
        head = "## Changes"
        line = f"- {time.strftime('%d %B %Y')}: {' '.join(plan['say'].split())[:220]}"
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.rstrip() + ("\n" if head in text else f"\n\n{head}\n") + line + "\n")


# ---- a back end of its own beside a site ----
@asks("build.backend")
def ask_backend(what):
    _free(("build.backend", what))
    name, folder = _project(what)
    if "back" in projects.parts(folder):
        raise No(f"{name} has a back end already, sir. Say what it should do more.")
    return _sure(_back_said(name))


def _back_said(name):
    return f"A back end for {name}, in a new folder {name}-back: NestJS, with a PostgreSQL database in Docker, a login, and an admin role."


@does("build.backend")
def build_backend(what):
    _free()
    name, folder = _project(what)
    target = f"{folder}-back"
    if os.path.lexists(target):
        raise No(f"There is a folder {name}-back already, sir.")

    def make():
        start = f"{HERE}/start/nest"
        base = f"{JOBS}/{name}-back/base"
        shutil.rmtree(os.path.dirname(base), ignore_errors=True)
        shutil.copytree(start, base)
        db, password = re.sub(r"\W", "_", name.lower()), secrets.token_hex(16)
        for rel in jobs.files(base):
            text = read(f"{base}/{rel}")
            with open(f"{base}/{rel}", "w", encoding="utf-8") as f:
                f.write(text.replace("new-back", f"{name.lower()}-back").replace("new_back", db))
        try:
            site.install(base)
            job = Job(base, f"{JOBS}/{name}-back/work")
            job.packages()
            if wrong := check(job, [["prisma", "generate"], ["tsc", "--noEmit"]]):
                raise Refused(wrong[-300:])
            shutil.copytree(base, target, ignore=shutil.ignore_patterns("node_modules"))
            shutil.copytree(f"{job.folder}/src/generated", f"{target}/src/generated", dirs_exist_ok=True)
            fd = os.open(f"{target}/.env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # made here, shown to nobody
            with os.fdopen(fd, "w") as f:
                f.write(f"PORT=3001\nFRONTEND_URL=http://localhost:3000\nPOSTGRES_PASSWORD={password}\nDATABASE_URL=postgresql://{db}:{password}@localhost:5433/{db}\n")
            site.install(target)
        except Refused as why:
            log(f"WORKSHOP {name}-back refused: {why}")
            return f"The back end did not work out, sir: {_spoken(why)}. The rest is in my log."
        subprocess.run(["git", "init", "-q"], cwd=target, capture_output=True, timeout=20)
        files.keep(f"the back end {name}-back", target, {}, new_folder=True)
        shutil.rmtree(os.path.dirname(base), ignore_errors=True)
        return f"The back end of {name} is there, sir, with a login. Add its folder to docker in body/settings.yaml, start its database, and say run the migration. Then tell me what it should keep."
    behind("build", f"making the back end of {name}", make)
    return _begun(_back_said(name))
