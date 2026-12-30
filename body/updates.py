"""Updates of the system and of single apps: only the fixed lines of settings.yaml, one after the other, in the background. The password box is the system's own."""
import os
import re
import shlex
import subprocess
import time

from .common import No, SETTINGS, STATE, asks, behind, busy, does, later, log, read, run, write

_LOG = f"{STATE}/update.log"
_ASKED = f"{STATE}/morning-update"  # the day he last asked by himself
_last = {"what": "", "said": "", "at": 0}
_WHY = ((r"Could not get lock|dpkg frontend lock", "another update is using the package system, so wait for it"), (r"Temporary failure resolving|Could not resolve|Failed to fetch|unreachable", "it couldn't reach the download server"),
        (r"dpkg was interrupted", "an earlier install was interrupted. It needs sudo dpkg --configure -a in a terminal"), (r"No space left", "the disk is full"), (r"Not authorized|Request dismissed|Error executing command as another", "the password box was cancelled"), (r"remove is disabled", "a program would have to be removed for it, and I don't do that by myself"))


def _apt():
    return any(name != "packagekitd" for name in run("pgrep", "-l", "-x", "apt-get|apt|dpkg|unattended-upgr", seconds=3)[1].split()[1::2])


def running():
    return "update" in busy or _apt()


def _packages(how):
    """The names of what apt would install now, as far as it knows: it only looks."""
    return re.findall(r"^Inst (\S+)", run("apt-get", "-s", how, seconds=30)[1], re.M)


def _after(what):
    if "system" not in what:
        return " Restart it to use the new version."
    if os.path.exists("/run/reboot-required") or os.uname().release not in os.path.realpath("/boot/vmlinuz"):
        return " Restart the computer when it suits you, then the new kernel runs too."
    held = 0 if "full" in what else len(_packages("full-upgrade"))
    return f" {held} package{'s were' if held > 1 else ' was'} held back. For those, say: fully update the system." if held else ""


def _begin(what, lines):
    if running():
        raise No("An update is running already, sir.")

    def work():
        with open(_LOG, "w", encoding="utf-8") as log:
            for line in lines:
                parts = shlex.split(line)
                log.write(f"$ {line}\n")
                log.flush()
                code = subprocess.run(parts, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=4 * 3600).returncode
                if code:
                    text = read(_LOG)
                    why = "the password box was cancelled" if code in (126, 127) and parts[0] == "pkexec" else next((said for rx, said in _WHY if re.search(rx, text)), "its log says why, in state/update.log")
                    _last.update(what=what, said=f"failed: {why}", at=time.time())
                    raise No(f"The update of {what} failed, sir: {why}.")
        _last.update(what=what, said="went well", at=time.time())
        return f"The update of {what} is done, sir.{_after(what)}"
    os.makedirs(STATE, exist_ok=True)
    behind("update", f"updating {what}", work)
    return "Your password goes in the box that opens, sir." if any(line.startswith("pkexec") for line in lines) else "I'll tell you when it's done, sir."


@asks("update.system")
def ask_system(_=""):
    if running():
        raise No("An update is running already, sir.")
    n = len(_packages("upgrade"))
    return f"I'll update the whole system and the Flatpak apps{f': {n} packages that I know of' if n else ''}. Shall I, sir?"


@does("update.system")
def system(_=""):
    return _begin("the system", SETTINGS["update_system"])


@asks("update.full")
def ask_full(_=""):
    if running():
        raise No("An update is running already, sir.")
    new = _packages("full-upgrade")
    kernel = " with a new kernel" if any(n.startswith("linux-image-") for n in new) else ""
    return f"I'll update everything{f': {len(new)} packages that I know of{kernel}' if new else ''}, and the Flatpak apps. Shall I, sir?"


@does("update.full")
def full(_=""):
    return _begin("the full system", SETTINGS["update_full"])


@asks("update.app")
def ask_app(name):
    said = SETTINGS["say"].get(name, name)
    if name in SETTINGS["update_themselves"]:
        raise No(f"{said} updates itself when it starts, sir.")
    if name not in SETTINGS["update_app"]:
        raise No(f"I can't update {said or 'that'} on its own, sir. I can update the whole system.")
    if running():
        raise No("An update is running already, sir.")
    return f"Shall I update only {said}, sir?"


@does("update.app")
def app(name):
    ask_app(name)
    return _begin(SETTINGS["say"].get(name, name), SETTINGS["update_app"][name])


@does("update.status")
def status(_=""):
    if running():
        text = read(_LOG)
        return f"It's still running, sir, {'installing now' if re.search(r'^(?:Unpacking|Setting up)', text, re.M) else 'downloading' if 'Get:' in text else 'and may be waiting for your password'}."
    return f"The update of {_last['what']} {_last['said']}, sir." if _last["what"] else "I haven't updated anything since I started, sir."


def morning(early, now=None):
    """The computer is on before the hour of `update_before`: he asks once that day whether to update everything. `early`: the day that was seen on in time, so an update that is still running only delays the question."""
    now = now or time.localtime()
    day = time.strftime("%Y-%m-%d", now)
    if 5 <= now.tm_hour < SETTINGS["update_before"]:  # before five it is still last night
        early = day
    if early != day or read(_ASKED).strip() == day or running():
        return early
    try:
        question = ask_full()
    except No:  # another update began just now: in a minute again
        return early
    write(_ASKED, day)
    log("MORNING asks for the full update")
    later(question, full)
    return early


def watch():
    """In the background. A game, a call or sleep needs no look here: what `later` keeps waits until they are over."""
    early = ""
    while SETTINGS["update_before"]:
        early = morning(early)
        time.sleep(60)
