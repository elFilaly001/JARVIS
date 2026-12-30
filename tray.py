#!/usr/bin/python3
"""The robot in the top bar. It shows what Jarvis is doing, and its menu restarts him, lets him sleep, or shows the last result or what was said. Runs with the system's Python: /usr/bin/python3 tray.py"""
import fcntl
import json
import os
import signal
import subprocess
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
from gi.repository import AyatanaAppIndicator3 as AI, GLib, Gtk  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
ICONS = os.path.join(ROOT, "state", "icons")
DARK = "#1d232b"
# what he does: (eyes, mouth, the words in the menu)
FACES = {"starting": ("open", "flat", "Starting"), "waiting": ("open", "smile", "Say Jarvis"), "hearing": ("wide", "o", "Listening to you"), "thinking": ("up", "dots", "Thinking"), "speaking": ("happy", "open", "Speaking"),
         "asking": ("wide", "o", "Waiting for your yes or no"), "listening": ("wide", "smile", "Still listening"), "focus": ("wide", "flat", "Focus mode: listening without his name"), "game": ("closed", "flat", "Asleep: a game is running"), "call": ("closed", "o", "Asleep: you are in a call"),
         "sleep": ("closed", "flat", "Asleep"), "frozen": ("wide", "frown", "Not responding"), "down": ("x", "flat", "Not running")}
_LINE = f'fill="none" stroke="{DARK}" stroke-width="1.5" stroke-linecap="round"'
_EYES = {"open": "".join(f'<circle cx="{x}" cy="10.8" r="1.9" fill="{DARK}"/>' for x in (8, 14)), "wide": "".join(f'<circle cx="{x}" cy="10.8" r="2.5" fill="{DARK}"/>' for x in (8, 14)),
         "up": "".join(f'<circle cx="{x}" cy="9.8" r="1.9" fill="{DARK}"/>' for x in (8.5, 14.5)), "closed": f'<path d="M5.6 11.2q2.4 2 4.8 0M11.6 11.2q2.4 2 4.8 0" {_LINE}/>',
         "happy": f'<path d="M5.8 11.6q2.2-3 4.4 0M11.8 11.6q2.2-3 4.4 0" {_LINE}/>', "x": f'<path d="M6 9.2l3.6 3.6M9.6 9.2L6 12.8M12.4 9.2l3.6 3.6M16 9.2l-3.6 3.6" {_LINE}/>'}
_MOUTH = {"flat": f'<path d="M8.5 15.6h5" {_LINE}/>', "smile": f'<path d="M8 14.8q3 2.4 6 0" {_LINE}/>', "frown": f'<path d="M8 16.4q3-2.4 6 0" {_LINE}/>', "o": f'<circle cx="11" cy="15.6" r="1.3" fill="{DARK}"/>',
          "open": f'<ellipse cx="11" cy="15.6" rx="2.4" ry="1.7" fill="{DARK}"/>', "dots": "".join(f'<circle cx="{x}" cy="15.6" r="0.9" fill="{DARK}"/>' for x in (8.3, 11, 13.7))}


def draw():
    os.makedirs(ICONS, exist_ok=True)
    for mode, (eyes, mouth, _) in FACES.items():
        colour = "#8f949b" if mode in ("down", "game", "call", "sleep") else "#ffffff"
        with open(f"{ICONS}/jarvis2-{mode}.svg", "w", encoding="utf-8") as f:
            f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 22 22"><path d="M11 5.2V2.6" stroke="{colour}" stroke-width="1.4"/><circle cx="11" cy="2.2" r="1.5" fill="{colour}"/><rect x="0.8" y="9" width="2.2" height="5.4" rx="1" fill="{colour}"/>'
                    f'<rect x="19" y="9" width="2.2" height="5.4" rx="1" fill="{colour}"/><rect x="3" y="5.2" width="16" height="14.6" rx="4" fill="{colour}"/>{_EYES[eyes]}{_MOUTH[mouth]}</svg>')


def status():
    """(what he does, his process or 0). Only a process that really is this Jarvis counts."""
    try:
        with open(f"{ROOT}/state/status.json", encoding="utf-8") as f:
            now = json.load(f)
        with open(f"/proc/{int(now['pid'])}/cmdline", encoding="utf-8") as f:
            if "jarvis.py" not in f.read() or os.readlink(f"/proc/{int(now['pid'])}/cwd") != ROOT:
                return "down", 0, []
    except (OSError, ValueError, KeyError):
        return "down", 0, []
    return "frozen" if time.time() - now["at"] > 15 else now["mode"] if now["mode"] in FACES else "starting", int(now["pid"]), now.get("busy", [])


def restart(_=None):
    mode, pid, _ = status()
    if pid:
        os.kill(pid, signal.SIGKILL if mode == "frozen" else signal.SIGUSR1)  # after a kill start.sh brings him back
    else:
        subprocess.Popen(["/bin/bash", f"{ROOT}/start.sh"], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def result(_=None):
    if (now := status())[1]:
        os.kill(now[1], signal.SIGUSR2)


def sleep(minutes):
    subprocess.Popen([f"{ROOT}/.venv/bin/python", "-c", "import sys; from voice import quiet; quiet.sleep(int(sys.argv[1])) if int(sys.argv[1]) else quiet.wake()", str(minutes)], cwd=ROOT)


def main():
    os.makedirs(f"{ROOT}/state", exist_ok=True)
    lock = open(f"{ROOT}/state/tray.lock", "w", encoding="utf-8")  # noqa: SIM115
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit(0)
    draw()
    icon = AI.Indicator.new_with_path("jarvis2", "jarvis2-starting", AI.IndicatorCategory.APPLICATION_STATUS, ICONS)
    icon.set_status(AI.IndicatorStatus.ACTIVE)
    menu = Gtk.Menu()
    head = Gtk.MenuItem(label="Jarvis")
    head.set_sensitive(False)
    menu.append(head)
    for label, what in (("Restart Jarvis", restart), ("Sleep 30 minutes", lambda _: sleep(30)), ("Wake up", lambda _: sleep(0)), ("Show the last result", result), ("Show what was said", lambda _: subprocess.Popen(["xdg-open", f"{ROOT}/state/talk.txt"])), ("Hide this icon", lambda _: Gtk.main_quit())):
        row = Gtk.MenuItem(label=label)
        row.connect("activate", what)
        menu.append(row)
    menu.show_all()
    icon.set_menu(menu)
    last = [None]

    def look():
        mode, _, busy = status()
        words = FACES[mode][2] + (f". Working: {', '.join(busy)}" if busy else "")
        if (mode, words) != last[0]:
            last[0] = (mode, words)
            icon.set_icon_full(f"jarvis2-{mode}", words)
            icon.set_title(f"Jarvis: {words}")
            head.set_label(f"Jarvis: {words}")
        return True
    GLib.timeout_add(500, look)
    Gtk.main()


if __name__ == "__main__":
    main()
