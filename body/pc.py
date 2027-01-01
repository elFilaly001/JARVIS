"""The computer itself: how it does, what fills the disk, locking, sleep and power, the trash. Power has only the three fixed lines of _POWER."""
import collections
import glob
import os
import re
import shutil
import threading
import time

from . import updates
from . import files
from .common import HOME, No, asks, busy, does, later, listed, log, read, run, size

_POWER, _CALLED = {"sleep": "suspend", "restart": "reboot", "shutdown": "poweroff"}, {"sleep": "go to sleep", "restart": "restart", "shutdown": "shut down"}
_NAMES = {"code": "VS Code", "claude-desktop": "Claude", "llama-server": "my own model", "ollama": "Ollama", "steamwebhelper": "Steam", "cosmic-comp": "the desktop", "chrome": "Chrome", "node": "Node", "java": "Java"}


@does("pc.lock")
def lock(_=""):
    session = run("loginctl", "show-user", str(os.getuid()), "-p", "Display", "--value")[1]
    if not session.isalnum() or not run("loginctl", "lock-session", session)[0]:
        raise No("I couldn't lock the screen, sir.")
    return ""


def _power(what):
    if updates.running():
        raise No("An update is still running, sir. Stopping now could break the system.")


def _question(what, says):
    def ask(_=""):
        _power(what)
        return f"{says}{f' I am still {listed(busy.values())}, and that stops.' if busy else ''} Shall I, sir?"
    return ask


def _switch(what):
    def go(_=""):
        _power(what)

        def later_():
            time.sleep(6)  # so that he is heard
            worked, why = run("systemctl", "--no-ask-password", _POWER[what], seconds=30)
            if not worked:
                log(f"POWER {what} refused: {why[:200]}")
                if "timed out" not in why:  # that one is only slow
                    later(f"The computer didn't {_CALLED[what]}, sir.{' Another program holds it back.' if 'inhibit' in why.lower() else ' The reason is in my log.'}")  # he had said "Shutting down, sir."
        threading.Thread(target=later_, daemon=True).start()
        return {"sleep": "Good night, sir.", "restart": "Restarting the computer, sir.", "shutdown": "Shutting down, sir."}[what]
    return go


for _what, _says in (("sleep", "I'll put the computer to sleep now."), ("restart", "I'll restart the computer now. Every app closes, and unsaved work is lost."), ("shutdown", "I'll shut down the computer now. Every app closes, and unsaved work is lost.")):
    asks(f"pc.{_what}")(_question(_what, _says))
    does(f"pc.{_what}")(_switch(_what))


@asks("pc.trash")
def ask_trash(_=""):
    folder = f"{HOME}/.local/share/Trash/files"
    n = len(os.listdir(folder)) if os.path.isdir(folder) else 0
    if not n:
        raise No("The trash is empty already, sir.")
    kb = run("du", "-sk", folder, seconds=30)[1].split()
    return f"The trash holds {n} item{'s' * (n > 1)}{f', {size(int(kb[0]) * 1024)}' if kb and kb[0].isdigit() else ''}. Emptying it can't be undone. Shall I, sir?"


@does("pc.trash")
def trash(_=""):
    if not run("gio", "trash", "--empty", seconds=120)[0]:
        raise No("I couldn't empty the trash, sir.")
    return "The trash is empty, sir."


# ---- how it does ----
def _heat(*chips):
    for name in glob.glob("/sys/class/hwmon/hwmon*/name"):
        if read(name).strip() in chips and (v := read(f"{os.path.dirname(name)}/temp1_input").strip()).isdigit():
            return round(int(v) / 1000)
    return 0


def _name(pid):
    parts = read(f"/proc/{pid}/cmdline").split("\0")
    if not parts[0]:
        return ""
    name = read(f"/proc/{pid}/comm").strip()
    if name.startswith("python"):
        return "I" if any("jarvis" in p.lower() for p in parts) else "Python"
    return _NAMES.get(name.lower(), name)


def _ticks():
    mine = {p.split("/")[2]: sum(map(int, r[11:13])) for p in glob.glob("/proc/[0-9]*/stat") if len(r := read(p).rpartition(")")[2].split()) > 12}
    whole = [int(n) for n in read("/proc/stat").split("\n")[0].split()[1:9]]
    return mine, sum(whole), whole[3] + whole[4]


def _card():
    cards = [[int(read(f"{d}/{f}").strip() or 0) for f in ("mem_info_vram_total", "mem_info_vram_used", "gpu_busy_percent")] for d in glob.glob("/sys/class/drm/card[0-9]*/device") if os.path.exists(f"{d}/mem_info_vram_total")]
    return max(cards, default=[0, 0, 0])


@does("pc.health")
def health(_=""):
    """Only what he asked for: all of it took half a minute to say."""
    asked = files.heard.get("text", "").lower()
    before, all0, idle0 = _ticks()
    time.sleep(0.6)
    after, all1, idle1 = _ticks()
    passed, by = max(1, all1 - all0), collections.Counter()
    for pid, n in after.items():
        if n > before.get(pid, n):
            by[_name(pid)] += n - before[pid]
    by.pop("", None)
    rows = dict(line.split(":", 1) for line in read("/proc/meminfo").splitlines())
    whole, free = (int(rows[k].split()[0]) * 1024 for k in ("MemTotal", "MemAvailable"))
    vram, used, load = _card()
    cpu, gpu, disk = _heat("k10temp", "coretemp"), _heat("amdgpu"), shutil.disk_usage("/")
    top = [(n, round(100 * t / passed)) for n, t in by.most_common(2) if t / passed > 0.04]
    parts = {r"processor|\bc ?p ?u\b|usage": f"the processor is {f'at {cpu} degrees and ' if cpu else ''}{round(100 * (1 - (idle1 - idle0) / passed))} percent busy",
             r"graphic|\bg ?p ?u\b|video (?:card|memory)|\bv\W*ram\b|usage": f"the graphics card is {f'at {gpu} degrees and ' if gpu else ''}{load} percent busy, with {size(used)} of {size(vram)} in use" if vram else "I see no graphics card I can read",
             r"(?<!video )memory|(?<!\bv)(?<!\bv\W)(?<!\bv\W\W)\bram\b": f"{size(whole - free)} of {size(whole)} of memory are used", r"disk|storage|space": f"{size(disk.free)} of the disk are free"}
    said = [text for words, text in parts.items() if re.search(words, asked)]
    if not said:
        said = [f"the processor is at {cpu} degrees" + (f" and the graphics card at {gpu}" if gpu else "")]
        if load > 80 or passed and (idle1 - idle0) / passed < 0.2 or free < whole / 10:
            said.append("it is working hard")
    if top and re.search(r"slow|busy|why|what.s using|who|heavy", asked):
        said.append(f"the busiest is {listed(f'{n} with {p} percent' for n, p in top)}")
    text = listed(said)
    return f"{text[0].upper()}{text[1:]}, sir." + (" The disk is nearly full." if disk.free < disk.total / 10 else "")
