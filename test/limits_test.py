"""The limits of the workshop with the real Pi and the real model (needs Ollama).   python3 test/limits_test.py"""
import os
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from workshop.cage import Cage
from workshop.pi import Step


class Limits(unittest.TestCase):
    def go(self, order, meanwhile=None, **limits):
        with tempfile.TemporaryDirectory(prefix="jarvis-job-") as folder, Cage(folder, gate=True) as cage:
            step = Step(cage, **limits)
            if meanwhile:
                threading.Thread(target=meanwhile, args=(step, cage), daemon=True).start()
            result = step.do(order)
            return result, cage, folder

    def test_stop_that(self):
        said = []

        def stop(step, cage):
            while not step.doing.startswith("bash"):
                time.sleep(0.05)
            said.append(time.time())
            step.stop()
        result = self.go("Run the command `sleep 50` with bash, then say done.", stop)[0]
        self.assertLess(time.time() - said[0], 4)
        self.assertEqual((result.well, result.why), (False, "you said stop"))

    def test_too_long(self):
        result = self.go("Run the command `sleep 50` with bash, then say done.", minutes=0.1)[0]
        self.assertIn("took longer", result.why)
        self.assertLess(result.seconds, 11)

    def test_too_many_answers(self):
        result = self.go("Make the files 1.txt to 8.txt, each in a step of its own with the write tool, and wait for the result of each one.", turns=3)[0]
        self.assertIn("more than 3", result.why)

    def test_in_circles(self):
        """The same call again and again: told at the third, stopped at the seventh."""
        said = []
        result = self.go("Run `date +%Y` with bash, one call at a time, again and again, until it says 1999. Do nothing else and never stop before.", tell=said.append)[0]
        calls = [x for x in said if x.startswith("bash")]
        self.assertLessEqual(max(map(calls.count, calls)), 7)
        self.assertLess(result.seconds, 120)
        print("calls:", len(calls), "why:", result.why, "| said:", result.said[:200])

    def test_same_error(self):
        result = self.go("Run `cat /nowhere` with bash exactly six times, one after another, each as its own step, whatever comes back.")[0]
        self.assertIn("same error", result.why)

    def test_jarvis_takes_the_model(self):
        """Held for two seconds in the middle of a question: the job goes on and ends well. Nothing that is being written gets lost."""
        def talk(step, cage):
            while not cage.gate.asking:
                time.sleep(0.01)
            time.sleep(0.4)
            cage.gate.hold()
            time.sleep(2)
            cage.gate.release()
        result, cage, _ = self.go("Write a poem of 20 lines about a garage into poem.txt.", talk)
        self.assertTrue(result.well, result.why)
        self.assertLessEqual(cage.gate.count["dropped"], 1)  # 1 when it was still reading


if __name__ == "__main__":
    unittest.main(verbosity=2, warnings="ignore")
