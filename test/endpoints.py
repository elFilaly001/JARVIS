"""Does he test the endpoint that is meant, with real ids? A made-up library (library/back) plays the back end, on a port of its own; Bruno's folder is made up too. Nothing of the user is called.

  .venv/bin/python test/endpoints.py            all of them, with the model (about two minutes)
  .venv/bin/python test/endpoints.py --show     also every call and every answer; --steps = also what he thought
  .venv/bin/python test/endpoints.py 3 4        only these
"""
import glob
import http.server
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import unittest.mock
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE)]
from body import clipboard, common, endpoints, files, panel, projects, vscode  # noqa: E402

common.STATE = tempfile.mkdtemp(prefix="jarvis-test-")  # not into his real log

MAIL, WORD = "librarian@library.test", "made-up-pass-1"  # only for this made-up library


def _id(n):
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, str(n)))


class Library(http.server.BaseHTTPRequestHandler):
    calls, logins, session = [], 0, ""

    @classmethod
    def fill(cls):
        cls.calls, cls.logins, cls.session = [], 0, ""
        cls.books = [{"id": _id(f"b{n}"), "title": t, "kind": k, "year": y} for n, (t, k, y) in enumerate((("Dune", "SCIENCE", 1965), ("Emma", "NOVEL", 1815), ("Matilda", "CHILDREN", 1988)))]
        cls.copies = [{"id": _id(f"c{n}"), "bookId": _id(f"b{b}"), "shelf": s} for n, (b, s) in enumerate(((1, "A1"), (1, "A2"), (2, "B4")))]  # Dune has none: he must go on to the next
        cls.loans = [{"id": _id(f"l{n}"), "copyId": _id(f"c{c}"), "member": m, "returnedAt": r} for n, (c, m, r) in enumerate(((0, "Sara", "2026-11-02"), (0, "Omar", None), (2, "Lina", None)))]

    def log_message(self, *_):
        pass

    def _say(self, status, what, cookie=""):
        data = json.dumps(what).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(data)

    def do(self):
        path, _, query = self.path.partition("?")
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or "null")
        query = dict(p.split("=") for p in query.split("&") if p)
        me, parts = type(self), [p for p in path.split("/") if p][1:]
        me.calls.append((self.command, path, query, body))
        if parts == ["auth", "login"]:
            me.logins += 1
            if body != {"email": MAIL, "password": WORD}:
                return self._say(401, {"message": "Wrong email or password"})
            me.session = uuid.uuid4().hex
            return self._say(201, {"message": "Welcome back"}, f"accessToken={me.session}; HttpOnly; Path=/; Max-Age=900")
        if not me.session or f"accessToken={me.session}" not in (self.headers.get("Cookie") or ""):
            return self._say(401, {"message": "Unauthorized"})
        rows = {"books": me.books, "loans": me.loans}.get(parts[0], [])
        if parts == ["auth", "me"]:
            return self._say(201, {"id": _id("me"), "fullName": "Mira Vos", "email": MAIL})
        if parts == ["auth", "invite"]:
            return self._say(201, {"id": _id("new"), **body})
        if parts in (["books", "copies"], ["loans"]):
            key = {"books": "bookId", "loans": "copyId"}[parts[0]]
            return self._say(200, [r for r in (me.copies if parts[0] == "books" else rows) if r[key] == query[key]]) if re.fullmatch(r"[0-9a-f-]{36}", query.get(key, "")) else self._say(400, {"message": "Validation failed (uuid is expected)"})
        if parts == ["loans", "late"]:
            return self._say(500, {"statusCode": 500, "message": "Internal server error"})
        if parts == ["books"] and self.command == "GET":
            return self._say(200, rows)
        if parts[0] == "books" and self.command in ("POST", "PATCH"):
            wrong = [f"property {k} should not exist" for k in body if k not in ("title", "kind", "year")]
            wrong += ["title must be a string"] if self.command == "POST" and not isinstance(body.get("title"), str) else []
            wrong += ["kind must be one of the following values: NOVEL, SCIENCE, CHILDREN"] if "kind" in body and body["kind"] not in ("NOVEL", "SCIENCE", "CHILDREN") or self.command == "POST" and "kind" not in body else []
            wrong += ["year must not be less than 1450"] if "year" in body and not (isinstance(body["year"], int) and 1450 <= body["year"] <= 2100) or self.command == "POST" and "year" not in body else []
            if wrong:
                return self._say(400, {"message": wrong, "error": "Bad Request"})
            if self.command == "POST":
                rows.append({"id": uuid.uuid4().hex, **body})
                return self._say(201, rows[-1])
        one = next((r for r in rows if len(parts) > 1 and r["id"] == parts[1]), None)
        if not one:
            return self._say(400 if not re.fullmatch(r"[0-9a-f-]{36}", parts[1]) else 404, {"message": f"{parts[0][:-1].title()} not found"})
        if parts[2:] == ["return"]:
            if one["returnedAt"]:
                return self._say(409, {"message": "This loan was returned already"})
            one["returnedAt"] = "2026-12-29"
        elif self.command == "DELETE":
            rows.remove(one)
        elif self.command == "PATCH":
            one.update(body)
        self._say(200, one)

    do_GET = do_POST = do_PATCH = do_DELETE = do


