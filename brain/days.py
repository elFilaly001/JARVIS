"""The days and hours he names, counted by code: "the fifth of January", "next Friday", "in two weeks", "at half past six".

In his head the model gets days wrong, and is sure of it: "the fifth of January is a Thursday" (30 December 2026; it is a Tuesday).
And until then no reminder with an hour in words was ever set ("at six to eat": "When, sir?"), and "on Friday at 9" rang the same evening.
"""
import calendar
import datetime
import re

_MONTHS, _WEEK = [m.lower() for m in calendar.month_name[1:]], [d.lower() for d in calendar.day_name]
_FIRST = "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split()
_ONE = "one two three four five six seven eight nine ten eleven twelve".split()
ORDER = {w: n for n, w in enumerate(_FIRST, 1)} | {f"twenty {w}": 20 + n for n, w in enumerate(_FIRST[:9], 1)} | {"thirtieth": 30, "thirty first": 31}
COUNT = {w: n for n, w in enumerate(_ONE + "thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split(), 1)} | {"thirty": 30, "a": 1, "an": 1, "a couple of": 2}


def _any(words):
    return "|".join(re.escape(w).replace(r"\ ", r"[\s-]") for w in sorted(words, key=len, reverse=True))


_NTH = rf"(?:\d{{1,2}}(?:st|nd|rd|th)?|{_any(ORDER)})"
_MONTH = "(?:" + "|".join(f"{m[:3]}(?:{m[3:]})?" if len(m) > 4 else m for m in _MONTHS) + ")"
_YEAR = r"(?:,?\s+(?P<year>\d{4}))?"
_FEAST = {"christmas eve": (12, 24), "christmas": (12, 25), "new year's eve": (12, 31), "new years eve": (12, 31), "new year's day": (1, 1), "new year": (1, 1)}
_WAYS = [re.compile(rf"\b(?:on\s+)?(?:{way})\b", re.I) for way in (
    rf"(?:the\s+)?(?P<nth>{_NTH})\s+(?:of\s+)?(?P<month>{_MONTH}){_YEAR}", rf"(?P<month>{_MONTH})\s+(?:the\s+)?(?P<nth>{_NTH}){_YEAR}", rf"(?P<feast>{_any(_FEAST)})(?:\s+day)?",
    r"(?P<near>the day after tomorrow|the day before yesterday|tomorrow|yesterday)", rf"in\s+(?P<many>\d+|{_any(COUNT)})\s+(?P<unit>day|week|month)s?(?:'?\s+time)?", rf"(?P<many>\d+|{_any(COUNT)})\s+(?P<unit>day|week|month)s?\s+(?P<ago>ago|from now)",
    rf"(?:(?P<which>last|next|this|this coming|the coming)\s+)?(?P<weekday>{'|'.join(_WEEK)})", rf"the\s+(?P<alone>\d{{1,2}}(?:st|nd|rd|th)|{_any(set(ORDER) - {'first', 'second', 'third'})})(?=\s*(?:[,.?!:]|$|at\b))", rf"(?:(?<=until )|(?<=till )|(?<=before ))(?P<only>{_MONTH})")]
_PAST = re.compile(r"\b(?:last|ago|since|was|were|did)\b", re.I)


def _number(word, words):
    return int(re.sub(r"\D", "", word)) if word[0].isdigit() else words[re.sub(r"[\s-]+", " ", word.lower())]


def _months(day, n):
    year, month = divmod(day.year * 12 + day.month - 1 + n, 12)
    return datetime.date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))


