"""Jarvis: hears, understands, does, answers.

    .venv/bin/python jarvis.py          with microphone and voice
    .venv/bin/python jarvis.py --text   typed, no microphone

Here is only the way of one sentence and when he listens. What was meant is decided in brain/, what can be done stands in body/ and workshop/, sound is in voice/.
"""
import argparse
import collections
import contextlib
import fcntl
import itertools
import os
import random
import re
import signal
import subprocess
import sys
import threading
import time
import traceback

import popup
from body import clock, common, focus, music, panel, updates, watch
from body.common import DO, MANNER, No, ROOT, STATE, busy, line, log, offers, waiting
from body.hands import Hands
from body.memory import _NEVER as PRIVATE
from brain import habits, llm, mind
from voice import name, quiet, singing
from workshop import alone, build, learn, model  # noqa: F401  (learn brings its own actions)

TALK = f"{STATE}/talk.txt"  # what was said, for the icon's "Show what was said". The last 400 lines, only for his eyes
QUIET_TALK = 7200  # seconds without a word: the conversation is over
AGAIN = "I didn't catch that. Should I?"  # to an answer he couldn't understand. Always the same words, like every question: a yes that comes late must fit it


_UH = re.compile(r"\W*(?:(?:uh+|um+|h+m+|er+|ah+|oh+)\W*)+", re.I)  # no answer to anything
_TO_HIM = re.compile(r"\b(?:uh+|um+|er+m?|h+m+)\b|^\W*(?:can|could|do|did|will|would|have|are|were) you\b.*\?|^\W*(?:what|which|how|where|why)\b.*\byou\b.*\?", re.I)  # never taken for singing. "Do you have access to ...?" was, on 29 December


class Status:
    """What he is doing, for the icon in the bar: a word every two seconds, never what was said."""

    def __init__(self):
        self.mode, self.sign = "starting", None
        threading.Thread(target=self._beat, daemon=True).start()

    def set(self, mode):
        self.mode = mode
        if self.sign:
            self.sign(mode)
        self._write()

    @contextlib.contextmanager
    def during(self, mode):
        before = self.mode
        self.set(mode)
        try:
            yield
        finally:
            self.set(before)

    def _write(self):
        with contextlib.suppress(OSError):
            common.write_json(f"{STATE}/status.json", {"pid": os.getpid(), "at": time.time(), "mode": self.mode, "busy": list(busy.values())})

    def _beat(self):
        while True:
            self._write()
            time.sleep(2)


