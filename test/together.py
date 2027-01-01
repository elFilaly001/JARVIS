"""Thinking, reasoning and planning as ONE chain: what he says -> what Jarvis makes of it -> the words the planner gets -> the plan. Nothing is built, and the computer and its projects are made up.

    .venv/bin/python test/together.py               the handover: the right steps in the right order, and does the planner hear all of it and nothing else? The plan itself is pretended (3 minutes)
    .venv/bin/python test/together.py changes       the plans for a change in a project that is there: is every wish in a step, in the right project? (3 minutes)
    .venv/bin/python test/together.py sites         whole plans for a new site, out of a talk (6 minutes)
    ... aside = the ones kept aside: only the numbers    1/2, 2/2 = every second one    show = also what is right    fresh = ask all of it anew    a word = only the cases with it

The cases stand in together.yaml. Before 30 December 2026 the sentence test pretended the building and the plan test got clean orders, so nothing looked at what is between them.
"""
import contextlib
import json
import os
import re
import sys
import tempfile
import time
import unittest.mock

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
import kept  # noqa: E402
from body import common  # noqa: E402
from body import hands as real  # noqa: E402
from brain import llm, mind  # noqa: E402
from new import Hands, neutral  # noqa: E402
from score import LOOKS, fits  # noqa: E402
from workshop import build, site  # noqa: E402

PAGE = "export default function Page() {\n  return <main />;\n}\n"
FILES = {  # the made-up projects: a site of his own making, a back end with a front end, and two that only stand there
    "garage/package.json": '{"scripts": {"dev": "next dev"}, "dependencies": {"next": "16", "react": "19"}}',
    "garage/jarvis.md": "# garage\n\nA garage where people book a repair.\n\n## Pages\n\n- `/` The first page\n- `/book` Book a repair on a free day and hour\n- `/my-bookings` Your own bookings (only who is logged in)\n- `/admin` The owner sees all bookings (only you)\n- `/login` Log in\n- `/register` Make an account\n\n"
                        "## What it keeps\n\n- services: name, minutes\n- bookings: account_id, service_id, day, hour, car, status\n\n## Rules\n\n- The same time is never booked twice (held by the database: day, hour only once)\n",
    "garage/docs/plan.json": '{"login": true, "kind": "place", "pages": [], "languages": ["en"], "rules": [], "things": []}',
    **{f"garage/app/[locale]/{p}page.tsx": PAGE for p in ("", "book/", "my-bookings/", "admin/", "login/", "register/")}, "garage/lib/data/bookings.ts": "", "garage/lib/data/services.ts": "",
    "Library/library-back/package.json": '{"scripts": {"start:dev": "nest start"}, "dependencies": {"@nestjs/core": "11", "@prisma/client": "7"}}', "Library/library-front/package.json": '{"scripts": {"dev": "next dev"}, "dependencies": {"next": "16", "react": "19"}}',
    "Library/CLAUDE.md": "# Library\n\nA library: readers borrow books. library-back = NestJS with Prisma, library-front = Next.js. Roles: READER, LIBRARIAN.\nTables: Book (title, author, copies), Reader (name, email), Loan (bookId, readerId, borrowedAt, returnedAt).\n",
    **{f"Library/library-back/src/{n}/{n}.{k}.ts": "" for n in ("books", "readers", "loans", "auth") for k in ("controller", "service", "module")}, "Library/library-back/prisma/schema.prisma": "",
    **{f"Library/library-front/app/{p}page.tsx": PAGE for p in ("", "books/", "loans/", "login/")}, "Taxi/readme.md": "", "Work/readme.md": ""}
PLAN = {"name": "new-site", "kind": "place", "business": "x", "mock": False, "login": False, "things": [], "pages": [], "rules": [], "parts": [], "languages": ["en"], "ask": [], "say": "A home page and a page to book"}
CHANGE = {"restyle": "", "onto": "", "part": "front", "say": "One page more.", "ask": ""}


