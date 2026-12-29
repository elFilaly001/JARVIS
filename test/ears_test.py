"""When he stops listening, with artificial voices and a pretend microphone (no sound, no model, half a minute).   .venv/bin/python test/ears_test.py

Counted in pieces of sound (80 ms), not in seconds: the number is the same on a busy computer. What reading the words costs (about 0.2 s a time) comes on top.
"""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
from brain import mind, orders  # noqa: E402
from new import Hands  # noqa: E402
from voice import listen, speak  # noqa: E402

SOON, WHOLE_SECOND = 8, 12  # pieces of quiet: 0.64 s at most for "open", nearly a second at least for all the rest


class Mic:
    """Says the parts (a text, or seconds of quiet) and is quiet afterwards."""

    def __init__(self, voice, parts):
        rate, sound = listen.RATE, [np.zeros(2 * listen.RATE)]
        for part in parts:
            if isinstance(part, float):
                sound.append(np.zeros(int(part * rate)))
                continue
            made, own = MOUTH.engine.create(part, voice=voice, speed=1.0, lang="en-gb")
            made = np.interp(np.arange(0, len(made), own / rate), np.arange(len(made)), made)
            loud = np.where(np.abs(made) > 0.01)[0]
            sound.append(made[loud[0]:loud[-1]] * 0.5)
        sound = np.concatenate(sound)
        self.last, self.at = len(sound) / listen.FRAME, 0  # the piece with the last word in it; how many were read
        noise = np.random.RandomState(1).randn(len(sound) + 15 * rate) * 0.0008
        noise[:len(sound)] += sound
        self.sound = (noise * 32767).clip(-32767, 32767).astype(np.int16)

    def read(self):
        self.at += 1
        piece = self.sound[(self.at - 1) * listen.FRAME:self.at * listen.FRAME]
        return piece if len(piece) == listen.FRAME else np.zeros(listen.FRAME, np.int16)

    def over(self):
        return self.at * listen.FRAME > len(self.sound)


