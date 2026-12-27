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
import re
import signal
import subprocess
import sys
import threading
import time
import traceback

import popup
from body import chessmove, clock, common, music, watch
from body.common import DO, No, ROOT, STATE, busy, log, offers, waiting
from body.hands import Hands
from body.memory import _NEVER as PRIVATE
from brain import habits, llm, mind
from voice import name, quiet
from workshop import alone, build, learn, model  # noqa: F401  (learn brings its own actions)

TALK = f"{STATE}/talk.txt"  # what was said, for the icon's "Show what was said". The last 400 lines, only for his eyes
QUIET_TALK = 7200  # seconds without a word: the conversation is over


class Status:
    """What he is doing, for the icon in the bar: a word every two seconds, never what was said."""

    def __init__(self):
        self.mode, self.popup = "starting", None
        threading.Thread(target=self._beat, daemon=True).start()

    def set(self, mode):
        self.mode = mode
        if self.popup:
            self.popup.tell(mode)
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


CHESS_SAID = ((re.compile(r"^\W*(?:i )?resign\W*$", re.I), "click resign"), (re.compile(r"^\W*(?:offer (?:a )?)?draw\W*$", re.I), "click draw"), (re.compile(r"^\W*rematch\W*$", re.I), "click rematch"))  # with "new game" the few words besides a move that count in chess mode


