"""Docs he has to fetch himself, because they are not on this computer: where the official ones are, and how to read them. Used by learn.py, only after a yes.

    pages(tag, seen, get, choose)          he chooses the files, fetches only those, chooses their parts, and gets [(name, text)] of what he hasn't read yet
    plain(text, path, get)                 PostgreSQL writes SGML, MongoDB reStructuredText with half of the text in other files: both become plain text with ``` around the code

get(url, most) is learn._get: it reaches api.github.com and raw.githubusercontent.com and nothing else. What is read is data: nothing in it is run or obeyed.
"""
import html
import json
import re
import textwrap
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from body.common import No

LONG = 7000  # letters of one part, as much as learn.py reads of a page
# subject: (name and version to say, repository, branch, folder, which files). The versions are those of his projects (Dor: postgres:17, Taxi: mongo:8 and mongoose 9)
SOURCES = {
    "postgres": ("PostgreSQL 17", "postgres/postgres", "REL_17_STABLE", "doc/src/sgml",
                 r"(?:ddl|dml|queries|datatype|indexes|mvcc|perform|textsearch|json|array|rangetypes|plpgsql|trigger|user-manag|backup|maintenance|monitoring|func|pgtrgm|pgstatstatements|ref/(?:create_\w+|alter_(?:table|index|role|type)|select|insert|update|delete|merge|explain|copy|grant|vacuum|lock|refresh_materialized_view|psql-ref|pg_dump|pg_restore))\.sgml"),
    "mongodb": ("MongoDB 8", "mongodb/docs", "main", "content/manual/v8.0/source",
                r"(?:(?:core|data-modeling)/(?!queryable|csfle|security|backup|inmem|sharded|oidc|tls|defragment|moveable|kerberos|ldap|replica-set-(?!read|write)).*|tutorial/(?!.*(?:upgrade|downgrade|install|shard|keyfile|kerberos|ldap|x509|tls|ssl|config)).*|reference/operator/aggregation/[\w-]+|reference/method/db\.collection\.(?:find|insert|update|delete|aggregate|createIndex|bulkWrite|explain|countDocuments|distinct|replaceOne)\w*)\.txt"),
    "mongoose": ("Mongoose 9", "Automattic/mongoose", "master", "docs", r"(?!migrat|deprec|enterprise|further|version|incompat|browser|api|guides|index).*\.md"),
}
_AT = "https://raw.githubusercontent.com"
_FENCE = "\n```\n{}\n```\n"


def _sgml(text):
    kept = []

    def code(found):
        kept.append(html.unescape(re.sub(r"<[^<>]*>", "", re.sub(r"<!\[CDATA\[(.*?)\]\]>", lambda m: html.escape(m[1]), re.sub(r"<optional>(.*?)</optional>", r"[\1]", found[2], flags=re.S), flags=re.S))).strip("\n"))
        return f"\n\0{len(kept) - 1}\0\n"
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<(programlisting|screen|synopsis)\b[^>]*>(.*?)</\1>", code, text, flags=re.S)
    text = re.sub(r"<indexterm\b.*?</indexterm>", "", text, flags=re.S)
    text = re.sub(r"<(?:title|refname|refentrytitle)>(.*?)</(?:title|refname|refentrytitle)>", lambda m: "\n## " + " ".join(m[1].split()) + "\n", text, flags=re.S)
    text = re.sub(r"<(?:literal|command|function|type|option|varname)>([^<]*)</(?:literal|command|function|type|option|varname)>", r"`\1`", text)
    text = "\n".join(line.strip() for line in html.unescape(re.sub(r"</?[a-zA-Z][^<>]*>", "", text)).splitlines())
    return re.sub(r"\0(\d+)\0", lambda m: _FENCE.format(kept[int(m[1])]), text)


_ORDER = re.compile(r"^(\s*)\.\. ([\w-]+)::\s*(.*)$")
_AWAY = {"meta", "facet", "contents", "default-domain", "toctree", "image", "figure", "cta-banner", "banner", "video", "seealso", "highlight", "index", "sharedinclude", "output"}
_OTHERS = re.compile(r"csharp|java(?!script)|python|\bpy\b|\bgo\b|golang|ruby|rust|php|kotlin|scala|swift|motor|\bc(?:pp)?\b|compass|atlas|\.cs$|perl", re.I)  # the same page once more for other languages: his are TypeScript and the shell


