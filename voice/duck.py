"""Turns the music down while Jarvis speaks, and puts it back exactly. Carried over from the old Jarvis.

The old volumes are written down first (state/music.json), so a crash in the middle of a sentence is repaired at the next start.
Chrome makes a new stream now and then, and that one inherits the LOWERED volume: such apps are remembered and looked for, for ten minutes.
"""
import json
import os
import threading
import time

from body.common import STATE, read_json, run, write_json

FILE, LATE = f"{STATE}/music.json", f"{STATE}/music_late.json"
_watching = threading.Event()


def _streams():
    try:
        return json.loads(run("pactl", "--format=json", "list", "sink-inputs", seconds=3)[1] or "[]")
    except ValueError:
        return []


def _set(index, value):
    run("pactl", "set-sink-input-volume", str(index), str(int(value)), seconds=3)


def _mine(s):
    p = s.get("properties", {})
    return str(p.get("application.process.id", "")) == str(os.getpid()) or "python" in (p.get("application.name", "") + p.get("application.process.binary", "")).lower()


def _app(s):
    return str(s.get("properties", {}).get("application.name", ""))


def _volume(s):
    return max((c["value"] for c in s.get("volume", {}).values()), default=0)


def _late():
    return {app: e for app, e in read_json(LATE, {}).items() if time.time() - e[2] < 86400}


def _settle(streams, late, but=()):
    """Puts back every stream of these apps that stands at the lowered level; the apps where one was found."""
    found = set()
    for s in streams:
        if (e := late.get(_app(s))) and s["index"] not in but and abs(_volume(s) - e[0] * e[1]) <= max(700, e[0] * 0.03):
            _set(s["index"], e[0])
            found.add(_app(s))
    return found


def _remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def _keep(late):
    write_json(LATE, late) if late else _remove(LATE)
    if late and not _watching.is_set():
        _watching.set()
        threading.Thread(target=_watch, daemon=True).start()


def _watch():
    end = time.time() + 600
    try:
        while time.time() < end and (late := _late()):
            time.sleep(1)
            if not os.path.exists(FILE) and (found := _settle(_streams(), late)):  # not while he speaks
                _keep({a: e for a, e in late.items() if a not in found})
    finally:
        _watching.clear()


def lower(share):
    if not 0 < share < 1:
        return
    before = {e[0]: e[1] for e in read_json(FILE, [])}  # still lowered: keep THOSE volumes, never a lowered one
    streams = _streams()
    if (late := _late()) and (found := _settle(streams, late)):
        _keep({a: e for a, e in late.items() if a not in found})
        streams = _streams()
    saved = [[s["index"], before.get(s["index"], _volume(s)), _app(s), share] for s in streams if not (s.get("corked") or s.get("mute") or _mine(s)) and _volume(s)]
    if saved:
        write_json(FILE, saved)
        for index, volume, *_ in saved:
            _set(index, volume * share)


def restore():
    saved = read_json(FILE, [])
    if not saved:
        return
    streams, late = _streams(), _late()
    there = {s["index"] for s in streams}
    for index, volume, app, share in saved:
        if index in there:
            _set(index, volume)
        entry = [volume, share, time.time()]
        if app and not _settle(streams, {app: entry}, {e[0] for e in saved}) and index not in there:
            late[app] = entry
    _remove(FILE)
    _keep(late)
