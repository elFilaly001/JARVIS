"""VS Code: its terminals, its file tabs, and opening a project.

He can't click there, so everything is one of his OWN shortcuts (keys.py): bound in keybindings.json to exactly the commands given here, then pressed.
The only texts that ever get into a terminal are the fixed lines of `LINES` (projects.py, phone.py), in a folder of the project list.
"""
import contextlib
import glob
import json
import os
import re
import signal
import time

from . import keys, windows
from .common import HOME, No, does, flat, launch, listed, log, number, projects, read, until

_BINDINGS = f"{HOME}/.config/Code/User/keybindings.json"
_WAIT = 1.5  # VS Code needs a moment to read keybindings.json after a change
REACH = 9  # "go to terminal N" exists for the first nine; a line is typed only in 1 to 6
ended = {"at": 0.0}  # when he last stopped something himself: focus.py doesn't report that
_used = {}  # {shell: when he typed in it}
_EDITOR = "workbench.action.focusActiveEditorGroup"  # first: with a terminal in front VS Code gives the keys to the shell


def is_code(window):
    return windows.is_app(window, "vscode")


# ---- his shortcuts ----
def _step(command, **more):
    return {"command": f"workbench.action.{command}", "args": more}


def _bind(shortcut, commands):
    """True when the file had to change. Every other entry stays as it is."""
    key = "+".join(keys.SHORTCUTS[shortcut][1])
    want = {"key": key, "command": "runCommands", "args": {"commands": commands}}
    try:
        rows = json.loads(read(_BINDINGS) or "[]")
    except ValueError:
        raise No("Your VS Code shortcuts file has comments in it, sir, so I left it alone and can't do that.") from None
    if want in rows:
        return False
    text = json.dumps([r for r in rows if r.get("key") != key] + [want], indent=2)
    os.makedirs(os.path.dirname(_BINDINGS), exist_ok=True)
    with open(_BINDINGS, "w", encoding="utf-8") as f:  # the same file, not a new one in its place: VS Code watches it
        f.write(text)
    return True


def press(shortcut, commands, project=""):
    """Bind it when needed, then press it. `project`: only while the window of that project is in front."""
    was = windows.front()
    if not is_code(was):
        raise No("VS Code has to be in front for that, sir.")
    if _bind(shortcut, commands):
        time.sleep(_WAIT)
        if not is_code(windows.front()):  # something else came to the front meanwhile
            windows.bring(lambda w: is_code(w) and w["title"] == was["title"])
    if project and not shows(windows.front(), project):
        raise No(f"The window of {project} isn't in front any more, sir.")
    keys.send(shortcut)


# ---- the window of a project ----
def names_of(project):
    """What its window can be called: the project, its workspace files, its main folders ("dor-front")."""
    try:
        inside = os.listdir(projects()[project])
    except (OSError, KeyError):
        inside = []
    return [project, *(f.removesuffix(".code-workspace") for f in inside if f.endswith(".code-workspace")), *(d for d in inside if flat(d).startswith(flat(project)) and "." not in d)]


def shows(window, project):
    return is_code(window) and any(windows.in_title(window, n) for n in names_of(project))


def windows_of(project):
    names = names_of(project)
    return [w for w in windows.every() if is_code(w) and any(windows.in_title(w, n) for n in names)]


def current():
    """The project of the VS Code window he looks at, or of the only one that is open, or ""."""
    codes = sorted((w for w in windows.every() if is_code(w)), key=lambda w: not w["active"])
    if not codes or len(codes) > 1 and not codes[0]["active"]:
        return ""
    return next((p for p in projects() if shows(codes[0], p)), "")


def open_project(project, wait=0):
    """Its window in front, opened when it isn't there yet. `wait`: until it is there."""
    if windows.bring(lambda w: shows(w, project)):
        return
    folder = projects()[project]
    spaces = [f for f in glob.glob(f"{glob.escape(folder)}/*.code-workspace")]
    launch(code(), spaces[0] if len(spaces) == 1 else folder)
    if wait:
        if not until(lambda: shows(windows.front(), project), wait, 0.3):
            if not windows.bring(lambda w: shows(w, project)):
                raise No(f"The window of {project} didn't open, sir.")
        time.sleep(2.5)  # its terminals need the window to be ready


def code():
    return next((p for p in ("/usr/bin/code", "/usr/share/code/bin/code", "/snap/bin/code") if os.access(p, os.X_OK)), "code")


# ---- terminals ----
def _shells():
    """[pid] of the shells in VS Code's terminals, the oldest first: the order in which they are numbered."""
    found = []
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            name, _, rest = read(f"/proc/{pid}/stat").partition(" (")[2].rpartition(") ")
            rest = rest.split()
            if name in ("bash", "zsh", "fish", "sh", "dash") and int(rest[4]) and re.search(r"/(?:code|vscode)", os.readlink(f"/proc/{rest[1]}/exe"), re.I):
                found.append((int(rest[19]), pid))
        except (OSError, ValueError, IndexError):
            continue
    return [pid for _, pid in sorted(found)]


