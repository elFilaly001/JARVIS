"""Is it sung? (user, 29 December: "and ignore if im singing too"). Only asked in focus mode, for what is said without his name.

Who sings holds a note and jumps to the next one; who speaks glides all the time. So: how much of the voice lies in notes that are held?
"""
import time

import numpy as np

from body.common import log

RATE, HOP, WIDE = 16000, 160, 640  # pieces of 40 ms, a new one every 10 ms


def pitch(sound):
    """The height of the voice every 10 ms in semitones, nan where there is none."""
    if len(sound) < WIDE * 2:
        return np.full(1, np.nan)
    rows = np.lib.stride_tricks.sliding_window_view(sound.astype(np.float32), WIDE)[::HOP]
    rows = (rows - rows.mean(axis=1, keepdims=True)) * np.hanning(WIDE)
    alike = np.fft.irfft(np.abs(np.fft.rfft(rows, 2 * WIDE)) ** 2)[:, :WIDE]
    window = np.fft.irfft(np.abs(np.fft.rfft(np.hanning(WIDE), 2 * WIDE)) ** 2)[:WIDE]
    loud, alike = alike[:, 0], alike / (alike[:, :1] + 1e-9) / (window / window[0] + 1e-3)
    low, high = RATE // 500, RATE // 75
    part = alike[:, low:high]
    best = part.max(axis=1)
    first = np.argmax((part >= 0.92 * best[:, None]) & (part >= alike[:, low - 1:high - 1]) & (part >= alike[:, low + 1:high + 1]), axis=1) + low  # the first high one, not its double
    n = np.arange(len(rows))
    a, b, c = alike[n, first - 1], alike[n, first], alike[n, first + 1]
    lag = first + np.clip((a - c) / (2 * (a - 2 * b + c) - 1e-9), -0.5, 0.5)
    return np.where((best > 0.6) & (loud > loud.max() * 0.003), 12 * np.log2(RATE / lag / 55), np.nan)


def held(sound, least=0.2, wide=0.45):
    """(share of the voice in held notes, seconds in them, how many). A note: at least `least` seconds within `wide` semitones up or down, a trembling voice evened out."""
    high = pitch(sound)
    voice, notes, seconds, start = int(np.isfinite(high).sum()), 0, 0.0, 0
    smooth = np.convolve(np.nan_to_num(high), np.ones(15) / 15, "same") / np.maximum(1e-9, np.convolve(np.isfinite(high), np.ones(15) / 15, "same"))
    while start < len(high):
        end = start
        lo = hi = smooth[start]
        while end < len(high) and np.isfinite(high[end]) and max(hi, smooth[end]) - min(lo, smooth[end]) <= 2 * wide:
            lo, hi, end = min(lo, smooth[end]), max(hi, smooth[end]), end + 1
        if end - start >= least * 100:
            notes, seconds, start = notes + 1, seconds + (end - start) / 100, end
        else:
            start += 1
    return seconds * 100 / max(1, voice), seconds, notes


_last = [0.0]  # when he last sang


def lately():
    """Did he sing in the last 15 seconds?"""
    return time.time() - _last[0] < 15


def sung(sound, now=None):
    """Who has just sung goes on singing: for 15 seconds a weaker sign is enough, so a short "stop" of the song is noticed too."""
    if sound is None or not len(sound):
        return False
    now = time.time() if now is None else now
    share, seconds, notes = held(sound)
    sure = notes >= 2 and seconds >= 0.5 and share >= 0.3
    if notes:
        log(f"NOTES held: {share:.2f} of the voice, {seconds:.2f} s, {notes}")  # his own voice was never measured: this says where the limits should be
    if sure:
        _last[0] = now
    return bool(sure or now - _last[0] < 15 and notes and seconds >= 0.25 and share >= 0.2)
