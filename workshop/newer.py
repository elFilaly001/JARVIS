"""Once a week: is there a newer version of what your projects are built with, and what changed? (user, 28 December 2026: "make him check once a week ... see what changes and learned from it")

    due()          is it a week ago?
    check()        asks npm for the newest finished version of each package, and puts the ones worth learning into his plan (alone.PLAN). What to tell you
    study(row)     one round of that plan: what is new between your version and the newest, as jobs, like every other lesson
    versions(folder)   {subject: version} of a project: a lesson about Prisma 8 never goes to a project with Prisma 7 (practice.fitting)

What changed = the release notes with code in them, and the parts of the official docs that are not in the docs of your version. Only names of public packages go out,
to registry.npmjs.org, and the pages come from GitHub. He never changes a version in your projects: that stays yours.
"""
import json
import re
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from body.common import STATE, No, log, read_json, write_json

from . import alone, packages, practice, reader
from .cage import SETTINGS

FILE = f"{STATE}/versions.json"
MOST = 8  # rounds one check may add to the plan; the rest comes next week
_FOLDERS = ("docs", "packages/docs/content", "packages/docs", "website/docs")  # where projects keep their docs; the whole list of a big project is too long to get

# docs that live in a project of their own, without versions: compared by the day his version came out
_APART = {"@nestjs/core": ("nestjs/docs.nestjs.com", "content"), "react": ("reactjs/react.dev", "src/content"), "react-native": ("react/react-native-website", "docs"), "typescript": ("microsoft/TypeScript-Website", "packages/documentation/copy/en")}
_HERE = {("prisma", 8): ("prisma", r"prisma/(?!.*/v[67]/).*/(?:orm|cli|guides/upgrade-prisma-orm)/.*")}  # whole docs of a new version that lie on this computer already

_WHICH = packages.WHICH.replace("migrat|", "").replace("release|", "")  # here the guides for changing over are the best pages of all


