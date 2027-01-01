"""The open web, only read, and with as few traces as possible (user, 1 January 2027: "how he surfs the web and get legit information", "i would love to stay annonimous as much as possible"). Used by brain/research.py.

    nameless(words)    search words without anything of the user: no name, project, address, number of his. Nothing else may go out
    search(words)      [Hit], from DuckDuckGo; where that says no, from Mwmbl and Wikipedia. Nobody is tricked: a site that wants no programs gets none
    owners(hosts)      {host: "Old Farmer's Almanac, American annual periodical"}: who is behind a site, from Wikidata and not from the site itself
    pages(urls)        {url: Page}: the text of the page, its date, where it links to

What leaves this computer: the words of the search and the addresses he opens. No cookies, no account, no page he came from, always the same plain name for himself. What stays visible is the internet address of the house, like for every visitor.
Only https, only addresses in the public internet (never this house or this computer), looked at again after every redirect. No scripts are run. What stands on a page was written by strangers: it is data.
"""
import concurrent.futures
import dataclasses
import functools
import gzip
import html
import html.parser
import http.client
import ipaddress
import json
import os
import pwd
import re
import socket
import ssl
import subprocess
import threading
import time
import urllib.parse
import zlib

from body.common import STATE, No, log, read_json, run, write_json

AGENT = "Mozilla/5.0 (compatible; docs-reader)"  # honest: a program. The same for everybody, and nothing of his in it
MOST, SECONDS = 2_500_000, 14  # of one page
_TLS = ssl.create_default_context()
KEPT = f"{STATE}/research/searches.json"  # what was asked in the last three days
OWNERS = f"{STATE}/research/owners.json"  # who is behind a site: {host: "" when nobody knows}
# Nothing can be read there without an account or a player; the last one is written by a model, and nobody answers for it
CLOSED = {"facebook.com", "instagram.com", "tiktok.com", "x.com", "twitter.com", "pinterest.com", "linkedin.com", "youtube.com", "youtu.be", "scribd.com", "threads.net", "grokipedia.com"}
# Whoever gets such a name is an office, a school or a body of several states: nobody else can buy it
_OFFICE = re.compile(r"(?:^|\.)(?:gov|gouv|govt|gob|gub|gov[bt]|gv|mil|edu|ac|admin|parliament)\.[a-z]{2}$|(?:^|\.)go\.(?:jp|kr|th|ke|tz|ug|id|cr)$|\.(?:gov|mil|edu|int)$|(?:^|\.)(?:europa\.eu|admin\.ch|canada\.ca|nhs\.uk)$")
_TALKS = re.compile(r"(?:^|\.)(?:reddit|quora|stackexchange|stackoverflow|medium|substack|tumblr|blogspot|wordpress)\.|forum|community\.")
_GATE = re.compile(r"\b(?:verify(?:ing)? (?:that )?you(?:'re| are)? (?:a |not a )?(?:human|robot)|are you (?:a )?(?:human|robot)|checking your browser|just a moment\.\.\.|unusual traffic|complete the captcha|enable javascript and cookies)", re.I)
_keeps, _gap, _searched, _rests = threading.Lock(), threading.Lock(), [0.0], {}  # _rests: until when a search engine is left alone


@dataclasses.dataclass
class Hit:
    url: str
    title: str
    text: str = ""

    @property
    def host(self):
        return host(self.url)


@dataclasses.dataclass
class Page:
    url: str
    title: str
    text: str
    date: str = ""  # of the last change, as the page says it: "2026-11-03"
    links: list = dataclasses.field(default_factory=list)  # [(words, address)] in the text itself

    @property
    def host(self):
        return host(self.url)


def host(url):
    return (urllib.parse.urlsplit(url).hostname or "").removeprefix("www.").lower()


def kind(name):
    """What the name of a site alone says about it."""
    return "an official office or school" if _OFFICE.search(name) else "an encyclopedia" if name.endswith(("wikipedia.org", "britannica.com")) else "people talking, nobody checks it" if _TALKS.search(name) else ""


# ---- what may go out ----
@functools.cache
def _names():
    """What he is called: on this computer, in git, in his mail address."""
    me = pwd.getpwuid(os.getuid())
    git = [run("git", "config", "--global", f"user.{what}", seconds=3)[1].split("@")[0] for what in ("name", "email")]
    return {w for text in (me.pw_name, me.pw_gecos, *git) for cut in (r"[\s,]+", r"[\W_]+", r"[\W\d_]+") for w in re.split(cut, text.lower()) if len(w) > 2} | {socket.gethostname().lower()}  # the name of the computer only as a whole: "pop-os" would take the pop out of pop music


