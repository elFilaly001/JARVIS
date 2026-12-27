"""A phone app of his on the Android emulator. Three fixed lines, a back end first, and the app connected to Metro so that a change in the code shows by itself.

With the extension "Embedded AVD" the phone opens in a tab of VS Code instead of a window of its own. No virtual phone is ever made or wiped here, no app installed by hand.
"""
import glob
import json
import os
import re
import time
import urllib.request

from . import vscode, windows
from .common import HOME, No, asks, behind, does, projects, read, read_json, run, until

SDK = os.path.expanduser(os.environ.get("ANDROID_HOME") or "~/Android/Sdk")
EMULATOR, METRO, ANDROID, PORT = "emulator -avd {}", "pnpm start", "pnpm run android", 8081


def _scripts(folder):
    return read_json(f"{folder}/package.json", {}).get("scripts", {})


def app_of(folder):
    """The folder of the phone app in a project, two levels deep, or ""."""
    for here in [folder, *sorted(glob.glob(f"{glob.escape(folder)}/*/")), *sorted(glob.glob(f"{glob.escape(folder)}/*/*/"))]:
        if "node_modules" not in here and re.search(r"react-native run-android|expo (?:start --android|run:android)", str(_scripts(here).get("android", ""))):
            return os.path.realpath(here)
    return ""


def _adb(*words):
    return run(f"{SDK}/platform-tools/adb", *words)[1]


def _phones():
    return re.findall(r"^(\S+)\tdevice$", _adb("devices"), re.M)


def on():
    """Is a virtual phone on? A real one on a cable is his own."""
    return any(p.startswith("emulator-") for p in _phones())


def _virtual():
    names = [n for n in run(f"{SDK}/emulator/emulator", "-list-avds")[1].split("\n") if re.fullmatch(r"\w[\w.-]{0,60}", n)]
    if not names:
        raise No("There is no virtual phone on this computer, sir. Make one in Android Studio first.")
    return names[0]


def _on():
    return any(_adb("-s", p, "shell", "getprop", "sys.boot_completed").strip() == "1" for p in _phones())


def _inside():
    """Does the emulator run in a tab of VS Code?"""
    return any("qemu-system" in (line := read(p)).split("\0")[0] and "-no-window" in line for p in glob.glob("/proc/[0-9]*/cmdline"))


def _tab(project, done):
    """The tab of the phone: his key for the extension, then the first line of its list."""
    vscode.open_project(project, wait=25)
    vscode.press("phone", ["embeddedAvd.start"], project)
    for _ in range(3):
        time.sleep(1)  # the extension asks the emulator for its phones first
        vscode.press("pick", ["workbench.action.acceptSelectedQuickOpenItem"], project)
        if until(done, 3, 0.2):
            return
    raise No("The tab of the emulator didn't open, sir.")


def _phone_on(project):
    if _phones():
        return
    name = _virtual()
    if (free := int(re.search(r"MemAvailable:\s+(\d+)", read("/proc/meminfo"))[1]) / 1048576) < 6:
        raise No(f"Only {int(free)} gigabytes of memory are free, sir, and the emulator needs six. Close something big first.")
    if glob.glob(f"{HOME}/.vscode/extensions/codectyl.vscode-embedded-avd-*/package.json"):
        for _ in range(2):
            _tab(project, lambda: _inside() or vscode.shown()[0] == name)
            if _inside():
                break
            vscode.close_file()  # the tab of a phone that ended: the extension only shows it again
    else:
        vscode.type_line(EMULATOR.format(name), projects()[project], project)
    if not until(_on, 180, 2):
        raise No("The phone didn't start, sir. Look at its tab in VS Code.")


def _android(app):
    m = re.search(r"\bapplicationId\s*=?\s*[\"']([\w.]+)[\"']", read(f"{app}/android/app/build.gradle"))
    return m[1] if m else ""


def _follows(app):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=2) as answer:
            return any(a.get("appId") == _android(app) for a in json.loads(answer.read(200_000)))
    except (OSError, ValueError, AttributeError):
        return False


