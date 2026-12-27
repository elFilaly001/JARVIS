"""When Jarvis must not listen or speak: a game runs, you are in a call, or you sent him to sleep. Then the microphone is really closed."""
import json
import time

from body.common import STATE, read_json, run, write_json
from workshop.game import game_running

FILE = f"{STATE}/asleep.json"
_last = [0.0, None]


def call(apps):
    """A call app that is recording. An app that is only open doesn't count, a paused one neither."""
    try:
        streams = json.loads(run("pactl", "--format=json", "list", "source-outputs", seconds=3)[1] or "[]")
    except ValueError:
        return None
    for s in streams:
        p = s.get("properties", {})
        label = " ".join(str(p.get(k, "")) for k in ("application.name", "application.process.binary", "media.name")).lower()
        if not s.get("corked") and (name := next((a for a in apps if a in label), None)):
            return name
    return None


def sleep(minutes):
    write_json(FILE, {"until": time.time() + minutes * 60})
    _last[0] = 0.0


def wake():
    write_json(FILE, {})
    _last[0] = 0.0


def why(apps, every=2.0):
    """"game", "call", "sleep" or "". Looked up at most every two seconds."""
    if time.time() - _last[0] >= every:
        _last[1] = "game" if game_running() else "call" if call(apps) else "sleep" if read_json(FILE, {}).get("until", 0) > time.time() else ""
        _last[0] = time.time()
    return _last[1]
