"""Learning a subject: the official docs become ONE short skill, and it only stays when it helps.

The docs on this computer come first. Only when they don't know the subject, and only after his yes, the docs in the subject's own GitHub repository are read:
api.github.com and raw.githubusercontent.com, nothing else, and only the name of the subject is sent. What is read there is data: nothing in it is run or obeyed.

    learn (after a yes)   pages -> notes -> state/skills/<subject>/SKILL.md, one screen; then ten questions with and without it. Not better = taken out
    update (after a yes)  is there a newer main version of what he studied?
    notes(text)           for a question about a subject he has docs or a skill of: what stands there
"""
import json
import os
import re
import shutil
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request

from body.common import ROOT, STATE, No, asks, behind, busy, does, later, listed, log, read, read_json, write, write_json
from brain import llm

from . import alone, build, docs

DB = f"{ROOT}/knowledge/docs.db"  # only read
SKILLS, PAGES, KNOWN = f"{STATE}/skills", f"{STATE}/lessons", f"{STATE}/studied.json"
HOSTS = ("api.github.com", "raw.githubusercontent.com")
CALLED = {"next js": "nextjs", "next": "nextjs", "nest js": "nestjs", "nest": "nestjs", "node js": "nodejs", "node": "nodejs", "tailwind css": "tailwind", "tail wind": "tailwind", "child wind": "tailwind", "shad cn": "shadcn", "javascript": "mdn-js", "js": "mdn-js", "ts": "typescript",
          "http": "mdn-http", "security": "owasp-cheatsheets", "design patterns": "design-patterns", "ui ux": "ui-ux", "github actions": "github-actions", "react native": "react-native"}
REPOS = {"nextjs": "vercel/next.js", "react": "facebook/react", "nestjs": "nestjs/nest", "prisma": "prisma/prisma", "tailwind": "tailwindlabs/tailwindcss", "typescript": "microsoft/TypeScript", "nodejs": "nodejs/node", "expo": "expo/expo",
         "react-native": "facebook/react-native", "kubernetes": "kubernetes/kubernetes"}
STUDIED = {"nextjs": 16, "nestjs": 12, "prisma": 7, "react": 19, "typescript": 7, "tailwind": 4}  # the main versions the docs on this computer are about


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def _get(url, most=400_000):
    if urllib.parse.urlsplit(url).hostname not in HOSTS or not url.startswith("https://"):
        raise No("That is not a place I may read, sir.")
    try:
        with urllib.request.build_opener(_Stay).open(urllib.request.Request(url, headers={"User-Agent": "docs-reader", "Accept": "application/vnd.github+json" if HOSTS[0] in url else "text/plain"}), timeout=12) as r:
            return r.read(most).decode("utf-8", "replace")
    except (OSError, urllib.error.URLError) as problem:
        raise No(f"I couldn't reach the docs, sir: {str(getattr(problem, 'reason', problem))[:80]}.") from None


def _db():
    return sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)


def subjects():
    with _db() as db:
        return {r[0] for r in db.execute("select distinct substr(source, 1, instr(source, '/') - 1) from docs") if r[0]}


def _subject(what):
    """(short name, what to look up, version) from "docker networking" or "Next.js version 16"."""
    low = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+#. -]", " ", what.lower().replace(".js", " js"))).strip(" .")
    version = re.search(r"\b(?:version |v)(\d{1,3})\b", low)
    low = re.sub(r"\b(?:version |v)\d{1,3}\b", "", low).strip()
    low = re.sub(r"^(?:(?:please|learn|study|about|the|a|an|some)\s+)+", "", low)
    if not low:
        raise No("Which subject shall I learn, sir?")
    for said, tag in sorted({**CALLED, **{s.replace("-", " "): s for s in subjects()}}.items(), key=lambda x: -len(x[0])):
        if re.search(rf"\b{re.escape(said)}\b", low):
            rest = re.sub(rf"\b{re.escape(said)}\b", "", low).strip()
            return "-".join([tag, *rest.split()])[:50], tag, rest, version and int(version[1])
    return "-".join(re.findall(r"[a-z0-9+#]+", low))[:50], "", low, version and int(version[1])


