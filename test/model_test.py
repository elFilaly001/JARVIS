"""Qwen4 comes and goes by itself (loads the real model, 40 s).   python3 test/model_test.py   The game is a made-up one, so the old Jarvis doesn't notice."""
import os
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from workshop import model

SERVE = "import os, sys; sys.path.insert(0, sys.argv[1]); from workshop import model as m; m.game_running = lambda: 'a test' if os.path.exists(sys.argv[2]) else None; m.SETTINGS['free_after_minutes'] = float(sys.argv[3]); m.serve()"


class Model(unittest.TestCase):
    def setUp(self):
        model.stop()
        self.flag = os.path.join(tempfile.mkdtemp(), "game")

    def begin(self, minutes):
        p = subprocess.Popen([sys.executable, "-c", SERVE, ROOT, self.flag, str(minutes)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.addCleanup(p.kill)
        for _ in range(120):
            if model.up():
                return p
            time.sleep(0.5)
        self.fail("it did not start")

    def test_a_game_frees_the_card(self):
        p = self.begin(5)
        open(self.flag, "w").close()
        self.assertIn("a game started", p.communicate(timeout=12)[0])
        self.assertFalse(model.up())

    def test_a_hot_card_rests(self):
        """With a limit the card is always above, it stands still, and a game still ends it."""
        p = subprocess.Popen([sys.executable, "-c", SERVE.replace("m.serve()", "m.SETTINGS.update(rest_at=1, go_on_at=1); m.serve()"), ROOT, self.flag, "5"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.addCleanup(p.kill)
        time.sleep(3)
        child = subprocess.run(["pgrep", "-P", str(p.pid)], capture_output=True, text=True).stdout.split()[0]
        with open(f"/proc/{child}/stat", encoding="ascii") as f:
            self.assertEqual(f.read().rsplit(")", 1)[1].split()[0], "T")
        open(self.flag, "w").close()
        self.assertIn("a game started", p.communicate(timeout=12)[0])
        self.assertFalse(os.path.exists(f"/proc/{child}"))

    def test_nobody_asks(self):
        p = self.begin(0.05)
        self.assertIn("nobody needs me", p.communicate(timeout=20)[0])
        self.assertFalse(model.up())

    def test_a_job_waits_until_the_game_is_over(self):
        games, told, real = iter(["a test", "a test"]), [], model.game_running
        self.addCleanup(setattr, model, "game_running", real)
        model.game_running = lambda: next(games, None)
        model.ready(tell=told.append)
        self.assertEqual((len(told), model.up()), (2, True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