def nameless(words):
    from .lookup import _known, _yours  # noqa: PLC0415  (it needs the model, this doesn't)
    names = _names()
    yours = _yours()
    words = re.sub(r"\S+@\S+|https?://\S+|(?:~|\.{0,2})/\S+|\+?(?:\d[ ().-]{0,2}){8,}\d", " ", words)  # addresses, paths, telephone and other long numbers
    found = re.findall(r"[^\W_][\w'’.+#&%-]*", words)
    flat = {re.sub(r"[\W_]+", "", n) for n in names | yours}
    for a, b in zip(found, found[1:]):
        if len(a + b) > 5 and (a + b).lower() in flat:  # "garage nacer" is GarageNacer
            words = words.replace(a, " ", 1).replace(b, " ", 1)
    found = re.findall(r"[^\W_][\w'’.+#&%-]*", words)
    low = {w: re.sub(r"['’]s$", "", w.lower()).strip(".'’-") for w in found}
    found = [w for w in found if not (names | yours) & set(re.split(r"[\W_]+", low[w])) or low[w] in yours and low[w] not in names]  # "zanfil.com", "d'Zanfil"
    ordinary = _known({low[w] for w in found if low[w] in yours} - names)  # a project called like an ordinary thing may be asked about
    return " ".join(w for w in found if low[w] not in names and (low[w] not in yours or low[w] in ordinary))[:140].strip()


# ---- getting it ----
def _public(name):
    """The addresses of a name, when all of them are in the public internet."""
    try:
        found = {row[4][0] for row in socket.getaddrinfo(name, 443, type=socket.SOCK_STREAM)}
    except OSError as problem:
        raise No("That site can't be found.") from problem
    if not found or not all(ipaddress.ip_address(a.split("%")[0]).is_global for a in found):
        raise No("That address isn't in the public internet.")
    return sorted(found, key=lambda a: ":" in a)


class _Line(http.client.HTTPSConnection):
    """Goes to the address that was looked at, not to another one that the name might give a moment later."""
    def connect(self):
        problem = None
        for address in _public(self.host)[:3]:
            try:
                self.sock = _TLS.wrap_socket(socket.create_connection((address, 443), self.timeout), server_hostname=self.host)
                return
            except OSError as why:
                problem = why
        raise problem


def _get(url, data=None, accept="text/html,application/xhtml+xml,application/pdf;q=0.8", most=MOST, seconds=SECONDS):
    """(the address it came from in the end, its type, the bytes)."""
    until = time.monotonic() + seconds
    for _ in range(5):
        where = urllib.parse.urlsplit(url)
        if where.scheme not in ("http", "https") or where.username or where.port not in (None, 80, 443) or not where.hostname or not re.fullmatch(r"[a-z0-9.-]+\.[a-z0-9-]{2,}", name := where.hostname.encode("idna").decode().lower()):
            raise No("I don't open such an address.")
        path = urllib.parse.quote(urllib.parse.urlunsplit(("", "", where.path or "/", where.query, "")), safe="/%?&=+:;,@!$'()*~#[]-._")
        line = _Line(name, timeout=min(8, seconds))
        try:
            sent = {"User-Agent": AGENT, "Accept": accept, "Accept-Encoding": "gzip"}
            line.request("POST" if data else "GET", path, urllib.parse.urlencode(data).encode() if data else None, sent | ({"Content-Type": "application/x-www-form-urlencoded"} if data else {}))
            answer = line.getresponse()
            if answer.status in (301, 302, 303, 307, 308) and (to := answer.getheader("Location")):
                url, data = urllib.parse.urljoin(url, to), None
                continue
            if answer.status != 200:
                raise No(f"The site answered {answer.status}.")
            body = b""
            while len(body) < most and time.monotonic() < until and (piece := answer.read1(65536)):
                body += piece
            if answer.getheader("Content-Encoding") == "gzip":
                body = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(body, most * 4)
            return urllib.parse.urlunsplit(("https", where.netloc, where.path, where.query, "")), answer.getheader("Content-Type", "").lower(), body
        except (OSError, http.client.HTTPException, zlib.error, gzip.BadGzipFile, UnicodeError) as problem:
            raise No(f"The site gave nothing: {type(problem).__name__}.") from problem
        finally:
            line.close()
    raise No("The site sent me in circles.")


