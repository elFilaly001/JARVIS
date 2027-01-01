"""Timers, reminders, the time, and sums. Both stand in a file until he has heard them: a restart, or a computer that is turned off during a game, loses none."""
import ast
import datetime
import operator
import re
import threading
import time
from fractions import Fraction

from brain import days

from . import files
from .common import No, STATE, does, later, line, listed, number, read_json, write_json

_timers = {}  # {when it ends: what he calls it}. Two of ten minutes are two
_half = {}  # the reminder of which he said only the hour, or only what for
_FILE, _TIMERS = f"{STATE}/reminders.json", f"{STATE}/timers.json"
_due = []  # the reminders that wait to be said
LATE = 120  # seconds after which he says for which hour it was: a game can keep it back for hours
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
    length = seconds(what) or (round(when(what)[0] - time.time()) if re.search(r"\bat\b|clock", what, re.I) and when(what)[0] else number(what, 0) * 60)  # "a timer for ten o'clock"
    if not 1 <= length <= 86400:
        raise No("For how long?")
    _set(time.time() + length, said(length))
    return f"{said(length)}, starting now."


def _set(end, name):
    _timers[end] = name
    write_json(_TIMERS, list(_timers.items()))
    t = threading.Timer(max(0, end - time.time()), lambda: later(lambda: _rung(end), None, lambda: _off(end)))
    t.daemon = True
    t.start()


def _rung(end):
    """What he says when it is over; "" = it was stopped meanwhile."""
    name = _timers.get(end)
    return name and (line("timer", name=name) if time.time() - end < LATE else f"Your timer of {name} was over at {_clock(end)}.")


def _off(end):
    _timers.pop(end, None)
    write_json(_TIMERS, list(_timers.items()))


@does("timer.cancel")
def cancel(_=""):
    if not _timers:
        raise No("No timer is running.")
    text = files.heard["text"]
    every = list(_timers) if re.search(r"\b(?:all|both|every|timers)\b", text, re.I) else []
    fits = every or [end for end, name in _timers.items() if seconds(text) and name == said(seconds(text))] or list(_timers)[-1:]  # the one he names, else the one he set last
    names = [_timers[end] for end in fits]
    for end in fits:
        _off(end)
    return f"The timer{'s' * (len(names) > 1)} of {listed(names)} {'are' if len(names) > 1 else 'is'} off."


def timers():
    return [f"{name}, {said(round(end - time.time()))} left" for end, name in _timers.items() if end > time.time()]


# ---- reminders ----
def _read(text):
    """(the moment, his words for it, what is left of the text), or (0, what is missing, "")."""
    if (cut := re.search(rf":\s+|\s+(?=(?:to|about|that)\s+(?!{days.HOUR}\b))", text, re.I)) and (got := _read(text[:cut.start()]))[0]:  # "at six to pack for tomorrow" is not tomorrow; "ten to six" is no task
        return *got[:2], text[cut.end():]
    if m := re.search(r"\bin\s+((?:[\w.]+[\s-]+){1,6}?(?:hours?|minutes?|mins?|seconds?|days?)(?: and (?:a half|[\w.]+ (?:minutes?|seconds?)))?)\b", text, re.I):
        if seconds(m[1]) and not ("day" in m[1] and days.moment(text)[0]):  # "in two days at nine"
            return time.time() + seconds(m[1]), [m[0]], text.replace(m[0], "", 1)
    if iso := re.search(r"\b(\d{4}-\d\d-\d\d)[ t,]+(\d\d?:\d\d)\b", text, re.I):
        return datetime.datetime.strptime(f"{iso[1]} {iso[2]}", "%Y-%m-%d %H:%M").timestamp(), [iso[0]], text.replace(iso[0], "", 1)
    at, words = days.moment(text)
    if not at:
        return 0, words, ""
    for w in words:
        text = text.replace(w, "", 1)
    return at.timestamp(), words, text


def when(text):
    """(the moment, what is left of the text) in "in 20 minutes: call mom" or "tomorrow at half past six to eat", or (0, what is missing)."""
    at, words, left = _read(text)
    return (at, left) if at else (0, words)


