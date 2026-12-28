"""Learning a subject from its official docs: which pages, and what he already studied. The exercises are in practice.py.

The docs on this computer come first. Only when they don't know the subject, and only after his yes, the docs in the subject's own GitHub repository are read:
api.github.com and raw.githubusercontent.com, nothing else, and only the name of the subject is sent. What is read there is data: nothing in it is run or obeyed.

    learn                 pages he hasn't read yet -> practice.py: jobs, his gaps, lessons for them in state/skills/<subject>/
    update (after a yes)  is there a newer main version of what he studied?
    notes(text)           for a question about a subject he has docs or a skill of: what stands there
"""
import json
import os
import re
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

from body.common import ROOT, STATE, No, asks, behind, busy, does, later, listed, log, read, read_json, write, write_json
from brain import llm

from . import alone, build, docs, packages, practice, reader

DB = f"{ROOT}/knowledge/docs.db"  # only read
SKILLS, PAGES, KNOWN = practice.SKILLS, f"{STATE}/lessons", f"{STATE}/studied.json"
HOSTS = ("api.github.com", "raw.githubusercontent.com", "api.stackexchange.com")  # the third only for lookup.py
CALLED = {"next js": "nextjs", "next": "nextjs", "nest js": "nestjs", "nest": "nestjs", "node js": "nodejs", "node": "nodejs", "tailwind css": "tailwind", "tail wind": "tailwind", "child wind": "tailwind", "shad cn": "shadcn", "javascript": "mdn-js", "js": "mdn-js", "ts": "typescript",
          "http": "mdn-http", "security": "owasp-cheatsheets", "design patterns": "design-patterns", "ui ux": "ui-ux", "github actions": "github-actions", "react native": "react-native",
          "mongo db": "mongodb", "mongo": "mongodb", "mongo ds": "mongodb", "postgresql": "postgres", "postgre sql": "postgres", "postgres sql": "postgres"}
REPOS = {"nextjs": "vercel/next.js", "react": "facebook/react", "nestjs": "nestjs/nest", "prisma": "prisma/orm", "tailwind": "tailwindlabs/tailwindcss", "typescript": "microsoft/TypeScript", "nodejs": "nodejs/node", "expo": "expo/expo",
         "react-native": "facebook/react-native", "kubernetes": "kubernetes/kubernetes"}
PACKAGES = {"nextjs": ["next"], "react": ["react", "react-dom"], "nestjs": ["@nestjs/common", "@nestjs/core", "@nestjs/swagger", "@nestjs/jwt", "@nestjs/config"], "prisma": ["@prisma/client"], "expo": ["expo", "expo-router"], "react-native": ["react-native"], "mongoose": ["mongoose", "@nestjs/mongoose"], "mongodb": ["mongodb"]}  # looked for in his projects
STUDIED = {"nextjs": 16, "nestjs": 12, "prisma": 7, "react": 19, "typescript": 7, "tailwind": 4}  # the main versions the docs on this computer are about


class Later(No):
    """Not now, but in an hour."""


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def _get(url, most=400_000):
    if urllib.parse.urlsplit(url).hostname not in HOSTS or not url.startswith("https://"):
        raise No("That is not a place I may read, sir.")
    try:
        with urllib.request.build_opener(_Stay).open(urllib.request.Request(url, headers={"User-Agent": "docs-reader", "Accept": "application/vnd.github+json" if HOSTS[0] in url else "text/plain", "Accept-Encoding": "gzip"}), timeout=12) as r:
            got = r.read(most)
            if r.headers.get("Content-Encoding") == "gzip":  # a list of files: 9 seconds, not 50
                got = zlib.decompressobj(31).decompress(got, most)
            return got.decode("utf-8", "replace")
    except (OSError, urllib.error.URLError, zlib.error) as problem:
        if HOSTS[0] in url and getattr(problem, "code", 0) in (403, 429):  # 60 questions an hour without an account
            raise Later("GitHub wants a pause of up to an hour, sir. Ask me again then.") from None
        raise No(f"I couldn't reach the docs, sir: {str(getattr(problem, 'reason', problem))[:80]}.") from None


def _db():
    return sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)


def subjects():
    with _db() as db:
        return {r[0] for r in db.execute("select distinct substr(source, 1, instr(source, '/') - 1) from docs") if r[0]}


