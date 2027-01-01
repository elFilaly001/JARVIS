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
from .common import HOME, No, asks, busy, does, line, later, listed, log, read, run, size, system

_POWER, _CALLED = {"sleep": "suspend", "restart": "reboot", "shutdown": "poweroff"}, {"sleep": "go to sleep", "restart": "restart", "shutdown": "shut down"}
_NAMES = {"code": "VS Code", "claude-desktop": "Claude", "llama-server": "my own model", "ollama": "Ollama", "steamwebhelper": "Steam", "cosmic-comp": "the desktop", "chrome": "Chrome", "node": "Node", "java": "Java"}


@does("pc.lock")
def lock(_=""):
    session = run("loginctl", "show-user", str(os.getuid()), "-p", "Display", "--value")[1]
    if not session.isalnum() or not run("loginctl", "lock-session", session)[0]:
        raise No("I couldn't lock the screen.")
    return ""


def _power(what):
    if updates.running():
        raise No("An update is still running. Stopping now could break the system.")


def _question(what, loses, does_):
    def ask(_=""):
        _power(what)
        return f"{loses}{f'I am still {listed(busy.values())}, that stops too. ' if busy else ''}Should I {does_}?"  # what it costs first, and what he says yes to last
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
                    later(f"The computer didn't {_CALLED[what]}.{' Another program holds it back.' if 'inhibit' in why.lower() else ' The reason is in my log.'}")  # he had said "Shutting down, sir."
        threading.Thread(target=later_, daemon=True).start()
        return line(f"pc_{what}")
    return go


_LOST = "Every app closes, saved or not. "
for _what, _loses, _does in (("sleep", "", "put the computer to sleep"), ("restart", _LOST, "restart the computer"), ("shutdown", _LOST, "shut down the computer")):
    asks(f"pc.{_what}")(_question(_what, _loses, _does))
    does(f"pc.{_what}")(_switch(_what))


@asks("pc.trash")
def ask_trash(_=""):
    folder = f"{HOME}/.local/share/Trash/files"
    n = len(os.listdir(folder)) if os.path.isdir(folder) else 0
    if not n:
        raise No("The trash is empty already.")
    kb = run("du", "-sk", folder, seconds=30)[1].split()
    return f"The trash holds {n} item{'s' * (n > 1)}{f', {size(int(kb[0]) * 1024)}' if kb and kb[0].isdigit() else ''}. Emptying it deletes them for good. Should I empty it?"


@does("pc.trash")
def trash(_=""):
    if not run("gio", "trash", "--empty", seconds=120)[0]:
        raise No("I couldn't empty the trash.")
    return line("trash")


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


@does("pc.parts")
def parts(_=""):
    """What is built into this computer, by name. Only what may be read without a password."""
    cpu = re.search(r"model name\s*: (.+)", read("/proc/cpuinfo"))
    cards = [n for n in re.findall(r"deviceName\s*= (.+?)(?: \(.*)?$", run("vulkaninfo", "--summary", seconds=6)[1], re.M) if "llvmpipe" not in n] or \
        [re.sub(r"^.*\[AMD/ATI\] |^.*?(?:Corporation|Inc\.) ", "", c) for c in re.findall(r"(?:VGA compatible|3D|Display) controller: (.+?)(?: \(rev|$)", run("lspci", seconds=5)[1], re.M)]
    vram = _card()[0]
    memory = int(re.search(r"MemTotal:\s+(\d+)", read("/proc/meminfo"))[1]) / 1048576
    disks = [" ".join(d.split()) for d in run("lsblk", "-dno", "MODEL,SIZE,TRAN", "-e", "7,11,252,251", seconds=5)[1].splitlines() if d.strip()]
    board = " ".join(read(f"/sys/class/dmi/id/board_{n}").strip() for n in ("vendor", "name")).strip()
    screens = [f"{re.search(r'Model: (.+)', part)[1].strip()} with {dots} dots at {round(float(rate))} Hz" for part in re.split(r"\n(?=\S+ \(enabled\))", "\n" + re.sub(r"\x1b\[[0-9;]*m", "", run("cosmic-randr", "list", seconds=5)[1]))
               if "Model:" in part for dots, rate in re.findall(r"(\d+x\d+) @ +([\d.]+) Hz \(current\)", part)] or [m[0] + " dots" for p in glob.glob("/sys/class/drm/card*-*/status") if read(p).strip() == "connected" and (m := read(os.path.dirname(p) + "/modes").split())]
    rows = [f"the processor is {re.sub(r' (?:[0-9]+|[A-Za-z]+)-Core Processor.*|[(](?:R|TM)[)]', '', cpu[1]).strip()}, with {os.cpu_count()} threads" if cpu else "",
            f"the graphics card is {listed(dict.fromkeys(cards))}{f' with {round(vram / 1073741824)} GB of its own memory' if vram else ''}" if cards else "",
            f"there are {min((8, 16, 24, 32, 48, 64, 96, 128, 192), key=lambda n: abs(n - memory - 1))} GB of memory", f"the disks are {listed(disks)}" if disks else "", f"the mainboard is {board}" if board else "", f"the screen is {listed(screens)}" if screens else "",
            f"the system is {system()}"]
    text = "; ".join(filter(None, rows))
    return f"{text[0].upper()}{text[1:]}."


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
    return f"{text[0].upper()}{text[1:]}." + (" The disk is nearly full." if disk.free < disk.total / 10 else "")
