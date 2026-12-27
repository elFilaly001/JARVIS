"""Is it he who speaks? The idea is from OpenUltron ("Voice ID"); the work is done by onnx_asr, on the processor.

    who.learn(sounds)      a few spoken sentences -> his voice in numbers, in state/my_voice.json. No recording is kept.
    who.stranger(sound)    True only when it is clearly somebody else: the television, a video, a friend

It never makes him deaf: without a learned voice, with too little speech ("yes") or with a broken model, everybody is heard.
"""
import os

import numpy as np

from body.common import STATE, log, read_json, write_json

from .listen import MODELS, SETTINGS

FILE, RATE = f"{STATE}/my_voice.json", 16000


def speech(sound):
    """Seconds in which somebody really speaks: silence around a "yes" says nothing about the voice."""
    if sound is None:
        return 0.0
    rows = sound[:len(sound) // 320 * 320].reshape(-1, 320)
    loud = np.sqrt((rows ** 2).mean(axis=1)) if len(rows) else np.zeros(1)
    return float((loud > 0.15 * loud.max()).sum() * 0.02) if loud.max() > 0.001 else 0.0


class Who:
    def __init__(self, file=FILE):
        self.file, self._model, kept = file, None, read_json(file, {})
        self.voice, self.least = np.array(kept["voice"], np.float32) if kept else None, kept.get("least", 0)

    def _numbers(self, sound):
        if self._model is None:
            import onnxruntime
            from onnx_asr.manager import Manager
            from onnx_asr.model_specs import create_se_resolver
            few = onnxruntime.SessionOptions()
            few.intra_op_num_threads = 2
            few.add_session_config_entry("session.intra_op.allow_spinning", "0")
            self._model = Manager().create_se(create_se_resolver(offline=True, local_dir=os.path.join(MODELS, "voiceid")), config={"sess_options": few, "providers": ["CPUExecutionProvider"]})
        got = self._model.embedding(sound.astype(np.float32), sample_rate=RATE)
        return got / np.linalg.norm(got)

    def learn(self, sounds):
        """False = these don't sound like one and the same person, nothing is kept."""
        rows = np.stack([self._numbers(s) for s in sounds])
        whole = rows.sum(axis=0)
        alike = [float(r @ (rest := whole - r) / np.linalg.norm(rest)) for r in rows]  # each sentence against the others: how much his own voice differs from itself
        log(f"VOICE learned, its sentences are alike: {', '.join(f'{a:.2f}' for a in alike)}")
        if min(alike) < 1.5 * SETTINGS["same_voice"]:
            return False
        self.voice = whole / np.linalg.norm(whole)
        self.least = round(min(SETTINGS["same_voice"], min(alike) * 0.6), 2)
        write_json(self.file, {"voice": [round(float(v), 5) for v in self.voice], "least": self.least})
        return True

    def forget(self):
        had, self.voice = self.voice is not None, None
        if os.path.exists(self.file):
            os.remove(self.file)
        return had

    def score(self, sound):
        """How much it is his voice, about 0 to 1. None = can't be judged."""
        if self.voice is None or sound is None or speech(sound) < SETTINGS["voice_seconds"]:
            return None
        return float(self._numbers(sound) @ self.voice)

    def stranger(self, sound):
        try:
            how = self.score(sound)
        except Exception as problem:  # never deaf because of this
            log(f"BROKEN voice: {type(problem).__name__}: {str(problem)[:200]}")
            return False
        return how is not None and how < self.least
