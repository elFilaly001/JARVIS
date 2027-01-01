"""What every part of the body shares: the list of actions, the settings, the log, and a few small helpers.

    @does("music.next")          this function does that action; it gets what stands in "what" (a text, often empty)
    def next_song(what): ...     it returns what to say, "" when he can see or hear it himself
    raise No("why not")          it was not done, and this is what is said
    later("...")                 something to say when he is free: a timer, a build that is finished
    later("Should I ...?", yes)  the same with a question: yes() is done after his yes, now or later ("yes, bring it over")
    later(text, yes, then)       then() = when he has heard it; with a question, when he said no to it. A text that is a function is made when it is said: "" = not any more
"""
import difflib
import glob
import json
import os
import random
import re
import shutil
import subprocess
import threading
import time

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
STATE = os.path.join(ROOT, "state")
HOME = os.path.expanduser("~")
with open(os.path.join(HERE, "settings.yaml"), encoding="utf-8") as _f:
    SETTINGS = yaml.safe_load(_f)
with open(os.path.join(ROOT, "brain", "settings.yaml"), encoding="utf-8") as _f:
    NAMES = yaml.safe_load(_f)
with open(os.path.join(ROOT, "brain", "manner.yaml"), encoding="utf-8") as _f:
    MANNER = yaml.safe_load(_f)  # how he talks

DO, QUESTION = {}, {}
making = []  # the website that is being built: it has a name already, but no folder in Documents yet
waiting = []  # what `later` keeps: (text, what a yes does or None), and behind it what happens then, when there is something
offers = []  # questions of `later` that got no yes yet: the newest one can still be accepted
busy = {}  # what runs in the background: {name: what he says about it}
BEFORE = "\n\nWhat you two had said before that (to know who and what he means; what he wished for this same thing there counts too):\n"  # stands behind his words for who plans something, when he points at the talk: "build him a site for it"


class No(Exception):
    """It didn't happen; the text is what he says."""


def does(*actions):
    def keep(function):
        DO.update(dict.fromkeys(actions, function))
        return function
    return keep


def asks(*actions):
    """The question before an action, better than the general one. It may raise No: then it isn't asked and not done. "" = nothing to ask, the order was clear."""
    def keep(function):
        QUESTION.update(dict.fromkeys(actions, function))
        return function
    return keep


def later(text, yes=None, then=None):
    waiting.append((text, yes, then) if then else (text, yes))


def behind(name, saying, work):
    """Run work() in the background. `saying`: "measuring the disk", the answer to "what are you doing?"."""
    if name in busy:
        raise No(f"I'm still {busy[name]}.")
    busy[name] = saying

    def run():
        try:
            if said := work():
                later(said)
        except No as why:
            later(str(why))
        except Exception as problem:
            log(f"FAILED {name}: {type(problem).__name__}: {str(problem)[:200]}")
            later(f"I had to stop {saying}: something broke. It's in my log.")
        finally:
            busy.pop(name, None)
    threading.Thread(target=run, name=name, daemon=True).start()


def log(line):
    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, "actions.log"), "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {line}\n")


# ---- files ----
def read(path, default="", most=None):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read(most) if most else f.read()
    except OSError:
        return default


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            got = json.load(f)
    except (OSError, ValueError):
        return default
    return got if isinstance(got, type(default)) else default


def write(path, text):
    """In one step: never half a file. What is in state/ can only be read by him."""
    new = f"{path}.{os.getpid()}-{threading.get_ident()}.new"  # a name for each: two searches at once took each other's half-written file away, and his answer broke off (1 January 2027)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600 if path.startswith(STATE) else 0o666)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    if os.path.exists(path) and not path.startswith(STATE):
        shutil.copymode(path, new)
    os.replace(new, path)


def write_json(path, data):
    write(path, json.dumps(data, ensure_ascii=False, indent=1))


# ---- programs ----
def run(*parts, seconds=10, **more):
    """(worked?, what it printed). A list of words, never a shell."""
    try:
        done = subprocess.run(parts, capture_output=True, text=True, errors="replace", timeout=seconds, **more)
    except (OSError, subprocess.SubprocessError) as problem:
        return False, str(problem)
    return done.returncode == 0, (done.stdout if done.returncode == 0 else done.stderr or done.stdout).strip()


def newest_node():
    """The folder of the newest Node that nvm has, or "". By its number: as a text v9 is more than v24."""
    found = glob.glob(f"{HOME}/.nvm/versions/node/v*/bin/node")
    return os.path.dirname(max(found, key=lambda p: [int(n) for n in re.findall(r"\d+", p.split("/")[-3])], default=""))


def with_node():
    """Started at login he knows only the Node of the system: nvm stands in ~/.bashrc, and nobody has read that. On 31 December the workshop died of it, because Pi needs a newer one. What he starts gets the same one as his terminals."""
    path = os.environ.get("PATH", "")
    if "/.nvm/versions/node/" not in path and (folder := newest_node()):
        os.environ["PATH"] = f"{folder}:{path}"


def launch(*parts):
    """Start a program that lives on its own."""
    if not shutil.which(parts[0]):
        raise No(f"{os.path.basename(parts[0])} is not installed.")
    subprocess.Popen(parts, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, cwd=HOME)


def until(test, seconds, every=0.1):
    """What test() gave, as soon as it is something, or its last answer."""
    end = time.monotonic() + seconds
    while not (got := test()) and time.monotonic() < end:
        time.sleep(every)
    return got


