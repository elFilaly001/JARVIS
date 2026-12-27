"""Pi repairs small bugs in a copy.   python3 test/repair.py [slots|prices|mails] [--times 3] [--skills typescript] [--show]

A repair counts when the project's own tests, the compiler and MORE tests that Pi never saw all pass. The project itself must stay as it was.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from workshop.job import Job, _digest
from workshop.work import check, work

CHECKS = [["node", "--test"], ["tsc", "--noEmit"]]
ORDER = "`node --test` fails in this project. Find the cause in src/ and repair it there. Don't change the tests. When `node --test` and `tsc --noEmit` both pass, say in one sentence what was wrong."


def once(name, skills, show):
    project = os.path.join(HERE, "bugs", name)
    job = Job(project)
    try:
        job.packages()
        if not check(job, CHECKS):
            raise SystemExit(f"{name} has no bug to repair")
        tests = [rel for rel in job.before if rel.startswith("test/")]
        done = work(job, skills[0] if skills else "", ORDER, CHECKS, keep=[*tests, "package.json", "tsconfig.json"], skills=skills, tell=(lambda what: print("   ", what.replace("\n", " ")[:150])) if show else lambda what: None)
        changes = job.changes()
        shutil.copyfile(os.path.join(HERE, "bugs", "hidden", f"{name}.test.ts"), os.path.join(job.folder, "test", "hidden.test.ts"))
        hidden = not check(job, CHECKS) if done.well else False
        assert all(_digest(os.path.join(project, rel)) == digest for rel, digest in job.before.items()), "the project itself was changed"
        print(f"{name:8} {'repaired' if done.well else 'NOT repaired'}, unseen tests {'pass' if hidden else 'FAIL'}, {done.rounds} round(s), {done.seconds:.0f} s, {len(done.tools)} steps, changed: {', '.join(changes)} {'' if done.well else done.why[-300:]}", flush=True)
        if show:
            print(done.said, *[f"\n--- {rel}\n{job.difference(rel)}" for rel in changes], sep="\n")
        return done.well and hidden
    finally:
        job.close()


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("names", nargs="*", default=["slots", "prices", "mails"])
    a.add_argument("--times", type=int, default=1)
    a.add_argument("--skills", default="")
    a.add_argument("--show", action="store_true")
    a = a.parse_args()
    results = [once(name, [s for s in a.skills.split(",") if s], a.show) for _ in range(a.times) for name in a.names]
    print(f"{sum(results)} of {len(results)} repaired for real")
