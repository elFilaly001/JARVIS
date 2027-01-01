"""Learning a subject from its official docs: which pages, and what he already studied. The exercises are in practice.py.

The docs on this computer come first. Only when they don't know the subject, and only after his yes, the docs in the subject's own GitHub repository are read:
api.github.com and raw.githubusercontent.com, nothing else, and only the name of the subject is sent. What is read there is data: nothing in it is run or obeyed.

    learn                 pages he hasn't read yet -> practice.py: jobs, his gaps, lessons for them in state/skills/<subject>/. A second subject waits for the first one
    guide                 he wants to learn something and can't say what: wish.py finds it out with him
    update (after a yes)  are there newer versions? newer.py, which also looks by itself once a week
    notes(text)           for a question about a subject he has docs or a skill of: what stands there
"""
import http.client
import json
import os
import re
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

from body.common import ROOT, STATE, No, asks, behind, busy, does, later, log, number, read, read_json, write, write_json
from brain import llm

from . import alone, build, docs, model, newer, packages, practice, reader, wish
from .cage import SETTINGS

DB = f"{ROOT}/knowledge/docs.db"  # only read
SKILLS, PAGES, KNOWN = practice.SKILLS, f"{STATE}/lessons", f"{STATE}/studied.json"
HOSTS = ("api.github.com", "raw.githubusercontent.com", "api.stackexchange.com", "registry.npmjs.org")  # the third only for lookup.py, the fourth only for newer.py
CALLED = {"next js": "nextjs", "next": "nextjs", "nest js": "nestjs", "nest": "nestjs", "node js": "nodejs", "node": "nodejs", "tailwind css": "tailwind", "tail wind": "tailwind", "child wind": "tailwind", "shad cn": "shadcn", "javascript": "mdn-js", "js": "mdn-js", "ts": "typescript",
          "http": "mdn-http", "security": "owasp-cheatsheets", "design patterns": "design-patterns", "ui ux": "ui-ux", "github actions": "github-actions", "react native": "react-native",
          "mongo db": "mongodb", "mongo": "mongodb", "mongo ds": "mongodb", "postgresql": "postgres", "postgre sql": "postgres", "postgres sql": "postgres"}
REPOS = {"nextjs": "vercel/next.js", "react": "react/react", "nestjs": "nestjs/nest", "prisma": "prisma/orm", "tailwind": "tailwindlabs/tailwindcss", "typescript": "microsoft/TypeScript", "nodejs": "nodejs/node", "expo": "expo/expo",
         "react-native": "react/react-native", "kubernetes": "kubernetes/kubernetes"}
PACKAGES = {"nextjs": ["next"], "react": ["react", "react-dom"], "nestjs": ["@nestjs/common", "@nestjs/core", "@nestjs/swagger", "@nestjs/jwt", "@nestjs/config"], "prisma": ["@prisma/client"], "expo": ["expo", "expo-router"], "react-native": ["react-native"], "mongoose": ["mongoose", "@nestjs/mongoose"], "mongodb": ["mongodb"]}  # looked for in his projects
_MIXED = {"next", "nest", "node", "security", "http", "js", "ts"}  # names of subjects that are also words: in an order for the workshop they prove nothing
_SMALL = set("more about and how it its they them this that works work working docs documentation something anything new useful in on for with s t to of is are do does me my i you can properly well really please learn study the a an".split())  # "react and how it works" looked for pages about "and how it works"
_PACKS = re.compile(r"\bpackages?\b")
STUDIED = {"nextjs": 16, "nestjs": 12, "prisma": 7, "react": 19, "typescript": 7, "tailwind": 4}  # the main versions the docs on this computer are about


class Later(No):
    """Not now, but in an hour."""


_stop = {"now": False}  # his "stop learning". A sign of its own: with the one of build.py, a round that began took back the stop he had just said to a website
BROKE = (OSError, RuntimeError, ValueError, http.client.HTTPException, model.NoModel)  # a game took the card, or the internet is gone: the round comes again


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def _get(url, most=400_000):
    if urllib.parse.urlsplit(url).hostname not in HOSTS or not url.startswith("https://"):
        raise No("That is not a place I may read.")
    try:
        with urllib.request.build_opener(_Stay).open(urllib.request.Request(url, headers={"User-Agent": "docs-reader", "Accept": "application/vnd.github+json" if HOSTS[0] in url else "text/plain", "Accept-Encoding": "gzip"}), timeout=12) as r:
            got = r.read(most)
            if r.headers.get("Content-Encoding") == "gzip":  # a list of files: 9 seconds, not 50
                got = zlib.decompressobj(31).decompress(got, most)
            return got.decode("utf-8", "replace")
    except (OSError, urllib.error.URLError, zlib.error) as problem:
        if HOSTS[0] in url and getattr(problem, "code", 0) in (403, 429):  # 60 questions an hour without an account
            raise Later("GitHub wants a pause of up to an hour. Ask me again then.") from None
        raise No(f"I couldn't reach the docs: {str(getattr(problem, 'reason', problem))[:80]}.") from None


