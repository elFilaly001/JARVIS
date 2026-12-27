#!/usr/bin/python3
"""The small moving circle at the right of the screen, half way up, while you talk with Jarvis. jarvis.py starts it and tells it what he does; it never gets a word of what was said.

    bars = he hears you (they follow your voice)    dots = he thinks    a wave = he speaks    amber, "Yes or no?" = he waits for your answer

It lies above every window, also a full-screen video, but takes no key and no click: both go to what is under it. While nothing is said it has no window and does nothing.
Runs with the system's Python (cairo is there, not in .venv). To see all signs one after another: /usr/bin/python3 popup.py --show
"""
import contextlib
import math
import mmap
import os
import select
import subprocess
import sys
import time

from body.wayland import Client, read_uint, text, uint

ROUND, EDGE = 50, 24  # half the width of the circle, and how far it stays from the right edge
WIDE, HIGH = 2 * ROUND + EDGE + 20, 2 * ROUND + 16  # its window: room to swing a little too far when it comes in
SHOWN = ("hearing", "listening", "asking", "thinking", "speaking")
DARK, LIGHT, AMBER = (0.114, 0.137, 0.169), (1, 1, 1), (0.96, 0.72, 0.26)
BARS, QUIET = 4, -99  # bars on each side of the middle one; the loudness (dB) that means nobody speaks


class Popup:
    """Jarvis's end of it. Whatever happens to the sign, he never waits for it."""

    def __init__(self):
        self.pipe = None
        with contextlib.suppress(OSError):
            self.pipe = subprocess.Popen(["/usr/bin/python3", os.path.abspath(__file__)], stdin=subprocess.PIPE, start_new_session=True).stdin
            os.set_blocking(self.pipe.fileno(), False)

    def tell(self, what):
        """A mode, or a loudness in dB."""
        if self.pipe:
            with contextlib.suppress(OSError):  # full or gone: then without the sign
                os.write(self.pipe.fileno(), f"{what}\n".encode())


