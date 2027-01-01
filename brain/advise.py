"""What he recommends when nobody tells him what to do: "I'm bored", "what should I work on?", "it's so slow today" (user, 1 January 2027: "he should recommend things").

    Advice.of(mind, text, done)   what he says: ONE thing he would do now and why, then "Should I ...?". A yes does it, "something else" gets another one. "" = there is nothing to recommend

Nobody lists such sentences: the model says itself that it has nothing to answer but something to recommend (`SIGN`, behind mind.TALK and mind.CHAT), and so does a form of the kind "unclear".
He chooses from what there is (hands.has: games, music, projects) and from his actions; code looks whether it exists and whether it may be offered. What only tells him something is done first ("my PC is slow"), and then he recommends with what he saw.
What takes nothing away is done at once when he only left open WHAT it shall be ("put something calm on"). All else waits for a yes.
"""
import re
import time

from body import clock
from body.common import MANNER, line, log, no_sir

from . import examples, llm

FRESH = 120  # so many seconds "no, something else" belongs to what he recommended
SIGN = "ADVISE"
ASKS_FOR_IT = (f" But does he ask what he should do, play, watch, hear or make, leave the choice to you, not know what he wants, or complain of something that you could do something about (he is bored or tired, can't concentrate, forgets things, doesn't get something, something doesn't work, is slow, loud, broken, ugly or too much)? "
               f"Then write no answer and ask nothing back, write only the word {SIGN}: you will recommend him one thing, and do it when he says yes.")
AT_ONCE = {"music.play", "music.next", "music.search", "video.play", "video.next", "site.open", "app.open", "project.open", "folder.open", "window.focus", "pc.lock"}  # opens or plays something, and takes nothing away
NEVER = {"terminal.migrate", "terminal.reset", "terminal.closeall", "update.system", "update.full", "update.app", "memory.forget", "self.update", "self.accept", "file.undo", "build.drop", "routine.keep", "self.myvoice", "pc.restart"}  # nobody wants these recommended
LOOKS = {"terminal.error", "error.more", "file.read", "screen.look", "pc.health", "pc.disk", "project.running", "docker.status", "steam.status", "remind.list"}  # what he can look at before he recommends
TELLS = {"news.list", "chess.review", "chess.scan", "day.brief"}  # only tells something too, but something he may want to hear
# What he can't know and likes to say: "You've been grinding on Dor all day", at six in the evening, about somebody who had played
OFFERS = re.compile(r"\bI (?:can|could) (?:also )?(?:help|fix|do|check|look|show|open|play|start|keep)\b", re.I)  # "I can fix it for you": that is what the question behind it says
MADE_UP = re.compile(r"\ball (?:day|morning|afternoon|evening|night|week)\b|\bfor hours\b|\bsince this morning\b", re.I)
ADVICE = """No FORM now, but ADVICE. He didn't say what he wants you to do: he leaves it to you, can't decide, or only says how it is. Never ask him what he means. Be the friend who decides: pick the ONE thing you would do for him now.
- behind = what is behind his words, in a few words, and the fact above that your reason comes from. Mind the window in front, the hour, the talk, and what he does on most days.
- look = an action that only tells something, when your advice depends on what you don't know yet: what the error in his terminal is, what the open file or the window in front shows, why the computer is slow . Something of his that is broken, ugly, slow, loud or not understood you look at first, always. Empty when enough stands above, or when you looked already.
- do and what = the one action that does what you recommend and helps with just what he said, with a real name in "what" that stands above (one game, one artist or song he knows, one project, a time and a task, or just the change in the file that you would make). Is it about something that isn't there yet, then it is made new: build.site, with what it needs first. Empty only when no action helps with it: then your advice is for himself (stand up, tell me right away what you must not forget). Does he ask which tool, language or way to take for his work, then name the one you would take, and do is empty.
- world = true when what he can't decide or doesn't know is no matter of this computer: something in his life (never how he feels now), his work, money, a thing to buy, to begin or to make that needs knowledge from outside. Also when he wants an idea for something new of his own, or turned one down: a good one comes from what there is already out there and what people miss. Then look, do and say stay empty: you find out on the internet and talk it through with him.
- now = true only when he told you to do something and left open just WHAT ("put something on", "surprise me"). When he only says how he feels or asks you what to do, it is false.
- say = one or two short sentences, spoken aloud to him: what you recommend, by its name, and your reason for it. The reason is a fact you can point at above, or what you saw: how long he hasn't played it, what he did last, the hour, a number. You don't know what he did all day, how he slept or how he feels: say nothing of that unless he said it. No question in it, no list, no "maybe", no second choice, and nothing you could do besides. Don't say that you do it or did it."""
HEARD_WRONG = "\n- Does his sentence break off in the middle, or are his words so broken that nobody can tell what it is about? Then leave do and say empty and world false: he is asked again."
NO_MORE = "\n- HE DID NOT WANT what you recommended before: take something of another kind, and say nothing about the old one. Does he want nothing at all any more, leave do and say empty."


_HOLE = {"something", "anything", "whatever", "some"}
_ANYHOW = {"make", "change", "improve", "fix", "it", "this", "that", "the", "a", "bit", "file", "code", "page", "open", "better", "nicer", "good", "nice", "best", "more", "look", "so", "please"}


def left_open(steps):
    """"Play something calm" and "make it better" are orders with a hole in them: Spotify would be searched for "something calm", and the file changed somehow. Then he chooses."""
    return any(a in AT_ONCE | {"game.start"} and set(examples.plain(w).split()) & _HOLE or a in ("file.edit", "build.add") and w and set(examples.plain(w).split()) <= _ANYHOW | _HOLE for a, w in steps)