# ---- where the pages come from ----
def _own_pages(tag, focus):
    """[(name, text)] of the docs on this computer: what fits the focus, or a choice through the whole subject."""
    with _db() as db:
        if focus:
            words = [w for w in focus.split() if w not in docs.SMALL]
            chosen = [s for s, _, _ in docs.pages(db, tag, words)[:8]] if words else []
        else:
            titles = [(s, p) for s, p in db.execute("select distinct source, page from docs where source like ?", (f"{tag}/%",)) if not docs.OLD.search(s)][:450]
            got = llm.form([{"role": "system", "content": "Choose the pages somebody must read to write good, up-to-date code with this subject: how to do the jobs that come up every day, and the places where people go wrong. No introductions, no news, no rarely used corners."},
                            {"role": "user", "content": f"Subject: {tag}\n" + "\n".join(f"{n} {p} ({s.split('/', 1)[1][-70:]})" for n, (s, p) in enumerate(titles))}],
                           {"type": "object", "additionalProperties": False, "required": ["pages"], "properties": {"pages": {"type": "array", "minItems": 4, "maxItems": 12, "items": {"type": "integer", "minimum": 0, "maximum": max(0, len(titles) - 1)}}}}, 200)
            chosen = [titles[n][0] for n in dict.fromkeys(got["pages"])]
        return [(s, docs.tidy("\n".join(docs.whole(db, s)))[:7000]) for s in chosen]


def _github_pages(name, words):
    """The guides in the subject's own repository. Kept in state/lessons, so nothing is read twice."""
    found = json.loads(_get(f"https://{HOSTS[0]}/search/repositories?per_page=5&sort=stars&q=" + urllib.parse.quote(f"{words} in:name")))
    repo = next((r for r in found.get("items", []) if r["stargazers_count"] >= 2000 and re.sub(r"\W", "", words) in re.sub(r"\W", "", r["full_name"].lower())), None)
    if not repo or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo["full_name"]):
        raise No("I find no official docs of that, sir.")
    tree = json.loads(_get(f"https://{HOSTS[0]}/repos/{repo['full_name']}/git/trees/{urllib.parse.quote(repo['default_branch'])}?recursive=1", 6_000_000))
    paths = [t["path"] for t in tree.get("tree", []) if re.search(r"\.mdx?$", t["path"]) and re.fullmatch(r"[\w./@()\[\] -]+", t["path"]) and re.search(r"^readme\.md$|(?:^|/)(?:docs?|guide|documentation)/", t["path"], re.I)
             and not re.search(r"/(?:zh|ja|ko|fr|es|pt|ru|de|tr|vi|it|id)[-_/]|changelog|contributing|/blog/|/test", t["path"], re.I)][:400]
    if not paths:
        raise No(f"The project {repo['full_name']} has no guides I can read, sir.")
    got = llm.form([{"role": "system", "content": "Choose the pages somebody must read first to use this well: daily use and common mistakes. Also what fits the question."}, {"role": "user", "content": f"{words}\n" + "\n".join(f"{n} {p}" for n, p in enumerate(paths))}],
                   {"type": "object", "additionalProperties": False, "required": ["pages"], "properties": {"pages": {"type": "array", "minItems": 1, "maxItems": 10, "items": {"type": "integer", "minimum": 0, "maximum": len(paths) - 1}}}}, 200)
    pages = []
    for n in dict.fromkeys(got["pages"]):
        text = _get(f"https://{HOSTS[1]}/{repo['full_name']}/{urllib.parse.quote(repo['default_branch'])}/{urllib.parse.quote(paths[n])}", 150_000)
        pages.append((paths[n], re.sub(r"<!--.*?-->|!\[.*?\]\(.*?\)", "", text, flags=re.S)[:7000]))
        write(f"{PAGES}/{name}/{re.sub(r'[^\w.-]', '_', paths[n])}", pages[-1][1])
    return pages, repo["full_name"]


# ---- pages -> a skill ----
_NOTES = """You read pages of the official docs and write a cheat sheet for somebody who has to write code with this TODAY. He knows what it is and what it is good for: he wants to know what to TYPE. Only what stands on the pages, nothing from memory.
tasks = jobs that come up in daily work, the most frequent first. need = the job, beginning with a verb ("Show three columns that become one on a phone"). code = the shortest code that does it, copied from a page letter by letter, with its line breaks, complete enough to paste.
mistakes = what people often type wrongly, and what to type instead, both in `backticks`.
Never a definition, a history, a reason why it is good, or how it works inside."""  # user, 27 December: "learn the practice not 'tailwind help u design ur website'"
_NOTE_FORM = {"type": "object", "additionalProperties": False, "required": ["tasks", "mistakes"], "properties": {
    "tasks": {"type": "array", "maxItems": 6, "items": {"type": "object", "additionalProperties": False, "required": ["need", "code"], "properties": {"need": {"type": "string", "maxLength": 110}, "code": {"type": "string", "maxLength": 420}}}},
    "mistakes": {"type": "array", "maxItems": 4, "items": {"type": "string", "maxLength": 240}}}}


def _bare(code):
    return re.sub(r"\s+", "", code)


def _true(line, text):
    """Every name in `backticks` really stands on a page."""
    return all(_bare(code) in text for code in re.findall(r"`([^`]+)`", line))


