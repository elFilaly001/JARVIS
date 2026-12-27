"""Does a skill help? The same small job with and without it.   python3 test/skills.py nextjs react tailwind typescript --times 3

`--answers` only tries the checks: they must refuse the untouched project and accept the right answer in test/skills/<name>/answer.
Every job is one step of Pi, without a second round, so that the skill is measured and not the repairs.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from workshop.cage import SETTINGS
from workshop.job import Job
from workshop.work import check, work

SKILL = {"steps": "react"}  # a job whose skill has another name
END = "\nWhen you are done, `tsc --noEmit` and `next build` must pass. Then say \"done\" in one sentence."


def judge(job, name):
    """What is wrong with the result, "" when nothing is."""
    job.place("hidden/check.mjs", os.path.join(HERE, "skills", name, "check.mjs"))
    for tool in ("site.mjs", "browser.mjs"):
        job.place(f"hidden/{tool}", os.path.join(HERE, "skills", tool))
    return check(job, [["tsc", "--noEmit"], *([["next", "build"]] if name != "typescript" else []), ["node", "hidden/check.mjs"]], browser=name in ("react", "steps"))


def once(name, skill, answer=False):
    job = Job(os.path.join(HERE, "garage"))
    try:
        job.packages()
        if answer:
            refused = judge(job, name)
            shutil.copytree(os.path.join(HERE, "skills", name, "answer"), job.folder, dirs_exist_ok=True)
            wrong = judge(job, name)
            print(f"{name:11} untouched: {'refused' if refused else 'ACCEPTED?!'}; right answer: {'accepted' if not wrong else 'REFUSED ' + wrong[-1500:]}", flush=True)
            return bool(refused) and not wrong
        order = open(os.path.join(HERE, "skills", name, "order.txt"), encoding="utf-8").read() + END
        done = work(job, SKILL.get(name, name) if skill else "", order, [], skills=[SKILL.get(name, name)] if skill else [], rounds=1)
        wrong = judge(job, name)
        used = sum(a.startswith("docs ") or " docs " in a for t, a in done.tools if t == "bash")
        os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
        with open(os.path.join(HERE, "results", f"skills-{SETTINGS['model'].split('-')[-1]}.log"), "a", encoding="utf-8") as f:
            f.write(f"\n===== {name} {'with' if skill else 'without'}\n{done.seconds:.0f} s, stopped: {done.why or 'no'}\nHe said: {done.said[:600]}\n{wrong}\n" + "\n".join(f"{t} {a[:200]}" for t, a in done.tools) + "".join(f"\n--- {r}\n{job.difference(r)[:4000]}" for r in job.changes() if r.endswith((".ts", ".tsx", ".css"))))
        short = next((l for l in wrong.splitlines() if "Error" in l or "error" in l), wrong[-200:]).strip()[:220]
        print(f"{name:11} {'with   ' if skill else 'without'} {'right' if not wrong else 'wrong'}  {done.seconds:4.0f} s, {len(done.tools):2} steps, docs asked {used}x  {done.why[:80]} {short}", flush=True)
        return not wrong
    finally:
        job.close()


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("names", nargs="*", default=["nextjs", "react", "steps", "tailwind", "typescript"])
    a.add_argument("--times", type=int, default=1)
    a.add_argument("--answers", action="store_true")
    a = a.parse_args()
    if a.answers:
        sys.exit(not all([once(name, False, True) for name in a.names]))
    count = {(n, s): 0 for n in a.names for s in (False, True)}
    for _ in range(a.times):
        for key in count:
            count[key] += once(*key)
    for name in a.names:
        print(f"{name:11} without the skill {count[name, False]} of {a.times}, with it {count[name, True]} of {a.times}")