class Advice:
    def __init__(self):
        self.before = []  # (when, step)
        self.forget()

    def forget(self):
        self.offered, self.at, self.about = [], 0.0, ""

    def earlier(self):
        """What he recommended in the last hours: the same game each time he is bored is no advice."""
        self.before = [(at, s) for at, s in self.before if time.time() - at < 12 * 3600][-6:]
        return [s for _, s in self.before if s not in self.offered]

    def fresh(self):
        return bool(self.offered) and time.time() - self.at < FRESH

    def of(self, mind, text, done, broken=False):
        """done = what was done for this sentence: what he looks at is written down there. broken = his words may have been heard wrongly: then there may be nothing to recommend."""
        from .mind import ACTIONS, only_looks  # noqa: PLC0415  (it needs this one first)
        again, began = self.fresh(), time.time()
        if not again:
            self.forget()
        self.about = self.about or text
        may = [a for a, row in ACTIONS.items() if row[0] in ("free", "order", "own") and a not in NEVER | LOOKS and (a in TELLS or not only_looks(a))]
        looks = sorted(LOOKS)
        seen, problem = "", ""
        for _ in range(3):
            got = self._ask(mind, text, seen, problem, broken, again, may, [] if seen else looks)
            if got.get("world"):
                return mind.matter.begin(mind, text)
            if got["do"] in ("self.learn", "self.guide"):  # HE wants to learn something: "Should I study music theory?" helps nobody who said that
                mind._run([("self.guide", self.about if again else text)], done)
                if not (done and done[-1][0] == "self.guide"):
                    return " " if mind.instead else line("left")  # he said no to the question, or something else: that is heard next
                said, done[-1] = done[-1][2], (*done[-1][:2], "")
                return said or " "  # "" would be: nothing to recommend
            if got.get("look") and not seen:
                well, seen = mind.hands.do(got["look"], "")
                done.append((got["look"], "", ""))
                seen = f"{got['look']}: {seen or 'nothing to see'}" + " (that didn't work)" * (not well)
                continue
            say, step = _plain(got["say"], self.about + text), None
            if got["say"] and (not say or MADE_UP.search(got["say"]) and not MADE_UP.search(self.about + text) and not problem):
                problem = "say was only a question, or something you can't know. Say what you recommend, and a reason that stands above"
                continue
            if got["do"] and not (got["do"] == "remind.set" and not clock.when(got["what"])[0]):  # without an hour it can only be said: "tell me what you keep forgetting, and I'll remind you"
                good, problem = mind._checked([{"do": got["do"], "what": got["what"].strip(" .?")}], [])
                step = good[0] if good else None
                if not step or step in self.offered:
                    problem = problem or "you recommended just that before"
                    continue
            if not say:
                return ""
            now = got["now"] and bool(step) and step[0] in AT_ONCE
            if step and step[1] and step[0] in AT_ONCE | {"game.start"} and step[1].split()[0].lower() not in say.lower():
                say = f"{step[1]}. {say}"  # "You've only played four of their songs": of whose?
            before, self.offered = self.offered, [*self.offered, step or ("", say)]
            if answer := mind.offer(say, step, now, done):
                self.at = time.time()
                self.before += [(self.at, step)] * bool(step)
                log(f"ADVICE {self.at - began:.1f} s: {step[0] if step else 'in words'}{f', after a look: {done[-1][0]}' if seen else ''}")
                return answer
            self.offered, problem = before, f"{' '.join(step)} can't be done now"
        return ""

    def _ask(self, mind, text, seen, problem, broken, again, may, looks):
        messages = mind._messages(text, [], "", alike=False)
        more = [mind.hands.has()]
        if mind.habits and (usual := mind.habits.words()):
            more.append("ON MOST DAYS\n" + usual)
        if again:
            more.append("YOU RECOMMENDED BEFORE, AND HE DID NOT WANT IT\n" + "\n".join(" ".join(s).strip() for s in self.offered) + f'\nIt began with his words: "{self.about}"')
        if earlier := self.earlier():
            more.append("RECOMMENDED BY YOU EARLIER TODAY, so take another one when you can: " + "; ".join(" ".join(s).strip() for s in earlier))
        if seen:
            more.append(f"YOU LOOKED JUST NOW\n{seen}")
        if problem:
            more.append(f"YOUR LAST ADVICE CAN'T BE USED: {problem}")
        messages[1]["content"] += "\n\n" + "\n\n".join(filter(None, [*more, ADVICE + HEARD_WRONG * broken + NO_MORE * again, MANNER["who"], "ADVICE:"]))
        short = lambda most: {"type": "string", "maxLength": most}  # noqa: E731
        rows = {"behind": short(160), **({"look": {"enum": ["", *looks]}} if looks else {}), "do": {"enum": ["", *may]}, "what": short(120), **({"world": {"type": "boolean"}} if mind._may_search() else {}), "now": {"type": "boolean"}, "say": short(260)}
        return llm.form(messages, {"type": "object", "additionalProperties": False, "required": list(rows), "properties": rows}, 350, tell=mind.tell)


def _plain(say, said=""):
    """What may be spoken of it: no question (that one comes from code), not like a waiter, nothing he can't know, two sentences."""
    from .mind import PROMISE, SERVES, aloud  # noqa: PLC0415
    lines = [x for x in no_sir(aloud(say)).replace("? ", "?\n").replace(". ", ".\n").replace("! ", "!\n").splitlines() if x and not x.rstrip().endswith("?") and not SERVES.search(x) and not OFFERS.search(x) and not PROMISE.match(x) and not (MADE_UP.search(x) and not MADE_UP.search(said))]
    return " ".join(lines[:2])