def timed(what, said):
    """The reminder as the model wrote it, with the time out of his own sentence when it was left out. "Remind me at seven to go to the gym" was written "go to the gym" every second time, and he had to say it three times (30 December);
    of "at nine to call about the ten o'clock meeting" only the ten was left. When he puts himself right ("at seven, no, at eight") the model knows better."""
    (at, written, _), (his, words, _) = _read(what), _read(said)
    over = bool(at) and at <= datetime.datetime.now().timestamp() < his  # he wrote a date of his own ("2026-12-30 20:00" on 1 January): "at eight" was refused as past
    if not his or all(w.strip().lower() in what.lower() for w in words) or at and not over and (abs(at - his) < 60 or any(w.strip().lower() not in said.lower() for w in written)):
        return what
    for w in written if over else ():
        what = what.replace(w, "", 1)
    rest = said
    for w in words:
        rest, what = rest.replace(w, " ", 1), re.sub(re.escape(w.strip()), "", what, count=1, flags=re.I)
    if re.search(r"\b(?:no|not|wait|sorry|actually|mean|rather|instead)\b", said, re.I) and _read(rest)[0]:
        return what
    return f"{' '.join(w.strip() for w in words)}: {what.strip(' :,')}"


@does("remind.set")
def remind(what):
    at, text = when(what)
    missing = text if not at else ""
    text = re.sub(r"^\W*(?:(?:to|about|that)\b\s*)?|[\s:,.]+$", "", " ".join((text if at else what).split()), flags=re.I)
    half = dict(_half) if time.time() < _half.get("until", 0) else {}  # "remind me in ten minutes" - "What shall I remind you of?" - "to call my mother"
    _half.clear()
    if not at and half.get("at", 0) > time.time():
        at = half["at"]
    elif at and not text and half.get("text"):
        at, text = when(f"{half['text'].replace(':', ' ')} {what}")  # with the day he had said: "on saturday: call mom" - "At what time, sir?" - "at ten"
        text = re.sub(r"^\W*(?:(?:to|about|that)\b\s*)?|[\s:,.]+$", "", " ".join(text.split()), flags=re.I) if at else ""
    if at and at <= datetime.datetime.now().timestamp():  # the clock that days.py reads too: in the tests it stands still, and every reminder there was "in the past"
        raise No("That's in the past already. When should I remind you?")
    if not at or not text:
        _half.update({"until": time.time() + 120} | ({"at": at} if at else {"text": what}))
        raise No("What should I remind you of?" if at else "At what time?" if missing == "hour" else "When?")
    write_json(_FILE, sorted([*read_json(_FILE, []), {"at": at, "text": text}], key=lambda r: r["at"]))
    day = _clock(at)
    return f"I'll remind you {'at ' if day[0].isdigit() else '' if day.startswith('tomorrow') else 'on '}{day}: {text}."  # with the task: a word heard wrongly is noticed now, not when it rings


def _clock(at):
    day = datetime.date.fromtimestamp(at)
    today = datetime.date.today()
    return time.strftime("%H:%M", time.localtime(at)) if day == today else time.strftime("tomorrow at %H:%M" if day == today + datetime.timedelta(days=1) else "%A %d %B at %H:%M", time.localtime(at))


@does("remind.list")
def reminders(_=""):
    rows = read_json(_FILE, [])
    return "; ".join(f"{_clock(r['at'])}: {r['text']}" for r in rows[:6]) + "." if rows else "No reminders."


@does("remind.cancel")
def forget(what):
    rows = read_json(_FILE, [])
    if not rows:
        raise No("There are no reminders.")
    words = set(re.findall(r"\w{3,}", what.lower())) - {"the", "reminder", "reminders", "about", "that", "this", "one", "last", "current", "for", "next", "first", "only", "today"}
    at = when(what)[0]  # "the one at seven"
    fits = rows if "all" in words or not words and not at and len(rows) == 1 else [r for r in rows if at and abs(r["at"] - at) < 60] or [r for r in rows if at and not days.named(what) and min((r["at"] - at) % 43200, (at - r["at"]) % 43200) < 60] or [r for r in rows if words & set(re.findall(r"\w{3,}", r["text"].lower()))]
    if not fits or len(fits) > 1 and "all" not in words:
        raise No(f"{'Which one' if len(rows) > 1 else 'I have only this one'}: {listed(r['text'] for r in rows[:5])}{'?' if len(rows) > 1 else '.'}")
    write_json(_FILE, [r for r in rows if r not in fits])
    return f"I took {'it' if len(fits) == 1 else 'them'} off the list: {listed(r['text'] for r in fits[:5])}."  # nothing of it can be seen, so he says what is gone


