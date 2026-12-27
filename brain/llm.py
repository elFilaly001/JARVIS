"""The one door to the model. Another model is another line in workshop/settings.yaml.

    form(messages, schema)   the answer as a filled-in form (a dict): it can only hold what the schema allows
    words(messages)          the answer in pieces, as they are written
    he_first()               while he waits for an answer: what the background asked is cut off, and asked again afterwards
"""
import contextlib
import http.client
import json
import os
import threading
import time

from workshop import model

BEHIND = {"learn", "build", "alone"}  # the names of the threads that step aside
_free, _lock, _lines = threading.Event(), threading.Lock(), set()
_free.set()
FIRST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "state", "first")  # stands there while he answers: another program with a job (a test) steps aside too


class Cut(Exception):
    """The background had to step aside in the middle of an answer."""


@contextlib.contextmanager
def he_first():
    _free.clear()
    with _lock:
        for wire in _lines:
            with contextlib.suppress(OSError):
                wire.shutdown(2)
    with contextlib.suppress(OSError), open(FIRST, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))
    try:
        yield
    finally:
        _free.set()
        with contextlib.suppress(OSError):
            os.remove(FIRST)


def elsewhere():
    """Is a Jarvis in another program answering now? After three minutes the sign is old and means nothing."""
    try:
        with open(FIRST, encoding="utf-8") as f:
            return time.time() - os.path.getmtime(FIRST) < 180 and f.read() != str(os.getpid())
    except OSError:
        return False


@contextlib.contextmanager
def _asked(messages, tell, more):
    """The open answer of the server."""
    behind = threading.current_thread().name in BEHIND
    if behind:
        _free.wait()
    model.ready(tell=tell)
    body = {"model": model.SETTINGS["model"], "messages": messages, "cache_prompt": True, "chat_template_kwargs": {"enable_thinking": False}, **more}
    line, wire = http.client.HTTPConnection(model.SETTINGS["address"], timeout=600 if behind else 120), None
    try:
        line.connect()
        wire = line.sock  # http.client forgets it as soon as the answer comes
        if behind:
            with _lock:
                _lines.add(wire)
            if not _free.is_set():
                raise Cut
        line.request("POST", "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        answer = line.getresponse()
        if answer.status != 200:
            raise RuntimeError(f"the model said {answer.status}: {answer.read(300).decode('utf-8', 'replace')}")
        yield answer
    except (OSError, http.client.HTTPException, ValueError) as problem:
        if behind and not _free.is_set():
            raise Cut from problem
        raise
    finally:
        with _lock:
            _lines.discard(wire)
        line.close()


def form(messages, schema, tokens=500, tell=lambda what: None):
    while True:
        try:
            with _asked(messages, tell, {"temperature": 0, "max_tokens": tokens, "response_format": {"type": "json_schema", "json_schema": {"name": "form", "schema": schema}}}) as answer:
                return json.loads(json.loads(answer.read())["choices"][0]["message"]["content"])
        except Cut:
            continue


def words(messages, tokens=350, tell=lambda what: None):
    with _asked(messages, tell, {"temperature": 0.6, "max_tokens": tokens, "stream": True}) as answer:
        for line in answer:
            if line.startswith(b"data: {") and (got := json.loads(line[6:]).get("choices")) and (piece := got[0]["delta"].get("content")):
                yield piece
