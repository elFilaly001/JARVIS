#!/usr/bin/python3
"""Search the official docs on this computer. Runs inside the cage as `docs`.

  docs nextjs redirect after a server action     the best page, the parts that fit, and other pages
  docs read nextjs/docs/01-app/.../forms.mdx      one whole page
  docs subjects                                   which docs there are
"""
import re
import sqlite3
import sys

DB, SHOW = "/opt/docs.db", 6000  # letters of one answer
OLD = re.compile(r"/v6/|^prisma/(?!.*/v7/)|/migrating/|/02-pages/|release-notes|/blog/|previous-versions|legacy|/community/", re.I)
# ^ prisma without /v7/ is Prisma 8, not finished yet and quite different: his projects have 7
SMALL = set("a an the in on of to for and or is are how do i with my after when what from it be by use using can you".split())


def pages(db, subject, words):
    """[(source, page title, points)] that fit best, first the best."""
    query = " OR ".join(f'"{w}"' if len(w) < 6 else f'"{w[:6]}"*' for w in words)  # "validate" also finds "validation"
    found, points = {}, {}
    for source, page, heading, body, rank in db.execute("select source, page, heading, body, bm25(docs, 1.0, 6.0, 10.0) from docs where docs match ? and source like ? order by 5 limit 400", (query, f"{subject}/%")):
        text = f"{page} {page} {heading} {heading} {body}".lower()
        hits = sum(w.lower()[:6] in text for w in words) / len(words)
        parts = points.setdefault(source, [])
        parts.append(-rank * hits * hits * (0.3 if OLD.search(source) and not OLD.search(" ".join(words)) else 1))
        found[source] = page
    return sorted(((s, found[s], sum(sorted(p, reverse=True)[:3])) for s, p in points.items()), key=lambda x: -x[2])


def whole(db, source):
    out, last = [], None
    for heading, body in db.execute("select heading, body from docs where source = ? order by rowid", (source,)):
        if heading != last and heading:
            out.append(f"\n## {heading}")
        last = heading
        out.append(body)
    return out


def fitting(db, source, words):
    """The parts of a page that hold the words, in their own order."""
    parts, now = [], None
    for heading, body in db.execute("select heading, body from docs where source = ? order by rowid", (source,)):
        if now is None or heading != now[0]:
            parts.append(now := [heading, []])
        now[1].append(body)
    def points(part):
        text = f"{part[0]} {part[0]} {' '.join(part[1])}".lower()
        return sum(w.lower()[:6] in text for w in words) + 2 * sum(w.lower()[:6] in part[0].lower() for w in words) + ("```" in text)
    best, size = set(), 0
    for i in sorted(range(len(parts)), key=lambda i: -points(parts[i])):
        length = sum(map(len, parts[i][1]))
        if size + length > SHOW - 800 and best:
            continue
        best.add(i)
        size += length
    return "\n\n".join((f"## {parts[i][0]}\n" if parts[i][0] else "") + "\n".join(parts[i][1]) for i in sorted(best))


def tidy(text):
    return re.sub(r"\n(?:[ \t]*\n)+", "\n\n", text)


def main(args, db_path=DB):
    db = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
    subjects = [r[0] for r in db.execute("select distinct substr(source, 1, instr(source, '/') - 1) from docs") if r[0]]
    if not args or args[0] in ("subjects", "--help", "-h"):
        return __doc__ + "\nSubjects: " + ", ".join(sorted(subjects))
    if args[0] == "read":
        text = tidy("\n".join(whole(db, args[1]))) if len(args) > 1 else ""
        return text[:3 * SHOW] or "There is no such page. Search first: docs <subject> <words>"
    if args[0] not in subjects:
        return f"I have no docs called {args[0]}. Subjects: " + ", ".join(sorted(subjects))
    words = [w for w in re.findall(r"[\w@.-]+", " ".join(args[1:])) if w.lower() not in SMALL]
    if not words or not (best := pages(db, args[0], words)):
        return "Nothing found. Try other or fewer words."
    source, title, _ = best[0]
    others = "\n".join(f"  {s}   ({t})" for s, t, _ in best[1:6])
    return f"# {title}\n(page: {source})\n\n{tidy(fitting(db, source, words))[:SHOW]}\n\nOther pages, to open with `docs read <page>`:\n{others}"


if __name__ == "__main__":
    print(main(sys.argv[1:]))