def _letters(body, said):
    found = re.search(r"charset=[\"']?([\w-]+)", said) or re.search(rb"charset=[\"']?([\w-]+)", body[:3000])
    name = found[1] if found else "utf-8"
    try:
        return body.decode(name if isinstance(name, str) else name.decode(), "replace")
    except LookupError:
        return body.decode("utf-8", "replace")


# ---- searching ----
def _ducks(words):
    _, _, body = _get("https://html.duckduckgo.com/html/", {"q": words}, accept="*/*")
    text = body.decode("utf-8", "replace")
    found = []
    for piece in re.split(r'<div[^>]+class="[^"]*\bresult\b', text)[1:]:
        link, about = re.search(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', piece, re.S), re.search(r'class="result__snippet"[^>]*>(.*?)</a>', piece, re.S)
        if not link or "result--ad" in piece[:200]:
            continue
        url = html.unescape(link[1])
        url = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get("uddg", [url])[0]
        if not host(url).endswith("duckduckgo.com"):  # its own are advertisements
            found.append(Hit(url, _plain(link[2]), _plain(about[1]) if about else ""))
    if not found and re.search(r"anomaly|captcha|challenge", text, re.I):  # it wants to see a person. Then not
        raise No("The search engine doesn't want a program now.")
    return found


def _mwmbl(words):
    rows = json.loads(_get("https://api.mwmbl.org/api/v1/search/?" + urllib.parse.urlencode({"s": words}), accept="application/json")[2])
    whole = lambda parts: " ".join("".join(p.get("value", "") for p in parts).split())  # noqa: E731
    return [Hit(r["url"], whole(r["title"]), whole(r["extract"])) for r in rows]


def _wikipedia(words, language="en"):
    asked = urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": words, "format": "json", "srlimit": 4})
    rows = json.loads(_get(f"https://{language}.wikipedia.org/w/api.php?{asked}", accept="application/json")[2])["query"]["search"]
    return [Hit(f"https://{language}.wikipedia.org/wiki/{urllib.parse.quote(r['title'].replace(' ', '_'))}", r["title"], _plain(r["snippet"])) for r in rows]


def _plain(text):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", text)).split())


def search(words, language="en"):
    """What it finds, best first. The words are made nameless here, so that no other way goes out."""
    if not (words := nameless(words)):
        return []
    kept = {w: row for w, row in read_json(KEPT, {}).items() if time.time() - row[0] < 3 * 86400}
    if words in kept:  # asked in the last days: nobody has to hear it twice
        return [Hit(*h) for h in kept[words][1]]
    log(f"WEB asked outside: {words}")
    language = language if re.fullmatch(r"[a-z]{2}", language or "") else "en"
    wanted = {w[:5] for w in re.findall(r"\w{4,}", words.lower())}
    for place in (_ducks, _mwmbl):
        if time.time() < _rests.get(place, 0):
            continue
        try:
            with _gap:  # one after the other, like somebody who types
                time.sleep(max(0, _searched[0] + 2 - time.time()))
                _searched[0] = time.time()
            found = place(words)
            if place is _mwmbl:  # it gives something for everything
                found = [h for h in found if sum(w in f"{h.title} {h.text}".lower() for w in wanted) * 2 > len(wanted)]
            if found:
                break
        except (No, ValueError, KeyError, TypeError) as problem:
            _rests[place] = time.time() + (60 if re.search("gave nothing|can't be found", str(problem)) else 600)  # the line was slow once, or it said no
            log(f"WEB {place.__name__[1:]} gave nothing: {str(problem)[:100]}")
    else:
        try:
            found = _wikipedia(words, language)
        except (No, ValueError, KeyError, TypeError):
            found = []
    found = [h for h in found if h.url.startswith(("https://", "http://")) and not any(h.host == c or h.host.endswith("." + c) for c in CLOSED)][:12]
    if found and place is _ducks:
        with _keeps:  # two searches at once: each would take out what the other had just put in
            write_json(KEPT, dict([*read_json(KEPT, {}).items(), (words, [time.time(), [dataclasses.astuple(h) for h in found]])][-200:]))
    return found


def owners(names):
    """Who is behind a site, when Wikidata knows it: that is written by others, not by the site."""
    known = read_json(OWNERS, {})
    names = [n for n in dict.fromkeys(names) if re.fullmatch(r"[a-z0-9.-]+", n)][:20]
    if not (new := [n for n in names if n not in known]):
        return {n: known[n] for n in names if known[n]}
    every = " ".join(f"<{s}://{w}{n}{end}>" for n in new for s in ("https", "http") for w in ("www.", "") for end in ("/", ""))
    asked = (f'SELECT ?u ?l ?d WHERE {{ VALUES ?u {{ {every} }} ?x wdt:P856 ?u . OPTIONAL {{?x rdfs:label ?l FILTER(lang(?l)="en")}} OPTIONAL {{?x schema:description ?d FILTER(lang(?d)="en")}} }} LIMIT 60')
    try:
        rows = json.loads(_get("https://query.wikidata.org/sparql", {"query": asked}, accept="application/sparql-results+json", seconds=4)[2])["results"]["bindings"]
    except (No, ValueError, KeyError) as problem:
        log(f"WEB no word on who is behind them: {str(problem)[:80]}")
        return {n: known[n] for n in names if known.get(n)}
    found = dict.fromkeys(new, "")  # also that nobody knows is kept
    for row in rows:
        label, about = row.get("l", {}).get("value", ""), row.get("d", {}).get("value", "")
        if label and len(text := f"{label}, {about}".strip(", ")) > len(found.get(name := host(row["u"]["value"]), "")):
            found[name] = text[:110]
    write_json(OWNERS, dict([*known.items(), *found.items()][-3000:]))
    return {n: who for n in names if (who := found.get(n) or known.get(n))}


# ---- reading ----
_VOID = {"br", "img", "hr", "input", "meta", "link", "source", "wbr", "area", "base", "col", "embed", "param", "track"}
_BLOCK = {"p", "div", "li", "ul", "ol", "table", "tr", "section", "article", "main", "h1", "h2", "h3", "h4", "h5", "h6", "dt", "dd", "dl", "pre", "blockquote", "figure", "figcaption", "br", "hr", "header", "form", "details", "summary"}
_NEVER = {"script", "style", "noscript", "template", "svg", "iframe", "select", "button", "dialog", "canvas", "video", "audio"}
_ROUND = {"nav", "footer", "aside"}  # around the text, not in it


class _Reader(html.parser.HTMLParser):
    def __init__(self, url, all_=False):
        super().__init__(convert_charrefs=True)
        self.url, self.drop = url, _NEVER | (set() if all_ else _ROUND)
        self.title, self.date, self.blocks, self.links = "", "", [], []
        self.skip, self.text, self.linked, self.link, self.begins, self.head = [], [], 0, None, "", False

    def handle_starttag(self, tag, attrs):
        attrs = {k: v or "" for k, v in attrs}
        if tag == "meta":
            name = (attrs.get("property") or attrs.get("name") or attrs.get("itemprop") or "").lower()
            if re.search(r"modified|updated|published|^date$|dc\.date", name) and (day := re.match(r"\d{4}-\d\d-\d\d", attrs.get("content", ""))):
                self.date = max(self.date, day[0])
        if tag == "time" and not self.skip and (day := re.match(r"\d{4}-\d\d-\d\d", attrs.get("datetime", ""))) and not self.date:
            self.date = day[0]
        if tag in _VOID and tag not in _BLOCK:
            return
        if self.skip and (self.skip[-1] == "p" and tag in _BLOCK - _VOID or self.skip[-1] == tag == "li"):
            self.skip.pop()  # those two are often left open
        if self.skip or tag in self.drop or "hidden" in attrs or attrs.get("aria-hidden") == "true" or re.search(r"display:\s*none|visibility:\s*hidden", attrs.get("style", "")):
            if tag not in _VOID:
                self.skip.append(tag)
            return
        if tag == "title":
            self.head = True
        if tag in _BLOCK:
            self._end()
            self.begins = "## " if re.fullmatch(r"h[1-4]", tag) else "- " if tag == "li" else ""
        if tag in ("td", "th") and self.text:
            self.text.append(" | ")
        if tag == "a":
            self.link = [attrs.get("href", ""), ""]

    def handle_endtag(self, tag):
        if self.skip and tag not in self.skip and set(self.skip) <= {"p", "li"}:
            self.skip.clear()  # its list or its part of the page ends, and so does what was hidden in it
        if self.skip:
            if tag in self.skip:
                while self.skip.pop() != tag:
                    pass
            return
        if tag == "title":
            self.head = False
        if tag == "a" and self.link:
            address, words = self.link[0], " ".join(self.link[1].split())
            self.link = None
            if len(words) > 3 and not address.startswith(("#", "javascript", "mailto", "tel")):
                try:
                    self.links.append((words[:90], urllib.parse.urljoin(self.url, address).split("#")[0]))
                except ValueError:
                    pass
        if tag in _BLOCK:
            self._end()

    def handle_data(self, data):
        if self.head:
            self.title += data
        elif not self.skip:
            self.text.append(data)
            if self.link:
                self.link[1] += data
                self.linked += len(data.strip())

    def _end(self):
        text = " ".join("".join(self.text).split()).strip(" |")
        if text and (self.begins == "## " or self.linked / len(text) < 0.6):  # a line that is only links is a menu
            self.blocks.append(self.begins + text)
        self.text, self.linked, self.begins = [], 0, ""


def _today():
    return time.strftime("%Y-%m-%d")


def _read(url, said, body):
    if "pdf" in said or body[:5] == b"%PDF-":
        # A stranger's file goes to a program that sees nothing but itself
        box = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv", "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]
        try:
            text = subprocess.run([*box, "/usr/bin/pdftotext", "-l", "30", "-", "-"], input=body, capture_output=True, timeout=20).stdout.decode("utf-8", "replace")
        except (OSError, subprocess.TimeoutExpired) as problem:
            raise No("I can't read that file.") from problem
        blocks = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text) if p.strip()]
        return Page(url, blocks[0][:120] if blocks else "", "\n".join(blocks))
    if said and "html" not in said and "text" not in said:
        raise No("That is no page to read.")
    text = _letters(body, said)
    for all_ in (False, True):  # where a menu was never closed, all behind it would be gone
        page = _Reader(url, all_)
        page.feed(text)
        page.close()
        page._end()
        if len("".join(page.blocks)) > 500:
            break
    for day in re.findall(r'"date(?:Modified|Published)"\s*:\s*"(\d{4}-\d\d-\d\d)', text):
        page.date = max(page.date, day)
    clean = "\n".join(dict.fromkeys(page.blocks))  # what stands there twice is a menu or a notice
    clean = "".join(c for c in clean if c == "\n" or c.isprintable())
    return Page(url, " ".join(page.title.split())[:140], clean, page.date if page.date <= _today() else "", list(dict.fromkeys(l for l in page.links if l[1].startswith("http"))))


