"""What he can't do yet: jobs from the docs that he has to solve himself. Only what he gets wrong twice becomes a lesson, and only when the lesson helps.

    study(what, pages)        jobs -> does he know them? -> lessons for the gaps -> does he know them now? (lessons, numbers)
    keep(name, what, new)     into state/skills/<name>/: lessons.json, and SKILL.md made from it
    fitting(names, text)      the lessons that fit an order or a question: for the coder's order and for an answer
    used(tag)                 what his projects take from a library, so that the lessons are about what he works with

No model judges: a job is right when the pieces of code it needs are in the answer, and those pieces stand on the page.
Every job is told three ways. Two find the gap (one miss may be bad luck), the third, which he never saw, measures with and without the lessons.
"""
import json
import os
import re
from collections import Counter

from body.common import STATE, projects, read, read_json, write, write_json
from brain import llm

SKILLS = f"{STATE}/skills"
MOST, LONGEST, TOLD = 200, 900, 420  # lessons of one subject (only those that fit are ever shown, and a page is read once: what falls out is gone); letters of one piece of code, and of one question
_SMALL = set("a an the in on of to for and or is are how do i with my after when what from it be by use using can you want need your that this so without into each one only not has have which where make add new file code page write show".split())

_JOBS = """You make practical exercises from pages of the official docs, for somebody who writes code every day. Only what stands on the pages.
Choose what experienced people still get wrong: what is new or has changed in this version, options that are easy to forget, the exact name of a thing. Never the first steps everybody knows, never a definition.
asks = the same job told three times in different words, each as a real situation at work ("The save button must be grey while the form is being sent."), in at most 35 words. Each one says all that is needed so that only the way of the docs is right. Never write a name from the answer in it. It is an order to write code, never a question why something happens or which name is right.
code = the shortest code of the page that does it, copied letter by letter with its line breaks, complete enough to paste.
must = one to three short pieces of that code which every right answer has to contain: names of functions, options, attributes, decorators, commands of the library itself. Never a name somebody made up for the example, never something that could be written another way.
trap = in one short sentence, what people type instead and why it is wrong."""
_JOB_FORM = {"type": "object", "additionalProperties": False, "required": ["jobs"], "properties": {"jobs": {"type": "array", "minItems": 4, "maxItems": 6, "items": {
    "type": "object", "additionalProperties": False, "required": ["asks", "code", "must", "trap"], "properties": {
        "asks": {"type": "array", "minItems": 3, "maxItems": 3, "items": {"type": "string", "maxLength": TOLD}}, "code": {"type": "string", "maxLength": LONGEST},
        "must": {"type": "array", "minItems": 1, "maxItems": 3, "items": {"type": "string", "maxLength": 50}}, "trap": {"type": "string", "maxLength": 200}}}}}}


def bare(code):
    return re.sub(r"\s+", "", code).replace('"', "'").replace("`", "'")


def copied(code, text):
    """Every line of it really stands on a page."""
    lines = [bare(line) for line in code.splitlines() if len(bare(line)) > 3]
    return bool(lines) and all(line in text for line in lines)


def whole(code):
    """Not cut off in the middle: a lesson once ended in ".pip"."""
    return len(code) < LONGEST - 5 and all(code.count(a) == code.count(b) for a, b in ("()", "[]", "{}"))


_PLAIN = set("export default const let var function class async await return import from new type interface extends implements if else try catch true false null undefined this string number boolean void promise".split())


_MADE = re.compile(r"\b(?:const|let|var|function|class|interface|type|enum|model)\s+([\w$]+)")


_SQL = re.compile(r"\s*(?:--.*\n\s*)*(?:SELECT|INSERT|UPDATE|DELETE|MERGE|WITH|CREATE|ALTER|DROP|EXPLAIN|ANALYZE|VACUUM|COPY|GRANT|REVOKE|BEGIN|SET|LOCK|REFRESH|TRUNCATE)\b")
_TABLE = re.compile(r"\b(?:TABLE|INTO|ON|INDEX|FROM|UPDATE|VIEW|JOIN|REFERENCES|CONCURRENTLY|EXISTS|ONLY|CONSTRAINT|TYPE|FUNCTION|TRIGGER|POLICY|ROLE|AS)\s+([a-z_]\w*)")
_KINDS = set("int integer bigint smallint text varchar char numeric boolean date time timestamp timestamptz interval uuid json jsonb bytea serial bigserial real tsvector tsquery int4range tstzrange daterange gin gist brin btree hash".split())


def _tables(code):
    """In SQL the language is in capitals: a small word is a table or a column, unless it is a type or a function."""
    return {*_TABLE.findall(code), *re.findall(r"\b[a-z_]\w*\b(?!\s*\()", code)} - _KINDS if _SQL.match(code) else set()