class Jarvis:
    offered = 0.0  # when he asked something by himself and got no yes
    others, deaf = 0, 0.0  # focus mode: sentences in a row that were no orders; until when the model is not asked about such
    unheard, sure, order = None, "", ""  # (when, sentence, question) that got no answer; the question a late yes was for; the sentence he is busy with
    refused = False  # was the last answer a clear no? Silence is none: then the question stays open

    def __init__(self, typing):
        self.typing, self.hands, self.status = typing, Hands(), Status()
        build.meanwhile = self.say
        self.mind = mind.Mind(self.hands, ask=self.ask, speak=self.speak, habits=habits.Habits(f"{STATE}/habits.json", mind.SETTINGS["habit_days"]))
        self.mouth, self.silent, self.spoke = threading.Lock(), False, False
        self.last, self.hushed, self.stay = time.time(), False, True
        self.first = None  # when the first word of this answer was spoken
        self.ears = self.voice = None
        DO.update({"self.quiet": self.be_quiet, "self.sleep": self.sleep, "self.restart": self.restart, "self.status": self.report, "self.voice": self.sound_like, "self.accept": self.accept, "self.myvoice": self.my_voice})
        if not typing:
            from voice import listen, speak
            self.settings = listen.SETTINGS
            print("Loading the ears and the voice...", flush=True)
            self.voice = speak.Voice()
            names = [n for what in ("apps", "sites", "projects", "games") for n in self.hands.names(what)]
            self.ears = listen.Ears([*names, *(f"{p} project" for p in self.hands.names("projects")), *mind.SETTINGS["music"]])
            self.ears.other = self.not_him
            self.ears.whole = self.mind.whole
            if self.settings["popup"]:
                self.status.sign = self.ears.loud = panel.signs(popup.Popup().tell)
            threading.Thread(target=self.voice.prepare, daemon=True).start()

    # ---- his own actions ----
    def be_quiet(self, _=""):
        self.stay = False
        return ""

    def sleep(self, _=""):
        text = self.hands.heard_text()
        minutes = round(clock.seconds(text) / 60) or (self.settings["sleep_minutes"] if self.ears else 60)
        self.say(f"Okay. Asleep until {time.strftime('%H:%M', time.localtime(time.time() + minutes * 60))}.")  # before the microphone closes
        quiet.sleep(minutes)
        self.stay = False
        return ""

    def report(self, _=""):
        if busy:
            return f"I'm {common.listed(busy.values())}. {build.progress()}".strip()
        for _, action, what, well in reversed(self.hands.recent):
            if action.startswith("self.") or mind.only_looks(action):
                continue  # asked twice, the last thing was this very question
            return f"Nothing at the moment. The last thing was to {mind.told(action, what)}{'' if well else ', and that did not work'}."
        return "Nothing at the moment."

    def sound_like(self, what):
        if not self.voice:
            raise No("I'm not speaking now.")
        self.voice.change(what.strip().lower())
        return "Like this?"

    def not_him(self, sound):
        """Somebody else spoke. What was heard stands in the talk, so that a mistake can be seen."""
        self._keep("(another voice?)", self.ears.words(sound) or "(nothing clear)")
        self.status.set("waiting")

    def my_voice(self, what):
        """He says five sentences after me; only the numbers of his voice are kept."""
        if not self.ears:
            raise No("I can't hear you now. You are typing.")
        if re.search(r"every|any|forget|other|stop|all", what, re.I):
            return "I listen to everybody again." if self.ears.who.forget() else "I listen to everybody already."
        from voice.who import speech
        sounds, before = [], self.ears.who.voice
        self.voice.keep_low(True)
        self.ears.who.voice = None  # while he learns, everybody is heard
        try:
            for n, line in enumerate(self.settings["voice_lines"]):
                for again in (False, True):
                    self.say(f"{'Once more' if again else 'Say after me' if not n else 'And'}: {line}")
                    sound = None if self.hushed else self.ears.take(self.must_stop, 8)
                    if self.hushed or name.answer(self.ears.words(sound)) == "no":
                        raise No("Okay, I didn't learn it.")
                    if speech(sound) >= 1:
                        sounds.append(sound)
                        break
            if len(sounds) < 4:
                raise No("I didn't hear enough of you. Try it when it's quiet.")
            if not self.ears.who.learn(sounds):
                raise No("Those didn't sound like one voice. Try it when it's quiet, without music.")
            before = self.ears.who.voice
            return "I know your voice now. Other voices I'll ignore."
        finally:
            self.ears.who.voice = before
            self.voice.keep_low(False)

    def accept(self, _=""):
        if not offers:
            raise No("I have nothing open to say yes to.")
        offer = offers[-1]
        said = offer[1]() or ""  # when it can't be done now ("Docker isn't running"), it stays open
        offers[:] = [o for o in offers if o is not offer]
        return said

    def restart(self, _=""):
        """The same program anew, with the code as it is on the disk now; but only if that code loads."""
        if "update" in common.busy:
            raise No("I'm in the middle of an update. I'll restart when it's done, if you say it again.")
        done = subprocess.run([sys.executable, "-c", "import jarvis"], cwd=ROOT, capture_output=True, text=True, timeout=90)
        if done.returncode:
            log(f"RESTART refused: {done.stderr.strip().splitlines()[-1][:200]}")
            raise No("My new code has a mistake in it, so I kept the old one running. It's in my log.")
        self.say(line("restart"))
        if "build" in common.busy:
            common.write(build.GO_ON, "")
        if self.ears:
            self.ears.close()
        sys.stdout.flush()
        os.execv(sys.executable, [sys.executable, "-u", os.path.join(ROOT, "jarvis.py"), *sys.argv[1:]])

    # ---- speaking ----
    def say(self, text):
        self.silent = False
        if not text:
            return
        text = common.no_sir(text)
        self._keep("Jarvis", text)
        print(f"JARVIS: {text}", flush=True)
        self._aloud(text)

    def _aloud(self, text):
        self.first = self.first or time.time()
        if self.voice and not self.hushed:
            with self.mouth, self.status.during("speaking"):
                if not self.voice.say(text, self.must_stop, self.ears.listen_over):
                    self.hushed = True  # "Jarvis, stop": the rest of this request is only written

    def speak(self, sentences):
        """An answer that is still being written: he begins with the first sentence. Gives the whole text."""
        said, broke = [], []

        def each():
            try:
                for one in sentences:
                    self.silent = False
                    said.append(one)
                    yield one
            except Exception as problem:  # it is read in the thread of the voice: brought back here
                broke.append(problem)
        lines = each()
        first = [*itertools.islice(lines, 1)]  # waited for here, so that "One moment." can still be said
        lines = itertools.chain(first, lines)
        if first and self.voice and not self.hushed:
            self._aloud(lines)
            if self.hushed:
                self.mind.matter.turn += 1  # "Jarvis, stop": what he is still finding out ends at its next step
        else:
            collections.deque(lines, maxlen=0)
        if broke and not said:
            raise broke[0]
        if broke:  # in the middle of it: until 1 January 2027 he just fell silent, and nobody knew why
            log(f"BROKE OFF after {len(said)} sentences: {type(broke[0]).__name__}: {str(broke[0])[:200]}")
            said.append(line("broke_off"))
            if self.voice and not self.hushed:
                self._aloud([said[-1]])
        self.spoke, text = True, " ".join(said)
        self._keep("Jarvis", text)
        print(f"JARVIS: {text}", flush=True)
        return text

    def _heard_you(self, named):
        """A word while he thinks, so that you know he heard you. Quick orders are done before it; without his name he waits longer, it may have been talk in the room."""
        if not self.voice:
            return []

        def word(text):
            with self.mouth:
                if self.silent and not self.hushed:
                    self.voice.say(text, self.must_stop)
        if self.mind.strict:
            return []
        self.silent = True
        timers = [threading.Timer(self.settings["word_after"] * (1 if named else 2), word, [line("wait")]), threading.Timer(11, word, [line("still")])]
        for t in timers:
            t.daemon = True
            t.start()
        return timers

    def must_stop(self):
        return bool(self.ears and quiet.why(self.settings["call_apps"]))

    @staticmethod
    def _keep(who, text):
        rows = common.read(TALK).splitlines()[-400:]
        common.write(TALK, "\n".join([*rows, f"{time.strftime('%H:%M')} {who}: {'[hidden]' if PRIVATE.search(text) else text}"]) + "\n")

    # ---- asking ----
    def ask(self, question):
        """True, False, the words he said instead, or "" when he said something and it could not be understood."""
        if self.sure == question and not self.mind.heavy:  # the yes to this very question came a moment too late
            self.sure = ""
            return True
        self.unheard, self.refused = None, False
        if self.voice:
            self.voice.keep_low(True)
        try:
            return self._asked(question)
        finally:
            if self.voice:
                self.voice.keep_low(False)

    def _asked(self, question):
        like = []  # per answer that wasn't understood: did it sound like a yes?
        for again in ("", AGAIN):
            self.say(again or question)
            if self.hushed:
                return False
            text = self._go_on(self._answer())
            print(f"(heard: {text!r})", flush=True)
            self._keep("You", text or "(nothing)")
            kind = name.answer(text, question)
            if kind == "nod" and not self.mind.heavy or kind == "yes":
                return True
            if kind == "no":
                self.refused = True
                return False
            if kind == "else" and not (again and len(text.split()) > 6):  # the second time a long sentence about nothing is the television
                return text
            like.append(bool(text and not self.typing and self.ears.like_yes()))
            if text and not self.typing:
                log(f"ANSWER not understood: {text!r}, like a yes: {like[-1]}")
        if like == [True, True] and "deletes" not in question:  # what deletes needs a clear yes: "Uh" and "Mm-hmm" ran a migration on 29 December, and could have reset the database. 28 December: "Uh", "Uh" after "Shall I shut down?". Twice the same is no accident
            return True
        if self.order:
            self.unheard = time.time(), self.order, question
        return "" if text else False

    def _go_on(self, text):
        """"No ... open Chrome": after a no alone he waits a moment for what is wanted instead, and doesn't talk over it."""
        ears = getattr(self, "ears", None)
        if self.typing or not ears or name.plain(text) != "no":
            return text
        with self.status.during("asking"):
            more = name.without(ears.phrase(self.must_stop, 1.5))
        return text if not more or name.NOTHING.match(more) or name.BYE.match(more) else f"{text.rstrip(' .!,')}, {more}"

    def _answer(self):
        if self.typing:
            return input("you> ").strip()
        with self.status.during("asking"):
            return name.without(self.ears.phrase(self.must_stop, 8))

    # ---- one sentence ----
    def handle(self, text, named=True):
        """True = go on listening without the name."""
        away = time.time() - self.last
        if away > QUIET_TALK:
            self.mind.forget_talk()
        self.hushed, self.stay, self.spoke = False, True, False
        self._keep("You", text)
        open_one = self.unheard if self.unheard and time.time() - self.unheard[0] < 40 else None
        if open_one and name.answer(text, open_one[2]) in ("yes", "nod"):
            _, text, self.sure = open_one  # he said yes, only too late
        self.unheard, self.order = None, text
        if away > 5 * 3600:
            self.say(line("morning" if 4 < (hour := time.localtime().tm_hour) < 12 else "afternoon" if 11 < hour < 18 else "evening"))
        self.first = None
        timers, began = self._heard_you(named), time.time()
        try:
            with self.status.during("thinking"), build.paused(), llm.he_first():  # he goes first: a job in the workshop waits
                self.mind.sung = not named and music.sounds()
                answer = self.mind.hear(text)
            if self.mind.sung and self.mind.form and self.mind.form["kind"] == "unclear":  # a line of the song: "I never starved" got "Could you say it again?"
                answer, self.mind.form["kind"] = "", "noise"
        except model.NoModel as why:
            log(f"NO MODEL: {why}")
            answer = "My brain didn't start. The reason is in my log."
        except Exception as problem:
            traceback.print_exc()
            log(f"BROKEN sentence: {type(problem).__name__}: {str(problem)[:200]}")
            answer = "Something went wrong in my head. It's in my log."
        finally:
            self.silent, self.sure, self.order = False, "", ""
            if open_one and not self.unheard and self.mind.form and self.mind.form["kind"] == "noise":
                self.unheard = open_one  # a noise in between is no answer
            for t in timers:
                t.cancel()
            first = f", first word after {self.first - began:.1f}" if self.first else ""
            log(f"TOOK {time.time() - began:.1f} s{first}, loading the model {llm.spent['loading']:.1f}, thinking {llm.spent['model']:.1f}")  # from the last word to done, or to the end of the spoken answer
        self.last = time.time()
        if not self.spoke:
            self.say(answer)
        return self.stay and not self.hushed

    def tell_news(self):
        """Timers, reminders and jobs that are finished. A question among them is asked now; without an answer it stays open, and a no ends it. What a game or a call cuts off is said after it."""
        while waiting and not self.must_stop():
            one = waiting.pop(0)
            text, yes, then = (*one, None)[:3]
            if not (text := text() if callable(text) else text):
                continue
            self.hushed = False
            if yes is None:
                self.say(text)
                if self.hushed and self.must_stop():
                    return waiting.insert(0, one)
                self.mind.said.append(f"You: {text}")
                if then:
                    then()
                continue
            self.mind.heavy = False
            answer = self.ask(text)
            if self.hushed and self.must_stop():
                return waiting.insert(0, one)
            self.mind.said.append(f"You asked: {text}")
            if answer is True:
                self.say(said := self._agreed(text, yes))
                self.mind.said.append(f"(he said yes) You: {said}" if said else "(he said yes, and you did it)")
                continue
            more = re.sub(r"^\W*(?:no|nope|nah)\b[\s,.!]*", "", answer, flags=re.I) if answer else ""
            if self.refused or answer and more != answer:  # before, a job he had said no to waited for the next yes, and that could be meant for something else
                self.mind.said.append("(he said no)")
                if then:
                    then()
                if not answer:
                    self.say(line("left"))  # a no got silence, and he couldn't know whether it was heard
            else:
                offers.append((text, yes))
                self.mind.matter.aside()  # his next yes is for this question
                self.offered = time.time()
                del offers[:-3]
            if answer:
                self.handle(more or answer)  # "no, open Chrome": the no was for the question

    def _agreed(self, text, yes):
        """Does what he offered by himself and got a yes for. A mistake in it is said, like in every other order; what to say."""
        try:
            with self.status.during("thinking"), build.paused(), llm.he_first():
                said, well = yes() or "", True
        except No as why:
            said, well = str(why), False
        except Exception as problem:
            traceback.print_exc()
            log(f"BROKEN offer: {type(problem).__name__}: {str(problem)[:200]}")
            said, well = "Something went wrong there. It's in my log.", False
        log(f"{'DONE' if well else 'NO'} after his yes to: {text[:80]}")
        return said

    # ---- the days ----
    def typed(self):
        while True:
            self.tell_news()
            text = input("you> ").strip()
            if text.lower() in ("quit", "exit"):
                return
            if text:
                self.handle(text)

    def heard(self):
        asleep = ""
        while True:
            if why := quiet.why(self.settings["call_apps"]):
                if why != asleep:
                    asleep = why
                    self.status.set(why)
                    self.ears.close()
                    log(f"ASLEEP {why}")
                time.sleep(2)
                continue
            if asleep:
                log("AWAKE")
                threading.Thread(target=model.remember, daemon=True).start()  # a game needed the memory
                self.say(line(f"after_{asleep}"))
                asleep = ""
            self.status.set("waiting")
            try:
                build.next_order()
                self.tell_news()
                if focus.on():
                    self.focused()
                    continue
                text = self.ears.wait(self.must_stop, lambda: bool(waiting), seen=lambda: self.status.set("hearing"), unsure=lambda heard: self._keep("(not for me?)", heard))
                if text is None:
                    continue
                threading.Thread(target=self._warm, daemon=True).start()
                if not text:
                    self.status.set("listening")
                    text = name.without(self.ears.phrase(self.must_stop, 5))
                    if not text:
                        self._keep("(woke, nothing said)", f"{self.ears.score:.2f}")
                self.converse(text)
            except Exception as problem:  # one bad sentence never ends him
                traceback.print_exc()
                log(f"BROKEN listening: {type(problem).__name__}: {str(problem)[:200]}")
                self.ears.close()
                time.sleep(1)

    def focused(self):
        """Focus mode: one sentence without his name. "Jarvis, ..." still works, and only that does while music plays, but for the orders he knows by heart."""
        self.status.set("focus")
        text = self.ears.phrase(lambda: self.must_stop() or bool(waiting), 60)
        if not text:
            return
        if (order := name.after(text)) is not None:
            threading.Thread(target=self._warm, daemon=True).start()
            if order := order or name.without(self.ears.phrase(self.must_stop, 5)):
                self.converse(order)
            return
        if name.BYE.match(text) or name.NOTHING.match(text):
            return
        if offers and time.time() - self.offered < 120 and name.plain(text) == "yes":  # "Shall I look why?", and the yes comes late
            return self.converse(text)
        if not (self.mind.quick(text) or [("", "")])[0][0].startswith("focus.") and not _TO_HIM.search(text) and self.ears.sung():  # a long "uh" is a held note too
            return self._keep("(focus, you sang)", text)
        if not self.mind.instant(text) and (len(text.split()) < 3 or time.time() < self.deaf or music.sounds() or singing.lately()):
            return self._keep("(focus, left alone)", text)
        before = len(self.hands.recent) and self.hands.recent[-1]
        self.converse(text, strict=True)
        if self.hands.recent and self.hands.recent[-1] != before:
            self.others = 0
        elif (others := self.others + 1) >= 4:  # people talk, or a film runs: for two minutes only his name and the orders he knows by heart, the model has better things to do
            self.others, self.deaf = 0, time.time() + 120
            log("FOCUS four sentences that were no orders: only his name and quick orders for two minutes")
        else:
            self.others = others

    def converse(self, text, strict=False):
        named, noises, like = not strict, 0, []  # like: answers to "Do you want me to ...?" he couldn't understand, and whether each sounded like a yes
        while text:
            print(f"(heard: {text!r})", flush=True)
            if self.mind.unsure:
                text = self._go_on(text)
            if name.BYE.match(text):
                self._keep("You", text)
                if re.search(r"\bthank|\bcheers\b", text, re.I) and random.random() < MANNER["answers_thanks"]:  # now and then: to every one it would be the waiter again
                    self.say(line("thanks"))
                break
            if name.NOTHING.match(text) and not offers and not (self.mind.matter.asked() and not _UH.fullmatch(text)) and not ((self.unheard or self.mind.unsure) and name.answer(text) in ("yes", "nod")):  # "uh", "okay": he goes on listening, without a thought
                self._keep("You", text)
                if self.mind.unsure and not self.typing and _UH.fullmatch(text):
                    like.append(self.ears.like_yes())
                    log(f"ANSWER not understood: {text!r}, like a yes: {like[-1]}")
                    if len(like) == 1:
                        self.say(AGAIN)
                    elif like == [True, True]:
                        self.handle("yes", False)
            else:
                like = []
                self.mind.strict = strict
                try:
                    well = self.handle(text, named)
                finally:
                    self.mind.strict = False
                noise = bool(self.mind.form) and self.mind.form["kind"] == "noise"
                noises = noises + 1 if noise else 0
                if strict and noise:
                    break
                strict = False
                if not well or noises > 1 or self.must_stop():  # one thing he can't make out is no reason to stop listening, two are: people talk in the room
                    break
            named = False
            self.status.set("listening")
            text = name.without(self.ears.phrase(lambda: self.must_stop() or bool(waiting), self.settings["stay_awake"]))

    def _warm(self):
        """Wakes the model while he is still talking, and gives it what never changes."""
        with contextlib.suppress(model.NoModel, OSError, RuntimeError):
            self.mind.warm(self.must_stop)