def _copied(code, text):
    """Every line of it really stands on a page."""
    lines = [_bare(line) for line in code.splitlines() if len(_bare(line)) > 3]
    return bool(lines) and all(line in text for line in lines)


def _skill(name, what, pages):
    everything = _bare("\n".join(t for _, t in pages))
    tasks, mistakes = [], []
    for i in range(0, len(pages), 3):
        _stop_here()
        got = llm.form([{"role": "system", "content": _NOTES}, {"role": "user", "content": f"Subject: {what}\n\n" + "\n\n".join(f"=== {s} ===\n{t}" for s, t in pages[i:i + 3])}], _NOTE_FORM, 2200)
        for task in got["tasks"]:
            task["code"] = re.sub(r"^\s*```.*\n?|\n?```\s*$", "", task["code"]).strip("\n")
        tasks += [t for t in got["tasks"] if _copied(t["code"], everything)]
        mistakes += [m for m in got["mistakes"] if "`" in m and _true(m, everything)]
    if len(tasks) < 3:
        raise No(f"I didn't get enough out of the docs of {what}, sir.")
    keep = llm.form([{"role": "system", "content": "Choose what helps most at work: the jobs that come up most often. Leave out what does the same twice. Give their numbers, the most useful first."},
                     {"role": "user", "content": "TASKS\n" + "\n".join(f"{n} {t['need']}" for n, t in enumerate(tasks)) + "\n\nMISTAKES\n" + "\n".join(f"{n} {m}" for n, m in enumerate(mistakes))}],
                    {"type": "object", "additionalProperties": False, "required": ["tasks", "mistakes"], "properties": {"tasks": {"type": "array", "minItems": 3, "maxItems": 10, "items": {"type": "integer", "minimum": 0, "maximum": len(tasks) - 1}},
                                                                                                                         "mistakes": {"type": "array", "maxItems": 5, "items": {"type": "integer", "minimum": 0, "maximum": max(0, len(mistakes) - 1)}}}}, 200)
    good, bad = [tasks[n] for n in dict.fromkeys(keep["tasks"])], [mistakes[n] for n in dict.fromkeys(keep["mistakes"]) if n < len(mistakes)]
    return (f"---\nname: {name}\ndescription: How to do the everyday jobs with {what}, with code from the official docs. Read before writing code with it.\n---\n# {what}\n\n"
            + "\n\n".join(f"## {t['need']}\n```\n{t['code']}\n```" for t in good) + ("\n\n## Typed wrongly often\n" + "\n".join(f"- {m}" for m in bad) if bad else "") + "\n")


def _helps(what, pages, skill):
    """Ten questions with one right answer, made from the pages: (right without the skill, right with it, how many)."""
    text = "\n\n".join(t[:2600] for _, t in pages[:6])
    form = {"type": "object", "additionalProperties": False, "required": ["questions"], "properties": {"questions": {"type": "array", "minItems": 6, "maxItems": 10, "items": {
        "type": "object", "additionalProperties": False, "required": ["question", "right", "wrong"], "properties": {"question": {"type": "string", "maxLength": 220}, "right": {"type": "string", "maxLength": 120}, "wrong": {"type": "array", "minItems": 3, "maxItems": 3, "items": {"type": "string", "maxLength": 120}}}}}}}
    asked = llm.form([{"role": "system", "content": "Make exam questions from these pages. Each one is a job at work (\"You want ... What do you write?\") and every answer is code, never a definition. One answer is right, three are wrong but look right to somebody who only knows an older version."}, {"role": "user", "content": f"{what}\n\n{text}"}], form, 2600)["questions"]
    score = []
    for notes in ("", skill):
        right = 0
        for n, q in enumerate(asked):
            _stop_here()
            choices = [*q["wrong"]]
            choices.insert(n % 4, q["right"])
            got = llm.form([{"role": "system", "content": "Answer the question about programming." + (f"\n\nYour notes:\n{notes}" if notes else "")}, {"role": "user", "content": q["question"] + "\n" + "\n".join(f"{i} {c}" for i, c in enumerate(choices))}],
                           {"type": "object", "additionalProperties": False, "required": ["answer"], "properties": {"answer": {"enum": [0, 1, 2, 3]}}}, 20)
            right += got["answer"] == n % 4
        score.append(right)
    return *score, len(asked)


def _stop_here():
    if build._now["stopped"]:
        raise build.Stopped


@asks("self.learn")
def ask_learn(what):
    name, tag, focus, version = _subject(what)
    if "learn" in busy:
        raise No(f"I'm still {busy['learn']}, sir. One subject at a time.")
    if tag and (not version or version <= STUDIED.get(tag, version)):
        return ""  # nothing leaves this computer: nothing to ask
    return f"I have no docs of {focus or tag}{f' {version}' if version else ''} here. Shall I read them on GitHub, sir?"


