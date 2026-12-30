"""One piece of work for Pi, checked by Jarvis: never by what Pi says about it.

    done = work(job, "coder", "Repair ...", [["node", "--test"]], keep=["test/slots.test.ts"])

After every step the files in `keep` are put back (nobody may change the test he is judged by) and the checks run in a cage of
their own, without the model. What fails goes back to him, `rounds` times at most.
"""
import collections
import hashlib
import os
import shutil
import time

from . import lookup, repairs
from .cage import SETTINGS, Cage
from .job import Refused, files
from .pi import Step

Done = collections.namedtuple("Done", "well why rounds seconds tools said")


def check(job, checks, browser=False):
    """What went wrong, "" when all is well. Built from nothing: what he left in .next was made by him too."""
    shutil.rmtree(os.path.join(job.folder, ".next"), ignore_errors=True)
    with Cage(job.folder, browser=browser, packages=job.has_packages) as cage:
        for line in checks:
            if callable(line):  # a check of Jarvis's own, on the files: gives "" or what is wrong
                if problem := line(job.folder):
                    return problem
                continue
            well, out = cage.run(line, 300)
            if not well:
                failed = out.rfind("failing tests:")  # node lists them at the end: he needs those, not the ones that passed
                return f"$ {' '.join(line)}\n{out[failed:failed + 3000] if failed >= 0 else out[-3000:]}"
    return ""


def looks(folder):
    """What the files hold now, to see whether a step changed anything."""
    seen = hashlib.sha256()
    for rel in sorted(files(folder)):
        if not rel.startswith((".trial", ".next", "data/")) and not rel.endswith(".tsbuildinfo"):
            with open(os.path.join(folder, rel), "rb") as f:
                seen.update(rel.encode() + hashlib.sha256(f.read()).digest())
    return seen.hexdigest()


def put_back(job, keep):
    for rel in keep:
        job.place(rel, os.path.join(job.project, rel))


def work(job, role, order, checks, keep=(), skills=None, tell=lambda what: None, rounds=None, watch=lambda step: None, repair=False):
    """`checks`: lines to run in the cage, or functions of the folder. What held the last time the same error came is shown with it."""
    seconds, tools, said, wrong, was, cuts = 0, [], "", "", looks(job.folder), 0
    number, last, tried, help_, source = 0, rounds or SETTINGS["rounds"], 0, "", ""  # tried: how often HE repaired this same error in vain
    today, before_now = f"Today is {time.strftime('%A %Y-%m-%d')}.\n", repairs.before(role)  # he thinks it is an older year, and tests with dates of then failed
    while number < last:
        number += 1
        with Cage(job.folder, gate=True, packages=job.has_packages, skills=[role] if skills is None and role else skills or []) as cage:
            step = Step(cage, role, tell=tell)
            watch(step)
            told = f"{today}{order() if callable(order) else order}{before_now}"  # a function: every round gets the files as they are then
            result = step.do(told if not wrong else f"{told}\n\nThis was tried already, the files are as that attempt left them. It still fails:\n\n{wrong}{repairs.known(wrong)}{help_}")
        seconds, said = seconds + result.seconds, result.said
        tools, cuts = tools + result.tools, cuts + result.cuts
        if result.why == "you said stop":
            return Done(False, result.why, number, seconds, tools, said)
        before = wrong
        try:
            put_back(job, keep)
            wrong = check(job, checks)
        except (Refused, OSError) as exc:
            wrong = f"{exc}. Put plain files and folders there."
        if not wrong and (repair or not result.well) and looks(job.folder) == was:  # all checks held before, too: that says nothing
            wrong = f"No file was changed{f', and {result.why}' if result.why else ''}. Nothing of the order is done. Open the file it is about, and write the change."
        if wrong:
            tell(f"BACK (round {number}): {' '.join(wrong.split())[:400]}")
        if before and repairs.key(before) != repairs.key(wrong):  # that error is gone: worth remembering how
            repairs.keep(before, said, role, source if help_ else "")
        if not wrong and cuts:  # his own way of dividing it is worth remembering
            repairs.keep("Problem: an answer was cut off because it was too long, and nothing of it was kept", f"I divided the work: {'; '.join(f'{t} {w}'[:80] for t, w in result.tools if t in ('write', 'edit'))[:400]}", role)
        if not wrong:  # without checks there is only what happened to him
            return Done(bool(checks) or result.well, "" if checks else result.why, number, seconds, tools, said)
        same = before and repairs.key(before) == repairs.key(wrong)
        tried, help_ = tried + 1 if same else int(repair and not before), help_ if same else ""
        if tried == 2 and not source:  # looked up once in a job, and then he gets one more round for it
            help_, source = lookup.hint(wrong, job.folder)
            if help_:
                tell(f"LOOKED UP: {source}")
                last = max(last, number + 1)
    return Done(False, result.why or wrong, number, seconds, tools, said)