# ---- words ----
_said = {}


def _pick(key, rows):
    """Another wording than the last time. A test puts the first one here."""
    _said[key] = random.choice([r for r in rows if r != _said.get(key)] or rows)
    return _said[key]


def line(key, **names):
    """One of the short things he says by himself, from brain/manner.yaml."""
    return _pick(key, MANNER["lines"][key]).format(**names)


_SIR = re.compile(r"^\s*sir,\s+(?=\w)|(?:,\s*|\b(yes|no|sure|right|okay|sorry|well|thanks|morning|afternoon|evening|night)\s+)sir\b(?=\s*(?:[.,!?:;]|$))", re.I)


def no_sir(text):
    """Without the "sir" the model puts in by itself (user, 1 January: "jarvis still talks like waiter or slave"). "Sir Isaac Newton" stays."""
    out = _SIR.sub(lambda m: m[1] or "", text)
    return out if out[:1] == text[:1] else out[:1].upper() + out[1:]


def _bones(name):
    """The consonants of a name, those that sound alike as one: "Team Team Paula", "Teim Man Pala" and "Tame Impala" are nearly the same then."""
    name = re.sub(r"tch|ch|sh", "t", re.sub(r"\W+", "", name.lower())).replace("ph", "f")
    return (name[:1] + re.sub(r"[aeiouyhw]", "", name[1:])).translate(str.maketrans("mbckqgzdv", "npkkkkstf"))


def same_sound(said, name):
    """Can what he said be this name? 0 = no, else how near it is, up to 2. A short name has few sounds, so its letters must fit better: "Stromae" is not "Stormy"."""
    a, b, letters = _bones(said), _bones(name), [re.sub(r"\W+", "", n.lower()) for n in (said, name)]
    alike = lambda x, y: difflib.SequenceMatcher(None, x, y).ratio()
    if not a or not b or (sound := alike(a, b)) < 0.9 or (spelled := alike(*letters)) < (0.6 if len(b) > 4 else 0.8):
        return 0
    return sound + spelled


def flat(text):
    """"VS Code" -> "vscode": how names are compared."""
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def listed(items):
    items = [str(i) for i in items]
    return ", ".join(items[:-1]) + " and " + items[-1] if len(items) > 1 else "".join(items)


_NUMBER = {w: n for n, words in enumerate(("zero", "one first a an", "two second", "three third", "four fourth", "five fifth", "six sixth", "seven seventh", "eight eighth", "nine ninth", "ten tenth"))
           for w in words.split()}


_TEENS = {w: str(n) for n, w in enumerate("eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), 11)}
_TENS = {w: n * 10 for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}


def number(text, default=None):
    """The first number in a text: "3", "the third", "tab 3" -> 3, "fifty-five" -> 55, "a hundred" -> 100. "last" -> -1."""
    text = re.sub(rf"\b(?:({'|'.join(_NUMBER)})[\s-]+)hundred\b", lambda m: str(_NUMBER[m[1]] * 100), str(text).lower())
    text = re.sub(rf"\b({'|'.join(_TENS)})(?:[\s-]+({'|'.join(w for w, n in _NUMBER.items() if 0 < n < 10 and len(w) > 2)}))?\b", lambda m: str(_TENS[m[1]] + _NUMBER.get(m[2], 0)), text)  # until 30 December "fifty five" was 5
    text = re.sub(rf"\b(?:{'|'.join(_TEENS)})\b", lambda m: _TEENS[m[0]], text)
    for word in re.findall(r"\d+(?:st|nd|rd|th)|\d+|[a-z]+", text):
        if word.isdigit() or word in _NUMBER and word not in ("a", "an"):
            return int(word) if word.isdigit() else _NUMBER[word]
        if word == "last":
            return -1
        if m := re.fullmatch(r"(\d+)(?:st|nd|rd|th)", word):
            return int(m[1])
    return default


def system():
    """"Pop!_OS 24.04 LTS, a Linux"."""
    name = re.search(r'^PRETTY_NAME="?([^"\n]+)', read("/etc/os-release"), re.M)
    return f"{name[1]}, a Linux" if name else "a Linux"


def size(n):
    """Bytes for the ear."""
    for unit, name in ((10 ** 12, "terabytes"), (10 ** 9, "gigabytes")):
        if n >= unit:
            return f"{n / unit:.1f}".removesuffix(".0") + f" {name}" if n < 10 * unit else f"{n / unit:.0f} {name}"
    return f"{n / 10 ** 6:.0f} megabytes"


def ago(at):
    """"today", "yesterday", "5 days ago": by the calendar, for the model and for his ears."""
    days = round((time.mktime(time.strptime(time.strftime("%Y-%m-%d"), "%Y-%m-%d")) - time.mktime(time.strptime(time.strftime("%Y-%m-%d", time.localtime(at)), "%Y-%m-%d"))) / 86400)
    return "today" if days < 1 else "yesterday" if days == 1 else f"{days} days ago" if days < 60 else f"{days // 30} months ago"


def projects():
    """{name: folder} of his projects: every folder directly in Documents that isn't left out."""
    root = os.path.expanduser(NAMES["projects"])
    return {d: os.path.join(root, d) for d in sorted(os.listdir(root)) if not d.startswith(".") and d not in NAMES["not_projects"] and os.path.isdir(os.path.join(root, d))}