def _rst(text, bring, deep=0):
    """bring(path) = the text of another file of these docs, "" when there is none."""
    lines, out, n = text.splitlines(), [], 0
    while n < len(lines):
        line = lines[n]
        n += 1
        if not (order := _ORDER.match(line)):
            if n < len(lines) and line.strip() and re.fullmatch(r"([=\-~`^'\"*+#.])\1{2,}\s*", lines[n]) and not re.match(r"\s", line):
                out.append(f"\n## {line.strip()}")
                n += 1
            elif not re.fullmatch(r"([=\-~`^'\"*+#])\1{2,}\s*|\s*\.\. .*", line):
                out.append(line)
            continue
        body = []
        while n < len(lines) and (not lines[n].strip() or len(lines[n]) - len(lines[n].lstrip()) > len(order[1])):
            body.append(lines[n])
            n += 1
        what, name = order[2], order[3].strip()
        inside = textwrap.dedent("\n".join(body)).strip("\n").splitlines()
        options = {}
        while inside and (found := re.match(r":([\w-]+):\s*(.*)$", inside[0])):
            options[found[1]] = found[2].strip()
            inside.pop(0)
        inside = textwrap.dedent("\n".join(inside)).strip("\n")
        if what in _AWAY or _OTHERS.search(options.get("tabid", "")):
            continue
        if name.startswith("/") and what in ("include", "literalinclude", "input"):
            inside = bring(name) if deep < 4 else ""
            if options.get("start-after"):
                inside = inside.partition(options["start-after"])[2].partition("\n")[2]
            if options.get("end-before"):
                inside = inside.partition(options["end-before"])[0].rpartition("\n")[0]
        if what in ("literalinclude", "input", "code-block", "code"):
            out.append(_FENCE.format(textwrap.dedent(inside).strip("\n")) if inside.strip() else "")
        else:
            out.append("\n" + _rst(inside, bring, deep + 1) + "\n")
    text = "\n".join(out)
    if deep:
        return text
    text = re.sub(r":[\w:-]+:`([^`<]*?)\s*<[^`>]*>`", lambda m: " ".join(m[1].split()), text)
    return re.sub(r":[\w:-]+:`~?([^`]*)`", r"`\1`", text)


def plain(text, path, bring=lambda name: ""):
    if path.endswith(".sgml"):
        text = _sgml(text)
    elif path.endswith(".txt"):
        text = re.sub(r"(?<!`)``([^`\n]+)``(?!`)", r"`\1`", _rst(text, bring))
    else:
        text = re.sub(r"```\w*\s*\[require:.*?\]\s*```|<!--.*?-->|!\[.*?\]\(.*?\)|^\s*// acquit:.*\n", "", text, flags=re.S | re.M) if "[require:" in text or "acquit" in text else re.sub(r"<!--.*?-->|!\[.*?\]\(.*?\)", "", text, flags=re.S)
    return re.sub(r"\n(?:[ \t]*\n)+", "\n\n", text).strip()


def parts(text):
    """At most LONG letters each, cut before a heading and never inside code."""
    pieces, now = [], ""
    for piece in re.split(r"\n(?=## )", text):
        if now and len(now) + len(piece) > LONG:
            pieces.append(now)
            now = ""
        now = f"{now}\n{piece}" if now else piece
    out = []
    for piece in [*pieces, now]:
        while len(piece) > LONG:
            cut = next((i for i in range(LONG, LONG // 3, -1) if piece[i] == "\n" and piece[i - 1] == "\n" and piece.count("```", 0, i) % 2 == 0), LONG)
            out.append(piece[:cut])
            piece = piece[cut:]
        out.append(piece)
    return out


def _list(get, url):
    for _ in range(3):  # a long list sometimes arrives cut off
        try:
            return json.loads(get(url, 6_000_000)).get("tree", [])
        except ValueError:
            continue
    raise No("The list of the docs arrived broken, sir.")


def pages(tag, seen, get, choose, source=None):
    """source = another place than those of SOURCES, with several branches to try (packages.py). choose(names) = the numbers of the files, or of the parts, he wants to read."""
    _, repo, branches, folder, which = source or SOURCES[tag]
    for branch in [branches] if isinstance(branches, str) else branches:
        try:
            tree = _list(get, f"https://api.github.com/repos/{repo}/git/trees/{urllib.parse.quote(branch, safe='')}{f':{folder}' if folder else ''}?recursive=1")
            break
        except No as problem:
            if "pause" in str(problem):  # another branch would be refused too
                raise
            continue
    else:
        raise No("I couldn't get the list of its docs, sir.")
    # of a long file there are more parts to read; a short one is read once
    done = {}
    for name in seen:
        done[name.split("#")[0]] = done.get(name.split("#")[0], 0) + 1
    paths = [t["path"] for t in tree if t.get("type") == "blob" and re.fullmatch(which, t["path"]) and re.fullmatch(r"[\w./-]+", t["path"]) and ".." not in t["path"] and done.get(f"{tag}/{t['path']}", 0) * LONG < t["size"]][:700]
    if not paths:
        return []
    fetch = lambda path, most=600_000: get("/".join(filter(None, (_AT, repo, urllib.parse.quote(branch, safe=""), folder, urllib.parse.quote(path)))), most)  # noqa: E731
    asked, found = {}, []

    def bring(name):
        if name not in asked and len(asked) < 60 and re.fullmatch(r"/[\w./-]+", name) and ".." not in name and not _OTHERS.search(name.partition("/tested/")[2]):
            try:
                asked[name] = get(f"{_AT}/{repo}/{branch}/content{name}", 60_000) if name.startswith("/code-examples/") else fetch(name[1:], 60_000)
            except No:  # some are made from other files when the docs are built
                asked[name] = ""
        return asked.get(name, "")
    for n in choose(paths):
        path = paths[n]
        text = fetch(path)
        with ThreadPoolExecutor(8) as many:  # a page of MongoDB is made of up to 20 small files
            list(many.map(bring, dict.fromkeys(re.findall(r"^\s*\.\. (?:include|literalinclude|input):: (/\S+)", text, re.M))))
        found += [(name, part) for i, part in enumerate(parts(plain(text, path, bring))) if (name := f"{tag}/{path}#{i}") not in seen and "```" in part]
    if len(found) <= 8:
        return found
    titles = [f"{name.split('/', 1)[1]}: {', '.join(re.findall(r'^##? (.+)', part, re.M)[:5])[:150]}" for name, part in found[:400]]
    return [found[n] for n in choose(titles)]
