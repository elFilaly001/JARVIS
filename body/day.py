"""His day in a few sentences: reminders, what waits for a yes, the computer, three headlines. The idea is from OpenJarvis (its "morning digest"), without mail or calendar: he has neither here."""
import datetime
import shutil
import time

from . import clock, news, watch
from .common import No, does, offers, read_json, size


@does("day.brief")
def brief(_=""):
    night = datetime.datetime.combine(datetime.date.today() + datetime.timedelta(days=1), datetime.time()).timestamp()
    rows = read_json(clock._FILE, [])
    today = [r for r in rows if r["at"] < night]
    said = [f"It's {time.strftime('%A')}, {time.strftime('%H:%M')}, sir."]
    said.append("Today: " + "; ".join(f"{clock._clock(r['at'])}, {r['text']}" for r in today[:4]) + "." if today else f"No reminders today{f'; the next is {clock._clock(rows[0]["at"])}, {rows[0]["text"]}' if rows else ''}.")
    from workshop import alone  # noqa: PLC0415  (the workshop needs the body first)
    if told := alone.news():
        said.append(told)
    if offers:
        said.append(f"This still waits for your yes: {offers[-1][0]}")
    trouble = watch.problems()
    said.append(" ".join(trouble.values()) or f"The computer is fine, with {size(shutil.disk_usage('/').free)} free on the disk.")
    try:
        said.append("In the news: " + news.headlines(most=3))
    except No:
        said.append("The news sites don't answer.")
    return " ".join(said)