def _day(got, today, past):
    """The day behind one of the _WAYS. Without a year it is the next one, or the one before when he speaks of the past."""
    if near := got.get("near"):
        return today + datetime.timedelta({"tomorrow": 1, "yesterday": -1}.get(near.lower(), 2 if "after" in near.lower() else -2))
    if many := got.get("many"):
        n = _number(many, COUNT) * (-1 if (got.get("ago") or "").lower() == "ago" else 1)
        return _months(today, n) if got["unit"].lower() == "month" else today + datetime.timedelta(n * (7 if got["unit"].lower() == "week" else 1))
    if weekday := got.get("weekday"):
        at = _WEEK.index(weekday.lower())
        if past or (got.get("which") or "").lower() == "last":
            return today - datetime.timedelta((today.weekday() - at) % 7 or 7)
        return today + datetime.timedelta((at - today.weekday()) % 7 or 7)
    if alone := got.get("alone"):
        nth, step = _number(alone, ORDER), -1 if past else 1
        tries = (_months(today.replace(day=1), step * n) for n in range(13))
        return next(d.replace(day=nth) for d in tries if nth <= calendar.monthrange(d.year, d.month)[1] and (d.replace(day=nth) - today).days * step > 0)
    if only := got.get("only"):  # "until March" = until its first day
        got = {"month": only, "nth": "1"}
    month, nth = _FEAST[got["feast"].lower()] if got.get("feast") else (next(n for n, m in enumerate(_MONTHS, 1) if m.startswith(got["month"].lower()[:3])), _number(got["nth"], ORDER))
    if got.get("year"):
        return datetime.date(int(got["year"]), month, nth)
    years = range(today.year, today.year - 9, -1) if past else range(today.year, today.year + 9)
    all_ = [datetime.date(y, month, nth) for y in years if nth <= calendar.monthrange(y, month)[1]]
    return next(d for d in all_ if (d <= today if past else d >= today))


def named(text, today=None, past=None):
    """[(his words, the day)], in the order he says them. past = does he speak of what was? None = his words say it."""
    today, past, found = today or datetime.date.today(), bool(_PAST.search(text)) if past is None else past, []
    for way in _WAYS:
        for m in way.finditer(text):
            if any(m.start() < end and begin < m.end() for begin, end, _ in found):
                continue
            try:
                found.append((*m.span(), _day(m.groupdict(), today, past)))
            except (ValueError, StopIteration, OverflowError, KeyError):
                continue  # the 31st of February
    return [(text[begin:end], day) for begin, end, day in sorted(found)]


def far(day, today=None):
    """"in 6 days", "3 days ago"."""
    n = (day - (today or datetime.date.today())).days
    if n in (-1, 0, 1):
        return ("yesterday", "today", "tomorrow")[n + 1]
    weeks, rest = divmod(abs(n), 7)
    more = f" ({weeks} weeks{f' and {rest} day' + 's' * (rest > 1) if rest else ''})" if weeks > 1 else ""
    return f"in {n} days{more}" if n > 0 else f"{-n} days ago{more}"


def told(text, now=None):
    """What there is to know about the days and the hour in his question, or "": "the fifth of January is Tuesday 5 January, in 6 days"."""
    now = now or datetime.datetime.now()
    found = named(re.sub(r"\bon (?=\w)", "", text), now.date())
    if len(found) > 1:
        found = [(words, day) for words, day in found if words.lower() not in _WEEK]  # "is the 14th of July a Friday?"
    rows = []
    for words, day in found:
        year = f" {day.year}" if abs((day - now.date()).days) > 300 else ""
        rows.append(f"{words} is {day:%A} {day.day} {day:%B}{year}" + f", {far(day, now.date())}" * (words.lower() not in ("tomorrow", "yesterday")))
    at, _ = moment(text, now)
    if at and re.search(r"\b(?:until|till|before|left|how long)\b", text, re.I):
        hours, minutes = divmod(round((at - now).total_seconds() / 60), 60)
        rows.append(f"until {at:%A %H:%M} it is " + " and ".join(f"{n} {word}{'s' * (n != 1)}" for n, word in ((hours, "hour"), (minutes, "minute")) if n))
    return "; ".join(rows)


