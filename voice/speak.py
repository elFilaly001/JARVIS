"""His voice: Kokoro, on the processor. "Captain" is a blend of two of its British voices, clean, without a filter.

    voice = Voice()
    voice.say(text, stop)        plays it, the next sentence is made while one plays. False = stopped
    voice.change("slower")       faster, slower, louder, softer: kept for the next time
"""
import hashlib
import os
import queue
import re
import threading
import time

import numpy as np

from body.common import No, STATE, read_json, write_json

from . import duck
from .listen import MODELS, SETTINGS

RATE = 24000
USUAL = ("Yes, sir?", "Very well, sir.", "I didn't hear you, sir. Yes or no?", "I'm back, sir.", "Ready when you are, sir.", "One moment, sir.", "What do you mean, sir?", "Yes, sir.", "Let me see, sir.", "Still on it, sir.")  # made once and kept: they start at once
_SAY = [(re.compile(rf"(?<![\w-]){re.escape(k)}(?![\w-])", re.I), v) for k, v in SETTINGS["say_as"].items()]


def spoken(text):
    """What can be read aloud: no signs of markdown, no addresses, names the way they sound."""
    text = re.sub(r"```.*?```", " ", str(text), flags=re.S)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"https?://(?:www\.)?([\w.-]+)\S*", r"\1", text)
    text = re.sub(r"[*_`#>|]+", " ", text)
    for rx, how in _SAY:
        text = rx.sub(how, text)
    return re.sub(r"\s+", " ", text).strip()


class Voice:
    def __init__(self):
        from kokoro_onnx import Kokoro
        self.engine = Kokoro(f"{MODELS}/kokoro/kokoro-v1.0.onnx", f"{MODELS}/kokoro/voices-v1.0.bin")
        shares = SETTINGS["voice"]
        self.style = sum(self.engine.get_voice_style(v) * (n / sum(shares.values())) for v, n in shares.items()).astype(np.float32)
        kept = read_json(f"{STATE}/voice.json", {})
        self.speed, self.volume = float(kept.get("speed", SETTINGS["speed"])), float(kept.get("volume", SETTINGS["volume"]))
        self._one, self._ready, self.low = threading.Lock(), {}, False
        duck.restore()  # he may have stopped in the middle of a sentence

    def make(self, text):
        """The sound of one sentence, always equally loud."""
        if (key := (text, self.speed)) in self._ready:
            return self._ready[key]
        with self._one:
            sound, _ = self.engine.create(text, voice=self.style, speed=self.speed, lang="en-gb")
        loud = np.abs(sound) > 0.01
        level = float(np.sqrt(np.mean(sound[loud] ** 2))) if loud.any() else 1.0
        return (sound * min(0.1 / level, 0.95 / max(float(np.abs(sound).max()), 1e-3))).astype(np.float32)

    def prepare(self):
        """His usual short sentences, read from the disk or made now."""
        folder = f"{STATE}/voice"
        os.makedirs(folder, exist_ok=True)
        keep = set()
        for text in USUAL:
            path = f"{folder}/{hashlib.sha1(repr((text, self.speed, sorted(SETTINGS['voice'].items()))).encode()).hexdigest()}.npy"
            keep.add(os.path.basename(path))
            try:
                self._ready[text, self.speed] = np.load(path)
            except (OSError, ValueError, EOFError):
                self._ready[text, self.speed] = sound = self.make(text)
                np.save(path, sound)
        for old in set(os.listdir(folder)) - keep:
            os.remove(f"{folder}/{old}")

    def change(self, what):
        speed, volume = {"slower": (-0.1, 0), "faster": (0.1, 0), "louder": (0, 0.12), "softer": (0, -0.12)}.get(what, (0, 0))
        if not speed and not volume:
            raise No("Slower, faster, louder or softer, sir?")
        self.speed, self.volume = round(min(1.4, max(0.7, self.speed + speed)), 2), round(min(1.0, max(0.1, self.volume + volume)), 2)
        write_json(f"{STATE}/voice.json", {"speed": self.speed, "volume": self.volume})

    # ---- playing ----
    @staticmethod
    def _pieces(text):
        parts = [p for p in re.split(r"(?<=[.!?])\s+", text) if re.search(r"\w", p)]
        if parts and len(parts[0]) > 70 and (cut := re.match(r"(.{20,70}?[,;:])\s+(.+)", parts[0], re.S)):  # don't wait for a whole long sentence
            parts[:1] = [cut[1], cut[2]]
        return parts

    def say(self, text, stop=lambda: False, hears=lambda text: lambda: False):
        """`text`: a text, or its sentences one after another while they are still being written. hears(said) gives the function that listens for "Jarvis, stop"."""
        said = []

        def pieces():
            for one in [text] if isinstance(text, str) else text:
                said.append(one)
                yield from self._pieces(spoken(one))
        parts = pieces()
        made, ended = queue.Queue(), threading.Event()

        def rest():
            try:
                for p in parts:
                    if ended.is_set():
                        return
                    made.put(self.make(p))
            finally:
                made.put(None)  # also after a failure: nobody waits for ever
        threading.Thread(target=rest, daemon=True).start()
        if (sound := made.get()) is None:
            return True
        duck.lower(SETTINGS["music_while_speaking"])
        told = hears(said)
        try:
            while sound is not None:
                if not self._play(sound, stop, told):
                    return False
                sound = made.get()
            return True
        finally:
            ended.set()
            if not self.low:
                duck.restore()

    def keep_low(self, low):
        """While he waits for a yes the music stays low: with a video at its full volume 8 of 30 were heard, with a low one 25."""
        self.low = low
        if not low:
            duck.restore()

    def _play(self, sound, stop, told):
        import sounddevice
        sound = np.concatenate([sound * self.volume, np.zeros(int(RATE * SETTINGS["pause"]), np.float32)])
        sounddevice.play(sound, RATE)
        end = time.time() + len(sound) / RATE + 0.1
        while time.time() < end:
            if stop() or told():
                sounddevice.stop()
                return False
            time.sleep(0.01)
        return True
