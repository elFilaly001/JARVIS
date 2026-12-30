"""Jarvis's end of the window that shows what an endpoint answered and which flaws he found. The window itself is ../panel.py, a program of its own.

    show({...})          what it shall show; it is started when it isn't there. Jarvis never waits for it
    back()               the same once more: closed, it only hides and keeps what it had, until Jarvis ends
    signs(circle)        gives what Jarvis tells about himself to the circle, or to the waves at the bottom of the panel while that is open
    @wants("again")      what a button in it does here: the function gets the line the window wrote
"""
import json
import os
import select
import subprocess
import threading

from . import files, vscode
from .common import No, ROOT, SETTINGS, does, log

_WANTS, _lock, _now = {}, threading.Lock(), {"window": None, "open": False, "circle": lambda what: None, "mode": "waiting"}


def wants(name):
    def keep(function):
        _WANTS[name] = function
        return function
    return keep


def show(what):
    threading.Thread(target=_write, args=(what,), name="panel", daemon=True).start()


def back():
    """Is there something to show again?"""
    if there := bool(_now["window"]) and _now["window"].poll() is None:
        show({"kind": "back"})
    return there


@does("panel.back")
def _back(_=""):
    if not back():
        raise No("There is nothing to show again, sir. I haven't tested an endpoint or found flaws since I started.")
    return ""


def signs(circle):
    _now["circle"] = circle
    return _sign


def _sign(what):
    """A mode, or a loudness in dB. It comes from the ears, so nothing here may wait."""
    if isinstance(what, str):
        _now["mode"] = what
    if not _now["open"]:
        return _now["circle"](what)
    if _lock.acquire(blocking=False):
        try:
            if select.select([], [_now["window"].stdin], [], 0)[1]:
                _now["window"].stdin.write((json.dumps({"kind": "sign", "what": what}) + "\n").encode())
                _now["window"].stdin.flush()
        except (OSError, ValueError):  # it is just ending
            pass
        finally:
            _lock.release()


def _opened(is_open):
    """Only one of the two shows what he does."""
    mode, _now["open"] = _now["mode"], is_open
    _now["circle"]("waiting" if is_open else mode)
    if is_open:
        _sign(mode)


def _write(what):
    line = (json.dumps(what, ensure_ascii=False) + "\n").encode()
    with _lock:
        for _ in range(2):  # he may have closed it: once more with a new one
            window = _now["window"]
            if not window or window.poll() is not None:
                try:
                    window = _now["window"] = subprocess.Popen(["/usr/bin/python3", f"{ROOT}/panel.py", str(SETTINGS["panel_closes_after"])], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
                except OSError:
                    return
                threading.Thread(target=_listen, args=(window,), name="panel", daemon=True).start()
            try:
                window.stdin.write(line)
                window.stdin.flush()
                return
            except OSError:
                window.kill()
                window.wait()


def _listen(window):
    for line in window.stdout:
        try:
            order = json.loads(line)
            _WANTS[order["do"]](order)
        except No as why:
            show({"kind": "note", "text": str(why)})
        except Exception as problem:  # a button must never end the line
            log(f"BROKEN panel: {type(problem).__name__}: {str(problem)[:200]}")
            show({"kind": "note", "text": "Something went wrong there. It's in the log."})
    if window is _now["window"]:
        _opened(False)


@wants("opened")
def _is_open(order):
    _opened(order["is"])


@wants("open")
def _open(order):
    path = str(order["file"])
    if why := files.refused(path):
        raise No(why)
    vscode.show(path, int(order["line"]))