class World(Hands):
    """The pretended computer of new.py, but building is real up to the plan. `events` = what happened, in its order: ("did", action, what), ("planned", what the planner was given), ("asked", question), ("site" or "change", name, plan)."""
    question_at, heard = real.Hands.question_at, real.Hands.heard
    told = staticmethod(real.Hands.told)

    def __init__(self, plans=None):
        """plans = what the planner pretends, one after the other (the last one stays); None = the real planner of new sites."""
        super().__init__()
        self.events, self.answers, self.plans, self.home = [], [], plans, tempfile.mkdtemp(prefix="jarvis-together-")
        for rel, text in FILES.items():
            os.makedirs(os.path.dirname(f"{self.home}/{rel}"), exist_ok=True)
            with open(f"{self.home}/{rel}", "w", encoding="utf-8") as f:
                f.write(text)
        self.him = mind.Mind(self, ask=self._asks, learned=None)

    def names(self, what):
        return sorted(self._projects()) if what == "projects" else super().names(what)

    def _projects(self):
        return {n: f"{self.home}/{n}" for n in sorted(os.listdir(self.home))}

    def here(self):
        return {"code": "Library", "taxi": "Taxi"}.get(self.front, "")

    def facts(self):
        return super().facts().replace("project Dor", "project Library") + "".join(f"\nIn the background you are {what}." for what in common.busy.values())

    def _asks(self, question):
        self.events.append(("asked", question))
        return self.answers.pop(0) if self.answers else True

    def question(self, action, what):
        return real.Hands.question(self, action, what) if action.startswith("build.") and action not in self.cant else super().question(action, what)

    def do(self, action, what):
        if action.startswith("build."):
            before, self.recent = self.recent, []
            well, said = real.Hands.do(self, action, what)
            self.recent = [*before, f"{action} {what}{'' if well else ' (did not work)'}"]
        else:
            well, said = super().do(action, what)
        if well:
            self.events.append(("did", action, what))
        return well, said

    def _plan(self, said, *_, **__):
        self.events.append(("planned", said))
        plan = json.loads(json.dumps(self.plans.pop(0) if len(self.plans) > 1 else self.plans[0])) if self.plans is not None else self._real_plan(said)
        return {**PLAN, **plan}

    def _form(self, messages, schema, *a, **k):
        if "restyle" in schema.get("properties", {}) and self.plans is not None:
            self.events.append(("planned", messages[1]["content"].split("\n\nThe project ")[0]))
            return {**CHANGE, "part": schema["properties"]["part"]["enum"][-1], "wishes": [{"wish": "it", "page": "/new", "does": "shows what is kept"}], "steps": [{"part": schema["properties"]["part"]["enum"][-1], "do": "Add it.", "wishes": [1]}]}
        return self._real_form(messages, schema, *a, **k)

    @contextlib.contextmanager
    def open(self):
        """Nothing here may reach a real project or a real job: building a site begins with throwing its old job away."""
        world, self._real_plan, self._real_form = self, site.plan, llm.form

        class Job:
            def __init__(self, name, said, kind):
                self.name, self.said, self.kind = name, said, kind

            def plan(self, asked):
                world.events.append(("site", self.name, asked))
                common.busy["build"] = f"building the {self.name} website"

        def change(plan):
            world.events.append(("change", plan["name"], plan))

        def behind(name, saying, work):
            if name in common.busy:
                raise common.No(f"I'm still {common.busy[name]}, sir.")
            work()
            common.busy[name] = saying
        self.lines = []
        with contextlib.ExitStack() as all_:
            for where, what, new in ((build, "Site", Job), (build, "_start", lambda him: None), (build, "_change", change), (build, "behind", behind), (build, "folders", self._projects), (build.projects, "projects", self._projects), (build.projects.vscode, "current", self.here),
                                     (build, "DOCUMENTS", self.home), (build, "JOBS", f"{self.home}/none"), (build.logo, "find", lambda name: ""), (site, "plan", self._plan), (llm, "form", self._form), *((m, "log", self.lines.append) for m in (mind, build, site, real))):
                all_.enter_context(unittest.mock.patch.object(where, what, new))
            for kept in (common.busy, build._after, build._back, build._asked, build._offer):
                kept.clear()
            try:
                yield self
            finally:
                for kept in (common.busy, build._after, build._back, build._asked, build._offer):
                    kept.clear()

    # ---- what came of it ----
    def of(self, *kinds):
        return [e for e in self.events if e[0] in kinds]

    def given(self):
        """What the last plan was made from."""
        return (self.of("planned") or [("", "")])[-1][1]


