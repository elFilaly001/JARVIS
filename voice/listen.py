"""The microphone, his name, and speech to text. All on the processor, nothing leaves this computer.

    ears = Ears(names)              names: apps, projects, games... words he should expect
    ears.wait(stop, news)           until his name is heard: (what was said after it, or "") ; None = stop() or news() became true
    ears.phrase(stop, wait)         one spoken sentence as text, "" when nobody spoke
    ears.close()                    the microphone is really off

The tuning was measured on the old Jarvis (its CLAUDE.md, "Lighter, and better ears"): a weak sign of his name is looked at while the sound goes on,
never by starting afresh, and speech-to-text pushes the words you use only BETWEEN words that sound alike.
"""
import collections
import concurrent.futures
import os
import re
import threading
import time

import numpy as np
import yaml

from body.common import run

from . import name, singing

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "settings.yaml"), encoding="utf-8") as _f:
    SETTINGS = yaml.safe_load(_f)
MODELS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), SETTINGS["models"])
os.environ.update(HF_HOME=os.path.join(MODELS, "hf"), HF_HUB_OFFLINE="1")  # before huggingface_hub is loaded: everything is on the disk

RATE, FRAME = 16000, 1280  # 80 ms, what the wake word model expects
AHEAD = 0.24  # seconds of quiet after which reading them begins beside the listening, so that they are ready at EARLY
EARLY = 0.45  # seconds of quiet after which the words so far are looked at
SURE = 0.6  # a sign of his name this strong counts with any word in it
PUSH, FIRST = 4.0, 0.4  # how much likelier a piece of a word he expects counts; its first piece gets this share. More makes him invent words
_CUT = re.compile(r"\b(?:[jch]a\w{0,3}|jer|char|ner|ser)(?:v|b|f)\w*\W*(?:\w+\W+)?(?:st[aou][bp]\w*|quiet|enough|silence|shut\s+up)|\bja\w*v\w*st[aou]\w*", re.I)
_CALLED = re.compile(r"\b(?:jarvis|jarvus|jarvas|javis|jervis|jarves|charvis)\b", re.I)
_STOP = re.compile(r"(?:^|\W)(?:stop|quiet|enough|silence|shut\s+up)(?:\s+(?:it|talking|please|now))*\W*$", re.I)
# "Skip" with his accent: "Script.", "Scub.", "Scoop.", "Scrib again." (28 December). s, k, a vowel and a sound made with the lips, and nothing else in the sentence but what belongs to a song
_SKIP = re.compile(r"^(\W*(?:jarvis\W+)?)(?!skype)s(?:c|k|ck|ch|q)h?r?[aeiouy]{1,2}(?:pp?|bb?)(?:e|t|ts|s|ed)?((?:\W+(?:again|this|it|the|to|next|song|music|track|one|please))*\W*)$", re.I)


class Microphone:
    """Filled by the sound system's own thread, so nothing is lost while Jarvis is busy. Keeps the last 3 seconds."""
    KEEP = 40

    def __init__(self):
        import sounddevice
        self._frames, self._news = collections.deque(maxlen=self.KEEP), threading.Condition()
        self._stream = sounddevice.InputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=FRAME, callback=self._fill)
        self._stream.start()

    def _fill(self, data, *_):
        with self._news:
            self._frames.append(data[:, 0].copy())
            self._news.notify()

    def read(self):
        with self._news:
            if not self._frames and not self._news.wait_for(lambda: self._frames, timeout=2.0):
                return np.zeros(FRAME, np.int16)  # the device stands still: quiet, never hang
            return self._frames.popleft()

    def clear(self):
        with self._news:
            self._frames.clear()

    def close(self):
        self._stream.stop()
        self._stream.close()


class Expected:
    """Which pieces may follow, letter by letter, so that one of the expected words comes out."""

    def __init__(self, vocab, words, size):
        names = {" " + p for w in words if len(p := re.sub(r"[^a-z0-9]+", " ", w.lower()).strip()) > 2}
        self.starts = {n[:i] for n in names for i in range(1, len(n) + 1)}
        self.pieces = {i: t.replace("\u2581", " ").lower() for i, t in vocab.items() if i < size and not t.startswith("<")}
        self.known, self.size = {}, size

    def push(self, begun):
        return np.maximum.reduce([self._after(b) for b in begun])

    def _after(self, said):
        if said not in self.known:
            row = self.known[said] = np.zeros(self.size, np.float32)
            for i, piece in self.pieces.items():
                if piece.strip() and said + piece in self.starts:
                    row[i] = 1.0 if said else FIRST
        return self.known[said]

    def go_on(self, begun, token):
        piece = self.pieces.get(token, "")
        return [b + piece for b in begun if piece and b + piece in self.starts] + [""]


