"""Qwen4 on the graphics card: started when a job needs it, gone when nobody does.

    ready()     the model answers when this returns (18 s from the disk). While a game runs it waits: the card is the game's.
    stop()      frees the card now
    remember()  the model's file into spare normal memory: the next start takes 7 s and not about 20

By hand:  python3 -m workshop.model start | stop | status

It runs as a program of its own (`jarvis-qwen4` in systemd), so one is enough for all jobs. That program looks every half second:
the card is hot, and the model stands still until it has cooled (a long job becomes many short ones, nothing gets lost);
a game started, or nobody asked for `free_after_minutes`, and it ends. llama.cpp runs it: Ollama can't load these files.
"""
import glob
import json
import os
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

import yaml

from .game import game_running

HERE = os.path.dirname(os.path.abspath(__file__))
UNIT = "jarvis-qwen4"
READ = os.path.join(os.path.dirname(HERE), "state", "model")  # what the model has read of his instructions (llm.read), so that a new start needn't read them again
with open(os.path.join(HERE, "settings.yaml"), encoding="utf-8") as _f:
    SETTINGS = yaml.safe_load(_f) | yaml.safe_load(os.environ.get("JARVIS_MODEL") or "{}")  # JARVIS_MODEL="{talks: 4}" = other settings for the tests (test/run.py)


class NoModel(Exception):
    pass


def _ask(path):
    try:
        with urllib.request.urlopen(f"http://{SETTINGS['address']}{path}", timeout=3) as r:
            return json.load(r)
    except (OSError, ValueError, urllib.error.URLError):
        return None


def _in_the_way():
    """The game the card belongs to now, or None. One small game may be named in `beside_game`: there is room for both (user, 1 January 2027: "can you run the tests even the game is running?")."""
    return game_running(str(SETTINGS["beside_game"] or ""))


def up():
    return (_ask("/health") or {}).get("status") == "ok"


def _runs():
    return subprocess.run(["systemctl", "--user", "is-active", "--quiet", UNIT]).returncode == 0


def ready(seconds=120, tell=lambda what: None, closed=lambda: False):
    """Starts it if needed and waits until it answers."""
    began = None
    while not up():
        if closed():
            raise NoModel("closed")
        if game := _in_the_way():
            tell(f"waiting until the game is over ({game})")
            began = None
        elif began is None:
            began = time.time()
            if not _runs():
                subprocess.run(["systemd-run", "--user", "--quiet", "--collect", f"--unit={UNIT}", f"--working-directory={os.path.dirname(HERE)}", f"--setenv=JARVIS_MODEL={os.environ.get('JARVIS_MODEL', '')}",
                                sys.executable, "-m", "workshop.model", "serve"], capture_output=True)  # two at once: the second is refused, and waits with us
        elif time.time() - began > seconds or not _runs():
            raise NoModel(f"Qwen4 did not start: journalctl --user -u {UNIT} says why")
        time.sleep(0.2 if began else 2)  # a game runs: looking through all programs five times a second would take from it


def stop():
    subprocess.run(["systemctl", "--user", "stop", UNIT], capture_output=True)


def remember():
    """Reads the model's file once, so that it stays in memory nobody else needs. Linux gives that away at once when a program asks for it; nothing is held. Takes 3 to 16 s, behind everything else. Twice: when the lookup table fills the memory, one time leaves 2 of its 15 GB out."""
    file, free = os.path.expanduser(SETTINGS["file"]), 0
    with open("/proc/meminfo", encoding="ascii") as f:
        free = next((int(row.split()[1]) * 1024 for row in f if row.startswith("MemAvailable")), 0)
    if os.path.isfile(file) and free > os.path.getsize(file) * 1.1:
        subprocess.run(["nice", "-n", "19", "ionice", "-c", "3", "cat", file, file], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def heat():
    """The hottest of the card's own sensors in degrees (the hot spot, as a rule); 0 when it has none."""
    found = [0]
    for path in glob.glob("/sys/class/drm/card*/device/hwmon/hwmon*/temp*_input"):
        try:
            with open(path, encoding="ascii") as f:
                found.append(int(f.read()) // 1000)
        except (OSError, ValueError):
            pass
    return max(found)


def line():
    """The program and its settings. Every file is a path from settings.yaml. Without its eyes it works, but sees no pictures."""
    path = {k: os.path.expanduser(SETTINGS[k]) for k in ("program", "file", "table", "eyes")}
    if missing := [p for k, p in path.items() if k != "eyes" and not os.path.isfile(p)]:
        raise NoModel(f"missing: {', '.join(missing)}")
    host, port = SETTINGS["address"].split(":")
    return ["nice", "-n", "5", path["program"], "-m", path["file"], "--ple", path["table"], *(["--mmproj", path["eyes"], "--no-mmproj-offload"] if os.path.isfile(path["eyes"]) else []), "--alias", SETTINGS["model"],
            "--host", host, "--port", port, "-ngl", "99", "-c", str(SETTINGS["context"]), "-ncmoe", str(SETTINGS["layers_in_ram"]), "-np", str(SETTINGS["talks"]), "-ctk", SETTINGS["keeps_as"], "-ctv", SETTINGS["keeps_as"], "-kvu", "--lazy-mode", "on",
            # guesses ahead from words that stand there already and only checks them: the same text, 152 instead of 67 pieces a second when he changes a file (64 instead of 68 for a new one)
            "--spec-type", "ngram-mod", "--spec-ngram-mod-n-min", "8", "--spec-ngram-mod-n-max", "24",
            "-b", "512", "--cache-ram", "4096",  # small bites: he can take the model from a job within half a second
            "--slot-save-path", READ, "--jinja", "--temp", "0.3", "--top-p", "0.9", "--offline"]


def serve():
    """Runs until nobody needs it. Ends with its child, whatever happens."""
    if _in_the_way():
        return
    os.makedirs(READ, mode=0o700, exist_ok=True)
    server = subprocess.Popen(line())
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    used, resting, tick, kept = time.time(), False, 0, False
    try:
        while server.poll() is None:
            time.sleep(0.5)
            if resting != (hot := heat() >= SETTINGS["go_on_at" if resting else "rest_at"]):
                resting = hot
                print(f"{'too hot, resting' if hot else 'cool again'}: {heat()} degrees", flush=True)
                server.send_signal(signal.SIGSTOP if resting else signal.SIGCONT)
            if resting:
                used = time.time()
            if tick := (tick + 1) % 4:
                continue  # the rest every two seconds
            slots = None if resting else _ask("/slots")
            if slots is None or any(s.get("is_processing") for s in slots):
                used, kept = time.time(), False  # loading counts as busy
            if game := _in_the_way():
                print(f"a game started: {game}", flush=True)
                break
            if not kept and time.time() - used > (SETTINGS["free_after_minutes"] - 1) * 60:
                kept = True  # it leaves in a minute: its file is made ready for the next start
                threading.Thread(target=remember, daemon=True).start()
            if time.time() - used > SETTINGS["free_after_minutes"] * 60:
                print("nobody needs me", flush=True)
                break
    finally:
        server.send_signal(signal.SIGCONT)  # one that stands still can't end
        server.terminate()
        try:
            server.wait(8)
        except subprocess.TimeoutExpired:
            server.kill()


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "status"
    if what == "serve":
        serve()
    elif what == "start":
        ready(tell=print)
        print("Qwen4 is ready.")
    elif what == "stop":
        stop()
        print("The card is free.")
    else:
        print("Qwen4 is ready." if up() else "Qwen4 is loading." if _runs() else "Qwen4 is not loaded.")
