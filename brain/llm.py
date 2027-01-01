"""The one door to the model. Another model is another line in workshop/settings.yaml.

    form(messages, schema)   the answer as a filled-in form (a dict): it can only hold what the schema allows
    words(messages)          the answer in pieces, as they are written
    patient(messages, schema)  a form for work that takes minutes: a game in the middle of it costs only time
    read(system)             starts the model and lets it know this beginning, so that the next question needs only its own end
    he_first()               while he waits for an answer: what the background asked is cut off, and asked again afterwards
"""
import contextlib
import hashlib
import http.client
import json
import math
import os
import re
import threading
import time

from workshop import model

BEHIND = {"learn", "build", "alone", "flaws"}  # the names of the threads that step aside
_free, _lock, _lines, _reading = threading.Event(), threading.Lock(), set(), threading.RLock()
_free.set()
spent = {"loading": 0.0, "model": 0.0}  # seconds of the sentence he is busy with, for the log
waited = {"seconds": 0.0}  # how long patient() stood still for a game: those are no minutes of learning
FIRST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "state", "first")  # stands there while he answers: another program with a job (a test) steps aside too

HIS, PLACE = False, 1  # HIS = this program is Jarvis himself (jarvis.py says so). Any other one, a test, takes the second place of the model and steps aside in the middle of an answer: on 30 December "open chess" took 32 seconds behind one. PLACE = 0 takes his own, twice as quick: only while nobody talks to him


class Cut(Exception):
    """The background had to step aside in the middle of an answer."""