def _chosen(code):
    """Names somebody chose for this example: he may call them something else."""
    names = set(_MADE.findall(code))
    for group in re.findall(r"(?:const|let|var)\s*\[([^\]]*)\]\s*=|\(([\w\s,:{}]*)\)\s*(?:=>|{)|(\w+)\s*=>", code):
        names |= {w for part in group for w in re.findall(r"[\w$]+", re.sub(r":\s*\w+", "", part))}  # (consumer: MiddlewareConsumer): the type is not his
    for group in re.findall(r"import\s+([^;'\"]+?)\s+from\s+['\"][.@~]/", code):  # from a file of the example
        names |= set(re.findall(r"[\w$]+", group))
    for group in re.findall(r"(?:const|let|var)\s*{([^}]*)}\s*=\s*(?:await\s+)?(?:props\.)?(?:params|searchParams|props|body)\b", code):  # {userId} = await params: a name of his page, not of Next.js
        names |= set(re.findall(r"[\w$]+", group))
    return names


def _own(piece, code, made=()):
    """Does this piece belong to the library, and not to the example or to every program? made = what the pages themselves declare."""
    words = [w for w in re.findall(r"[A-Za-z_$][\w$-]*", piece) if w.lower() not in _PLAIN]
    return bool(words) and not {*_chosen(code), *_tables(code), *made}.intersection(words)


_WHY = re.compile(r"\b(?:why|which|is (?:this|it|that)|does (?:this|it|that)|what (?!do you (?:type|write)))\b[^.?]*\?", re.I)  # answered with a word or an explanation, not with code


def fair(job, text, made=()):
    """Can code judge it? The code is from the page, the pieces stand in it, and no question gives them away."""
    job["code"] = re.sub(r"^\s*```.*\n?|\n?```\s*$", "", job["code"]).strip("\n")
    asked = bare(" ".join(job["asks"])).lower()
    job["must"] = [m for m in job["must"] if len(bare(m)) > 3 and bare(m) in bare(job["code"]) and bare(m).lower().strip("@<>()=:") not in asked and _own(m, job["code"], made)]
    return bool(job["must"]) and not any(_WHY.search(a) for a in job["asks"]) and all(len(a) < TOLD - 5 and len(a.split()) > 5 for a in job["asks"]) and copied(job["code"], text) and whole(job["code"])


def _sql(code):
    """SQL doesn't know capitals, and FULL OUTER JOIN is FULL JOIN: until 1 January he was told that he had it wrong."""
    return re.sub(r"\b(?:inner|outer)\s+(?=join\b)", "", code.lower())


def right(job, answer):
    same = _sql if _SQL.match(job["code"]) else str
    return all(bare(same(m)) in bare(same(answer)) for m in job["must"])


def _jobs(what, pages, stop):
    text, found, made = bare("\n".join(t for _, t in pages)), [], _chosen("\n".join(t for _, t in pages))
    for source, page in pages:
        stop()
        try:
            found += llm.patient([{"role": "system", "content": _JOBS}, {"role": "user", "content": f"Subject: {what}\n\n=== {source} ===\n{page}"}], _JOB_FORM, 3500)["jobs"]
        except ValueError:  # longer than it may be: this page gives nothing
            continue
    seen, good = set(), []
    for job in found:
        if fair(job, text, made) and (mark := frozenset(map(bare, job["must"]))) not in seen:
            seen.add(mark)
            good.append(job)
    return good


def _solve(what, ask, lessons=()):
    """The code he types for a job, with nothing to choose from."""
    notes = "\n\nYour notes from the official docs:\n" + told(lessons) if lessons else ""
    try:
        return llm.patient([{"role": "system", "content": f"You write code with {what}{'' if re.search(r"\d", what) else ", the newest version"}. Give only the code that does the job, as short as possible, with its imports; for a job in the terminal only the command. No explanation.{notes}"}, {"role": "user", "content": ask}],
                        {"type": "object", "additionalProperties": False, "required": ["code"], "properties": {"code": {"type": "string", "maxLength": 1400}}}, 600)["code"]
    except ValueError:
        return ""


def _since(lesson):
    return f" (only from version {lesson['of']} on)" if lesson.get("new") else ""


def _right_version(lesson, have):
    """Not Prisma 8 for a project with 7, and not what was learned about 7 for one with 8."""
    mine, its = (tuple(int(x) for x in re.findall(r"\d+", str(v))[:2]) for v in (have or "", lesson.get("of") or ""))
    return not mine or not its or (mine >= its if lesson.get("new") else mine[0] <= its[0])


def told(lessons):
    return "\n\n".join(f"## {x['asks'][0]}{_since(x)}\n```\n{x['code']}\n```\nNot: {x['trap']}" for x in lessons)


