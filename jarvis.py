"""Jarvis: hears, understands, does, answers.

    .venv/bin/python jarvis.py          with microphone and voice
    .venv/bin/python jarvis.py --text   typed, no microphone

Here is only the way of one sentence and when he listens. What was meant is decided in brain/, what can be done stands in body/ and workshop/, sound is in voice/.
"""
import argparse
import contextlib
import fcntl
import os
import signal
import subprocess
import sys
import threading
import time
import traceback

from body import clock, common, music
from body.common import DO, No, ROOT, STATE, busy, log, offers, waiting
from body.hands import Hands
from body.memory import _NEVER as PRIVATE
from brain import mind
from voice import name, quiet
from workshop import build, learn, model  # noqa: F401  (learn brings its own actions)

OLD_LOCK = os.path.expanduser("~/Documents/JARVIS/state/jarvis.lock")  # the old Jarvis: only one of the two may use the microphone
TALK = f"{STATE}/talk.txt"  # what was said, for the icon's "Show what was said". The last 400 lines, only for his eyes
QUIET_TALK = 7200  # seconds without a word: the conversation is over


class Status:
    """What he is doing, for the icon in the bar: a word every two seconds, never what was said."""

    def __init__(self):
        self.mode = "starting"
        threading.Thread(target=self._beat, daemon=True).start()

    def set(self, mode):
        self.mode = mode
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
    def __init__(self, typing):
        self.typing, self.hands, self.status = typing, Hands(), Status()
        self.mind = mind.Mind(self.hands, ask=self.ask)
        self.last, self.hushed, self.stay = time.time(), False, True
        self.ears = self.voice = None
        DO.update({"self.quiet": self.be_quiet, "self.sleep": self.sleep, "self.restart": self.restart, "self.status": self.report, "self.voice": self.sound_like, "self.accept": self.accept})
        if not typing:
            from voice import listen, speak
            self.settings = listen.SETTINGS
            print("Loading the ears and the voice...", flush=True)
            self.voice = speak.Voice()
            names = [n for what in ("apps", "sites", "projects", "games") for n in self.hands.names(what)]
            self.ears = listen.Ears([*names, *(f"{p} project" for p in self.hands.names("projects")), *mind.SETTINGS["music"]])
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
        if self.ears:
            self.ears.close()
        sys.stdout.flush()
        os.execv(sys.executable, [sys.executable, "-u", os.path.join(ROOT, "jarvis.py"), *sys.argv[1:]])

    # ---- speaking ----
    def say(self, text):
        if not text:
            return
        self._keep("Jarvis", text)
        print(f"JARVIS: {text}", flush=True)
        if self.voice and not self.hushed:
            with self.status.during("speaking"):
                if not self.voice.say(text, self.must_stop, self.ears.listen_over):
                    self.hushed = True  # "Jarvis, stop": the rest of this request is only written

    def must_stop(self):
        return bool(self.ears and quiet.why(self.settings["call_apps"]))

    @staticmethod
    def _keep(who, text):
        rows = common.read(TALK).splitlines()[-400:]
        common.write(TALK, "\n".join([*rows, f"{time.strftime('%H:%M')} {who}: {'[hidden]' if PRIVATE.search(text) else text}"]) + "\n")

    # ---- asking ----
    def ask(self, question):
        """True, False, or the words he said instead."""
        for again in ("", "Yes or no, sir?"):
            self.say(again or question)
            if self.hushed:
                return False
            text = self._answer()
            print(f"(heard: {text!r})", flush=True)
            self._keep("You", text or "(nothing)")
            kind = name.answer(text)
            if kind == "nod" and not self.mind.heavy or kind == "yes":
                return True
            if kind == "no":
                return False
            if kind == "else":
                return text
        return False

    def _answer(self):
        if self.typing:
            return input("you> ").strip()
        with self.status.during("asking"):
            return name.without(self.ears.phrase(self.must_stop, 8))

    # ---- one sentence ----
    def handle(self, text):
        """True = go on listening without the name."""
        if time.time() - self.last > QUIET_TALK:
            self.mind.forget_talk()
        self.hushed, self.stay = False, True
        self._keep("You", text)
        try:
            with self.status.during("thinking"), build.paused():  # he goes first: a job in the workshop waits
                answer = self.mind.hear(text)
        except model.NoModel as why:
            log(f"NO MODEL: {why}")
            answer = "My brain didn't start, sir. The reason is in my log."
        except Exception as problem:
            traceback.print_exc()
            log(f"BROKEN sentence: {type(problem).__name__}: {str(problem)[:200]}")
            answer = "Something went wrong in my head, sir. It's in my log."
        self.last = time.time()
        self.say(answer)
        noise = bool(self.mind.form) and self.mind.form["kind"] == "noise"
        return self.stay and not noise and not self.hushed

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
                self.say("I'm back, sir.")
                asleep = ""
            self.status.set("waiting")
            try:
                self.tell_news()
                text = self.ears.wait(self.must_stop, lambda: bool(waiting), seen=lambda: self.status.set("hearing"))
                if text is None:
                    continue
                threading.Thread(target=self._warm, daemon=True).start()
                self.voice.sound("heard" if text else "wake")
                if not text:
                    text = name.without(self.ears.phrase(self.must_stop, 5))
                self.converse(text)
            except Exception as problem:  # one bad sentence never ends him
                traceback.print_exc()
                log(f"BROKEN listening: {type(problem).__name__}: {str(problem)[:200]}")
                self.ears.close()
                time.sleep(1)

    def converse(self, text):
        while text:
            print(f"(heard: {text!r})", flush=True)
            if name.BYE.match(text):
                self._keep("You", text)
                break
            if not self.handle(text) or self.must_stop():
                break
            self.status.set("listening")
            text = name.without(self.ears.phrase(lambda: self.must_stop() or bool(waiting), self.settings["stay_awake"]))
            if text:
                self.voice.sound("heard")
        self.voice.sound("over")

    def _warm(self):
        """Wakes the model while he is still talking."""
        with contextlib.suppress(model.NoModel):
            model.ready(closed=self.must_stop)


def only_one():
    """Two would answer twice. The lock of the old Jarvis is only looked at and held, nothing in his folder is changed."""
    os.makedirs(STATE, exist_ok=True)
    held = []
    for path in (f"{STATE}/jarvis.lock", OLD_LOCK):
        if path == OLD_LOCK and not os.path.exists(path):
            continue
        lock = open(path, "a" if path != OLD_LOCK else "r")  # noqa: SIM115  (held as long as he runs)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("The old Jarvis is running. Only one of the two may use the microphone." if path == OLD_LOCK else "Jarvis is running already.")
            sys.exit(3)
        held.append(lock)
    return held


def main():
    parser = argparse.ArgumentParser(description="Jarvis")
    parser.add_argument("--text", action="store_true", help="type instead of talking")
    typing = parser.parse_args().text
    locks = [] if typing else only_one()  # noqa: F841
    him = Jarvis(typing)
    log(f"STARTED {'typed' if typing else 'with voice'}")
    signal.signal(signal.SIGUSR1, lambda *_: him.restart())  # the icon's "Restart Jarvis"
    threading.Thread(target=clock.watch, daemon=True).start()
    if common.SETTINGS["learn_songs"] and not typing:
        threading.Thread(target=music.watch, daemon=True).start()
    build.unfinished()
    try:
        him.say("Ready when you are, sir.")
        him.typed() if typing else him.heard()
    except (KeyboardInterrupt, EOFError):
        print("\nGoodbye, sir.")


if __name__ == "__main__":
    main()