@contextlib.contextmanager
def he_first():
    _free.clear()
    spent.update(loading=0.0, model=0.0)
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
    behind, over, gone = threading.current_thread().name in BEHIND, threading.Event(), threading.Event()
    if behind:
        _free.wait()
    while _free.is_set() and elsewhere():  # this is a test or a job in a program of its own, and he is asked something
        time.sleep(0.1)
    began = time.time()
    if not behind:
        with _reading:  # a model that was just started gets his instructions first
            pass
    model.ready(tell=tell)
    loaded = time.time()
    body = {"model": model.SETTINGS["model"], "messages": messages, "cache_prompt": True, "id_slot": min(1 if behind else 0 if HIS else PLACE, model.SETTINGS["talks"] - 1), "chat_template_kwargs": {"enable_thinking": False}, **more}
    line, wire = http.client.HTTPConnection(model.SETTINGS["address"], timeout=600 if behind or more.get("max_tokens", 0) > 2000 else 120), None
    try:
        line.connect()
        wire = line.sock  # http.client forgets it as soon as the answer comes
        if behind:
            with _lock:
                _lines.add(wire)
            if not _free.is_set():
                raise Cut
        if not HIS:
            threading.Thread(target=_leaves, args=(wire, over, gone), daemon=True).start()
        line.request("POST", "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        answer = line.getresponse()
        if not behind:
            spent["loading"] += loaded - began
            spent["model"] += time.time() - loaded  # a form is complete now, of an answer in words this is the first one
        if answer.status != 200:
            raise RuntimeError(f"the model said {answer.status}: {answer.read(300).decode('utf-8', 'replace')}")
        yield answer
        if gone.is_set():
            raise Cut
    except (OSError, http.client.HTTPException, ValueError) as problem:
        if behind and not _free.is_set() or gone.is_set():
            raise Cut from problem
        raise
    finally:
        over.set()
        with _lock:
            _lines.discard(wire)
        line.close()


def _leaves(wire, over, gone):
    """Beside a question of another program: he is asked something, so it ends here and comes again afterwards."""
    while not over.wait(0.1):
        if elsewhere():
            gone.set()
            with contextlib.suppress(OSError):
                wire.shutdown(2)
            return


def form(messages, schema, tokens=500, tell=lambda what: None, certain=False, think=0):
    """certain = also "sure": 0 to 1, how certain he was of what decides. think = so many pieces he may think before he fills it in: for what has to be right and may take a while."""
    longer = False
    while True:
        try:
            thinks = {"chat_template_kwargs": {"enable_thinking": True}, "thinking_budget_tokens": think, "reasoning_budget_message": "\nI have thought enough. Now the form.\n"} if think else {}
            with _asked(messages, tell, {"temperature": 0, "max_tokens": tokens + think, "logprobs": certain, **thinks, "response_format": {"type": "json_schema", "json_schema": {"name": "form", "schema": schema}}}) as answer:
                got = json.loads(answer.read())["choices"][0]
                if think and not got["message"].get("content"):  # he only thought
                    think = 0
                    continue
                if got.get("finish_reason") == "length" and not longer:  # cut off in the middle: that is no form, and once it was "Something went wrong in my head"
                    tokens, longer = tokens * 3, True
                    continue
                return _whole(json.loads(got["message"]["content"]), schema) | ({"sure": sure((got.get("logprobs") or {}).get("content") or [])} if certain else {})
        except Cut:
            continue


def _whole(got, schema):
    """What was cut off at its longest ends in half a word, or in a Chinese one: "so that no reader can" and a sign nobody can speak (30 December). It ends with its last whole sentence then, or word."""
    if isinstance(got, dict):
        return {k: _whole(v, schema.get("properties", {}).get(k, {})) for k, v in got.items()}
    if isinstance(got, list):
        return [_whole(v, schema.get("items", {})) for v in got]
    if not isinstance(got, str) or "\n" in got or len(got) < schema.get("maxLength", 10 ** 6):
        return got
    ends = re.match(r".*[.!?](?=\s)", got)
    return ends[0] if ends and len(ends[0]) > len(got) / 2 else got.rpartition(" ")[0].rstrip(" ,;:-(") or got


def patient(messages, schema, tokens=500):
    """form() for work that takes minutes. A game takes the model away in the middle of an answer: asked again, it waits until the game is over. Until 1 January 2027 a whole round of learning was lost each time."""
    for left in (2, 1, 0):
        began = time.time()
        try:
            return form(messages, schema, tokens)
        except (OSError, http.client.HTTPException, RuntimeError):
            if not left:
                raise
            time.sleep(3)  # it is still leaving
        finally:
            waited["seconds"] += max(0, time.time() - began - 120)  # no answer takes two minutes: the rest was waiting


def sure(pieces):
    """The least certain piece among those that decide: the kind of the sentence and the names of the actions. A model knows quite well when it guesses."""
    text, at = "", []
    for piece in pieces:
        at.append((len(text), len(text) + len(piece["token"]), piece["logprob"]))
        text += piece["token"]
    values = [m.span(1) for m in re.finditer(r'"(?:kind|do)"\s*:\s*"([^"]*)"', text)]
    return round(math.exp(min((p for begin, end, p in at for a, b in values if end > a and begin < b), default=0)), 2)


def _told(path, body):
    """One plain question to the server, {} when it says no."""
    line = http.client.HTTPConnection(model.SETTINGS["address"], timeout=60)
    try:
        line.request("POST", path, json.dumps(body).encode(), {"Content-Type": "application/json"})
        answer = line.getresponse()
        got = json.loads(answer.read())
        return got if answer.status == 200 else {}
    except (OSError, http.client.HTTPException, ValueError):
        return {}
    finally:
        line.close()


def read(system, closed=lambda: False):
    """Starts the model if needed. A new one gets from the disk what an earlier one had read (0.1 s, not 5.5); the first time, or when the text has changed, it is read and kept."""
    with _reading:
        new = not model.up()
        model.ready(closed=closed)
        if not new:
            with _asked([{"role": "system", "content": system}, {"role": "user", "content": "."}], lambda what: None, {"max_tokens": 1}) as answer:
                answer.read()
            return
        begins = [_told("/apply-template", {"messages": [{"role": "system", "content": system}, {"role": "user", "content": end}], "chat_template_kwargs": {"enable_thinking": False}}).get("prompt", "") for end in "ab"]
        begin = os.path.commonprefix(begins)  # everything before his own words
        file = os.path.expanduser(model.SETTINGS["file"])
        name = hashlib.sha256(repr((begin, model.line(), os.path.getmtime(file))).encode()).hexdigest()[:20] + ".bin"  # another text or another model: another file
        if not begin or os.path.exists(f"{model.READ}/{name}") and _told("/slots/0?action=restore", {"filename": name}).get("n_restored"):
            return
        size = _told("/completion", {"prompt": begin, "n_predict": 0, "cache_prompt": True}).get("tokens_evaluated")
        kept = _told("/slots/0?action=save", {"filename": name}).get("n_saved")
        for old in os.listdir(model.READ):
            if old.endswith(".bin") and (old != name or not size or kept != size):  # another question came in between: that is not what may be kept
                os.remove(f"{model.READ}/{old}")


def words(messages, tokens=350, tell=lambda what: None):
    if HIS:
        yield from _pieces(messages, tokens, tell)
        return
    while True:  # a test needs no words while they are written: whole, or once more
        try:
            yield from list(_pieces(messages, tokens, tell))
            return
        except Cut:
            continue


def _pieces(messages, tokens, tell):
    with _asked(messages, tell, {"temperature": 0.6, "max_tokens": tokens, "stream": True}) as answer:
        for line in answer:
            if line.startswith(b"data: {") and (got := json.loads(line[6:]).get("choices")) and (piece := got[0]["delta"].get("content")):
                yield piece