def _db():
    return sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)


def subjects():
    with _db() as db:
        return {r[0] for r in db.execute("select distinct substr(source, 1, instr(source, '/') - 1) from docs") if r[0]}


def _version(low):
    """(the words without it, 16) from "nextjs version sixteen caching" or "react v19"."""
    if not (m := re.search(r"\bv(\d{1,3})\b|\bversion (\w+)(?: (\w+))?", low)):
        return low, None
    two = m[3] if m[3] and not m[2].isdigit() and not m[3].isdigit() and number(m[3]) not in (None, -1) else ""  # "twenty one"
    got = int(m[1]) if m[1] else number(f"{m[2]} {two}")
    if not got or got < 0:
        return low, None  # "version control"
    return " ".join(f"{low[:m.start()]} {(m[3] or '') if not two else ''} {low[m.end():]}".split()), got


def _narrow(words):
    """What is left to look for, without the words that say nothing."""
    return " ".join(w for w in words.split() if w not in _SMALL and not w.isdigit())


def _subject(what):
    """(short name, its tag, what to look up in it, version) from "docker networking" or "Next.js version 16". No tag: he has no docs of it. All empty: nothing was named."""
    low, version = _version(re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+# ]", " ", what.lower().replace(".js", " js"))).strip(" ."))
    for said, tag in sorted({**packages.called(packages.installed()), **CALLED, **{s.replace("-", " "): s for s in {*subjects(), *reader.SOURCES}}}.items(), key=lambda x: -len(x[0])):
        if m := re.search(rf"\b{re.escape(said)}\b(?: (\d{{1,2}})\b)?", low):  # "react 19", "next js 16 caching"
            rest = _narrow(f"{low[:m.start()]} {low[m.end():]}")
            return "-".join([tag, *rest.split()])[:50], tag, rest, version or m[1] and int(m[1]) or None
    low = _narrow(low)
    return "-".join(re.findall(r"[a-z0-9+#]+", low))[:50], "", low, version


def _several(what):
    """"tailwind and prisma" are two subjects, when he knows each of them; else []."""
    parts = [p for p in re.split(r"\s*,\s*(?:and\s+)?|\s+(?:and|plus)\s+|\s*&\s*", what.lower()) if p.strip()]
    tags = [_subject(p)[1] for p in parts] if len(parts) > 1 else []
    return parts if tags and all(tags) and len({*tags}) == len(tags) else []


# ---- where the pages come from ----
def _own_pages(tag, focus, seen=()):
    """[(name, text)] of the docs on this computer, never one he studied before: what fits the focus, or a choice through the whole subject."""
    with _db() as db:
        if focus:
            words = [w for w in focus.split() if w not in docs.SMALL]
            chosen = [s for s, _, _ in docs.pages(db, tag, words) if s not in seen and (not docs.OLD.search(s) or docs.OLD.search(focus))][:8] if words else []
        else:
            titles = [(s, p) for s, p in db.execute("select distinct source, page from docs where source like ?", (f"{tag}/%",)) if not docs.OLD.search(s) and s not in seen]
            if len(titles) > 450:  # of a big subject another part each time: before 1 January only the first 450 pages of it were ever offered
                every = -(-len(titles) // 450)
                titles = titles[len(seen) % every::every]
            got = {"pages": range(len(titles))} if len(titles) < 4 else llm.patient([{"role": "system", "content": "Choose the pages with the most to learn for somebody who already works with this every day: what is new, what people get wrong, and above all what his own projects use or he asked about. Different corners of the subject. No introductions, no news, nothing about contributing."},
                            {"role": "user", "content": f"Subject: {tag}{practice.wishes(tag, PACKAGES.get(tag, []))}\n" + "\n".join(f"{n} {p} ({s.split('/', 1)[1][-70:]})" for n, (s, p) in enumerate(titles))}],
                           {"type": "object", "additionalProperties": False, "required": ["pages"], "properties": {"pages": {"type": "array", "minItems": 4, "maxItems": 10, "items": {"type": "integer", "minimum": 0, "maximum": len(titles) - 1}}}}, 200)
            chosen = [titles[n][0] for n in dict.fromkeys(got["pages"])]
        return [(s, docs.tidy("\n".join(docs.whole(db, s)))[:7000]) for s in chosen]


def _project(tag, words):
    """Where the docs of a subject are on GitHub: the official place when REPOS has it, else the best known project of that name. Nothing of it is read yet."""
    if tag in REPOS:
        return json.loads(_get(f"https://{HOSTS[0]}/repos/{REPOS[tag]}"))
    found = json.loads(_get(f"https://{HOSTS[0]}/search/repositories?per_page=20&sort=stars&q=" + urllib.parse.quote(f"{words} in:name")))
    bare = lambda text: re.sub(r"\W", "", text.lower())
    fits = [r for r in found.get("items", []) if r["stargazers_count"] >= 2000 and bare(words) in bare(r["full_name"])]
    its = lambda part: next((r for r in fits if bare(r["full_name"].split("/")[part]) == bare(words)), None)  # noqa: E731
    repo = its(0) or its(1) or (fits[0] if fits else None)  # "graphql": something of graphql itself before the better known graphql-engine of hasura, and "python" before somebody's list of exercises called Python
    if not repo or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo["full_name"]):
        raise No(f"I find no official docs of {words}, so I didn't study it.")
    return repo


def _which(repo):
    """Its name for the ear. Never its description: that is a stranger's text."""
    owner, name = repo["full_name"].split("/")
    stars = repo["stargazers_count"]
    return f"{name} by {owner}, with {f'{stars // 1000} thousand' if stars < 10 ** 6 else 'over a million'} stars"


def _github_pages(name, words, repo, seen=()):
    """The guides in the subject's own repository that he hasn't read yet, [] when he knows them all. Kept in state/lessons."""
    tree = json.loads(_get(f"https://{HOSTS[0]}/repos/{repo['full_name']}/git/trees/{urllib.parse.quote(repo['default_branch'])}?recursive=1", 6_000_000))
    paths = [t["path"] for t in tree.get("tree", []) if re.search(r"\.mdx?$", t["path"]) and re.fullmatch(r"[\w./@()\[\] -]+", t["path"]) and re.search(r"^readme\.md$|(?:^|/)(?:docs?|guide|documentation)/", t["path"], re.I)
             and not re.search(r"/(?:zh|ja|ko|fr|es|pt|ru|de|tr|vi|it|id)[-_/]|changelog|contributing|/blog/|/test", t["path"], re.I)][:400]
    if not paths:
        raise No(f"The project {repo['full_name']} has no guides I can read.")
    if not (paths := [p for p in paths if p not in seen]):
        return [], repo["full_name"]
    got = llm.patient([{"role": "system", "content": "Choose the pages somebody must read first to use this well: daily use and common mistakes. Also what fits the question."}, {"role": "user", "content": f"{words}\n" + "\n".join(f"{n} {p}" for n, p in enumerate(paths))}],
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
        got = llm.patient([{"role": "system", "content": "Choose the files, or parts of files, with the most to learn for somebody who already works with this every day: what people get wrong, what makes it fast and safe, and above all what his own projects use, he asked about, or the question names. Different corners of the subject. No introductions, nothing about running a server."},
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
        raise No(f"{package.name} doesn't say where its docs are.")
    found = reader.pages(tag, seen, get, _chooser(tag, focus), source)
    for name, text in found:
        write(f"{PAGES}/{tag}/{re.sub(r'[^\w.-]', '_', name)}", text)
    return found, f"github.com/{source[1]}"


def _stop_here():
    if _stop["now"]:
        raise build.Stopped


def question(what):
    """What he must be asked before this subject is studied; "" = nothing leaves this computer."""
    name, tag, focus, version = _subject(what)
    if not tag and _PACKS.search(name):
        return ""
    if (package := packages.installed().get(tag)) and tag not in subjects():
        from_ = f", from {place[1].split('/')[0]}" if (place := packages.source(package)) else ""
        return "" if packages.guide(package, read_json(KNOWN, {}).get(tag, {}).get("pages", ())) else f"I have nothing new about {package.name} on this computer. Should I read its docs on GitHub{from_}?"
    if tag in reader.SOURCES:
        return f"The docs of {reader.SOURCES[tag][0]} are not on this computer. Should I read them on GitHub?"
    if tag and (not version or version <= STUDIED.get(tag, version)):
        return ""  # nothing leaves this computer: nothing to ask
    return f"I have no docs of {tag.replace('-', ' ') or focus}{f' {version}' if version else ''} here. Should I {'read them' if tag in REPOS else 'look for them'} on GitHub?"


def _to_ask(found):
    return question(found["thing"]) if found["code"] and found["study"] else ""


@asks("self.learn")
def ask_learn(what):
    """A subject he has docs of, or several of them, is clear. Anything else is found out first (wish.py): until 1 January "something new" and "hardware and how they work" were looked for on GitHub, word for word."""
    if not wish.asked():
        name, tag, focus, _ = _subject(what)
        if _several(what):
            return ""
        if tag and len(focus.split()) < 4 or _PACKS.search(name):  # "that thing in react where only a part of the page loads" is no subject yet: he doesn't know what it is called
            return question(what)
    return _to_ask(wish.find(what))


@asks("self.guide")
def ask_guide(what):
    return _to_ask(wish.find(what))


@does("self.learn")
def learn(what):
    if found := wish.take(what):
        return _wished(found)
    if parts := _several(what):
        return " ".join(filter(None, map(start, parts)))
    return begin(what)


@does("self.guide")
def guide(what):
    return _wished(wish.take(what) or wish.find(what))


def _wished(found):
    """He studies it himself, or tells him where it begins, or both: "can you learn about X, and where do I start?"."""
    said = begin(found["thing"]) if found["code"] and found["study"] else ""
    return f"{said} {wish.begin(found)}".strip() if found["himself"] or not found["code"] else said


def start(what):
    """Studies it, when nobody asked him about it yet: what needs the internet gets its question first."""
    if ask := question(what):
        later(ask, lambda: begin(what))
        return ""
    return begin(what)


def begin(what):
    """Studies it, now or behind what he is learning already; his yes was given."""
    name, tag, focus, version = _subject(what)
    if not name:
        raise No("Which subject should I learn?")
    if not tag and _PACKS.search(name):  # "learn the packages I use": the next one
        if not (tag := packages.next_one(read_json(KNOWN, {}))):
            return "I've read the guides of all your packages."
        name, focus = tag, ""
    package = packages.installed().get(tag) if tag not in subjects() else None
    online = not packages.guide(package, read_json(KNOWN, {}).get(tag, {}).get("pages", ())) if package else not tag or tag in reader.SOURCES or bool(version and version > STUDIED.get(tag, version))
    return _go({"learn": tag or name, "tag": tag, "about": focus, "version": version, "online": online})  # "nestjs cli" belongs to nestjs: there the coder finds it


def called(row):
    """What is studied in such a row, for the ear."""
    return f"{row.get('tag', row['learn'])} {row.get('about', '')}".replace("-", " ").strip()


def _go(row):
    """Now, or right behind what he is learning: until 1 January a second subject was refused ("One subject at a time")."""
    said = called(row)
    if "learn" in busy:
        if busy["learn"] == f"learning {said}":
            return ""  # "Tailwind" and "Child Wind" in one sentence are the same subject
        alone.first(row)
        return f"I'm still {busy['learn']}. {said[:1].upper()}{said[1:]} comes right after that."
    behind("learn", f"learning {said}", lambda: _work(row))
    tag = row["tag"]
    if row["online"] and not row.get("repo") and tag not in reader.SOURCES and tag not in REPOS and tag not in packages.installed():
        return f"I'll look for the docs of {said}."  # whether there are any he doesn't know yet: "I'll study hardware, sir", and a moment later there were none
    return f"I'll study {said}."


def _work(row):
    """One subject after the other, as long as one waits that he asked for. What to say about the last; the others are told when they are done."""
    alone.step_aside()
    while True:
        busy["learn"] = f"learning {called(row)}"
        try:
            said = study(row["learn"], row.get("tag", row["learn"]), row.get("about", ""), row.get("version"), bool(row.get("online")), row.get("repo"))
            alone.finished(row)
        except Later as why:
            alone.first(row, waits=False)
            said = f"GitHub wants a pause of up to an hour. I'll learn {called(row)} after that, in a quiet moment." if SETTINGS["learn_alone"] else str(why)
        except No as why:
            said = str(why)
            alone.finished(row)
        except BROKE as problem:
            log(f"LEARN broke off {row['learn']}: {type(problem).__name__}: {str(problem)[:150]}")
            alone.first(row, waits=False)
            said = f"I couldn't finish learning {called(row)}." + " I'll do it in a quiet moment." * bool(SETTINGS["learn_alone"])
        if _stop["now"]:
            alone.not_now()
            return said
        if not (row := alone.next_asked()):
            return said
        if said:
            later(said)


def study(name, tag, focus, version=None, online=False, repo=None):
    """Reads, writes the skill, and keeps it only when it helps. What to say about it. repo = the project on GitHub he said yes to."""
    said, studied = called({"learn": name, "tag": tag, "about": focus}), read_json(KNOWN, {})
    _stop["now"] = False
    package = packages.installed().get(tag) if tag not in subjects() else None
    exact = f"{package.name} {package.version}" if package else reader.SOURCES[tag][0] if tag in reader.SOURCES else said  # the lessons are about the version he has
    was = studied.get(name, {})
    seen = was.get("pages", [])
    if online and not repo and not package and tag not in reader.SOURCES:
        repo = _project(tag, focus or tag)
        if tag not in REPOS and was.get("from") != repo["full_name"]:  # user, 28 December: "Yes, ask me first"
            log(f"LEARN asks before {repo['full_name']}")
            row = {"learn": name, "tag": tag, "about": focus, "version": version, "online": True, "repo": {k: repo[k] for k in ("full_name", "default_branch", "stargazers_count") if k in repo}}
            later(f"For {said} I found {_which(repo)}. Should I learn from it?", lambda: _go(row))
            return ""
    try:
        if package and not online:
            pages, source = packages.guide(package, seen), "the package itself"
            if len(pages) > 6:
                titles = [f"{', '.join(re.findall(r'^#+ (.+)', text, re.M)[:6])[:160]}" for _, text in pages]
                pages = [pages[n] for n in _chooser(tag, focus)(titles)]
        else:
            pages, source = _fetched(tag, focus, seen, package) if package or tag in reader.SOURCES else _github_pages(name, focus or tag, repo, seen) if online else (_own_pages(tag, focus, seen), "the docs on this computer")
        if not pages:
            return f"I found nothing {'new ' if seen else ''}about {said} in my docs."
        lessons, score = practice.study(exact, pages, _stop_here, lambda line: log(f"LESSON {name}: {line}"))
    except build.Stopped:
        return f"I've stopped learning {said}."
    score["kept"] = len(lessons)
    log(f"LEARNED {name}: {len(pages)} pages, {score}")
    studied = read_json(KNOWN, {})
    studied[name] = {"day": time.strftime("%Y-%m-%d"), "at": time.time(), "from": source, "version": version or STUDIED.get(tag), "pages": [*seen, *(s for s, _ in pages)], "rounds": was.get("rounds", 0) + 1,
                     "empty": 0 if lessons else was.get("empty", 0) + (not focus), "lessons": was.get("lessons", 0) + len(lessons), "last": score}  # nothing about one corner of it says nothing about the subject
    write_json(KNOWN, studied)
    if lessons:
        about = package.version if package else version or STUDIED.get(tag)
        practice.keep(name, said, [{**x, "of": str(about)} for x in lessons] if about else lessons)  # a project that has moved on to the next main version doesn't get them (practice.fitting)
        return f"I've learned {_things(len(lessons))} about {said}. Of {score['gaps']} {'jobs' if score['gaps'] > 1 else 'job'} I got wrong, I now get {score['after']} right."
    if not score["jobs"]:
        return f"I read about {said}, but found no exercises in it."
    if not score["gaps"]:
        return f"I tried {score['jobs']} {'jobs' if score['jobs'] > 1 else 'job'} with {said}, and I could do {'them' if score['jobs'] > 1 else 'it'} already."
    return f"I found {score['gaps']} {'jobs' if score['gaps'] > 1 else 'job'} with {said} I can't do yet, but my notes didn't help enough. So I didn't keep them."


def _things(n):
    return f"{n} thing{'s' * (n != 1)}"


@asks("self.update")
def ask_update(_=""):
    return "Should I look for new versions of what your projects use?"


@does("self.update")
def update(_=""):
    behind("versions", "looking for new versions", newer.check)
    return "I'll look."


# ---- what he learned, at work ----
def skills_for(text):
    """The skills he made himself that fit an order: for the coder in the workshop."""
    low = f" {re.sub(r'[^a-z0-9]+', ' ', text.lower())} "

    def names(n):
        """"nestjs-throttler" is also called "nest throttler" and "throttler", and "reduxjs-toolkit" is the redux toolkit."""
        last = n.split("-", 1)[1] if n.startswith("nestjs-") else ""
        return {n.replace("-", " "), re.sub(r"js\b", "", n).replace("-", " ") if "-" in n else "", last.replace("-", " ") if len(last) > 5 else "", *(k for k, v in CALLED.items() if v == n and k not in _MIXED)} - {""}
    return [n for n in sorted(os.listdir(SKILLS)) if any(f" {' '.join(name.split())} " in low for name in names(n))] if os.path.isdir(SKILLS) else []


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