def _subject(what):
    """(short name, what to look up, version) from "docker networking" or "Next.js version 16"."""
    low = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+# ]", " ", what.lower().replace(".js", " js"))).strip(" .")
    version = re.search(r"\b(?:version |v)(\d{1,3})\b", low)
    low = re.sub(r"\b(?:version |v)\d{1,3}\b", "", low).strip()
    low = re.sub(r"^(?:(?:please|learn|study|about|the|a|an|some)\s+)+", "", low)
    if not low:
        raise No("Which subject shall I learn, sir?")
    for said, tag in sorted({**packages.called(packages.installed()), **CALLED, **{s.replace("-", " "): s for s in {*subjects(), *reader.SOURCES}}}.items(), key=lambda x: -len(x[0])):
        if re.search(rf"\b{re.escape(said)}\b", low):
            rest = re.sub(rf"\b{re.escape(said)}\b", "", low).strip()
            return "-".join([tag, *rest.split()])[:50], tag, rest, version and int(version[1])
    return "-".join(re.findall(r"[a-z0-9+#]+", low))[:50], "", low, version and int(version[1])


# ---- where the pages come from ----
def _own_pages(tag, focus, seen=()):
    """[(name, text)] of the docs on this computer, never one he studied before: what fits the focus, or a choice through the whole subject."""
    with _db() as db:
        if focus:
            words = [w for w in focus.split() if w not in docs.SMALL]
            chosen = [s for s, _, _ in docs.pages(db, tag, words) if s not in seen and (not docs.OLD.search(s) or docs.OLD.search(focus))][:8] if words else []
        else:
            titles = [(s, p) for s, p in db.execute("select distinct source, page from docs where source like ?", (f"{tag}/%",)) if not docs.OLD.search(s) and s not in seen][:450]
            if len(titles) < 4:
                return []
            got = llm.form([{"role": "system", "content": "Choose the pages with the most to learn for somebody who already works with this every day: what is new, what people get wrong, and above all what his own projects use or he asked about. Different corners of the subject. No introductions, no news, nothing about contributing."},
                            {"role": "user", "content": f"Subject: {tag}{practice.wishes(tag, PACKAGES.get(tag, []))}\n" + "\n".join(f"{n} {p} ({s.split('/', 1)[1][-70:]})" for n, (s, p) in enumerate(titles))}],
                           {"type": "object", "additionalProperties": False, "required": ["pages"], "properties": {"pages": {"type": "array", "minItems": 4, "maxItems": 10, "items": {"type": "integer", "minimum": 0, "maximum": len(titles) - 1}}}}, 200)
            chosen = [titles[n][0] for n in dict.fromkeys(got["pages"])]
        return [(s, docs.tidy("\n".join(docs.whole(db, s)))[:7000]) for s in chosen]


def _project(tag, words):
    """Where the docs of a subject are on GitHub: the official place when REPOS has it, else the best known project of that name. Nothing of it is read yet."""
    if tag in REPOS:
        return json.loads(_get(f"https://{HOSTS[0]}/repos/{REPOS[tag]}"))
    found = json.loads(_get(f"https://{HOSTS[0]}/search/repositories?per_page=5&sort=stars&q=" + urllib.parse.quote(f"{words} in:name")))
    bare = lambda text: re.sub(r"\W", "", text.lower())
    fits = [r for r in found.get("items", []) if r["stargazers_count"] >= 2000 and bare(words) in bare(r["full_name"])]
    repo = next((r for r in fits if bare(words) in (bare(x) for x in r["full_name"].split("/"))), fits[0] if fits else None)  # "graphql": something of graphql itself before the better known graphql-engine of hasura
    if not repo or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo["full_name"]):
        raise No("I find no official docs of that, sir.")
    return repo


def _which(repo):
    """Its name for the ear. Never its description: that is a stranger's text."""
    owner, name = repo["full_name"].split("/")
    stars = repo["stargazers_count"]
    return f"{name} by {owner}, with {f'{stars // 1000} thousand' if stars < 10 ** 6 else 'over a million'} stars"


def _github_pages(name, words, repo):
    """The guides in the subject's own repository. Kept in state/lessons, so nothing is read twice."""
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