def _born(shell):
    """(the VS Code window it belongs to, the folder it was opened in). Nothing else of its surroundings is kept."""
    env = dict(e.split("=", 1) for e in read(f"/proc/{shell}/environ").split("\0") if e.startswith(("VSCODE_GIT_IPC_HANDLE=", "PWD=")))
    return env.get("VSCODE_GIT_IPC_HANDLE", ""), env.get("PWD", "")


def shells(project=""):
    """The terminals of the window in front, or of a project's window, in their order. None = with several windows he can't be sure."""
    every = _shells()
    if sum(map(is_code, windows.every())) < 2:
        return every
    folder = os.path.realpath(projects().get(project or current(), "/nowhere"))
    born = {s: _born(s) for s in every}
    marks = {mark for mark, at in born.values() if (os.path.realpath(at) + "/").startswith(folder + "/")}
    return [s for s, (mark, _) in born.items() if mark in marks] if len(marks) == 1 and "" not in marks and all(m for m, _ in born.values()) else None


def runs(shell):
    """[pid] of what a terminal is running."""
    return read(f"/proc/{shell}/task/{shell}/children").split()


def _free(shell):
    rest = read(f"/proc/{shell}/stat").rpartition(") ")[2].split()
    return len(rest) > 5 and not runs(shell) and rest[2] == rest[5]  # at its prompt, nothing in the background


def folder_of(pid):
    try:
        return os.path.realpath(os.readlink(f"/proc/{pid}/cwd"))
    except OSError:
        return ""


def safe(folder):
    """A real folder whose name can stand between quotes in a terminal."""
    return os.path.isdir(folder) and not re.search(r"['\"\\\r\n$`]", folder)


def type_line(line, folder, project):
    """One of the FIXED lines, in a free terminal of this project's window or a new one. Callers pass constants, never words that were said."""
    if not safe(folder):
        raise No("I won't type the name of that folder into a terminal, sir.")
    open_project(project, wait=25)
    now = time.time()
    free = [(folder_of(s) != os.path.realpath(folder), n, s) for n, s in enumerate((shells(project) or [])[:6], 1) if now - _used.get(s, 0) > 20 and _free(s)]
    if free:
        _, n, shell = min(free)
        # Ctrl+E Ctrl+U first: what somebody left half typed there must not become a part of this line
        press("line", [_step(f"terminal.focusAtIndex{n}"), _step("terminal.sendSequence", text=f"\u0005\u0015cd '{folder}' && {line}\r")], project)
        _used[shell] = time.time()
        if until(lambda: runs(shell) or folder_of(shell) == os.path.realpath(folder) and not _free(shell), 5, 0.05) or folder_of(shell) == os.path.realpath(folder):
            return shell
    before = set(_shells())
    for _ in range(2):  # a key can get lost
        press("line", [_step("terminal.newWithCwd", cwd=folder), _step("terminal.sendSequence", text=line + "\r")], project)
        if new := until(lambda: set(_shells()) - before, 6, 0.2):
            _used[(shell := new.pop())] = time.time()
            return shell
    raise No("I couldn't open a terminal in VS Code, sir, so nothing was typed.")


def running(line, folder, project=""):
    """[number] of the terminals that run exactly this line in this folder."""
    found, folder = [], os.path.realpath(folder)
    for n, shell in enumerate(shells(project) or [], 1):
        for pid in runs(shell):
            typed = " ".join(read(f"/proc/{pid}/cmdline").replace("\0", " ").split())
            if typed.endswith(line) and folder_of(pid) == folder:
                found.append(n)
    return found


def _pressed(n, project):
    """Ctrl+C in terminal n with the keyboard. False = another window had it, and nothing was pressed."""
    try:
        press("stop", [_step(f"terminal.focusAtIndex{n}"), _step("terminal.sendSequence", text="\u0003")], project)
        return True
    except No as why:
        log(f"STOP without the keyboard: {why}")
        return False


def _signal(shell):
    """The same as Ctrl+C, without a window: what this shell runs in front is told to stop."""
    rest = read(f"/proc/{shell}/stat").rpartition(") ")[2].split()
    if len(rest) > 5 and int(rest[5]) > 1 and rest[5] != rest[2]:  # the shell itself is at its prompt: nothing to stop
        with contextlib.suppress(OSError):
            os.killpg(int(rest[5]), signal.SIGINT)


def interrupt(n, project=""):
    """Stops what runs in terminal n: with Ctrl+C, and when that got lost or another window has the keyboard, without it. Docker and the emulator are told once: twice harms them.
    29 December: a game came to the front, and "the window of Dor isn't in front any more" left the project running."""
    mine = shells(project)
    if mine is None or not 1 <= n <= min(len(mine), REACH):
        raise No(f"I can't tell which one terminal {n} is, sir." if mine is None else f"VS Code has {len(mine)} terminals open, sir, and I can reach the first nine.")
    shell, pids = mine[n - 1], runs(mine[n - 1])
    if not pids:
        raise No(f"Nothing is running in terminal {n}, sir.")
    ended["at"] = time.time()
    gentle = any(re.search(r"docker|qemu|emulator", read(f"/proc/{p}/cmdline")) for p in pids)
    for again in range(1 if gentle else 2):
        if again or not _pressed(n, project):
            _signal(shell)
        if until(lambda: runs(shell) != pids, 30 if gentle else 4, 0.1):
            return ""
    raise No(f"What runs in terminal {n} didn't stop, sir.")


