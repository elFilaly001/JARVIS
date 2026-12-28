"""The npm packages his projects are built with, as subjects to learn (user, 28 December 2026: "make him learn about packages too"). Used by learn.py.

    everything()         {name: Package} of all of them, for newer.py
    installed()          {subject: Package}: "nestjs-throttler" for @nestjs/throttler. Not those he has whole docs of (next, react, prisma ...), and no tools like eslint
    guide(tag, seen)     the parts he hasn't read yet of the guide that lies in the package itself: the exact version of the project, nothing is fetched
    source(tag)          its own repository and version, for reader.pages: only after a yes
    next_one(known)      what is worth most now, for "learn the packages I use"; "" when all guides are read

What stands in a package is data: nothing in it is run or obeyed.
"""
import collections
import os
import re

from body.common import projects, read, read_json

from . import reader

Package = collections.namedtuple("Package", "name version folder used")
_COVERED = {"next", "react", "react-dom", "typescript", "tailwindcss", "prisma", "@prisma/client", "@prisma/adapter-pg", "mongoose", "mongodb", "pg", "expo", "react-native", "shadcn", "eslint-config-next"}  # he has their whole docs, or fetches them (reader.SOURCES)
_TOOLS = re.compile(r"^@types/|eslint|prettier|oxlint|fontsource|postcss|autoprefixer|^globals$|^ts-|^tsconfig|source-map|reflect-metadata|polyfill|^@nestjs/(?:cli|schematics|mau|testing|common|core|platform-express|mongoose|config|swagger)$|analytics|animate")


_OTHERS = r"(?!.*(?:^|/)(?:beta|alpha|canary|vue|nuxt|angular|svelte|solid|qwik|lit|alpine|preact|ember|octane)/)"  # docs of a version he hasn't got, or for somebody who doesn't work with React
WHICH = rf"(?i)(?!.*(?:/|^)(?:node_modules|test|tests|blog|zh|ja|ko|fr|es|pt|ru|de|tr|[a-z]{{2}}-[a-z]{{2}})/)(?!\..*|.*/\.)(?!.*(?:changelog|contributing|migrat|code_of|release|security|\.[a-z]{{2}}-[a-z]{{2}}\.|/api/(?:classes|interfaces|functions|modules|type-aliases|enumerations|variables)/)){_OTHERS}(?:readme\.md|(?:.*/)?(?:docs?|guides?|documentation|website)/.*\.mdx?)"  # the files with docs
_MOVED = {"facebook/react": "react/react", "facebook/react-native": "react/react-native"}  # they have a new owner on GitHub, and he follows no redirect
_ASKED = {"@nestjs/core"}  # a part of what he has whole docs of, but the one whose version counts


def tag_of(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _folders(project, deep=2):
    """The project and the folders in it, two deep: the app of Taxi is Taxi/Taxi/TaxiFront."""
    inside = [f"{project}/{d}" for d in sorted(os.listdir(project)) if d[0] != "." and d not in ("node_modules", "ios", "android", "src", "public", "dist") and os.path.isdir(f"{project}/{d}")] if deep else []
    return [project, *(f for d in inside for f in _folders(d, deep - 1))]


def everything():
    """{name: Package} of all that is installed, also what he has whole docs of; no tools. The highest version when two projects differ."""
    used, at = collections.Counter(), {}
    for project in projects().values():
        for folder in _folders(project):
            pack = read_json(f"{folder}/package.json", {})
            for name, range_ in {**pack.get("dependencies", {}), **pack.get("devDependencies", {})}.items():
                here = f"{folder}/node_modules/{name}"
                if (_TOOLS.search(name) and name not in _ASKED) or re.match(r"workspace:|file:|link:|git", str(range_)) or not re.fullmatch(r"(?:@[\w.-]+/)?[\w.-]+", name) or not os.path.isfile(f"{here}/package.json"):
                    continue
                mine = read_json(f"{here}/package.json", {})
                if mine.get("private"):
                    continue
                used[name] += 1
                version = str(mine.get("version", ""))
                if name not in at or [int(x) for x in re.findall(r"\d+", version)[:3]] > [int(x) for x in re.findall(r"\d+", at[name][0])[:3]]:
                    at[name] = (version, here)
    return {n: Package(n, *at[n], many) for n, many in used.items()}


def installed():
    return {tag_of(n): p for n, p in everything().items() if n not in _COVERED and n not in _ASKED}


def called(packages):
    """{how he may say it: subject}. "throttler" is @nestjs/throttler."""
    out = {}
    for tag, package in packages.items():
        home = (source(package) or ("", ""))[1].split("/")[-1]  # @reduxjs/toolkit lives in "redux-toolkit"
        last = tag_of(package.name.split("/")[-1])
        for said in (tag, last, tag_of(home) if last in home and last != tag else ""):
            if len(said) > 2:
                out.setdefault(said.replace("-", " "), tag)
    return out


def guide(package, seen=()):
    name = next((n for n in sorted(os.listdir(package.folder)) if n.lower() == "readme.md"), "")
    text = re.sub(r"(?im)^#+ *(?:sponsors?|contribut|licen[sc]e|backers|credits|changelog|table of contents).*?(?=^#+ |\Z)", "", read(f"{package.folder}/{name}", most=400_000) if name else "", flags=re.S)
    parts = [(f"{tag_of(package.name)}/{package.version}#{n}", part) for n, part in enumerate(reader.parts(reader.plain(text, "readme.md")))]
    return [(at, part) for at, part in parts if at not in seen and part.count("```") >= 4]


def source(package):
    """(what to say, repository, branches to try, folder, which files), or None when it names no place on GitHub."""
    where = read_json(f"{package.folder}/package.json", {}).get("repository") or ""
    where = where.get("url", "") if isinstance(where, dict) else str(where)
    found = re.fullmatch(r"(?:(?:git\+)?(?:https?|git|ssh)://(?:git@)?github\.com/|github:|git@github\.com:)?([\w.-]+/[\w.-]+?)(?:\.git)?(?:[/ #].*)?", where)
    if not found or not package.version:
        return None
    return (f"{package.name} {package.version}", _MOVED.get(found[1], found[1]), (f"v{package.version}", package.version, f"{package.name}@{package.version}"), "",
            WHICH)


def worth(known):
    """{subject: points}: how many projects use it, how much there is to read, how often he studied it."""
    points = {}
    for tag, package in installed().items():
        row = known.get(tag, {})
        if row.get("empty", 0) < 2 and (left := guide(package, row.get("pages", ()))):
            points[tag] = package.used * min(len(left), 4) / 2 / (1 + row.get("rounds", 0)) ** 2
    return points


def next_one(known):
    points = worth(known)
    return max(sorted(points), key=points.get, default="")