def _chooser(tag, focus):
    """He chooses from a list of files, or of parts of them."""
    def choose(names):
        got = llm.form([{"role": "system", "content": "Choose the files, or parts of files, with the most to learn for somebody who already works with this every day: what people get wrong, what makes it fast and safe, and above all what his own projects use, he asked about, or the question names. Different corners of the subject. No introductions, nothing about running a server."},
                        {"role": "user", "content": f"Subject: {tag} {focus}{practice.wishes(tag, PACKAGES.get(tag, []))}\n" + "\n".join(f"{n} {p}" for n, p in enumerate(names))}],
                       {"type": "object", "additionalProperties": False, "required": ["pages"], "properties": {"pages": {"type": "array", "minItems": min(4, len(names)), "maxItems": 8, "items": {"type": "integer", "minimum": 0, "maximum": len(names) - 1}}}}, 200)
        return list(dict.fromkeys(got["pages"]))
    return choose


def _fetched(tag, focus, seen, package=None):
    """Docs that are not on this computer: he looks through the list of their files, chooses, and fetches only those."""
    def get(url, most):
        if HOSTS[0] not in url:
            return _get(url, most)
        kept = f"{PAGES}/{tag}/files.json"  # the list of files is long and changes little
        if not os.path.exists(kept) or time.time() - os.path.getmtime(kept) > 7 * 86400:
            write_json(kept, {"tree": [{k: t.get(k) for k in ("path", "type", "size")} for t in json.loads(_get(url, most)).get("tree", [])]})
        return read(kept)
    source = packages.source(package) if package else reader.SOURCES[tag]
    if not source:
        raise No(f"{package.name} doesn't say where its docs are, sir.")
    found = reader.pages(tag, seen, get, _chooser(tag, focus), source)
    for name, text in found:
        write(f"{PAGES}/{tag}/{re.sub(r'[^\w.-]', '_', name)}", text)
    return found, f"github.com/{source[1]}"


def _stop_here():
    if build._now["stopped"]:
        raise build.Stopped


@asks("self.learn")
def ask_learn(what):
    name, tag, focus, version = _subject(what)
    if "learn" in busy:
        raise No(f"I'm still {busy['learn']}, sir. One subject at a time.")
    if not tag and re.search(r"\bpackages?\b", name):
        return ""
    if (package := packages.installed().get(tag)) and tag not in subjects():
        from_ = f", from {place[1].split('/')[0]}" if (place := packages.source(package)) else ""
        return "" if packages.guide(package, read_json(KNOWN, {}).get(tag, {}).get("pages", ())) else f"I have nothing new about {package.name} on this computer. Shall I read its docs on GitHub{from_}, sir?"
    if tag in reader.SOURCES:
        return f"The docs of {reader.SOURCES[tag][0]} are not on this computer. Shall I read them on GitHub, sir?"
    if tag and (not version or version <= STUDIED.get(tag, version)):
        return ""  # nothing leaves this computer: nothing to ask
    return f"I have no docs of {focus or tag}{f' {version}' if version else ''} here. Shall I {'read them' if tag in REPOS else 'look for them'} on GitHub, sir?"


@does("self.learn")
def learn(what):
    name, tag, focus, version = _subject(what)
    if not tag and re.search(r"\bpackages?\b", name):  # "learn the packages I use": the next one
        if not (tag := packages.next_one(read_json(KNOWN, {}))):
            return "I've read the guides of all your packages, sir."
        name, focus = tag, ""
    package = packages.installed().get(tag) if tag not in subjects() else None
    online = not packages.guide(package, read_json(KNOWN, {}).get(tag, {}).get("pages", ())) if package else not tag or tag in reader.SOURCES or bool(version and version > STUDIED.get(tag, version))
    said = f"{tag} {focus}".strip() if tag else focus
    if busy.get("learn") == f"learning {said}":
        return ""  # "Tailwind" and "Child Wind" in one sentence are the same subject
    behind("learn", f"learning {said}", lambda: study(tag or name, tag, focus, version, online))  # "nestjs cli" belongs to nestjs: there the coder finds it
    return f"I'll study {said}, sir."


