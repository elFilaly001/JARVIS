"""Timers, reminders, the time, and sums. A reminder survives a restart, a timer doesn't."""
import ast
import datetime
import operator
import re
import threading
import time
from fractions import Fraction

from .common import No, STATE, does, later, listed, number, read_json, write_json

_timers = {}  # {name: when it ends}
_FILE = f"{STATE}/reminders.json"
_WORDS = {w: str(n) for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_WORDS |= {w: str(n * 10) for n, w in enumerate("twenty thirty forty fifty sixty".split(), 2)} | {"half an": "0.5", "an": "1", "a": "1", "quarter of an": "0.25"}
_UNITS = {"h": 3600, "m": 60, "s": 1, "d": 86400}


def seconds(text):
    """"an hour and 20 minutes" -> 4800; 0 = no length of time in it."""
    text = text.lower()
    for w in sorted(_WORDS, key=len, reverse=True):
        text = re.sub(rf"\b{w}\b", _WORDS[w], text)
    text = re.sub(r"\b([2-6]0)[\s-]([1-9])\b", lambda m: str(int(m[1]) + int(m[2])), text)
    text = re.sub(r"(\d+) (hours?|minutes?) and 1 0\.5|(\d+) and 1 half (hours?|minutes?)", lambda m: f"{m[1] or m[3]}.5 {m[2] or m[4]}", text)
    return round(sum(float(n) * _UNITS[u] for n, u in re.findall(r"(\d+(?:\.\d+)?)\s*(h|m|s|d)(?:ours?|rs?|in(?:ute)?s?|ec(?:ond)?s?|ays?)?\b", text)))


def said(n):
    parts = [(n // 3600, "hour"), (n % 3600 // 60, "minute"), (n % 60 if n < 600 else 0, "second")]
    return listed(f"{a} {w}{'s' * (a != 1)}" for a, w in parts if a) or "no time"


@does("timer.set")
def timer(what):
    length = seconds(what) or (number(what, 0) * 60)
    if not 1 <= length <= 86400:
        raise No("For how long, sir?")
    name = said(length)
    end = _timers[name] = time.time() + length

    def ring():
        if _timers.get(name) == end:
            del _timers[name]
            later(f"Your timer of {name} is over, sir.")
    t = threading.Timer(length, ring)
    t.daemon = True
    t.start()
    return f"{name}, sir."


@does("timer.cancel")
def cancel(_=""):
    if not _timers:
        raise No("No timer is running, sir.")
    name = max(_timers, key=_timers.get) if len(_timers) == 1 else list(_timers)[-1]
    del _timers[name]
    return f"The timer of {name} is off, sir."


def timers():
    return [f"{name}, {said(round(end - time.time()))} left" for name, end in _timers.items()]


# ---- reminders ----
def when(text):
    """(the moment, the words that said it) in "in 20 minutes: call mom" or "at 6 pm tomorrow: ...", or (0, "")."""
    low = text.lower()
    if m := re.search(r"\bin\s+((?:[\w.]+[\s-]+){1,6}?(?:hours?|minutes?|mins?|seconds?|days?)(?: and (?:a half|[\w.]+ (?:minutes?|seconds?)))?)\b", low):
        return (time.time() + seconds(m[1]), m[0]) if seconds(m[1]) else (0, "")
    if iso := re.search(r"\b(\d{4}-\d\d-\d\d)[ t,]+(\d\d?:\d\d)\b", low):
        return datetime.datetime.strptime(f"{iso[1]} {iso[2]}", "%Y-%m-%d %H:%M").timestamp(), iso[0]
    m = re.search(r"\b(?:at\s+)?(\d{1,2})(?::(\d\d))?\s*(am|pm|a\.m\.|p\.m\.|o'?clock)?(?=\W|$)", low)
    if not m or not (m[2] or m[3] or "at " in m[0]) or int(m[1]) > 23 or int(m[2] or 0) > 59:
        return 0, ""
    hour, half = int(m[1]), (m[3] or "").replace(".", "")
    hour += 12 if half == "pm" and hour < 12 else -12 if half == "am" and hour == 12 else 0
    at = datetime.datetime.now().replace(hour=hour, minute=int(m[2] or 0), second=0, microsecond=0)
    if "tomorrow" in low:
        at += datetime.timedelta(days=1)
    elif at <= datetime.datetime.now():
        at += datetime.timedelta(hours=12 if not half and hour < 12 and at + datetime.timedelta(hours=12) > datetime.datetime.now() else 24)
    return at.timestamp(), m[0]


@does("remind.set")
def remind(what):
    at, words = when(what)
    text = re.sub(re.escape(words), "", what, flags=re.I) if words else what
    text = re.sub(r"\btomorrow\b|^\W+|^(?:to|about|that)\s+|\W+$", "", re.sub(r"^\W+", "", text), flags=re.I).strip(" :,.")
    if not at:
        raise No("When, sir?")
    if not text:
        raise No("What shall I remind you of, sir?")
    write_json(_FILE, sorted([*read_json(_FILE, []), {"at": at, "text": text}], key=lambda r: r["at"]))
    return f"{_clock(at)}, sir."


def _clock(at):
    day = datetime.date.fromtimestamp(at)
    today = datetime.date.today()
    return time.strftime("%H:%M", time.localtime(at)) if day == today else time.strftime("tomorrow at %H:%M" if day == today + datetime.timedelta(days=1) else "%A %d %B at %H:%M", time.localtime(at))


@does("remind.list")
def reminders(_=""):
    rows = read_json(_FILE, [])
    return "; ".join(f"{_clock(r['at'])}: {r['text']}" for r in rows[:6]) + "." if rows else "No reminders, sir."


@does("remind.cancel")
def forget(what):
    rows = read_json(_FILE, [])
    words = set(re.findall(r"\w{3,}", what.lower())) - {"the", "reminder", "about"}
    fits = rows if len(rows) == 1 or "all" in words else [r for r in rows if words & set(re.findall(r"\w{3,}", r["text"].lower()))]
    if not fits or len(fits) > 1 and "all" not in words:
        raise No(f"Which one, sir: {listed(r['text'] for r in rows[:5])}?" if rows else "There are no reminders, sir.")
    write_json(_FILE, [r for r in rows if r not in fits])
    return ""


def watch():
    """Says what is due, for as long as Jarvis runs."""
    first = True
    while True:
        rows, now = read_json(_FILE, []), time.time()
        if due := [r for r in rows if r["at"] <= now]:
            write_json(_FILE, [r for r in rows if r["at"] > now])
            for r in due:
                later(f"{'While I was off you missed: ' if first and now - r['at'] > 120 else 'A reminder, sir: '}{r['text']}.")
        first = False
        time.sleep(5)


@does("time")
def now(_=""):
    return time.strftime("It's %H:%M, sir, %A %d %B.").replace(" 0", " ")


# ---- sums: numbers and signs only, never eval ----
_SIGNS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Mod: operator.mod, ast.FloorDiv: operator.floordiv}


def _value(node):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return Fraction(str(node.value))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        return _value(node.operand) * (-1 if isinstance(node.op, ast.USub) else 1)
    if isinstance(node, ast.BinOp):
        a, b = _value(node.left), _value(node.right)
        if isinstance(node.op, ast.Pow):
            if abs(b) > 1000 or abs(b) * max(a.numerator.bit_length(), a.denominator.bit_length()) > 4000:
                raise ValueError("too big")
            return a ** int(b) if b.denominator == 1 else Fraction(float(a) ** float(b))
        return _SIGNS[type(node.op)](a, b)
    raise ValueError("no sum")


@does("calc")
def calc(what):
    text = re.sub(r"(\d+(?:\.\d+)?)\s*(?:%|percent)\s*(?:of|\*|x)", r"(\1/100)*", what.lower())
    text = re.sub(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", r"(\1/100)", text)
    text = re.sub(r"sqrt\s*(?:of\s*)?\(?\s*([\d.]+)\s*\)?", r"((\1)**0.5)", re.sub(r"(?<=\d),(?=\d{3})", "", text))
    text = text.replace("^", "**").replace("×", "*").replace("÷", "/").replace("−", "-").rstrip("=? ")
    text = re.sub(r"(?<=[\d)])\s*x\s*(?=[\d(])", "*", text)
    try:
        v = _value(ast.parse(text, mode="eval").body)
    except ZeroDivisionError:
        return "Nothing can be divided by zero, sir."
    except (ValueError, SyntaxError, KeyError, TypeError, OverflowError):
        raise No("I couldn't work that out, sir.") from None
    if v.denominator == 1 and abs(v) < 10 ** 15:
        return f"That's {int(v):,}, sir."
    short = f"{float(v):,.4g}" if abs(v) < 1 or abs(v) >= 10 ** 15 else f"{float(v):,.2f}".rstrip("0").rstrip(".")
    return f"That's {'' if Fraction(short.replace(',', '')) == v else 'about '}{short}, sir."
