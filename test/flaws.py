"""How many real flaws does he find, and how many does he make up? A small gym app without a known flaw (flaws/), and the same with the ones planted here.

  .venv/bin/python test/flaws.py planted        needs the model, about a minute and a half
  .venv/bin/python test/flaws.py clean          the same app untouched: everything he finds here is made up, or a flaw of mine
  --all = also every check, and what the second look threw away; a word like "bookings" = only the parts with that name
"""
import os
import shutil
import sys
import tempfile
import time
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
from body import common, endpoints, files, flaws  # noqa: E402
from endpoints import typescript  # noqa: E402  (test/endpoints.py)

common.STATE = tempfile.mkdtemp(prefix="jarvis-test-")  # not into his real log

B, C, A = "back/src/bookings/bookings", "back/src/classes/classes", "back/src/auth/auth"
# (what is wrong, file, the right text, the wrong one, a word the finding may stand at when it isn't that line)
PLANTED = [
    ("the last page is lost", f"{C}.service.ts", "Math.ceil(total / PER_PAGE)", "Math.floor(total / PER_PAGE)", ""),
    ("page 1 skips the first twenty", f"{C}.service.ts", "skip: (page - 1) * PER_PAGE", "skip: page * PER_PAGE", ""),
    ("anybody cancels the booking of another", f"{B}.service.ts", "findFirst({ where: { id, memberId }, include", "findFirst({ where: { id }, include", "deleteMany"),
    ("a full class takes one more", f"{B}.service.ts", "_count.bookings >= gymClass.places", "_count.bookings > gymClass.places", ""),
    ("the credit isn't awaited", f"{B}.service.ts", "        await tx.member.update({ where: { id: memberId }", "        tx.member.update({ where: { id: memberId }", ""),
    ("credits below zero", f"{B}.service.ts", "where: { id: memberId, credits: { gt: 0 } }", "where: { id: memberId }", "paid.count"),
    ("bookings without a login", f"{B}.controller.ts", "@UseGuards(AuthGuard)\n@Controller('bookings')", "@Controller('bookings')", "@Get()"),
    ("the login accepts a wrong password", f"{A}.service.ts", "(await argon2.verify(member.passwordHash, password))", "argon2.verify(member.passwordHash, password)", "if (!right)"),
    ("the password hash goes out", f"{A}.service.ts", "name: member.name }", "member }", ""),
    ("the front end sends another name", "front/lib/api.ts", "await api.post('/bookings', { classId })", "await api.post('/bookings', { id: classId })", ""),
    ("an endpoint that isn't there", "front/lib/api.ts", "api.delete<{ refund: boolean }>(`/bookings/${bookingId}`)", "api.delete<{ refund: boolean }>(`/booking/${bookingId}`)", ""),
    ("an older page overwrites the newer", "front/app/classes/class-list.tsx", "        if (!current) return // he went on to another page in the meantime\n", "", "getClasses(page)"),
    ("the button stays dead after an error", "front/app/book/book-button.tsx", "    } catch (error) {\n      setState('ready')\n", "    } catch (error) {\n", "setState('sending')"),
    ("Next never goes on to the last page", "front/app/classes/class-list.tsx", "disabled={page >= pages}", "disabled={page >= pages - 1}", ""),
]


def main():
    kind, shown = "clean" if "clean" in sys.argv else "planted", "--all" in sys.argv
    with tempfile.TemporaryDirectory() as home:
        home = os.path.realpath(home)
        gym = f"{home}/Gym"
        shutil.copytree(f"{HERE}/flaws", gym)
        os.makedirs(f"{gym}/back/node_modules")
        os.symlink(typescript(), f"{gym}/back/node_modules/typescript")
        at = []
        for what, name, good, bad, near in PLANTED if kind == "planted" else ():
            with open(f"{gym}/{name}", encoding="utf-8") as f:
                text = f.read()
            assert text.count(good) == 1, what
            with open(f"{gym}/{name}", "w", encoding="utf-8") as f:
                f.write(text.replace(good, bad))
        for what, name, good, bad, near in PLANTED if kind == "planted" else ():
            with open(f"{gym}/{name}", encoding="utf-8") as f:
                rows = f.read().split("\n")
            words = [w for w in (max(bad.split("\n"), key=len).strip(), near) if w]
            at.append((what, name, [n for n, r in enumerate(rows, 1) if any(w in r for w in words)]))
        real, took = flaws.llm.form, [0]

        def told(messages, schema, *more):
            t = time.time()
            got = real(messages, schema, *more)
            if schema is flaws._LOOK:
                took[0] += time.time() - t
                print(f"  {time.time() - t:.1f} s {messages[1]['content'].rsplit('LOOK NOW ONLY AT ')[-1][:70]}: " + "; ".join(f"{c['part']} [{c['case'][:70]}] {'WRONG ' + c.get('what', '') if c['wrong'] else 'fine'}" for c in got["checks"]), flush=True)
            if schema is flaws._PROOF and not got["real"]:
                claim = messages[1]["content"].split("THE CLAIM\n")[1]
                print(f"  thrown away: {claim[:260]!r}\n      because {got['walk'][:400]!r} comes out {got['comes_out']!r}", flush=True)
            return got
        with unittest.mock.patch.object(files, "DOCUMENTS", home), unittest.mock.patch.object(flaws, "STATE", home), unittest.mock.patch.object(flaws.llm, "form", told if shown else real):
            every = flaws._code(f"{gym}/back") + flaws._code(f"{gym}/front")
            routes = endpoints.routes_of(f"{gym}/back")
            began, rows = time.time(), []
            heaps = flaws.parts_of(gym, every)
            only = [a for a in sys.argv[1:] if a not in ("clean", "planted") and a[0] != "-"]
            heaps = [h for h in heaps if not only or any(o in p for o in only for p in h[1])]
            at = [a for a in at if not only or any(p.endswith(a[1]) for h in heaps for p in h[1])]
            for _, inside in heaps:
                rows += flaws.look(gym, inside, every, routes)
        hit = set()
        for f in rows:
            mine = [what for what, name, lines in at if name == f["place"] and any(abs(n - f["line"]) < 3 for n in lines)]
            hit |= set(mine[:1]) if len(mine) < 2 else {min(mine, key=lambda w: min(abs(n - f["line"]) for x, name, lines in at if x == w for n in lines))}
            print(f"{'found ' if mine else 'EXTRA '} {'serious' if f['serious'] else 'small'} {f['place']}:{f['line']} {f['what']}\n         {f['happens']}")
        for what, *_ in at:
            if what not in hit:
                print("MISSED ", what)
        print(f"{kind}: {len(hit)} of {len(at)} found, {len([f for f in rows if not any(name == f['place'] and any(abs(n - f['line']) < 3 for n in lines) for _, name, lines in at)])} extra, {len(heaps)} parts, {time.time() - began:.0f} s")


if __name__ == "__main__":
    main()
