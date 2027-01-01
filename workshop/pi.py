"""Starts Pi in the cage for ONE step of a job, and watches it. Pi knows no limits of its own, so they are here.

    step = Step(cage, role="coder", tell=print)
    result = step.do("Repair the bug that makes `node --test` fail.")
    step.stop()     from another thread: "stop that"
    step.doing      what he does right now: "How is it going?"
"""
import collections
import json
import os
import queue
import re
import subprocess
import threading
import time

from .cage import SETTINGS

PI = "/opt/pi/node_modules/@earendil-works/pi-coding-agent/dist/cli.js"
RULES = """You work in the current folder. Write paths from there: app/page.tsx, never /app/page.tsx.
There is no internet and nothing can be installed. Use only the packages in package.json.
The official docs are on this computer: `docs nextjs params in a page` gives the best page (also react, typescript, tailwind, nodejs...). When you are not sure how something is written, or an error comes back twice, look there instead of guessing or searching in node_modules.
Data that is there stays: never empty or overwrite a file you did not make yourself, also not to try something.
One answer holds about 150 lines, your thinking included; what is longer is cut off and lost. Before something big, decide for yourself how to divide it, and give each piece an answer of its own.
Leave functions that exist as they are, unless you are asked to change them: call them.
Before you say you are done, read the order once more, point by point, and run the checks. Say plainly what does not work."""
CUT = """Your last answer was cut off: it was too long, and nothing of it was kept. The same again would be cut off again.
So make the work smaller. Decide yourself where it can be divided (a file, a page, a group of texts, one part of a long file) and write only the first piece now, with little thinking. Write the next pieces in your next answers: a new file with write, more of the same file with edit or `cat >>`. Go on until the whole order is done."""
CUTS = 4  # so often he may try to divide it better
Result = collections.namedtuple("Result", "well why said turns seconds tools cuts", defaults=(0,))


def _text(content):
    return content if isinstance(content, str) else "\n".join(p.get("text", "") for p in content or [] if isinstance(p, dict))


def _size(folder):
    """How many bytes a job wrote, its packages left out."""
    total = 0
    for base, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d != "node_modules"]
        for name in names:
            try:
                total += os.lstat(os.path.join(base, name)).st_size
            except OSError:
                pass
    return total


def _same(error, command=""):
    """How an error is recognised when it comes again: its text without times. Numbers stay: 37.50 instead of 25.00 is progress.
    A search that found nothing has no text of its own, so there the command counts."""
    text = re.sub(r"Command exited with code \d+|\(no output\)", "", error)
    text = re.sub(r"\s+", " ", re.sub(r"duration_ms:? [\d.]+|\(?\b\d+(?:\.\d+)?\s?m?s\b\)?|0x[0-9a-f]+", "", text)).strip()
    return text or f"nothing from {command}"