def _join(app):
    """A phone that started again has forgotten its ports, and no change shows any more: forward them and open the app."""
    name = _android(app)
    linked = f"tcp:{PORT} tcp:{PORT}" in _adb("reverse", "--list")
    if _adb("shell", "pidof", name).strip() and until(lambda: _follows(app), 60 if linked else 10, 1):
        return True
    for port in {str(PORT), *re.findall(r"\badb reverse tcp:(\d{2,5}) tcp:\1\b", " ".join(map(str, _scripts(app).values())))}:
        _adb("reverse", f"tcp:{port}", f"tcp:{port}")
    _adb("shell", "am", "force-stop", name)
    _adb("shell", "monkey", "-p", name, "-c", "android.intent.category.LAUNCHER", "1")
    return until(lambda: _follows(app), 30, 1)


def _which(name):
    """(project, folder of its app). Without a name: the one in front, or the only one with an app."""
    if name and name != "current" and not (name in projects() and app_of(projects()[name])):
        raise No(f"{name} has no phone app I can run, sir.")
    name = name if name in projects() else vscode.current()
    if name not in projects() or not app_of(projects()[name]):
        have = [n for n, f in projects().items() if app_of(f)]
        if len(have) != 1:
            raise No("Which project, sir?")
        name = have[0]
    return name, app_of(projects()[name])


def _back(app):
    """The back end beside the app, or ""."""
    beside = os.path.dirname(app)
    return next((os.path.join(beside, d) for d in sorted(os.listdir(beside)) if "@nestjs/core" in read_json(f"{beside}/{d}/package.json", {}).get("dependencies", {}) and os.path.realpath(f"{beside}/{d}") != app), "")


def half(folder):
    """What start() types for the app of a project: ([(line, folder)] in the order to stop them, the folder of its back end)."""
    from . import projects as parts
    if not (app := app_of(folder)):
        return [], ""
    back = _back(app)
    return [(ANDROID, app), (METRO, app), *([(parts.LINES["back"], back)] if back else [])], back


@asks("phone.start")
def ask(name):
    return f"Shall I start the {_which(name)[0]} app on the emulator, sir? Yes or no?"


@does("phone.start")
def start(name):
    from . import projects as parts
    name, app = _which(name)
    if len(_phones()) > 1:
        raise No("More than one phone is connected, sir, and the app needs exactly one.")
    if not os.path.isdir(f"{app}/node_modules"):
        raise No(f"The packages of the {name} app aren't installed, sir.")
    if back := _back(app):
        if base := parts.docker_of(back, {"back": back}):
            parts._containers_up(base, name)
        if not parts.ports_of(back):
            vscode.type_line(parts.LINES["back"], back, name)
            parts._back_up(back)
    _phone_on(name)
    metro = lambda: any(port == PORT for port, _, _ in parts.listeners())
    if not metro():
        vscode.type_line(METRO, app, name)
        if not until(metro, 60, 1):
            raise No("Metro didn't come up, sir. Its terminal says why.")
    vscode.type_line(ANDROID, app, name)
    before = _adb("shell", "pidof", _android(app)).strip()

    def build():
        time.sleep(8)
        until(lambda: not vscode.running(ANDROID, app, name), 1500, 3)
        time.sleep(3)
        if (now := _adb("shell", "pidof", _android(app)).strip()) and now != before:
            return f"The {name} app is open on the phone, sir." if _join(app) else f"The {name} app is open, sir, but it doesn't reach Metro, so changes in the code won't show."
        raise No(f"The {name} app didn't open, sir. Its terminal says why.")
    behind("phone", f"building the {name} app", build)
    return "The app is being built, sir. The first time takes a few minutes."


@does("phone.stop")
def stop(_=""):
    if not _phones():
        raise No("No emulator is running, sir.")
    name = _virtual()
    if _inside():
        project = next((p for p in projects() if app_of(projects()[p]) and vscode.windows_of(p)), vscode.current())
        for _ in range(2):  # by closing its tab: ended in another way, the dead tab stays and the next start only shows that
            _tab(project, lambda: vscode.shown()[0] == name)
            time.sleep(0.5)
            try:
                vscode.close_file()
                break
            except No:
                continue
    else:
        for project in projects():
            for n in vscode.running(EMULATOR.format(name), projects()[project], project):
                windows.bring(lambda w: vscode.shows(w, project))
                vscode.interrupt(n, project)
    if not until(lambda: not _phones(), 40, 0.5):
        raise No("The emulator is still on, sir.")
    return ""