def number(version):
    """(16, 5, 3) from "^16.5.3"; () when there is none."""
    found = re.search(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?", str(version))
    return tuple(int(x or 0) for x in found.groups()) if found else ()


def subject(name):
    return alone._USED.get(name) or packages.tag_of(name)


def short(version):
    return ".".join(map(str, number(version)[:2 if number(version)[1:2] != (0,) else 1]))


def versions(folder):
    pack = read_json(f"{folder}/package.json", {})
    return {subject(n): str(v) for n, v in {**pack.get("dependencies", {}), **pack.get("devDependencies", {})}.items() if number(v)}


def due():
    return SETTINGS["check_versions_days"] > 0 and time.time() - read_json(FILE, {}).get("at", 0) > SETTINGS["check_versions_days"] * 86400


def _newest(name, get):
    return str(json.loads(get(f"https://registry.npmjs.org/-/package/{urllib.parse.quote(name, safe='@')}/dist-tags", 20_000)).get("latest", ""))


def check(get=None):
    if get is None:
        from .learn import _get as get  # noqa: PLC0415
    kept, found = read_json(FILE, {}), []
    libs = kept.get("libs", {})
    used = {n: p for n, p in packages.everything().items() if not n.startswith(("@radix-ui/", "@opentelemetry/"))}  # parts of others, without docs of their own

    def ask(name):
        try:
            return _newest(name, get)
        except (No, ValueError, AttributeError):
            return ""
    with ThreadPoolExecutor(6) as many:
        answers = dict(zip(used, many.map(ask, used)))
    if used and not any(answers.values()):
        raise No("I couldn't reach npm to look for new versions.")
    for name, package in used.items():
        if not (newest := answers[name]):
            continue
        row = libs.setdefault(name, {})
        have = max(package.version, row.get("learned", ""), key=number)
        row.update(have=package.version, newest=newest)
        if number(newest)[:2] > number(have)[:2] and re.fullmatch(r"\d+\.\d+\.\d+", newest):  # 16.5.3 after 16.5.1 only repairs things: nothing to learn
            found.append((name in alone._USED, number(newest)[0] > number(have)[0], package.used, name, have, newest))
    write_json(FILE, {"at": time.time(), "libs": libs})

    def with_news(plan):
        """What he ordered himself stays in front, then the news, then the rest."""
        waiting = {r["update"][0] for r in plan if r.get("update")}
        new = [f for f in sorted(found, reverse=True) if f[3] not in waiting][:MOST]
        his = [r for r in plan if r.get("asked")]
        return [*his, *({"learn": subject(name), "update": [name, have, newest], "online": True} for *_, name, have, newest in new), *(r for r in plan if r not in his)]
    alone._plan(with_news)
    log(f"VERSIONS looked at {len(libs)}, newer: {', '.join(f'{n} {h} -> {v}' for *_, n, h, v in found)}")
    if not found:
        return "What your projects use is up to date."
    big = [f"{_said(n)} {number(v)[0]}, you have {number(h)[0]}" for _, major, _, n, h, v in sorted(found, reverse=True) if major][:3]
    rest = len(found) - len(big)
    return f"{'New main versions: ' + '; '.join(big) + '. ' if big else ''}{f'{rest} ' + ('other packages have' if big else 'packages have') + ' something new. ' if rest else ''}I'll learn what changed. Your projects stay as they are."


def _said(name):
    return name.removeprefix("@").replace("/", " ").replace("-", " ")


# ---- what changed ----
def _tag(repo, name, version, get):
    """The name this project gives to a version on GitHub, "" when it has none."""
    for tag in (f"v{version}", f"{name}@{version}", version):
        try:
            get(f"https://api.github.com/repos/{repo}/git/ref/tags/{urllib.parse.quote(tag, safe='@')}", 5_000)
            return tag
        except No as problem:
            if "pause" in str(problem):
                raise
    return ""


def _notes(repo, name, have, newest, tag, get):
    """Release notes with code in them: of the newest, and of the first of its line (8.0.0), where the big things stand."""
    a, b = number(have), number(newest)
    minors = range(b[1], (a[1] if a[0] == b[0] else -1), -1)
    out = []
    for version in dict.fromkeys([newest, *(f"{b[0]}.{m}.0" for m in [*minors][:4]), *([f"{b[0]}.0.0"] if a[0] < b[0] else [])]):
        try:
            text = json.loads(get(f"https://api.github.com/repos/{repo}/releases/tags/{urllib.parse.quote(tag.replace(newest, version), safe='@')}", 400_000)).get("body") or ""
        except (No, ValueError) as problem:
            if "pause" in str(problem):
                raise
            continue
        out += [(f"{name} {version} release notes#{n}", part) for n, part in enumerate(reader.parts(reader.plain(text, "notes.md"))) if part.count("```") >= 2]
    return out


def _then(repo, tag, docs_repo, get):
    """What the docs looked like when that version came out."""
    try:
        day = json.loads(get(f"https://api.github.com/repos/{repo}/releases/tags/{urllib.parse.quote(tag, safe='@')}", 400_000)).get("published_at") or ""
        return json.loads(get(f"https://api.github.com/repos/{docs_repo}/commits?per_page=1&until={urllib.parse.quote(day)}", 400_000))[0]["sha"] if day else ""
    except (No, ValueError, KeyError, IndexError) as problem:
        if "pause" in str(problem):
            raise
        return ""


def _files(repo, tag, get, apart=""):
    """(folder, {path: (mark, size)}) of the docs at one version. "_name.md" is only a piece of other pages."""
    for folder in [apart] if apart else _FOLDERS:
        try:
            tree = reader._list(get, f"https://api.github.com/repos/{repo}/git/trees/{urllib.parse.quote(tag, safe='')}:{folder}?recursive=1")
        except No as problem:
            if "pause" in str(problem):
                raise
            continue
        files = {t["path"]: (t.get("sha"), t.get("size", 0)) for t in tree if t.get("type") == "blob" and re.search(r"\.mdx?$", t["path"]) and re.fullmatch(r"[\w./()\[\] -]+", t["path"]) and ".." not in t["path"]
                 and (apart or re.fullmatch(_WHICH, f"docs/{t['path']}")) and not re.search(r"02-pages|/errors?/|community/|blog/|(?:^|/)_[^/]*$", t["path"])}
        if files:
            return folder, files
    return "", {}


def _changed(repo, old, new, get, choose, apart=""):
    """The parts of the docs that are not in the docs of his version."""
    (folder, now), (was_in, before) = _files(repo, new, get, apart), _files(repo, old, get, apart)
    if not now or not before:  # without the old ones nobody knows what is new
        return []
    paths = [p for p in now if now[p][0] != before.get(p, ("",))[0]][:500]
    if not paths:
        return []
    fetch = lambda tag, at, path: get("/".join((reader._AT, repo, urllib.parse.quote(tag, safe="@"), at, urllib.parse.quote(path))), 600_000)  # noqa: E731
    out = []
    for n in choose([f"{p}{'' if p in before else '  (new page)'}" for p in paths]):
        try:
            text = reader.plain(fetch(new, folder, paths[n]), paths[n])
            known = {practice.bare(x) for x in reader.plain(fetch(old, was_in, paths[n]), paths[n]).splitlines()} if paths[n] in before else set()
        except No:
            continue
        pieces = [piece for piece in re.split(r"\n(?=#+ )", text) if sum(len(practice.bare(x)) > 8 and practice.bare(x) not in known for x in piece.splitlines()) >= 3]  # two changed words are no news
        out += [(f"{paths[n]}#{i}", part) for i, part in enumerate(reader.parts("\n".join(pieces))) if "```" in part]
    return out


def _local(name, newest):
    """The pages about a new version that are on this computer already."""
    from . import docs, learn  # noqa: PLC0415
    tag, which = _HERE.get((name, number(newest)[0]), ("", ""))
    if not tag:
        return []
    with learn._db() as db:
        titles = [(s, p) for s, p in db.execute("select distinct source, page from docs where source like ?", (f"{tag}/%",)) if re.fullmatch(which, s)][:300]
        chosen = learn._chooser(tag, f"what is new in {newest}, for somebody who comes from the version before")([f"{p} ({s[-70:]})" for s, p in titles])
        return [(titles[n][0], docs.tidy("\n".join(docs.whole(db, titles[n][0])))[:reader.LONG]) for n in chosen]


def study(row, stop, get=None):
    """One round about a new version. What to say, "" when there was nothing in it."""
    from . import learn  # noqa: PLC0415
    get, (name, have, newest), tag = get or learn._get, row["update"], row["learn"]
    package = packages.everything().get(name)
    place, choose = packages.source(package) if package else None, learn._chooser(tag, f"what is new after version {short(have)}")
    pages = _local(name, newest)
    if place and not pages:
        repo = place[1]
        new = _tag(repo, name, newest, get)
        pages = _notes(repo, name, have, newest, new, get) if new else []
        if name in _APART:
            repo, folder = _APART[name]
            old = _then(place[1], new.replace(newest, have), repo, get) if new else ""
            pages += _changed(repo, old, "HEAD", get, choose, folder) if old else []
        elif new:
            pages += _changed(repo, new.replace(newest, have), new, get, choose)
    log(f"NEWER {name} {have} -> {newest}: {len(pages)} parts with something new")
    if not pages:
        return _done(name, newest, "")
    if len(pages) > 8:
        titles = [f"{at}: {', '.join(re.findall(r'^#+ (.+)', part, re.M)[:5])[:150]}" for at, part in pages[:300]]
        pages = [pages[n] for n in choose(titles)]
    lessons, score = practice.study(f"{name} {newest}", pages, stop, lambda line: log(f"LESSON {tag} {short(newest)}: {line}"))
    log(f"LEARNED {tag} {newest}: {len(pages)} parts, {score}, kept {len(lessons)}")
    if not lessons:
        return _done(name, newest, "")
    practice.keep(tag, tag, [{**x, "of": newest, "new": True} for x in lessons])
    return _done(name, newest, f"I learned {len(lessons)} {'things' if len(lessons) > 1 else 'thing'} that {'are' if len(lessons) > 1 else 'is'} new in {_said(name)} {short(newest)}.")


def _done(name, newest, said):
    kept = read_json(FILE, {})
    kept.setdefault("libs", {}).setdefault(name, {})["learned"] = newest
    write_json(FILE, kept)
    return said