def _number(what, none=0):
    n = number(what, none)
    return len(shells() or []) if n == -1 else n


@does("terminal.open")
def open_terminals(what):
    n = _number(what, 1)
    if not 1 <= n <= 6:
        raise No("I can open one to six terminals, sir.")
    if not is_code(windows.front()) and not windows.bring(is_code):
        raise No("VS Code isn't open, sir.")
    folder, before = projects().get(current(), ""), set(_shells())
    step = _step("terminal.newWithCwd", cwd=folder) if folder else {"command": "workbench.action.terminal.new"}
    for _ in range(2):  # a key can get lost, when another window takes the front
        if (left := n - len(set(_shells()) - before)) > 0 and windows.bring(is_code):
            press("terminals", [step] * left)
            until(lambda: len(set(_shells()) - before) >= n, 5, 0.2)
    if (came := len(set(_shells()) - before)) < n:
        raise No(f"Only {came} of {n} terminals opened, sir." if came else "No terminal opened, sir. Another window kept the keyboard.")
    return ""


@does("terminal.focus")
def focus_terminal(what):
    n = _number(what, 1)
    if not 1 <= n <= REACH:
        raise No("I can go to terminal one to nine, sir.")
    if not is_code(windows.front()) and not windows.bring(is_code):
        raise No("VS Code isn't open, sir.")
    press("go", [f"workbench.action.terminal.focusAtIndex{n}"])
    return ""


@does("terminal.count")
def count(_=""):
    every = _shells()
    busy = [n for n, s in enumerate(every, 1) if runs(s)]
    return (f"{len(every)} terminal{'s are' if len(every) != 1 else ' is'} open, sir" + (f", and {listed(busy)} {'is' if len(busy) == 1 else 'are'} running something." if busy else ", all free.")) if every else "No terminal is open in VS Code, sir."


@does("terminal.stop")
def stop_terminal(what):
    n = _number(what)
    if not n:
        busy = [i for i, s in enumerate(shells() or [], 1) if runs(s)]
        if len(busy) != 1:
            raise No(f"Which terminal, sir? {listed(busy)} are running something." if busy else "No terminal is running anything, sir.")
        n = busy[0]
    if not is_code(windows.front()):
        windows.bring(is_code)  # so that he sees it; it is stopped also when this fails
    return interrupt(n)


@does("terminal.closeall")
def close_terminals(_=""):
    if not is_code(windows.front()) and not windows.bring(is_code):
        raise No("VS Code isn't open, sir.")
    if not (mine := set(shells() or _shells())):
        raise No("No terminal is open in VS Code, sir.")
    ended["at"] = time.time()
    for _ in range(2):
        if mine & set(_shells()) and windows.bring(is_code):
            press("close_terminals", ["workbench.action.terminal.killAll"])
            until(lambda: not mine & set(_shells()), 5, 0.2)
    if left := mine & set(_shells()):
        raise No(f"{len(left)} terminal{'s are' if len(left) > 1 else ' is'} still open, sir.")
    return ""


# ---- files ----
def shown():
    """(name of the open file, has it unsaved changes?) of the VS Code window he looks at."""
    w = next((w for w in sorted(windows.every(), key=lambda w: not w["active"]) if is_code(w)), None)
    title = (w or {"title": ""})["title"]
    parts = re.sub(r"^[●•*]\s*", "", title).split(" - ")
    return (parts[0].strip() if len(parts) > 2 else ""), bool(re.match(r"[●•*]", title))


def show(path, line=0, column=1):
    """The file in front. False when it isn't."""
    here = lambda w: is_code(w) and f"{re.sub(r'^[●•*] *', '', w['title'])} - ".startswith(f"{os.path.basename(path)} - ")
    began = any(map(is_code, windows.every()))
    launch(code(), "-r", "-g", f"{path}:{line}:{column}" if line else path)
    return bool(until(lambda: here(windows.front()), 4 if began else 20, 0.1) or windows.bring(here))  # the one in front first: another project can have a file of this name


def close_file(everything=False):
    """The tab in front, or all of them; never the window. VS Code itself asks about unsaved changes."""
    if not is_code(windows.front()) and not windows.bring(is_code):
        raise No("VS Code isn't open, sir.")
    name, _ = shown()
    if not name:
        raise No("No file is open in VS Code, sir.")
    before = windows.front()["title"]
    press("close_files" if everything else "close_file", [_EDITOR, f"workbench.action.{'closeAllEditors' if everything else 'closeActiveEditor'}"])
    if not until(lambda: (w := windows.front()) and w["title"] != before, 2):
        raise No(f"{name} is still open, sir. VS Code may be asking about unsaved changes.")
    return ""