def _reminded(r):
    """What he says; "" = it was taken away while it waited. It stays in the file until he has heard it."""
    if r not in read_json(_FILE, []):
        return ""
    return line("reminder", what=r["text"]) if time.time() - r["at"] < LATE else f"A reminder for {_clock(r['at'])}: {r['text']}."


def _heard(r):
    write_json(_FILE, [x for x in read_json(_FILE, []) if x != r])


def watch():
    """Says what is due, for as long as Jarvis runs. First the timers from before a restart; what was over more than half a day ago means nothing any more."""
    for end, name in read_json(_TIMERS, []):
        if end > time.time() - 43200:
            _set(end, name)
    while True:
        for r in read_json(_FILE, []):
            if r["at"] <= time.time() and r not in _due:
                _due.append(r)
                later(lambda r=r: _reminded(r), None, lambda r=r: _heard(r))
        time.sleep(5)


def _counted():
    """"How many days until the tenth?" is no sum and more than the time: the answer, or ""."""
    text = files.heard["text"]
    counted = days.told(text) if re.search(r"\b(?:days?|dates?|weeks?|long|until|till|when)\b", text, re.I) else ""
    return f"{counted[0].upper()}{counted[1:]}.".replace("; ", ", and ") if counted else ""


@does("time")
def now(_=""):
    if counted := _counted():
        return counted
    return time.strftime("It's %H:%M, %A %d %B.").replace(" 0", " ")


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


_AT = r"\d{1,2}:\d\d(?:\s*[ap]\.?m\.?)?"


def _times(what):
    """"3:40 + 2 hours 35 minutes" -> "6:15", "18:15 - 3:40" -> "14 hours and 35 minutes"; "" = no sum of times."""
    if not (m := re.fullmatch(rf"\s*({_AT}|.*?[a-z])\s*([-+−])\s*({_AT}|.*?[a-z])[\s=?]*", what, re.I)):
        return ""

    def read(text):  # (seconds, is it an hour of the clock)
        if not re.fullmatch(_AT, text, re.I):
            return seconds(text), False
        at, _ = days.moment(f"at {text}", datetime.datetime(2000, 1, 1))
        return (at.hour * 3600 + at.minute * 60, True) if at else (0, False)
    (a, from_clock), plus, (b, to_clock) = read(m[1]), m[2] == "+", read(m[3])
    if not (a or from_clock) or not (b or to_clock) or to_clock and (plus or not from_clock):
        return ""
    total = a + b if plus else a - b
    if from_clock and not to_clock:
        return f"{total % 86400 // 3600}:{total % 3600 // 60:02d}" + (" the next day" if total >= 86400 else " the day before" if total < 0 else "")
    return said(total % 86400 if from_clock else abs(total))


@does("calc")
def calc(what):
    if answer := _times(what):
        return f"That's {answer}."
    text = re.sub(r"(\d+(?:\.\d+)?)\s*(?:%|percent)\s*(?:of|\*|x)", r"(\1/100)*", what.lower())
    text = re.sub(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", r"(\1/100)", text)
    text = re.sub(r"sqrt\s*(?:of\s*)?\(?\s*([\d.]+)\s*\)?", r"((\1)**0.5)", re.sub(r"(?<=\d),(?=\d{3})", "", text))
    text = text.replace("^", "**").replace("×", "*").replace("÷", "/").replace("−", "-").rstrip("=? ")
    text = re.sub(r"(?<=[\d)])\s*x\s*(?=[\d(])", "*", text)
    try:
        v = _value(ast.parse(text, mode="eval").body)
    except ZeroDivisionError:
        return "Nobody divides by zero, not even me."
    except (ValueError, SyntaxError, KeyError, TypeError, OverflowError):
        if counted := _counted():
            return counted
        raise No("I couldn't work that out.") from None
    if v.denominator == 1 and abs(v) < 10 ** 15:
        return f"That's {int(v):,}."
    short = f"{float(v):,.4g}" if abs(v) < 1 or abs(v) >= 10 ** 15 else f"{float(v):,.2f}".rstrip("0").rstrip(".")
    return f"That's {'' if Fraction(short.replace(',', '')) == v else 'about '}{short}."