def study(name, tag, focus, version=None, online=False, repo=None):
    """Reads, writes the skill, and keeps it only when it helps. What to say about it. repo = the project on GitHub he said yes to."""
    said, studied = f"{tag} {focus}".strip() if tag else focus, read_json(KNOWN, {})
    build._now["stopped"] = False
    package = packages.installed().get(tag) if tag not in subjects() else None
    exact = f"{package.name} {package.version}" if package else reader.SOURCES[tag][0] if tag in reader.SOURCES else said  # the lessons are about the version he has
    was = studied.get(name, {})
    seen = was.get("pages", []) if not online or package or tag in reader.SOURCES else []
    if online and not repo and not package and tag not in reader.SOURCES:
        repo = _project(tag, focus or tag)
        if tag not in REPOS and was.get("from") != repo["full_name"]:  # user, 28 December: "Yes, ask me first"
            log(f"LEARN asks before {repo['full_name']}")
            later(f"For {said} I found {_which(repo)}. Shall I learn from it, sir?", lambda: behind("learn", f"learning {said}", lambda: study(name, tag, focus, version, True, repo)) or f"I'll study {said}, sir.")
            return ""
    try:
        if package and not online:
            pages, source = packages.guide(package, seen), "the package itself"
            if len(pages) > 6:
                titles = [f"{', '.join(re.findall(r'^#+ (.+)', text, re.M)[:6])[:160]}" for _, text in pages]
                pages = [pages[n] for n in _chooser(tag, focus)(titles)]
        else:
            pages, source = _fetched(tag, focus, seen, package) if package or tag in reader.SOURCES else _github_pages(name, focus or tag, repo) if online else (_own_pages(tag, focus, seen), "the docs on this computer")
        if not pages:
            return f"I found nothing {'new ' if seen else ''}about {said} in my docs, sir."
        lessons, score = practice.study(exact, pages, _stop_here, lambda line: log(f"LESSON {name}: {line}"))
    except build.Stopped:
        return f"I've stopped learning {said}, sir."
    score["kept"] = len(lessons)
    log(f"LEARNED {name}: {len(pages)} pages, {score}")
    studied = read_json(KNOWN, {})
    studied[name] = {"day": time.strftime("%Y-%m-%d"), "from": source, "version": version or STUDIED.get(tag), "pages": [*seen, *(s for s, _ in pages)], "rounds": was.get("rounds", 0) + 1,
                     "empty": 0 if lessons else was.get("empty", 0) + 1, "lessons": was.get("lessons", 0) + len(lessons), "last": score}
    write_json(KNOWN, studied)
    if lessons:
        practice.keep(name, said, lessons)
        return f"I've learned {len(lessons)} things about {said}, sir. Of {score['gaps']} jobs I got wrong, I now get {score['after']} right."
    if not score["jobs"]:
        return f"I read about {said}, sir, but found no exercises in it."
    if not score["gaps"]:
        return f"I tried {score['jobs']} jobs with {said}, sir, and I could do them already."
    return f"I found {score['gaps']} jobs with {said} I can't do yet, sir, but my notes didn't help enough. So I didn't keep them."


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
    return [n for n in sorted(os.listdir(SKILLS)) if f" {n.replace('-', ' ')} " in low or n in reader.SOURCES and any(v == n and f" {k} " in low for k, v in CALLED.items())] if os.path.isdir(SKILLS) else []


def named(text):
    """The subject he has docs of that a sentence names, or None."""
    low = f" {re.sub(r'[^a-z0-9]+', ' ', text.lower())} "
    names = {**{s.replace("-", " "): s for s in subjects() - {"mine", "tips"}}, **{k: v for k, v in CALLED.items() if v in subjects() and k not in ("next", "nest", "node", "security")}}
    return next((names[n] for n in sorted(names, key=len, reverse=True) if f" {n} " in low), None)


def notes(text):
    """For an answer: his skill and the best page of the docs, when the sentence names a subject he has docs of."""
    low = f" {re.sub(r'[^a-z0-9]+', ' ', text.lower())} "
    alone.asked_about(text, tag := named(text))
    mine = [t for t in dict.fromkeys([*skills_for(text), tag]) if t]
    out = [found] if (found := practice.fitting(mine, text)) else [read(f"{SKILLS}/{n}/SKILL.md")[:4000] for n in mine[:1] if not os.path.exists(f"{SKILLS}/{n}/lessons.json") and os.path.exists(f"{SKILLS}/{n}/SKILL.md")]
    if tag:
        page = docs.main([tag, *(w for w in low.split() if w not in tag.split("-") and w not in ("js", "jarvis", "please", "tell", "explain"))], DB)
        if page.startswith("# "):
            out.append(page.split("\n\nOther pages")[0][:3500])
    return "\n\n".join(out)