class Hears(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        him = mind.Mind(Hands(), None, learned=None)
        cls.ears = listen.Ears([*mind.SETTINGS["apps"], *mind.SETTINGS["sites"]])
        cls.ears.keep_volume = lambda *_: None  # never touches the real microphone
        cls.ears.who.voice = None  # these voices are not his
        cls.ears.whole = him.whole
        cls.him = him

    def hear(self, voice, *parts):
        """(what he heard after his name, how many pieces of quiet he waited)."""
        self.ears.mic = mic = Mic(voice, parts)
        text = self.ears.wait(mic.over)
        return text, mic.at - mic.last

    def test_open_and_a_name_is_heard_at_once(self):
        for voice, parts, step in (("bm_lewis", ["Jarvis, open Spotify."], "app.open spotify"), ("af_heart", ["Jarvis, open Spotify."], "app.open spotify"), ("af_heart", ["Jarvis, open YouTube, please."], "site.open youtube"),
                                   ("bm_lewis", ["Jarvis.", 0.5, "Open VS Code."], "app.open vscode"), ("af_heart", ["Jarvis.", 0.5, "Open VS Code."], "app.open vscode"), ("am_michael", ["Jarvis.", 0.5, "Open VS Code."], "app.open vscode")):
            with self.subTest(voice=voice, parts=parts):
                text, waited = self.hear(voice, *parts)
                self.assertEqual([" ".join(s) for s in self.him.quick(text or "") or []], [step], text)
                self.assertLessEqual(waited, SOON, text)

    def test_words_that_worked_twice_are_heard_at_once(self):
        """27 December: a second of quiet after every order. Not for what closes something, however often it was said."""
        rows = {"open the garage project": ([["project.open", "garage"]], SOON + 2, 0), "close this window": ([["window.close", "current"]], 99, WHOLE_SECOND), "switch to chrome": (None, SOON + 2, 0)}
        self.addCleanup(setattr, self.him.known, "rows", self.him.known.rows)
        self.him.known.rows = {orders.short(words): {"steps": steps, "times": 2} for words, (steps, _, _) in rows.items() if steps}
        for voice in ("bm_lewis", "af_heart"):
            for words, (_, most, least) in rows.items():
                with self.subTest(voice=voice, words=words):
                    text, waited = self.hear(voice, f"Jarvis, {words}.")
                    self.assertTrue(least <= waited <= most, f"{waited} pieces: {text}")

    def test_a_reflex_is_heard_at_once(self):
        """28 December: "pause" and "stop the music" waited a whole second, "skip" didn't. "Play" and "stop" still do: more may follow."""
        for voice, words, action, soon in (("bm_lewis", "Pause.", "music.pause", True), ("af_heart", "Pause.", "music.pause", True), ("bm_lewis", "Stop the music.", "music.pause", True), ("af_heart", "Stop the music.", "music.pause", True), ("bm_lewis", "Go back to the previous song.", "music.previous", True),
                                           ("bm_lewis", "Skip this.", "music.next", True), ("bm_lewis", "Play.", "music.play", False)):
            with self.subTest(voice=voice, words=words):
                self.ears.mic = mic = Mic(voice, [words])
                text = self.ears.phrase(mic.over, 5)
                self.assertEqual(self.him.quick(text), [(action, "")], text)
                waited = mic.at - mic.last
                self.assertTrue(waited <= SOON if soon else waited >= WHOLE_SECOND, f"{waited} pieces: {text}")

    def test_a_short_order_in_one_breath_with_his_name(self):
        """28 December: "Jarvis, pause" was over before the name was understood, and then he waited a second for the order."""
        for voice, words, action in (("bm_lewis", "Jarvis, pause.", "music.pause"), ("af_heart", "Jarvis, pause.", "music.pause"), ("af_heart", "Jarvis, next song.", "music.next")):
            with self.subTest(voice=voice, words=words):
                text, waited = self.hear(voice, words)
                self.assertEqual(self.him.quick(text or ""), [(action, "")], text)
                self.assertLessEqual(waited, WHOLE_SECOND, text)
        text, _ = self.hear("bm_lewis", "Jarvis.")
        self.assertEqual(text, "")

    def test_the_rest_after_a_pause_is_the_next_sentence(self):
        for voice in ("bm_lewis", "af_heart", "am_michael"):
            with self.subTest(voice=voice):
                text, _ = self.hear(voice, "Jarvis.", 0.5, "open Spotify", 0.8, "and play some music.")
                self.assertTrue(self.him.whole(text or ""), text)
                self.assertRegex(self.ears.phrase(self.ears.mic.over, 5).lower(), r"^and play some music\W*$")

    def test_a_noise_does_not_wake_him(self):
        """27 December: he began to listen though nobody had spoken. Here the sign is made strong on purpose; the words decide."""
        plain, told = self.ears.wake.predict, []
        rate = listen.RATE
        whistle = np.sin(np.arange(rate // 2) * 2 * np.pi * 440 / rate) * np.hanning(rate // 2) * 0.5
        mics = {"whistle": Mic("bm_lewis", []), "sentence": Mic("bm_lewis", ["The harvest is over now."]), "name": Mic("bm_lewis", ["Jarvis, open Spotify."])}
        mics["whistle"].sound[2 * rate:2 * rate + len(whistle)] = (whistle * 32767).astype(np.int16)
        self.addCleanup(setattr, self.ears.wake, "predict", plain)
        for what, mic in mics.items():
            self.ears.wake.predict = lambda frame, mic=mic: {"jarvis": 0.5 if 31 <= mic.at <= 34 else 0.0}
            self.ears.mic, end = mic, mic.over
            with self.subTest(what=what):
                text = self.ears.wait(end, unsure=told.append)
                self.assertEqual(text is None, what != "name", text)
        self.assertTrue(any("a noise" in t for t in told), told)

    def test_close_waits_the_whole_second(self):
        """Cut short, "close VS Code ... terminal" would end all of VS Code."""
        for voice in ("bm_lewis", "af_heart"):
            with self.subTest(voice=voice):
                text, waited = self.hear(voice, "Jarvis, close VS Code.")
                self.assertEqual(self.him.quick(text or ""), [("app.close", "vscode")], text)
                self.assertGreaterEqual(waited, WHOLE_SECOND, text)


if __name__ == "__main__":
    MOUTH = speak.Voice()
    unittest.main()