class Ears:
    def __init__(self, names=()):
        import onnx_asr
        import onnxruntime
        import openwakeword
        from openwakeword.model import Model
        from openwakeword.vad import VAD
        self.wake = Model(wakeword_model_paths=[os.path.join(os.path.dirname(openwakeword.__file__), "resources", "models", "hey_jarvis_v0.1.onnx")])
        self.vad = VAD()
        quiet = onnxruntime.SessionOptions()
        quiet.add_session_config_entry("session.intra_op.allow_spinning", "0")  # its threads sleep between two sentences
        self.model = onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v2", sess_options=quiet)  # not the int8 one: it hears nothing on this processor
        self.expect([*SETTINGS["hear"], *names])
        from .who import Who
        self.who, self.other, self._refused = Who(), lambda sound: None, 0
        self.whole = lambda text: False  # is this a complete order, so that he needn't wait for more? ("open Spotify"; jarvis.py knows)
        self.loud = lambda decibels: None  # how loud he speaks, for the sign on the screen
        self._reading, self._reader = threading.Lock(), concurrent.futures.ThreadPoolExecutor(1)
        self.mic, self.score, self.cut, self._volume_at = None, 0.0, False, 0.0

    # ---- speech to text ----
    def expect(self, words):
        """These words win from others that sound alike. In the short clip that only answers "was that his name?" nothing like "java" may be pushed."""
        asr = self.model.asr
        plain, now = type(asr)._decode, {}
        self._lists = {"all": Expected(asr._vocab, words, asr._vocab_size), "name": Expected(asr._vocab, [w for w in words if not w.lower().startswith("java")], asr._vocab_size),
                       "answer": Expected(asr._vocab, [*words, "yes", "yeah", "yes please", "no"], asr._vocab_size)}
        self._list = "all"

        def decode(tokens, state, sound):
            known = self._lists[self._list]
            scores, step, new = plain(asr, tokens, state, sound)
            if not tokens:
                now.update(n=0, begun=[""])
            elif len(tokens) != now["n"]:
                now.update(n=len(tokens), begun=known.go_on(now["begun"], tokens[-1]))
            if scores.argmax() != asr._blank_idx:  # a sound was heard: only WHICH word may change
                pushed = scores[:known.size] + PUSH * known.push(now["begun"])[:len(scores)]
                pushed[asr._blank_idx] = -np.inf
                return pushed, step, new
            return scores, step, new
        asr._decode = decode

    def words(self, sound, for_name=False, answer=False):
        if sound is None or len(sound) < 1600:
            return ""
        self._reading.acquire()  # one at a time: which words are pushed stands in self
        self._list = "name" if for_name else "answer" if answer else "all"
        try:
            said = str(self.model.recognize(sound.astype(np.float32))).strip()
            if not said and not for_name and len(sound) < 2 * RATE:  # a "yes" of a quarter of a second gave nothing: once more, louder and with quiet around it (44 -> 50 of 60 short answers)
                said = str(self.model.recognize(self._loud(sound))).strip()
            return said if for_name else _SKIP.sub(r"\1Skip\2", said)
        finally:
            self._list = "all"
            self._reading.release()

    # ---- the microphone ----
    def open(self):
        """One stream stays open while he is awake: right after opening there is a loud pop, which is thrown away here."""
        self.keep_volume(0)
        if self.mic is None:
            self.mic, began, calm = Microphone(), time.time(), 0
            while time.time() - began < 5 and not (calm >= 5 and time.time() - began > 0.5):
                calm = calm + 1 if np.abs(self.mic.read()).max() < 6000 else 0
        return self.mic

    def close(self):
        if self.mic is not None:
            self.mic.close()
            self.mic = None

    def keep_volume(self, every=10):
        """Other programs turn the microphone down. One that is muted stays muted: that was done on purpose."""
        if not (wanted := SETTINGS["mic_volume"]) or time.time() - self._volume_at < every:
            return
        self._volume_at = time.time()
        out = run("wpctl", "get-volume", "@DEFAULT_AUDIO_SOURCE@", seconds=2)[1]
        if (m := re.search(r"Volume:\s*([\d.]+)", out)) and "MUTED" not in out and abs(float(m[1]) * 100 - wanted) > 1:
            run("wpctl", "set-volume", "@DEFAULT_AUDIO_SOURCE@", f"{wanted / 100:.2f}", seconds=2)

    def _speech(self, frame):
        return self.vad.predict(frame, frame_size=640) >= 0.5

    @staticmethod
    def _joined(frames):
        return np.concatenate(frames).astype(np.float32) / 32768.0

    def _clear(self, frames):
        """Loud enough and with quiet around it, or so short a clip is read as something else."""
        return self._loud(self._joined(frames))

    @staticmethod
    def _loud(clip):
        return np.concatenate([np.zeros(4000), clip * (0.6 / max(float(np.abs(clip).max()), 1e-3)), np.zeros(8000)]).astype(np.float32)

    def _fresh(self):
        """Quiet through the model: else the last "Jarvis" is still in it and wakes him again."""
        self.wake.predict(np.zeros(FRAME * 20, np.int16))
        self.wake.reset()

    # ---- his name ----
    def wait(self, stop, news=lambda: False, seen=lambda: None, unsure=lambda heard: None):
        """Until HE calls: another voice that says his name is left alone. Called twice within half a minute, he comes anyway, so that a wrong guess never makes him deaf."""
        while True:
            self._after = None
            text = self._wait(stop, news, seen, unsure)
            if text is None or not self.who.stranger(self._after) or time.time() - self._refused < 30:
                self._refused = 0
                return text
            self._refused = time.time()
            self.other(self._after)

    def _wait(self, stop, news=lambda: False, seen=lambda: None, unsure=lambda heard: None):
        """Until his name is heard. Returns what came after it ("" = only the name), None when stop() or news() is true. seen() is called at once, unsure(words) when something sounded a little like his name and wasn't."""
        mic = self.open()
        self._fresh()
        self.vad.reset_states()
        ring, looked = collections.deque(maxlen=50), time.time()  # the last 4 seconds
        length = quiet = beat = calm = doubt = 0  # frames of the sentence so far, of quiet at its end; what a new weak sign has to beat, for so many frames
        hit = None  # [frames since a weak sign, how strong]
        while True:
            ring.append(frame := mic.read())
            top = float(max(self.wake.predict(frame).values(), default=0.0))
            doubt = max(0, doubt - 1)
            if top >= SETTINGS["wake"] and not doubt and self._called(ring, top, unsure):
                self.score = top
                seen()
                return self._rest(stop, list(ring)[-min(len(ring), max(length + 4, 20)):])
            if top >= SETTINGS["wake"] and not doubt:
                doubt = 6  # refused: not read again at every piece; as a weak sign it gets its second look below
            calm = max(0, calm - 1)
            if (speech := self._speech(frame)) or length:
                length, quiet = length + 1, 0 if speech else quiet + 1
                if hit:
                    hit = [hit[0] + 1, max(hit[1], top)]
                elif top >= SETTINGS["wake_look"] and (not calm or top > beat):
                    hit = [0, top]
                if hit and (quiet >= 5 or hit[0] >= 6):  # the word is over: look at it, a tight clip first
                    before = list(ring)[-min(len(ring), length + 4, hit[0] + 14):]
                    for clip in (self._joined(before[-(hit[0] + 9):]), self._clear(before)):
                        heard = self.words(clip, for_name=True)
                        rest = name.after(heard, near=True)
                        if rest is None:
                            rest = name.almost(heard)
                        if rest is not None:
                            self.score = hit[1]
                            seen()
                            return self._rest(stop, before, rest)
                    if heard and hit[1] >= SETTINGS["wake_look"] * 3:
                        unsure(heard)
                    hit, beat, calm = None, 1.5 * hit[1], 12
                if quiet >= 5:
                    length = quiet = 0
            if time.time() - looked >= 1:
                looked = time.time()
                self.keep_volume()
                if stop() or news():
                    return None

    def _called(self, ring, top, unsure):
        """A strong sign is read too: 2 of 72 noises gave one, without a word in them. In all 15 real calls with a strong sign his name could be read at that moment. A very strong one needs only some word: his name is often written wrongly."""
        heard = self.words(self._clear(list(ring)[-20:]), for_name=True)
        if name.after(heard) is not None or top >= SURE and heard:
            return True
        unsure(f"{heard or 'a noise'} [{top:.2f}]")
        return False

    def _rest(self, stop, before, rest=""):
        """What he said together with the name: "Jarvis, open Spotify" is one breath."""
        self._after = sound = self._record(stop, SETTINGS["first_wait"], front=before, begun=rest)
        if self._known and self._complete(self._known):
            return self._known
        whole = self._known or self.words(np.concatenate([self._joined(before), sound]) if sound is not None else self._joined(before))
        after = name.after(whole)
        if after is None:
            after = name.almost(whole)
        if after is not None:
            return after
        return " ".join(filter(None, (rest, self.words(sound)))) if sound is not None else rest

    # ---- a sentence ----
    def phrase(self, stop, wait):
        """Another voice is passed over, he goes on listening for the rest of the time."""
        end = time.time() + wait
        while (left := end - time.time()) > 0:
            sound = self._record(stop, left)
            if sound is None:
                return ""
            if not self.who.stranger(sound):
                self._last = sound
                return self._known if self._known else self.words(sound)
            self.other(sound)
        return ""

    def sung(self):
        """Was the last phrase sung?"""
        return singing.sung(self._last)

    def like_yes(self):
        """Was the last short phrase perhaps a yes? With "yes" pushed: 68 of 72 instead of 56, but an "ah" or "huh" becomes one too, now and then. So one alone never counts."""
        sound, self._last = self._last, None
        return sound is not None and len(sound) < 2.5 * RATE and name.answer(self.words(sound, answer=True)) == "yes"

    def take(self, stop, wait):
        """One spoken sentence as sound."""
        return self._record(stop, wait)

    _known, _over, _after, _last = None, (), None, None
    whole = staticmethod(lambda text: False)  # one more test for "that is all of it"

    def _complete(self, order):
        return bool(name.WHOLE.match(order)) or self.whole(order)

    def _read(self, front, frames, begun=""):
        """(all that was said so far, the order in it). begun = what was read behind his name already: "Pause." was right there, and the whole became "JavaScript". The quiet that is still to come is put behind it: with that, 57 of 58 sentences were read as they are later."""
        if begun and not frames and self._complete(begun):
            return begun, begun
        rest = np.zeros(int((EARLY - AHEAD) * RATE), np.float32)
        known = self.words(np.concatenate([self._joined([*front, *frames]), rest]))
        order = name.after(known) or known
        if front and frames and not self._complete(order) and name.after(known) is None:  # his name was read as "Java": only what came after it
            order = self.words(np.concatenate([self._joined(frames), rest]))
            if begun and not self._complete(order) and self._complete(f"{begun} {order}"):
                order = f"{begun} {order}"
        return known, order

    def _record(self, stop, wait, most=15, front=(), begun=""):
        """One sentence. It ends after a second of quiet, or sooner when it is a complete short order. front = the frames with his name: "Jarvis, open Spotify" is one breath and is read as one."""
        self._known = None
        mic, tail = self.open(), SETTINGS["end_silence"]
        frames, before, started, quiet, looked, ahead, began = [], [], False, 0.0, False, None, time.time()
        self.vad.reset_states()
        over, self._over = collections.deque([*self._over][-4:]), ()  # who answers fast begins in the pause after his last word
        while True:
            frame = over.popleft() if over else mic.read()
            speaks = self._speech(frame)
            self.loud(round(20 * np.log10(max(1.0, float(np.sqrt(np.mean(frame.astype(np.float32) ** 2)))) / 32768)) if speaks else -99)
            if speaks:
                if not started:
                    frames = list(before)  # the first sound of the first word
                if ahead:
                    ahead.cancel()
                started, quiet, looked, ahead, self._known = True, 0.0, False, None, None
            elif started or front:  # "Jarvis, pause": the order was over before his name was understood, and nothing more comes
                quiet += FRAME / RATE
            if started:
                frames.append(frame)
            before = [*before[-2:], frame]
            if (started or front) and not ahead and AHEAD <= quiet:
                ahead = self._reader.submit(self._read, [*front], [*frames], begun)
            if (started or front) and not looked and quiet >= EARLY:
                looked, (self._known, order) = True, ahead.result()
                if self._complete(order):
                    self._known = order
                    break
            if started and quiet >= tail or not started and time.time() - began > wait or time.time() - began > most:
                break
            if stop():
                return None
        return self._joined(frames) if started else None

    # ---- while he speaks ----
    def listen_over(self, said):
        """A function for every moment he speaks: true once "Jarvis, stop" was said. He never pauses to listen, that sounds like stuttering."""
        if self.mic is None:
            return lambda: False
        self.mic.clear()
        self._fresh()
        ring, state = collections.deque(maxlen=24), {"since": None}
        self._over = ring

        def told():
            ring.append(frame := self.mic.read())
            top = max(self.wake.predict(frame).values(), default=0.0)
            if state["since"] is None:
                state["since"] = 0 if top >= SETTINGS["wake_look"] else None
                return False
            state["since"] += 1
            if state["since"] not in (7, 14):  # half a second later "stop" has been said; once more for who speaks slowly
                return False
            heard, saying = self.words(self._clear(list(ring)), for_name=True), " ".join(said)
            if state["since"] == 14:
                state["since"] = None
            if any(rx.search(heard) and not rx.search(saying) for rx in (_CUT, _CALLED)) or not re.search(r"\bstop", saying, re.I) and _STOP.search(heard):  # his own words are no order
                self.mic.clear()
                return True
            return False
        return told
