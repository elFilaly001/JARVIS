"""The error in a terminal of VS Code: he reads it once from the screen, looks at the line of code it names, and keeps both for what is asked next.

    terminal.error   goes to the terminal, reads the error, says it
    error.more       "what function is that?", "why?", "how do I fix it?": from what was kept, without looking again

He asks for the function, the place or the line: VS Code goes there too (user: "when i ask what functtion caused the error i want it to focus in it").
29 December: he read the error well, but kept only his own sentence. Asked for the function he explained a text that was selected somewhere else.
"""
import difflib
import os
import re
import time

from brain import llm

from . import files, look, projects, vscode, windows
from .common import No, does, log

KEEP = 600  # seconds that "that function" can still mean the error he read
_FORM = {"type": "object", "required": ["error", "places"], "properties": {
    "error": {"type": "string", "maxLength": 900},
    "places": {"type": "array", "maxItems": 4, "items": {"type": "object", "required": ["file", "line"], "properties": {"file": {"type": "string", "maxLength": 200}, "line": {"type": "integer"}}}}}}
_READ = ("This is the lower part of VS Code, with a terminal in it. Look only at the terminal. Copy the NEWEST error that stands there into \"error\", word for word, with its first lines and without times and process numbers; \"\" when no error stands there "
         "(\"Found 0 errors\" is none). \"places\": the files of the project with their line numbers that the error names, nothing from node_modules, the first one first. A line you can't read clearly: leave it out, never invent code. Never copy passwords, keys or tokens.")
_GO = re.compile(r"\b(?:functions?|methods?|components?|which (?:file|line)|what (?:file|line)|where|show me|open|go to|focus|jump|take me)\b", re.I)
_last = {"at": 0.0, "text": "", "place": None}


def fresh():
    return bool(_last["text"]) and time.time() - _last["at"] < KEEP


def read(rgb):
    """{"error", "places"}. The terminal stands in the lower half: only that, so that small letters stay sharp."""
    return llm.form(look.message(_READ, look.png(look.small(rgb[rgb.shape[0] // 2:], 1280))), _FORM, 500)


def _place(folder, places):
    """(path, line) of the first place that really is a file of this project, or None."""
    for place in places:
        base, want = os.path.basename(place["file"].strip()), place["file"].strip().lstrip("./").split("/")
        every = list(files._walk(folder)) if base else []
        near = difflib.get_close_matches(base, {os.path.basename(p) for p in every}, 1, 0.9)  # "booking.service.ts" was "bookings.service.ts": small letters
        found = [p for p in every if near and os.path.basename(p) == near[0]]
        if not found:
            continue
        path = max(found, key=lambda p: sum(a == b for a, b in zip(reversed(p.split(os.sep)), reversed(want))))
        if 1 <= place["line"] <= len(files.text_of(path).split("\n")):
            return path, place["line"]
    return None


def _go(asked):
    """VS Code to the function the error came from, when he asks for it. The name of the function, not only the line: that is what he wants to see."""
    if not _last["place"] or not _GO.search(asked):
        return
    path, line = _last["place"]
    rows = files.text_of(path).split("\n")
    name, at = next(iter(files.inside(rows, line)), ("", line))
    if not vscode.show(path, at, max(rows[at - 1].find(name), 0) + 1):
        log(f"FAULT {os.path.basename(path)} did not come to the front")


@does("terminal.error")
def terminal_error(what):
    """Of the back end, the front end, a number, or the terminal he looks at."""
    if not vscode.is_code(windows.front()) and not windows.bring(vscode.is_code):
        raise No("VS Code isn't open, sir.")
    if n := projects.terminal_of(what):
        vscode.focus_terminal(str(n))
        time.sleep(0.6)  # until it is drawn
    window, rgb = look.picture()
    if not vscode.is_code(window):
        raise No("Another window came to the front, sir, so I couldn't look at the terminal.")
    return tell(rgb, projects.projects().get(vscode.current(), ""), files.heard["text"])


def tell(rgb, folder, asked):
    got = read(rgb)
    _last.update(at=time.time(), text="", place=None)
    if len(got["error"].strip()) < 8:
        return "That terminal shows no error, sir."
    _last["place"] = place = _place(folder, got["places"]) if folder else None
    code = files.around(*place) if place else ""
    _last["text"] = f"THE ERROR IN HIS TERMINAL\n{files.mask('terminal.log', got['error'])}" + (f"\n\nTHE CODE IT NAMES, {code}" if code else "")
    _go(asked)
    return files.say(_last["text"], f"{asked or 'What is the error?'} (Say which error it is and what causes it.)")


@does("error.more")
def more(_=""):
    if not fresh():
        raise No("Which error, sir? Ask me to look into the terminal first.")
    _last["at"] = time.time()
    _go(files.heard["text"])
    return files.say(_last["text"], files.heard["text"])
