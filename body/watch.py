"""He keeps an eye on the computer and speaks up by himself, once, when something needs you: a full disk, no memory left, a card or processor that is too hot.

It only looks and tells. The same thing is said again after six hours at the earliest.
"""
import shutil
import time

from .common import later, log, read, size
from .pc import _card, _heat

_said = {}


def problems():
    """{what: what to say}"""
    found, disk = {}, shutil.disk_usage("/")
    if disk.free < disk.total * 0.07:
        found["disk"] = f"The disk is nearly full, sir: {size(disk.free)} left. Ask me what takes the space."
    rows = dict(line.split(":", 1) for line in read("/proc/meminfo").splitlines())
    if (free := int(rows["MemAvailable"].split()[0]) * 1024) < 1_200_000_000:
        found["memory"] = f"The memory is nearly full, sir: only {size(free)} left."
    if (cpu := _heat("k10temp", "coretemp") or 0) >= 92:
        found["processor"] = f"The processor is at {cpu} degrees, sir. That's too hot."
    if (gpu := _heat("amdgpu") or 0) >= 95:
        found["card"] = f"The graphics card is at {gpu} degrees, sir. That's too hot."
    return found


def watch(free):
    """In the background. Said only when it is still so a minute later, and never into a game or a call."""
    before = {}
    while True:
        time.sleep(60)
        now = problems() if free() else {}
        for what in now.keys() & before.keys():
            if time.time() - _said.get(what, 0) > 6 * 3600:
                _said[what] = time.time()
                log(f"WARNED {what}")
                later(now[what])
        before = now
