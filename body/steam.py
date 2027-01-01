"""Games and downloads of Steam, from Steam's own files: only names and numbers are used, never a command that stands there."""
import glob
import re
import threading

from . import windows
from .common import HOME, No, does, later, launch, line, listed, read, until

_ROOT = f"{HOME}/.local/share/Steam"
_PAUSED, _LOADING = 512, 256 | 1024 | 1048576 | 2097152 | 4194304
_PAGES = {"library": "open/games", "downloads": "open/downloads", "store": "store", "friends": "open/friends"}


def _rows():
    for folder in sorted({_ROOT, *re.findall(r'"path"\s+"([^"]+)"', read(f"{_ROOT}/steamapps/libraryfolders.vdf"))}):
        for path in glob.glob(f"{folder}/steamapps/appmanifest_*.acf"):
            row = dict(re.findall(r'"(\w+)"\s+"([^"]*)"', read(path)))
            if row.get("name") and row.get("appid", "").isdigit() and not re.search(r"Proton|Steam Linux Runtime|Redistributable", row["name"]):
                yield row


def _added():
    """{name: number} of the games he added to Steam by hand."""
    out = {}
    for path in glob.glob(f"{_ROOT}/userdata/*/config/shortcuts.vdf"):
        with open(path, "rb") as f:
            data = f.read(2_000_000)
        for m in re.finditer(rb"\x02appid\x00(.{4}).*?\x01appname\x00([^\x00]+)\x00", data, re.S | re.I):
            out[re.sub(r"\.exe$", "", m[2].decode("utf-8", "replace"), flags=re.I)] = int.from_bytes(m[1], "little") << 32 | 0x02000000
    return out


def games():
    return {**{r["name"]: int(r["appid"]) for r in _rows()}, **_added()}


def played():
    """{name: when he last played it, 0 = not known}, the newest first."""
    last = {r["name"]: int(r.get("LastPlayed") or 0) for r in _rows()}
    return dict(sorted({n: last.get(n, 0) for n in games()}.items(), key=lambda g: -g[1]))


@does("game.start")
def start(name):
    if name not in (known := games()):
        raise No(f"{name or 'That game'} isn't in your Steam library here.")
    launch("steam", f"steam://rungameid/{known[name]}")
    threading.Thread(target=_came, args=(name,), daemon=True).start()
    return line("game", game=name)


def _came(name):
    """Looks whether a game came. Steam asks things sometimes, or brings an update first, and then nothing happens on the screen."""
    from workshop import game  # noqa: PLC0415  (the workshop needs the body first)
    if not until(game.game_running, 180, 3):
        later(f"{name} isn't running yet. Steam may be asking you something.")


@does("game.download")
def download(name):
    number = games().get(name, 0)
    if not number or number >= 2 ** 32:
        raise No(f"I can only download games Steam knows here, and {name or 'that'} isn't one.")
    launch("steam", f"steam://install/{number}")
    return "Steam may ask you to confirm it."


@does("steam.page")
def page(what):
    known = next((p for p in _PAGES if p in what.lower()), "library")
    launch("steam", f"steam://{_PAGES[known]}")
    if not windows.show("steam", 30):
        raise No("Steam didn't come to the front.")
    return ""


@does("steam.status")
def status(_=""):
    said = []
    for row in _rows():
        flags, done, whole = (int(row.get(k) or 0) for k in ("StateFlags", "BytesDownloaded", "BytesToDownload"))
        if flags & (_PAUSED | _LOADING):
            said.append(f"{row['name']} is {'paused' if flags & _PAUSED else 'downloading'}{f' at {100 * done // whole} percent' if whole else ''}")
    return f"{listed(said)}." if said else "Steam isn't downloading anything."