def pages(urls, enough=4, most=9):
    """Those that can be read. One that wants no program, or shows its text only with scripts, is missing. A slow one is not waited for when there are `enough`, or two and a moment later, or after `most` seconds."""
    def one(url):
        try:
            page = _read(*_get(url))
            if len(page.text) < 400:
                raise No("There is hardly any text on it.")
            if len(page.text) < 3000 and _GATE.search(f"{page.title}\n{page.text}"):
                raise No("It wants to know first whether I'm a person.")  # and that page would have been read as the answer (seen in the audit of Odysseus)
            return page
        except No as why:
            log(f"WEB can't read {host(url)}: {why}")
        except (ValueError, AssertionError, RecursionError) as problem:
            log(f"WEB can't read {host(url)}: {type(problem).__name__}")
    many, found, until = concurrent.futures.ThreadPoolExecutor(6), {}, time.time() + most
    left = {many.submit(one, url): url for url in urls}
    while left and len(found) < enough and time.time() < until:
        for done in concurrent.futures.wait(left, max(0, until - time.time()), concurrent.futures.FIRST_COMPLETED).done:
            url = left.pop(done)
            if done.exception():  # one odd page must not take the whole answer away
                log(f"WEB can't read {host(url)}: {type(done.exception()).__name__}")
            elif page := done.result():
                found[url] = page
        if len(found) > 1:
            until = min(until, time.time() + 2.5)  # two are in: the others get a moment more
    many.shutdown(wait=False, cancel_futures=True)
    return {url: found[url] for url in urls if url in found}


def about(page, words, most=6000):
    """The parts of a long page that speak of these words, in their order, with the heading above each."""
    if len(page.text) <= most:
        return page.text
    wanted = {w[:6] for w in re.findall(r"\w{4,}", words.lower())}
    blocks, parts, head = page.text.split("\n"), [], ""
    for block in blocks:
        if block.startswith("## "):
            head = block
        if parts and len(parts[-1][1]) < 700 and parts[-1][0] == head:
            parts[-1][1] += "\n" + block[:2500]
        else:
            parts.append([head, block[:2500] if block == head else f"{head}\n{block[:2500]}".strip()])
    scored = []
    for n, (_, text) in enumerate(parts):
        low = text.lower()
        scored.append((sum(w in low for w in wanted) + 0.5 * bool(re.search(r"\d", text)), -n))
    taken, size = set(), 0
    for _, n in sorted(scored, reverse=True):
        n = -n
        if size + len(parts[n][1]) <= most:
            taken.add(n)
            size += len(parts[n][1])
    return "\n".join(parts[n][1] for n in sorted(taken))