def study(what, pages, stop=lambda: None, tell=lambda line: None):
    """(lessons worth keeping, {"jobs", "gaps", "before", "after", "lost"}). Each lesson is judged by itself: it stays when it helped with its own job and spoils nothing he can do already.
    Until 1 January 2027 one rule was for all of them together: on 29 and 30 December 6 lessons of React Native and at least 5 of Mongoose 9.13 that had helped were thrown away because of a few other jobs, and a single gap was never learned at all (Zod, next-intl). Their pages counted as read."""
    jobs = _jobs(what, pages, stop)
    gaps, known = [], []
    for job in jobs:
        stop()
        first = right(job, _solve(what, job["asks"][0]))
        if first:
            known.append(job)
        elif not right(job, _solve(what, job["asks"][1])):
            gaps.append(job)
    score, helped = {"jobs": len(jobs), "gaps": len(gaps), "before": 0, "after": 0, "lost": 0}, []
    for n, job in enumerate(gaps):
        stop()
        notes = gaps[:12] if n < 12 else [*gaps[:11], job]  # its own lesson must be among them: of 20 gaps the last 8 were tried without
        plain, noted = (right(job, _solve(what, job["asks"][2], x)) for x in ((), notes))
        score["before"] += plain
        score["after"] += noted
        if noted and not plain:
            helped.append(job)
        tell(f"{'helped' if noted and not plain else 'knew it' if plain else 'no help'}: {job['asks'][2]} -> {job['must']}")
    if len(helped) == 1:  # one right answer may be luck: then it must help with the two other ways to ask as well
        stop()
        helped = helped if all(right(helped[0], _solve(what, ask, helped)) for ask in helped[0]["asks"][:2]) else []
    for job in known[:6]:  # the lessons must not spoil what he can do. He gets them as at work: only those that seem to fit
        stop()
        if (notes := _best(helped, job["asks"][2])) and right(job, _solve(what, job["asks"][2])) and not right(job, _solve(what, job["asks"][2], notes)):
            score["lost"] += 1
            helped = [x for x in helped if x not in notes]
            tell(f"spoiled: {job['asks'][2]} -> {len(notes)} lessons taken out")
    return helped, score


def keep(name, what, new):
    """What is only in a newer version ("new") stays out of SKILL.md, which every project gets: it comes with the order, and only where the version fits (fitting)."""
    here = f"{SKILLS}/{name}"
    marks = {frozenset(map(bare, x["must"])) for x in new}
    rows = [*(x for x in read_json(f"{here}/lessons.json", []) if frozenset(map(bare, x["must"])) not in marks), *new][-MOST:]
    write_json(f"{here}/lessons.json", rows)
    write(f"{here}/SKILL.md", f"---\nname: {name}\ndescription: Jobs with {what} that were done wrong before, with the right code from the official docs. Read before writing code with it.\n---\n# {what}\n\n{told([x for x in rows if not x.get('new')][-12:])}\n")


def _words(text):
    return {w[:6] for w in re.findall(r"[a-z]{3,}", text.lower())} - _SMALL


def _best(rows, text, most=3):
    """The lessons that fit a text best, [] when none does. Seldom words count more than those many lessons have."""
    each, asked = [_words(" ".join([*x["asks"], *x["must"], x["trap"]])) for x in rows], _words(text)
    often = Counter(w for words in each for w in words)
    points = [(sum(1 / often[w] ** 0.5 for w in words & asked) if len(words & asked) > 1 else 0, n) for n, words in enumerate(each)]
    best = max(points, default=(0, 0))[0]
    return [rows[n] for p, n in sorted(points, key=lambda x: (-x[0], x[1]))[:most] if p and p > best * 0.6]  # one that fits half as well only distracts


def fitting(names, text, most=3, have=None):
    """The lessons of these subjects that fit best, as text; "" when none does. have = {subject: version} of the project they are for."""
    return told(_best([x for n in names for x in read_json(f"{SKILLS}/{n}/lessons.json", []) if _right_version(x, (have or {}).get(n))], text, most))


def used(package):
    """{name: how often} of what his own projects take from a library."""
    found = Counter()
    take = re.compile(rf"import\s+(?:type\s+)?(?:\w+\s*,\s*)?{{([^}}]+)}}\s*from\s*['\"]{re.escape(package)}(?:/[\w./-]+)?['\"]")
    for folder in projects().values():
        seen = 0
        for at, inside, names in os.walk(folder):
            inside[:] = [d for d in inside if d[0] != "." and d not in ("node_modules", "dist", "build", "out", "generated")]
            for name in names:
                if name.endswith((".ts", ".tsx")) and not name.endswith(".d.ts") and seen < 600:
                    seen += 1
                    for names_in in take.findall(read(f"{at}/{name}")):
                        found.update(w.split(" as ")[0].replace("type ", "").strip() for w in names_in.split(",") if w.strip())
    return found


def wishes(tag, packages):
    """For choosing pages: what his projects use, and what he asked about."""
    names = sum((used(p) for p in packages), Counter())
    asked = read_json(f"{STATE}/curious.json", {}).get("words", {}).get(tag, [])
    return (f"\nHis projects use: {', '.join(n for n, _ in names.most_common(40))}" if names else "") + (f"\nHe asked: {json.dumps(asked, ensure_ascii=False)}" if asked else "")