def wrong(case, world, said):
    """Everything that is not as it should be, in words."""
    want, did = case["want"], [neutral(*e[1:]) for e in world.of("did")]
    left, found = list(did), []
    for step in want:
        if (hit := next((d for d in left if fits(d, step)), None)) is None:
            found.append(f"not done: {step}")
        else:
            left.remove(hit)
    found += [f"done and not wanted: {d}" for d in left if d.split()[0] not in LOOKS]
    if case.get("order") and not found and [next(i for i, d in enumerate(did) if fits(d, w)) for w in want] != sorted(next(i for i, d in enumerate(did) if fits(d, w)) for w in want):
        found.append(f"in another order: {did}")
    kinds = [e[1] if e[0] == "did" else e[0] for e in world.events]
    if case.get("first") and "planned" in kinds and (case["first"] not in kinds or kinds.index(case["first"]) > kinds.index("planned")):
        found.append(f"{case['first']} had to wait until the plan was made")
    told = world.given()
    found += [f"the planner never heard: {rx}" for rx in case.get("heard", ()) if not re.search(rx, told, re.I)]
    found += [f"the planner heard what isn't for him: {rx}" for rx in case.get("unheard", ()) if re.search(rx, told, re.I)]
    if case.get("tells") and not re.search(case["tells"], " ".join([*(e[1] for e in world.of("asked")), said]), re.I):
        found.append(f"he didn't say: {case['tells']}")
    if case.get("project") and [e[1] for e in world.of("change")][-1:] != [case["project"]]:
        found.append(f"for {[e[1] for e in world.of('change')][-1:]}, not {case['project']}")
    if case.get("later") is not None and [a[1] for a in build._after] != case["later"]:
        found.append(f"kept for later: {[a[1] for a in build._after]}")
    if case.get("plans") and len(world.of("planned")) > case["plans"]:
        found.append(f"planned {len(world.of('planned'))} times")
    made = world.of("site", "change")
    for rx in case.get("in", ()) if made else ():
        if not re.search(rx, _all(made[-1]), re.I):
            found.append(f"not in the plan: {rx}")
    for rx in case.get("not in", ()) if made else ():
        if m := re.search(rx, _all(made[-1]), re.I):
            found.append(f"in the plan, and nobody asked for it: {m[0]}")
    if made and made[-1][0] == "site" and world.plans is None:
        for rx, who in (case.get("who") or {}).items():
            pages = [p for p in made[-1][2]["pages"] if any(re.search(rx, w, re.I) for w in p.get("wishes", ()))]
            found += [f"{p['path']} is for {p['who']}, not {who}: {rx}" for p in pages if p["who"] != who] or ([] if pages else [f"on no page: {rx}"])
        tables, locks = {t["table"]: t["fields"] for t in made[-1][2]["things"]}, [" ".join(r["once"]) for r in made[-1][2]["rules"] if r.get("once")]
        if case.get("lock") and not any(all(re.search(rx, lock) for rx in case["lock"]) for lock in locks):
            found.append(f"no lock with {' and '.join(case['lock'])}: {locks}")
        found += [f"only one may have it, and there is enough for all: {lock}" for lock in locks if case.get("many") and not re.search("account|family|customer|email|phone|dog", lock)]
        found += [f"kept nowhere: {rx}" for rx in case.get("kept", ()) if not any(re.search(rx, f"{t}.{f}") for t, fields in tables.items() for f in fields)]
        if case.get("apart") and not any(re.search(case["apart"], " ".join(f)) and not re.search("account|customer|phone|email|day|date", " ".join(f)) for f in tables.values()):
            found.append(f"no table of its own for what has a {case['apart']}")
    if made and made[-1][0] == "change":
        one, steps = made[-1][2].get("restyle") or made[-1][2].get("onto"), made[-1][2]["steps"]
        if one and one != case.get("alone"):
            found.append(f"only the page {one} is made, and nothing else of it")
        if not one and len(steps) > case.get("most", 6):
            found.append(f"{len(steps)} steps for so little")
        found += [f"cut off: ...{t[-40:]}" for t in (made[-1][2]["say"], *(s["do"] for s in steps)) if re.search(r"[^\x00-\u024f\u2000-\u22ff]", t) or not re.search(r"[.!?)\"'`]$", t.strip())]
    if case.get("parts") and made:
        parts = [s["part"] for s in made[-1][2].get("steps", [])] * (not made[-1][2].get("onto"))
        found += [f"no step for the {p}" for p in case["parts"] if p not in parts] + ["front end before the back end"] * ("back" in parts and "front" in parts[:parts.index("back")])
    return found