class Step:
    def __init__(self, cage, role="", tools="read,bash,edit,write,grep,find,ls", tell=lambda what: None, minutes=None, turns=None):
        self.cage, self.tell = cage, tell
        self.minutes, self.turns = minutes or SETTINGS["step_minutes"], turns or SETTINGS["step_turns"]
        self.doing, self.why = "starting", ""
        self.line = ["node", PI, "--mode", "rpc", "--no-session", "--agent-dir", "/tmp/agent", "--offline", "--provider", "ollama", "--model", SETTINGS["model"], "--tools", tools,
                     "--no-skills", "--no-extensions", "--no-mcp", "--no-prompt-templates", "--no-themes", "--no-context-files", "--no-approve", "--append-system-prompt", RULES]
        for skill in cage.skills:
            self.line += ["--skill", f"/opt/skills/{skill}"]
        self.role, self.process, self._stop = role, None, threading.Event()

    def stop(self, why="you said stop"):
        self.why = self.why or why
        self._stop.set()

    def _send(self, **command):
        try:
            self.process.stdin.write(json.dumps(command).encode() + b"\n")
            self.process.stdin.flush()
        except (OSError, ValueError):
            pass

    def do(self, order):
        """One order in a fresh session, until he is done or a limit is reached."""
        began, records, tools, errors, turns, said, what = time.time(), queue.Queue(), [], collections.Counter(), 0, "", ""
        self.process = self.cage.start(self.line, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        noise = collections.deque(maxlen=20)
        threading.Thread(target=lambda: [noise.append(line) for line in self.process.stderr], daemon=True).start()
        threading.Thread(target=self._listen, args=(records,), daemon=True).start()
        # A model may overlook a skill, so the one of the role is called by its name.
        self._send(type="prompt", message=(f"/skill:{self.role} " if self.role in self.cage.skills else "") + order)
        well, broken, looked, waited, same, cuts, short = False, "", began, 0, collections.Counter(), 0, False  # short: his last answer was cut off
        try:
            while True:
                if self._stop.is_set():
                    break
                if time.time() - began - waited > self.minutes * 60:
                    self.stop(f"it took longer than {self.minutes} minutes")
                    break
                if (since := time.time() - looked) > 3:
                    looked = time.time()
                    if self.cage.gate and self.cage.gate.waiting():
                        waited += since  # a hot card or a game is not his fault
                    if _size(self.cage.job) > SETTINGS["disk_gb"] * 1e9:
                        self.stop("it wrote too much to the disk")
                        break
                try:
                    record = records.get(timeout=0.3)
                except queue.Empty:
                    continue
                kind = record.get("type")
                if kind == "closed":
                    self.why = self.why or "Pi ended by itself: " + b" ".join(n for n in noise if not n.lstrip().startswith(b"at ")).decode("utf-8", "replace")[-300:]  # without the stack: what went wrong stands above it
                    break
                if kind == "response" and not record.get("success"):
                    self.stop(f"Pi refused the order: {record.get('error')}")
                elif kind == "tool_execution_start":
                    args = record.get("args") or {}
                    what = str(args.get("command") or args.get("path") or args.get("pattern") or "")
                    tools.append((record["toolName"], what))
                    self.doing = f"{record['toolName']} {what}"[:160]
                    self.tell(f"{record['toolName']} {json.dumps(args, ensure_ascii=False)[:700]}")
                    call = json.dumps([record["toolName"], args], sort_keys=True)
                    if record["toolName"] in ("edit", "write") and call not in same:  # the very same text again is no change: a designer once wrote one file thirty times
                        same.clear()  # after a change it may be worth another look
                    same[call] += 1
                    if same[call] == 3 and max(same.values()) == 3 and list(same.values()).count(3) == 1:  # a model that reads the same file for ever: told once, stopped when it doesn't help
                        self._send(type="steer", message=f"You did exactly the same three times now: {self.doing}. Its answer stays the same. Don't do it again. You know enough: make the change the order asks for now, or say why nothing has to change.")
                    elif same[call] >= 6:
                        self.stop(f"he went in circles with: {self.doing}")
                elif kind == "tool_execution_end" and record.get("isError"):
                    self.tell(f"   ERROR {_text((record.get('result') or {}).get('content'))[:500]}")
                    error = _same(_text((record.get("result") or {}).get("content")), what)
                    errors[error] += 1
                    if errors[error] >= SETTINGS["same_error"]:
                        self.stop("the same error came back three times")
                elif kind == "message_end" and (message := record.get("message") or {}).get("role") == "assistant":
                    said = _text(message.get("content")) or said
                    self.tell(f"   SAYS {_text(message.get('content')).strip()[:500]} [{message.get('stopReason')}]")
                    broken = message.get("errorMessage") or "" if message.get("stopReason") == "error" else ""
                    short = message.get("stopReason") == "length"
                elif kind == "turn_end":
                    turns += 1
                    if turns >= self.turns and record.get("toolResults"):
                        self.stop(f"he needed more than {self.turns} answers")
                elif kind == "agent_settled" and short and cuts < CUTS:  # he can't see that himself: his order simply seems to be over
                    cuts, short = cuts + 1, False
                    self.tell(f"CUT OFF ({cuts}): told to divide the work")
                    self._send(type="prompt", message=CUT)
                elif kind == "agent_settled":
                    well, self.why = not broken, broken
                    break
        finally:
            self._end()
        return Result(well, self.why, said.strip(), turns, round(time.time() - began - waited, 1), tools, cuts)

    def _listen(self, records):
        for line in self.process.stdout:
            try:
                records.put(json.loads(line))
            except ValueError:
                pass
        records.put({"type": "closed"})

    def _end(self):
        """The whole cage goes with its first program (--die-with-parent, its own process space)."""
        self._send(type="abort")
        try:
            self.process.stdin.close()
            self.process.wait(timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            self.process.kill()
            self.process.wait()
        self.doing = "nothing"