# ---- the hour ----
HOUR, _MINUTES = rf"(?:\d{{1,2}}|{_any(_ONE)})", {"five": 5, "ten": 10, "quarter": 15, "a quarter": 15, "twenty": 20, "twenty five": 25, "half": 30}
_PART = r"(?:\s+(?:in the|this|at)?\s*(?P<part>morning|afternoon|evening|night|tonight))?"
_CLOCK = [re.compile(rf"\b{way}{_PART}(?!\w|[.:]\d)", re.I) for way in (
    rf"(?:at\s+)?(?P<min>{_any(_MINUTES)}|\d{{1,2}})\s+(?P<side>to|past)\s+(?P<hour>{HOUR})(?:\s*(?P<half>[ap]\.?m\b\.?))?", r"(?:at\s+)?(?P<name>noon|midday|midnight)",
    rf"(?P<at>at\s+)?(?P<hour>{HOUR})(?:[:.](?P<min>[0-5]\d)|[\s-](?P<min2>fifteen|thirty|forty[\s-]five))?(?:\s*(?P<half>[ap]\.?m\b\.?)|\s*(?P<clock>o'?\s?clock))?")]


_BESIDE = re.compile(rf"\b(?:(?:this|in\s+the|tomorrow|yesterday|{'|'.join(_WEEK)})\s+(?P<part>morning|afternoon|evening|night)|(?P<now>tonight))\b", re.I)  # "friday evening at 8", "tonight at nine"


def _hour(text):
    """(hour, minute, is it clear which half of the day, the words) or None. A bare number is an hour only after "at"."""
    for way in _CLOCK:
        for m in way.finditer(text):
            got = m.groupdict()
            if got.get("name"):
                return (0 if got["name"].lower() == "midnight" else 12), 0, True, m
            if "side" not in got and not (got["at"] or got["min"] or got["half"] or got["clock"] or got["part"]):
                continue
            hour, least = _number(got["hour"], COUNT), (got["min"] or got.get("min2") or "0").lower()
            minute = int(least) if least.isdigit() else {"fifteen": 15, "thirty": 30}.get(least) or _MINUTES.get(re.sub(r"[\s-]+", " ", least), 45)
            beside = _BESIDE.search(text)
            part, half = (got["part"] or beside and (beside["part"] or beside["now"]) or "").lower(), (got["half"] or "").lower()[:1]
            if hour > 23 or minute > 59:
                continue
            if hour == 12 and (half == "a" or part in ("night", "tonight")):
                hour = 0
            elif hour < 12 and (half == "p" or part in ("afternoon", "evening", "tonight") or part == "night" and hour > 4):
                hour += 12
            if (got.get("side") or "").lower() == "to":
                hour, minute = (hour - 1) % 24, 60 - minute
            return hour, minute, bool(half or part) or hour > 12 or hour == 0, m
    return None


def moment(text, now=None):
    """(the moment he names, his words for it as places in the text) or (None, what is missing: "day" or "hour")."""
    now, hour = now or datetime.datetime.now(), _hour(text)
    days = named(text, now.date(), past=False)
    if not hour:
        if days and re.match(r"in\b", days[0][0], re.I):  # "in two weeks": at this hour
            return datetime.datetime.combine(days[0][1], now.time()).replace(second=0, microsecond=0), [days[0][0]]
        return None, "hour" if days else "day"
    h, minute, clear, m = hour
    if days:
        h += 12 * (not clear and 1 <= h < 6)  # nobody means three at night
        beside = [b[1] or b[2] for b in _BESIDE.finditer(text) if b.start() >= m.end() or b.end() <= m.start()]
        return datetime.datetime.combine(days[0][1], datetime.time(h, minute)), [m[0], *(f"{days[0][0]} {b}" for b in beside), days[0][0]]
    at = now.replace(hour=h, minute=minute, second=0, microsecond=0)
    words = [m[0], *(b[0] for b in _BESIDE.finditer(text) if b.start() >= m.end() or b.end() <= m.start())]
    if at <= now and not clear and 0 < h < 13 and now < (later := at.replace(hour=0 if h == 12 else h + 12) + datetime.timedelta(h == 12)):
        at = later
    at += datetime.timedelta(at <= now)
    if not clear and 0 < at.hour < 6 and at - now > datetime.timedelta(hours=6):  # "at three", said at four in the afternoon
        at += datetime.timedelta(hours=12)
    return at, words
