"""Qwen4 on the graphics card: started when a job needs it, gone when nobody does.

    ready()     the model answers when this returns (18 s from the disk). While a game runs it waits: the card is the game's.
    stop()      frees the card now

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
import time
import urllib.error
import urllib.request

import yaml

from .game import game_running

HERE = os.path.dirname(os.path.abspath(__file__))
UNIT = "jarvis-qwen4"
with open(os.path.join(HERE, "settings.yaml"), encoding="utf-8") as _f:
    SETTINGS = yaml.safe_load(_f)


class NoModel(Exception):
    pass


def _ask(path):
    try:
        with urllib.request.urlopen(f"http://{SETTINGS['address']}{path}", timeout=3) as r:
            return json.load(r)
    except (OSError, ValueError, urllib.error.URLError):
        return None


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
        if game := game_running():
            tell(f"waiting until the game is over ({game})")
            began = None
        elif began is None:
            began = time.time()
            if not _runs():
                subprocess.run(["systemd-run", "--user", "--quiet", "--collect", f"--unit={UNIT}", f"--working-directory={os.path.dirname(HERE)}",
                                sys.executable, "-m", "workshop.model", "serve"], capture_output=True)  # two at once: the second is refused, and waits with us
        elif time.time() - began > seconds or not _runs():
            raise NoModel(f"Qwen4 did not start: journalctl --user -u {UNIT} says why")
        time.sleep(0.5)


def stop():
    subprocess.run(["systemctl", "--user", "stop", UNIT], capture_output=True)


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
            "--host", host, "--port", port, "-ngl", "99", "-c", str(SETTINGS["context"]), "-ncmoe", str(SETTINGS["layers_in_ram"]), "-np", "1", "--lazy-mode", "on",
            # guesses ahead from words that stand there already and only checks them: the same text, 152 instead of 67 pieces a second when he changes a file (64 instead of 68 for a new one)
            "--spec-type", "ngram-mod", "--spec-ngram-mod-n-min", "8", "--spec-ngram-mod-n-max", "24",
            "-b", "512", "--cache-ram", "4096",  # small bites: he can take the model from a job within half a second
             "--jinja", "--temp", "0.3", "--top-p", "0.9", "--offline"]


def serve():
    """Runs until nobody needs it. Ends with its child, whatever happens."""
    if game_running():
        return
    server = subprocess.Popen(line())
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    used, resting, tick = time.time(), False, 0
    try:
        while server.poll() is None:
            time.sleep(0.5)
            if resting != (hot := heat() >= SETTINGS["go_on_at" if resting else "rest_at"]):
                resting = hot
                server.send_signal(signal.SIGSTOP if resting else signal.SIGCONT)
            if resting:
                used = time.time()
            if tick := (tick + 1) % 4:
                continue  # the rest every two seconds
            slots = None if resting else _ask("/slots")
            if slots is None or any(s.get("is_processing") for s in slots):
                used = time.time()  # loading counts as busy
            if game := game_running():
                print(f"a game started: {game}", flush=True)
                break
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