class Sign:
    """What it looks like at this moment."""

    def __init__(self):
        self.mode, self.face, self.since, self.seen, self.peak = "waiting", "hearing", 0.0, 0.0, -40.0  # seen: 0 = outside the screen, 1 = in its place
        self.speed, self.big, self.last = 0.0, 1.0, None
        self.levels, self.now, self.moved = [0.0] * (BARS + 1), 0.0, 0.0

    def hear(self, line):
        if line.lstrip("-").isdigit():
            loud = int(line)
            self.peak = max(loud, self.peak - 0.2, -45)  # his own loudest is a full bar: every microphone is set differently
            self.now = 0.0 if loud <= QUIET else min(1.0, max(0.1, (loud - self.peak + 28) / 28))
        elif line != self.mode:
            self.mode, self.now = line, 0.0
            if line in SHOWN:  # while it leaves it keeps its last face
                self.face, self.since = line, time.time()

    def step(self, now):
        """One picture further. False = it has left the screen."""
        here = self.mode in SHOWN
        passed, self.last = min(0.1, now - self.last) if self.last else 1 / 30, now
        pull = 13 if here else 8  # it comes in quickly on a spring, and leaves a little slower
        for _ in range(8):
            self.speed += ((here - self.seen) * pull ** 2 - 1.2 * pull * self.speed) * passed / 8
            self.seen += self.speed * passed / 8
        if now - self.moved > 0.05:  # the newest sound is in the middle and runs outwards
            self.moved = now
            self.levels = [self.levels[0] * 0.4 + self.now * 0.6, *self.levels[:-1]]
        calm = self.mode == "listening" and max(self.levels) <= 0.05
        self.big += ((0.62 if calm else 1.0) - self.big) * min(1, passed * 8)
        if not here and self.seen <= 0:
            self.seen = self.speed = 0.0
            self.last = None
        return here or self.seen > 0

    def draw(self, c, now):
        import cairo
        c.set_operator(cairo.OPERATOR_CLEAR)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        c.push_group()
        size = self.big * (0.5 + 0.5 * min(1.0, max(0.0, self.seen)))  # it grows while it comes in
        c.translate(WIDE + ROUND - self.seen * (2 * ROUND + EDGE), HIGH / 2)
        c.scale(size, size)
        c.arc(0, 0, ROUND, 0, 2 * math.pi)
        c.set_source_rgb(*DARK)
        c.fill()
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        t = now - self.since
        if self.face == "thinking":
            for i in (-1, 0, 1):
                c.arc(i * 18, -6 * max(0, math.sin(t * 5 - i * 0.8)), 4.5, 0, 2 * math.pi)
                c.set_source_rgb(*LIGHT)
                c.fill()
        elif self.face == "speaking":
            for x in range(-34, 35, 2):
                c.line_to(x, 15 * math.cos(x / 34 * math.pi / 2) * (0.65 + 0.35 * math.sin(t * 4.1)) * math.sin(x / 7 - t * 9))
            c.set_source_rgb(*LIGHT)
            c.set_line_width(3.5)
            c.stroke()
        else:
            asks = self.face == "asking"
            if asks:
                c.select_font_face("sans-serif", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                c.set_font_size(13)
                c.set_source_rgb(*AMBER)
                c.move_to(-c.text_extents("Yes or no?").x_advance / 2, -7)
                c.show_text("Yes or no?")
            for i in range(-BARS, BARS + 1):
                high = 2 + (22 if asks else 46) * self.levels[abs(i)] * (1 - 0.13 * abs(i)) + 1.5 * math.sin(t * 3 - abs(i) * 0.7) + 1.5  # it breathes a little: he is there
                self._pill(c, i * (7 if asks else 8.5), 15 if asks else 0, 4, max(4, high), AMBER if asks else LIGHT)
        c.pop_group_to_source()
        c.paint_with_alpha(min(1.0, max(0.0, self.seen * 1.5)) * (0.6 + 0.4 * (self.big - 0.62) / 0.38))

    @staticmethod
    def _pill(c, x, y, wide, high, colour):
        r = min(wide, high) / 2
        c.new_sub_path()
        for cx, cy, turn in ((x + wide / 2 - r, y - high / 2 + r, -1), (x + wide / 2 - r, y + high / 2 - r, 0), (x - wide / 2 + r, y + high / 2 - r, 1), (x - wide / 2 + r, y - high / 2 + r, 2)):
            c.arc(cx, cy, r, turn * math.pi / 2, (turn + 1) * math.pi / 2)
        c.set_source_rgb(*colour)
        c.fill()


class Window:
    """Its place on the screen: a layer above the windows (zwlr_layer_shell_v1). Two pictures take turns, one is drawn while the other is shown."""

    def __init__(self):
        import cairo
        self.wl = wl = Client()
        try:
            maker, shm, shell = wl.bind("wl_compositor"), wl.bind("wl_shm"), wl.bind("zwlr_layer_shell_v1")
            self.surface, self.layer, nowhere, pool = (wl.new_id() for _ in range(4))
            wl.send(maker, 0, uint(self.surface))
            wl.send(shell, 0, uint(self.layer, self.surface, 0, 3) + text("jarvis"))  # 3 = above everything
            wl.send(self.layer, 0, uint(WIDE, HIGH))
            wl.send(self.layer, 1, uint(8))  # at the right, half way up
            wl.send(self.layer, 4, uint(0))  # no keys
            wl.send(maker, 1, uint(nowhere))
            wl.send(self.surface, 5, uint(nowhere))  # no clicks
            wl.send(self.surface, 6)
            self.ready = self.closed = False
            size = WIDE * HIGH * 4
            fd = os.memfd_create("jarvis-popup")
            try:
                os.ftruncate(fd, size * 2)
                memory = mmap.mmap(fd, size * 2)
                wl.send(shm, 0, uint(pool, size * 2), fd=fd)
            finally:
                os.close(fd)
            self.canvas = {}  # picture -> what is drawn on
            for n in (0, 1):
                picture = wl.new_id()
                wl.send(pool, 0, uint(picture, n * size, WIDE, HIGH, WIDE * 4, 0))
                self.canvas[picture] = cairo.ImageSurface.create_for_data(memoryview(memory)[n * size:(n + 1) * size], cairo.FORMAT_ARGB32, WIDE, HIGH)
            self.free = dict(self.canvas)  # not in here = the screen is still using it
            wl.roundtrip(self._event)
        except BaseException:
            wl.close()
            raise

    def _event(self, obj, op, payload):
        if obj == self.layer and op == 0:
            self.wl.send(self.layer, 6, uint(read_uint(payload)))
            self.ready = True
        elif obj == self.layer:
            self.closed = True
        elif obj in self.canvas:
            self.free[obj] = self.canvas[obj]

    def show(self, draw):
        import cairo
        if not self.ready or not self.free:
            return
        picture, canvas = self.free.popitem()
        draw(cairo.Context(canvas))
        canvas.flush()
        self.wl.send(self.surface, 1, uint(picture, 0, 0))
        self.wl.send(self.surface, 2, uint(0, 0, WIDE, HIGH))
        self.wl.send(self.surface, 6)

    def news(self):
        self.wl.arrived(self._event)
        if self.closed:
            raise RuntimeError("the screen took the sign away")


def main(orders):
    """Reads what Jarvis tells until he is gone."""
    sign, window, rest, broken = Sign(), None, b"", 0.0
    os.set_blocking(orders, False)
    while True:
        active = sign.mode in SHOWN or window
        if active:
            time.sleep(1 / 30)
        ready, _, _ = select.select([orders], [], [], 0 if active else None)
        if ready:
            if not (chunk := os.read(orders, 4096)):
                return
            *lines, rest = (rest + chunk).split(b"\n")
            for line in lines:
                sign.hear(line.decode())
        try:
            now = time.time()
            if not window and sign.mode in SHOWN and now - broken > 5:
                window = Window()
            if window:
                window.news()
                if sign.step(now):
                    window.show(lambda c: sign.draw(c, now))
                else:
                    window.wl.close()
                    window = None
        except (OSError, RuntimeError, KeyError) as why:  # the screen is locked, or has no such layers: once more in five seconds
            print(f"popup: {type(why).__name__}: {why}", file=sys.stderr, flush=True)
            if window:
                window.wl.close()
            window, broken = None, now


def show():
    """All signs, with a pretended voice."""
    him = Popup()
    for mode in ("hearing", "thinking", "speaking", "asking", "listening", "waiting"):
        him.tell(mode)
        for n in range(40 if mode != "waiting" else 8):
            him.tell(int(-28 + 12 * math.sin(n * 0.9) + 6 * math.sin(n * 2.3)) if mode in ("hearing", "asking") or mode == "listening" and n > 15 else QUIET)
            time.sleep(0.08)


if __name__ == "__main__":
    show() if "--show" in sys.argv else main(sys.stdin.fileno())