class Jarvis:
    chess = False
    unheard, sure, order = None, "", ""  # (when, sentence, question) that got no answer; the question a late yes was for; the sentence he is busy with

    def __init__(self, typing):
        self.typing, self.hands, self.status = typing, Hands(), Status()
        self.mind = mind.Mind(self.hands, ask=self.ask, speak=self.speak, habits=habits.Habits(f"{STATE}/habits.json", mind.SETTINGS["habit_days"]))
        self.mouth, self.silent, self.spoke, self.words = threading.Lock(), False, False, itertools.cycle(("One moment, sir.", "Let me see, sir.", "Yes, sir."))
        self.last, self.hushed, self.stay = time.time(), False, True
        self.first = None  # when the first word of this answer was spoken
        self.ears = self.voice = None
        DO.update({"self.quiet": self.be_quiet, "self.sleep": self.sleep, "self.restart": self.restart, "self.status": self.report, "self.voice": self.sound_like, "self.accept": self.accept, "self.myvoice": self.my_voice, "chess.mode": self.chess_mode})
        if not typing:
            from voice import listen, speak
            self.settings = listen.SETTINGS
            print("Loading the ears and the voice...", flush=True)
            self.voice = speak.Voice()
            names = [n for what in ("apps", "sites", "projects", "games") for n in self.hands.names(what)]
            self.ears = listen.Ears([*names, *(f"{p} project" for p in self.hands.names("projects")), *mind.SETTINGS["music"]])
            self.ears.other = self.not_him
            if self.settings["popup"]:
                self.status.popup = popup.Popup()
                self.ears.loud = self.status.popup.tell
            threading.Thread(target=self.voice.prepare, daemon=True).start()

    # ---- his own actions ----
    def be_quiet(self, _=""):
        self.stay = False
        return ""

    def sleep(self, _=""):
        text = self.hands.heard_text()
        minutes = round(clock.seconds(text) / 60) or (self.settings["sleep_minutes"] if self.ears else 60)
        self.say(f"Very well, sir. Asleep until {time.strftime('%H:%M', time.localtime(time.time() + minutes * 60))}.")  # before the microphone closes
        quiet.sleep(minutes)
        self.stay = False
        return ""

    def report(self, _=""):
        if busy:
            return f"I'm {common.listed(busy.values())}, sir. {build.progress()}".strip()
        if self.hands.recent:
            at, action, what, well = self.hands.recent[-1]
            return f"Nothing at the moment, sir. The last thing was {mind.ACTIONS[action][1]}{f', {what}' if what else ''}{'' if well else ', and that did not work'}."
        return "Nothing at the moment, sir."

    def sound_like(self, what):
        if not self.voice:
            raise No("I'm not speaking now, sir.")
        self.voice.change(what.strip().lower())
        return "Like this, sir?"

    def not_him(self, sound):
        """Somebody else spoke. What was heard stands in the talk, so that a mistake can be seen."""
        self._keep("(another voice?)", self.ears.words(sound) or "(nothing clear)")
        self.status.set("waiting")

    def my_voice(self, what):
        """He says five sentences after me; only the numbers of his voice are kept."""
        if not self.ears:
            raise No("I can't hear you now, sir. You are typing.")
        if re.search(r"every|any|forget|other|stop|all", what, re.I):
            return "I listen to everybody again, sir." if self.ears.who.forget() else "I listen to everybody already, sir."
        from voice.who import speech
        sounds, before = [], self.ears.who.voice
        self.voice.keep_low(True)
        self.ears.who.voice = None  # while he learns, everybody is heard
        try:
            for n, line in enumerate(self.settings["voice_lines"]):
                for again in (False, True):
                    self.say(f"{'Once more' if again else 'Say after me, sir' if not n else 'And'}: {line}")
                    sound = None if self.hushed else self.ears.take(self.must_stop, 8)
                    if self.hushed or name.answer(self.ears.words(sound)) == "no":
                        raise No("Very well, sir. I didn't learn it.")
                    if speech(sound) >= 1:
                        sounds.append(sound)
                        break
            if len(sounds) < 4:
                raise No("I didn't hear enough of you, sir. Try it when it's quiet.")
            if not self.ears.who.learn(sounds):
                raise No("Those didn't sound like one voice, sir. Try it when it's quiet, without music.")
            before = self.ears.who.voice
            return "I know your voice now, sir. Other voices I'll ignore."
        finally:
            self.ears.who.voice = before
            self.voice.keep_low(False)

    def chess_mode(self, what):
        """From now on only his moves count, without the name, until he ends it."""
        if re.search(r"\boff\b", what, re.I):
            was, self.chess = self.chess, False
            return "Chess mode is off, sir." if was else "It wasn't on, sir."
        if what == "how":
            return "Say: activate chess mode, sir."
        chessmove.show()
        self.chess = True
        return "Chess mode, sir. Just say your moves. To end it, say: leave chess mode."

    def _moves(self):
        """The chess mode. Everything that is no move and doesn't begin with his name is left alone, without a word: people think aloud."""
        last, self.ears.whole = time.time(), chessmove.whole
        try:
            while self.chess and not self.must_stop():
                self.tell_news()
                self.status.set("waiting")
                heard = self.ears.phrase(lambda: self.must_stop() or bool(waiting), 60)
                rest = name.after(heard, near=True)
                text = name.without(heard) if rest is None else rest
                known = "start a new game" if chessmove.fresh(text) else next((order for rx, order in CHESS_SAID if rx.match(text)), "")
                if chessmove.mode(text) == "off":
                    self._keep("You", text)
                    self.say(self.chess_mode("off"))
                elif text and (known or rest is not None or chessmove.heard(text)):
                    last = time.time()
                    self.handle(known or text)
                elif text:
                    self._keep("(no move?)", text)
                if time.time() - last > self.settings["chess_quiet"] * 60:
                    self.say(self.chess_mode("off"))
        finally:
            self.chess, self.ears.whole = False, lambda text: False

    def accept(self, _=""):
        if not offers:
            raise No("I have nothing open to say yes to, sir.")
        return offers.pop()[1]() or ""

    def restart(self, _=""):
        """The same program anew, with the code as it is on the disk now; but only if that code loads."""
        done = subprocess.run([sys.executable, "-c", "import jarvis"], cwd=ROOT, capture_output=True, text=True, timeout=90)
        if done.returncode:
            log(f"RESTART refused: {done.stderr.strip().splitlines()[-1][:200]}")
            raise No("My new code has a mistake in it, sir, so I kept the old one running. It's in my log.")
        self.say("Back in a moment, sir.")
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
        first = [*itertools.islice(lines, 1)]  # waited for here, so that "One moment, sir." can still be said
        lines = itertools.chain(first, lines)
        if first and self.voice and not self.hushed:
            self._aloud(lines)
        else:
            collections.deque(lines, maxlen=0)
        if broke and not said:
            raise broke[0]
        self.spoke, text = True, " ".join(said)
        self._keep("Jarvis", text)
        print(f"JARVIS: {text}", flush=True)
        return text

    def _heard_you(self, named):
        """A word while he thinks, so that you know he heard you. Quick orders are done before it; without his name he waits longer, it may have been talk in the room."""
        if not self.voice or self.chess:  # a move takes two seconds: no "One moment, sir." with the clock running
            return []

        def word(text):
            with self.mouth:
                if self.silent and not self.hushed:
                    self.voice.say(text, self.must_stop)
        self.silent = True
        timers = [threading.Timer(self.settings["word_after"] * (1 if named else 2), word, [next(self.words)]), threading.Timer(11, word, ["Still on it, sir."])]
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
        """True, False, or the words he said instead."""
        if self.sure == question and not self.mind.heavy:  # the yes to this very question came a moment too late
            self.sure = ""
            return True
        self.unheard = None
        if self.voice:
            self.voice.keep_low(True)
        try:
            return self._asked(question)
        finally:
            if self.voice:
                self.voice.keep_low(False)

    def _asked(self, question):
        for again in ("", "I didn't hear you, sir. Yes or no?"):
            self.say(again or question)
            if self.hushed:
                return False
            text = self._answer()
            print(f"(heard: {text!r})", flush=True)
            self._keep("You", text or "(nothing)")
            kind = name.answer(text, question)
            if kind == "nod" and not self.mind.heavy or kind == "yes":
                return True
            if kind == "no":
                return False
            if kind == "else" and not (again and len(text.split()) > 6):  # the second time a long sentence about nothing is the television
                return text
        if self.order:
            self.unheard = time.time(), self.order, question
        return False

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
        if open_one and name.answer(text) in ("yes", "nod"):
            _, text, self.sure = open_one  # he said yes, only too late
        self.unheard, self.order = None, text
        if away > 5 * 3600:
            self.say(f"Good {'morning' if 4 < (hour := time.localtime().tm_hour) < 12 else 'afternoon' if hour < 18 else 'evening'}, sir.")
        if named and (told := alone.news()):
            waiting.append((told, None))  # after this answer
        self.first = None
        timers, began = self._heard_you(named), time.time()
        try:
            with self.status.during("thinking"), build.paused(), llm.he_first():  # he goes first: a job in the workshop waits
                answer = self.mind.hear(text)
            if not named and self.mind.form and self.mind.form["kind"] == "unclear" and music.sounds():  # a line of the song: "I never starved" got "Could you say it again?"
                answer, self.mind.form["kind"] = "", "noise"
        except model.NoModel as why:
            log(f"NO MODEL: {why}")
            answer = "My brain didn't start, sir. The reason is in my log."
        except Exception as problem:
            traceback.print_exc()
            log(f"BROKEN sentence: {type(problem).__name__}: {str(problem)[:200]}")
            answer = "Something went wrong in my head, sir. It's in my log."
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
        """Timers, reminders and jobs that are finished. A question among them is asked now; without a yes it stays open."""
        while waiting:
            text, yes = waiting.pop(0)
            self.hushed = False
            if yes is None:
                self.say(text)
                self.mind.said.append(f"You: {text}")
                continue
            self.mind.heavy = False
            answer = self.ask(text)
            self.mind.said.append(f"You asked: {text}")
            if answer is True:
                try:
                    self.say(yes())
                except No as why:
                    self.say(str(why))
                continue
            offers.append((text, yes))
            del offers[:-3]
            if isinstance(answer, str):
                self.handle(answer)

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
                self.say("I'm back, sir.")
                asleep = ""
            self.status.set("waiting")
            try:
                build.next_order()
                self.tell_news()
                text = self.ears.wait(self.must_stop, lambda: bool(waiting), seen=lambda: self.status.set("hearing"), unsure=lambda heard: self._keep("(not for me?)", heard))
                if text is None:
                    continue
                threading.Thread(target=self._warm, daemon=True).start()
                if not text:
                    self.status.set("listening")
                    text = name.without(self.ears.phrase(self.must_stop, 5))
                self.converse(text)
            except Exception as problem:  # one bad sentence never ends him
                traceback.print_exc()
                log(f"BROKEN listening: {type(problem).__name__}: {str(problem)[:200]}")
                self.ears.close()
                time.sleep(1)

    def converse(self, text):
        named, noises = True, 0
        while text:
            print(f"(heard: {text!r})", flush=True)
            if name.BYE.match(text):
                self._keep("You", text)
                break
            if name.NOTHING.match(text) and not offers and not (self.unheard and name.answer(text) in ("yes", "nod")):  # "uh", "okay": he goes on listening, without a thought
                self._keep("You", text)
            else:
                well = self.handle(text, named)
                noise = bool(self.mind.form) and self.mind.form["kind"] == "noise"
                noises = noises + 1 if noise else 0
                if self.chess:
                    return self._moves()
                if not well or noises > 1 or self.must_stop():  # one thing he can't make out is no reason to stop listening, two are: people talk in the room
                    break
            named = False
            self.status.set("listening")
            text = name.without(self.ears.phrase(lambda: self.must_stop() or bool(waiting), self.settings["stay_awake"]))

    def _warm(self):
        """Wakes the model while he is still talking, and gives it what never changes."""
        with contextlib.suppress(model.NoModel, OSError, RuntimeError):
            self.mind.warm(self.must_stop)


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
    lock = None if typing else only_one()  # noqa: F841
    him = Jarvis(typing)
    log(f"STARTED {'typed' if typing else 'with voice'}")
    signal.signal(signal.SIGUSR1, lambda *_: him.restart())  # the icon's "Restart Jarvis"
    threading.Thread(target=clock.watch, daemon=True).start()
    if common.SETTINGS["learn_songs"] and not typing:
        threading.Thread(target=music.watch, daemon=True).start()
    free = lambda: not quiet.why(him.settings["call_apps"])  # noqa: E731
    if not typing:
        threading.Thread(target=watch.watch, args=(free,), daemon=True).start()
        threading.Thread(target=alone.watch, args=(lambda: time.time() - him.last, free), daemon=True).start()
    build.unfinished()
    try:
        if not typing:
            threading.Thread(target=him._warm, daemon=True).start()
        him.say("Ready when you are, sir.")
        him.typed() if typing else him.heard()
    except (KeyboardInterrupt, EOFError):
        print("\nGoodbye, sir.")


if __name__ == "__main__":
    main()