def _all(made):
    """A plan as one text: what somebody will build from it."""
    kind, _, plan = made
    if kind == "change":
        one = plan.get("restyle") or plan.get("onto")  # then only this page is made, and the steps are not looked at
        return " ".join([one, plan["said"]]) if one else " ".join(f"{s['do']} {build._wished_for(plan, s)}" for s in plan["steps"])
    return " ".join([plan["business"], *(f"{p['path']} {p['does']} {' '.join(p.get('wishes', ()))}" for p in plan["pages"]), *(f"{t['table']} {' '.join(t['fields'])}" for t in plan["things"]), *(r["say"] for r in plan["rules"])])


def play(case, plans):
    """One case from its first word to the plan: (what is wrong, the world, what he said last, seconds)."""
    world = World(plans)
    with world.open():
        world.front, world.answers = case.get("front", "chrome"), list(case.get("answers", ()))
        world.fails, world.cant = {k.lower(): v for k, v in case.get("fails", {}).items()}, case.get("cant", {})
        if case.get("busy"):
            common.busy["build"] = case["busy"]
        for before in case.get("before", ()):
            world.him.hear(before)
        world.events.clear()
        said = []
        kept.seconds(began := time.time())
        for text in case["say"] if isinstance(case["say"], list) else [case["say"]]:
            said.append(world.him.hear(text))
        return wrong(case, world, " ".join(said)), world, " / ".join(said), kept.seconds(began)


def main():
    words = sys.argv[1:]
    part, aside = next((w for w in words if w in ("changes", "sites")), "handover"), "aside" in words
    turn, of = next((map(int, w.split("/")) for w in words if re.fullmatch(r"\d/\d", w)), (1, 1))
    only = [w for w in words if w not in ("handover", "changes", "sites", "aside", "show", "fresh") and "/" not in w]
    with open(f"{HERE}/together.yaml", encoding="utf-8") as f:
        cases = yaml.safe_load(f)[part + "_aside" * aside]
    whole = len(cases)
    cases = [c for c in cases if not only or any(w in str(c["say"]) for w in only)][turn - 1::of]
    kept.remember(words)

    def one(case):
        try:
            return play(case, None if part == "sites" else case.get("plan", [{}]) if part == "handover" else None)
        except Exception as problem:  # noqa: BLE001
            return [f"CRASH {type(problem).__name__}: {problem}"], None, "", 0

    good, took, marks = 0, [], {}
    for case in cases:
        bad, world, said, seconds = one(case)
        marks[str(case["say"])] = ("missed" if bad else "right", case)
        good += not bad
        took.append(seconds)
        if aside or not bad and "show" not in words:
            continue
        print(f"{'right' if not bad else 'WRONG'} {seconds:.0f} s: {str(case['say'])[:150]}", *(f"   {b}" for b in bad), f"   he said: {said[:260]}", sep="\n", flush=True)
        if world and ("show" in words or bad):
            for e in world.events:
                print("      ", e[0], *(json.dumps(x, ensure_ascii=False)[:1500] if isinstance(x, dict) else str(x)[:600].replace("\n", " | ") for x in e[1:]))
            print("      ", *world.lines, sep="\n       ", flush=True)
    print(f"{part}{' aside' * aside}: {good} of {len(cases)} right, half of them within {sorted(took)[len(took) // 2]:.0f} s, slowest {max(took):.0f} s", flush=True)
    kept.result(part + "_aside" * aside, marks, whole, took, lambda say: "missed" if one(marks[say][1])[0] else "right")


if __name__ == "__main__":
    main()