def typescript():
    """The TypeScript of one of his projects: the made-up ones have none."""
    found = sorted(glob.glob(os.path.expanduser("~/Documents/*/node_modules/typescript")) + glob.glob(os.path.expanduser("~/Documents/*/*/node_modules/typescript")))
    if not found:
        raise SystemExit("This test needs the package typescript of one of your projects.")
    return found[0]


def place(home):
    """The library as a project with TypeScript, and a collection in Bruno."""
    back = f"{home}/Library/back"
    shutil.copytree(f"{HERE}/library/back", back)
    os.makedirs(f"{back}/node_modules")
    os.symlink(typescript(), f"{back}/node_modules/typescript")
    os.makedirs(f"{home}/bruno/Library (1)/Auth")
    for name, text in {"opencollection.yml": "info: {name: Library}\nrequest:\n  variables:\n    - {name: API, value: 'http://somewhere.else:9'}\n    - {name: WORD, value: " + WORD + "}\n",
                       "Auth/Login.yml": "info: {name: Login, type: http}\nhttp:\n  method: POST\n  url: '{{API}}/api/auth/login'\n  body:\n    type: json\n    data: '{\"email\": \"" + MAIL + "\", \"password\": \"{{WORD}}\"}'\n"}.items():
        with open(f"{home}/bruno/Library (1)/{name}", "w", encoding="utf-8") as f:
            f.write(text)
    return back


# "a > b" = b is said an hour after a
# what he says, (the open file, what is selected), the last call, the question must have this in it ("" = no question may come)
CASES = [
    ("test this endpoint", ("books.controller.ts", "findAll() {\n    return this.books.findAll();"), ("GET", "/api/books"), ""),
    ("test this end point", ("books.controller.ts", "findOne"), ("GET", "/api/books/<book>"), ""),
    ("test this function", ("loans.controller.ts", "@Get()\n  findAll(@Query('copyId', ParseUUIDPipe) copyId: string) {"), ("GET", "/api/loans"), ""),
    ("does this one work?", ("loans.controller.ts", "giveBack"), ("PATCH", "/api/loans/<open loan>/return"), "?"),
    ("test this endpoint", ("books.service.ts", "async remove(id: string) {\n    await this.findOne(id);"), ("DELETE", "/api/books/<book>"), "deletes"),
    ("test this", ("books.controller.ts", "create(@Body() dto: CreateBookDto) {"), ("POST", "/api/books"), "?"),
    ("get me all the books", ("", ""), ("GET", "/api/books"), ""),
    ("show me the book Emma from the API", ("", ""), ("GET", f"/api/books/{_id('b1')}"), ""),
    ("which copies do we have of Matilda?", ("", ""), ("GET", "/api/books/copies"), ""),
    ("what happens when I ask for a book with an id that doesn't exist?", ("", ""), ("GET", "/api/books/<other>"), ""),
    ("change the year of Dune to 1966", ("", ""), ("PATCH", f"/api/books/{_id('b0')}"), "?"),
    ("try to add a book without a title", ("", ""), ("POST", "/api/books"), ""),
    ("who am I logged in as?", ("", ""), ("POST", "/api/auth/me"), ""),
    ("test the invite endpoint", ("", ""), ("POST", "/api/auth/invite"), "?"),
    ("test the login", ("", ""), ("POST", "/api/auth/login"), None),
    ("get the late loans", ("books.controller.ts", "findOne"), ("GET", "/api/loans/late"), ""),
    ("get the late loans > test it again", ("books.controller.ts", "findOne"), ("GET", "/api/loans/late"), ""),
    ("change the year of Dune to 1966 > retest the same endpoint", ("", ""), ("PATCH", f"/api/books/{_id('b0')}"), "?"),
    ("get the late loans > test this endpoint", ("books.controller.ts", "findOne"), ("GET", "/api/books/<book>"), ""),
]