def own_name():
    """Started from a terminal of Claude Code he inherits its marks, and so does every program he opens (user, 29 December: "remove the markers"): Prisma took the user's own terminals in VS Code for Claude Code."""
    for mark in [k for k in os.environ if k in ("CLAUDECODE", "AI_AGENT") or k.startswith("CLAUDE_CODE_")]:
        del os.environ[mark]


def only_one():
    """Two would answer twice."""
    os.makedirs(STATE, exist_ok=True)
    lock = open(f"{STATE}/jarvis.lock", "a")  # noqa: SIM115  (held as long as he runs)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("Jarvis is running already.")
        sys.exit(3)
    return lock


def main():
    parser = argparse.ArgumentParser(description="Jarvis")
    parser.add_argument("--text", action="store_true", help="type instead of talking")
    typing = parser.parse_args().text
    own_name()
    common.with_node()
    llm.HIS = True
    lock = None if typing else only_one()  # noqa: F841
    him = Jarvis(typing)
    log(f"STARTED {'typed' if typing else 'with voice'}")
    signal.signal(signal.SIGUSR1, lambda *_: him.restart())  # the icon's "Restart Jarvis"
    signal.signal(signal.SIGUSR2, lambda *_: panel.back())  # its "Show the last result"
    threading.Thread(target=clock.watch, daemon=True).start()
    if common.SETTINGS["learn_songs"] and not typing:
        threading.Thread(target=music.watch, daemon=True).start()
    free = lambda: not quiet.why(him.settings["call_apps"])  # noqa: E731
    if not typing:
        threading.Thread(target=watch.watch, args=(free,), daemon=True).start()
        threading.Thread(target=focus.watch, args=(free,), daemon=True).start()
        threading.Thread(target=updates.watch, daemon=True).start()
        threading.Thread(target=alone.watch, args=(lambda: time.time() - him.last, free), daemon=True).start()
    build.unfinished()
    try:
        if not typing:
            threading.Thread(target=him._warm, daemon=True).start()
        him.say(line("ready"))
        him.typed() if typing else him.heard()
    except (KeyboardInterrupt, EOFError):
        print("\nSee you.")


if __name__ == "__main__":
    main()