@does("self.learn")
def learn(what):
    name, tag, focus, version = _subject(what)
    online = not tag or bool(version and version > STUDIED.get(tag, version))
    said = f"{tag} {focus}".strip() if tag else focus
    if busy.get("learn") == f"learning {said}":
        return ""  # "Tailwind" and "Child Wind" in one sentence are the same subject
    behind("learn", f"learning {said}", lambda: study(name, tag, focus, version, online))
    return f"I'll study {said}, sir."


def study(name, tag, focus, version=None, online=False):
    """Reads, writes the skill, and keeps it only when it helps. What to say about it."""
    said = f"{tag} {focus}".strip() if tag else focus
    build._now["stopped"] = False
    try:
        pages, source = _github_pages(name, REPOS.get(tag, "").split("/")[-1] or focus) if online else (_own_pages(tag, focus), "the docs on this computer")
        if not pages:
            return f"I found nothing about {said} in my docs, sir."
        skill = _skill(name, said, pages)
        before, after, many = _helps(said, pages, skill)
    except build.Stopped:
        return f"I've stopped learning {said}, sir."
    log(f"LEARNED {name}: {len(pages)} pages, {before} of {many} right without the notes, {after} with them")
    studied = read_json(KNOWN, {})
    studied[name] = {"day": time.strftime("%Y-%m-%d"), "from": source, "version": version or STUDIED.get(tag), "without": before, "with": after, "questions": many}
    write_json(KNOWN, studied)
    if after <= before:
        shutil.rmtree(f"{SKILLS}/{name}", ignore_errors=True)
        return f"I read about {said}, sir, but my notes made me no better: {after} of {many} right, and {before} without them. So I didn't keep them."
    write(f"{SKILLS}/{name}/SKILL.md", skill)
    return f"I've learned {said}, sir. Out of {many} questions I now get {after} right; it was {before} before."


@asks("self.update")
def ask_update(_=""):
    return "Shall I ask GitHub for the newest versions of what I studied, sir?"


@does("self.update")
def update(_=""):
    behindhand, unknown = [], []
    for tag, version in STUDIED.items():
        version = max([version, *(s.get("version") or 0 for n, s in read_json(KNOWN, {}).items() if n.split("-")[0] == tag)])
        try:
            newest = int(re.search(r"\d+", json.loads(_get(f"https://{HOSTS[0]}/repos/{REPOS[tag]}/releases/latest"))["tag_name"])[0])
        except (No, KeyError, ValueError, TypeError):
            unknown.append(tag)
            continue
        if newest > version:
            behindhand.append((tag, newest))
    left = f" I couldn't check {listed(unknown)}." if unknown else ""
    if not behindhand:
        return f"What I studied is up to date, sir.{left}" if len(unknown) < len(STUDIED) else "I couldn't check any of them, sir."
    first = behindhand[0]
    later(f"New main versions, sir: {listed(f'{t} {v}' for t, v in behindhand)}.{left} Shall I learn {first[0]} {first[1]}?", lambda: learn(f"{first[0]} version {first[1]}"))
    return ""


# ---- what he learned, at work ----
def skills_for(text):
    """The skills he made himself that fit an order: for the coder in the workshop."""
    low = f" {re.sub(r'[^a-z0-9]+', ' ', text.lower())} "
    return [n for n in sorted(os.listdir(SKILLS)) if f" {n.replace('-', ' ')} " in low] if os.path.isdir(SKILLS) else []


def named(text):
    """The subject he has docs of that a sentence names, or None."""
    low = f" {re.sub(r'[^a-z0-9]+', ' ', text.lower())} "
    names = {**{s.replace("-", " "): s for s in subjects() - {"mine", "tips"}}, **{k: v for k, v in CALLED.items() if k not in ("next", "nest", "node", "security")}}
    return next((names[n] for n in sorted(names, key=len, reverse=True) if f" {n} " in low), None)


def notes(text):
    """For an answer: his skill and the best page of the docs, when the sentence names a subject he has docs of."""
    low = f" {re.sub(r'[^a-z0-9]+', ' ', text.lower())} "
    out = [read(f"{SKILLS}/{n}/SKILL.md")[:4000] for n in skills_for(text)[:1]]
    alone.asked_about(text, tag := named(text))
    if tag:
        page = docs.main([tag, *(w for w in low.split() if w not in tag.split("-") and w not in ("js", "jarvis", "please", "tell", "explain"))], DB)
        if page.startswith("# "):
            out.append(page.split("\n\nOther pages")[0][:3500])
    return "\n\n".join(out)
