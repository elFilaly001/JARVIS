"""A big site with the real model: does he get the texts and the design done, although you talk to him all the time?

    .venv/bin/python test/big.py            a library with nine pages; a question every 20 seconds meanwhile (about 10 minutes, needs the model)
    .venv/bin/python test/big.py quiet      without the questions
    .venv/bin/python test/big.py quiet /admin   then also the data, the frame and that page: which ready parts does he take by himself? (about 25 minutes)

It counts rounds, answers that were cut off, and how long you wait for an answer. Nothing comes into Documents, no picture is looked up.
"""
import os
import re
import shutil
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from brain import llm  # noqa: E402
from workshop import build, repairs, site  # noqa: E402

PAGES = (("/", "Search the books and see which are free today", "everyone"), ("/books/[id]", "One book: what it is about, when it is back, reserve it", "everyone"), ("/loans", "What I borrowed and until when, and make it longer", "account"),
         ("/desk", "The staff lends a book, takes one back, and sees who waits for it", "account"), ("/admin", "Add, change and remove books and shelves", "admin"), ("/admin/members", "Add, block and change members", "admin"), ("/admin/numbers", "Loans by day, the most read books, late books", "admin"),
         ("/login", "Log in", "everyone"), ("/register", "Make an account", "everyone"))
ASKED = {"name": "trial-library", "kind": "tool", "business": "A public library where members reserve books and the staff lends them at the desk", "mock": True, "login": True, "pages": [{"path": p, "does": d, "who": w} for p, d, w in PAGES],
         "things": [{"table": "books", "fields": ["title", "author", "shelf", "is_free"]}, {"table": "loans", "fields": ["book_id", "account_id", "since", "until", "back_at"]}, {"table": "reservations", "fields": ["book_id", "account_id", "made_at"]}, {"table": "members", "fields": ["name", "email", "is_blocked"]}],
         "rules": [{"say": "A book is lent to one member at a time", "table": "loans", "once": ["book_id", "back_at"]}], "parts": [], "languages": ["en", "fr", "ar"], "ask": [], "say": "x"}


def main():
    home, over, waits, trace = tempfile.mkdtemp(prefix="jarvis-big-"), threading.Event(), [], []
    build.JOBS, site.USED, repairs.FILE = f"{home}/jobs", f"{home}/used.json", f"{home}/repairs.json"
    site.pictures = lambda folder, tell: []

    def talk():
        while not over.wait(20):
            began = time.time()
            with build.paused(), llm.he_first():
                "".join(llm.words([{"role": "user", "content": "Say in one short sentence what a library is for."}], 60))
            waits.append(time.time() - began)
    him = build.Site("trial-library", "a site for a library", "site")
    him.plan(ASKED)
    him.open()
    him.trace = lambda what: (trace.append(what), print(f"{time.strftime('%H:%M:%S')} {what[:150]}", flush=True))
    if "quiet" not in sys.argv:
        threading.Thread(target=talk, daemon=True).start()
    try:
        page = next((a for a in sys.argv[1:] if a.startswith("/")), "")
        for name in ("set_up", "brief", "design", *(("data", "frame", "page") if page else ())):
            began = time.time()
            try:
                why = getattr(him, f"_{name}")({"do": name, "path": page})
            except build.Refused as no:
                why = str(no)
            print(f"== {name}: {'WELL' if not why else 'NOT: ' + why[:300]} in {time.time() - began:.0f} s", flush=True)
            if why:
                break
        over.set()
        cut, back = sum("[length]" in t for t in trace), sum(t.startswith("BACK") for t in trace)
        print(f"cut off {cut} times, sent back {back} times; {len(waits)} questions meanwhile, answered in {sum(waits) / max(1, len(waits)):.1f} s, the longest {max(waits, default=0):.1f} s")
        if os.path.exists(f"{him.folder}/design.md"):
            print("pages designed:", len(re.findall(r"^## /", open(f"{him.folder}/design.md", encoding="utf-8").read(), re.M)), "of", len(PAGES))
            print("the design names:", ", ".join(k for k in site.KIT if re.search(rf"`<?{k}\\b|<{k.replace('-', '')}\\b", open(f"{him.folder}/design.md", encoding="utf-8").read(), re.I)))
        for base, _, names in os.walk(him.folder):
            for n in names if "node_modules" not in base and "/components/site" not in base else ():
                took = re.findall(r"components/site/([\w-]+)'", open(os.path.join(base, n), encoding="utf-8").read()) if n.endswith(".tsx") else ()
                if took := [t for t in took if t in site.KIT]:
                    print(os.path.relpath(os.path.join(base, n), him.folder), "takes", ", ".join(took))
        print("header takes", re.findall(r"components/site/([\w-]+)'", open(f"{him.folder}/components/site/header.tsx", encoding="utf-8").read()))
        if os.path.exists(repairs.FILE):
            print("he remembers:", open(repairs.FILE, encoding="utf-8").read()[:900])
    finally:
        over.set()
        shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    main()