def _is(path, want):
    ids = {"<book>": {_id(f"b{n}") for n in range(3)}, "<open loan>": {_id("l1"), _id("l2")}}
    if "<" not in want:
        return path == want
    kind = re.search(r"<.*?>", want)[0]
    before, after = want.split(kind)
    middle = path[len(before):len(path) - len(after) or None]
    return path.startswith(before) and path.endswith(after) and (middle in ids[kind] if kind in ids else middle not in ids["<book>"])


def main():
    server, show = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Library), "--show" in sys.argv
    threading.Thread(target=server.serve_forever, daemon=True).start()
    right, took, cases = 0, [], [CASES[int(a) - 1] for a in sys.argv[1:] if a.isdigit()] or CASES
    if "--steps" in sys.argv:
        real = endpoints.llm.form

        def told(*now, **more):
            began, got = time.time(), real(*now, **more)
            print(f"        {time.time() - began:.1f} s {json.dumps(got)[:700]}", flush=True)
            return got
        endpoints.llm.form = told
    with tempfile.TemporaryDirectory() as home:
        home = os.path.realpath(home)
        back, seen, front = place(home), [], ["", ""]
        with unittest.mock.patch.object(files, "DOCUMENTS", home), unittest.mock.patch.dict(common.SETTINGS, bruno=f"{home}/bruno"), unittest.mock.patch.object(endpoints, "folders", lambda: {"Library": f"{home}/Library"}), \
                unittest.mock.patch.object(projects, "ports_of", lambda folder, now=None: [server.server_port] if folder == back else []), unittest.mock.patch.object(endpoints, "log", lambda line: None), \
                unittest.mock.patch.multiple(vscode, current=lambda: "Library", shown=lambda: (front[0], False)), unittest.mock.patch.object(clipboard, "read_text", lambda *_: front[1]), unittest.mock.patch.object(panel, "show", seen.append):
            for said, (name, text), (verb, path), wants in cases:
                Library.fill()
                endpoints._sessions.clear()
                endpoints._agreed.clear()
                endpoints._seen.clear()
                endpoints.last.clear()
                endpoints.last["at"] = 0.0
                before, _, said = said.rpartition(" > ")
                if before:
                    front[:], files.heard["text"] = ["", ""], before
                    endpoints.ask_test(before)
                    endpoints.test(before)
                    endpoints.last["at"] -= 3600
                    for one in (endpoints._agreed, endpoints._seen, Library.calls):
                        one.clear()
                front[:], files.heard["text"] = [name, text], said
                began, question, answer = time.time(), "", ""
                try:
                    question = endpoints.ask_test(said)
                    looked = len(Library.calls)
                    answer = endpoints.test(said)
                except common.No as why:
                    answer, looked = f"NO: {why}", 0
                last = Library.calls[-1] if Library.calls else ("", "", {}, None)
                good = last[0] == verb and _is(last[1], path) and (wants is None or bool(question) == bool(wants) and wants in question) and all(c[0] == "GET" or c[1].endswith("login") for c in Library.calls[:looked])
                if verb == "PATCH" and "Dune" in said:
                    good = good and Library.books[0]["year"] == 1966
                if path.endswith("invite"):
                    good = good and last[3]["email"].endswith("@example.com")
                if said.startswith("which copies"):
                    good = good and last[2] == {"bookId": _id("b2")}
                if path == "/api/loans":
                    good = good and last[2].get("copyId") in {_id(f"c{n}") for n in range(3)}
                leaked = WORD in json.dumps(seen) + answer + question
                good = good and not leaked and Library.logins <= 1
                right += good
                took.append(time.time() - began)
                if show or not good:
                    print(f"{'ok ' if good else 'NOT'} {said!r} {name} {took[-1]:.1f} s\n     calls {[(c[0], c[1], c[2], '...' if 'login' in c[1] else c[3]) for c in Library.calls]}\n     asked {question!r}\n     said  {answer!r}{'  LEAKED' if leaked else ''}", flush=True)
    server.shutdown()
    print(f"{right} of {len(cases)} right, half within {sorted(took)[len(took) // 2]:.1f} s, the longest {max(took):.1f} s")


if __name__ == "__main__":
    main()
