"""Is a game running? Launchers such as Steam itself never count, only the game. Carried over from the old Jarvis (`game_guard.py`).

Rules (launchers such as Steam itself never count, only the game):
  1. A process of yours with SteamAppId / SteamGameId set to a non-zero value
     (Steam sets this for every game, native or Proton).
  2. Steam's `reaper ... AppId=<n>` wrapper process.
  3. A process of a game that Lutris started (it carries LUTRIS_GAME_UUID), or gamescope.
     Not Wine's own helpers: they can stay for a while after the game.
  4. A Windows program that Wine runs and that draws on the graphics card, whoever started it. Not Wine's own helpers, not an installer without a picture.
  5. GameMode reports active (if gamemoded is installed).
"""
import os
import shutil
import subprocess

PROC = "/proc"  # the tests put a pretend one here
_STEAM_VARS = (b"SteamAppId=", b"SteamGameId=")
_HELPERS = {"wineserver", "wineserver64", "services.exe", "winedevice.exe", "plugplay.exe", "explorer.exe", "svchost.exe", "rpcss.exe", "tabtip.exe", "conhost.exe", "start.exe"}


def _wine_game(base, cmd):
    """The name of the Windows program when it draws on the card. By its name first: that costs nothing, and looking through open files does."""
    name = cmd.split(b"\0")[0].decode(errors="ignore").replace("\\", "/").split("/")[-1]
    if not name.lower().endswith(".exe") or name.lower() in _HELPERS or "crashhandler" in name.lower():
        return ""
    try:
        return name if any(os.readlink(f"{base}/fd/{n}").startswith("/dev/dri/render") for n in os.listdir(f"{base}/fd")) else ""
    except OSError:
        return ""


def _read(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:  # PermissionError, FileNotFoundError, process gone
        return None


def _gamemode_active():
    if not shutil.which("gamemoded"):
        return False
    try:
        out = subprocess.run(["gamemoded", "-s"], capture_output=True,
                             text=True, timeout=2).stdout.lower()
    except (OSError, subprocess.SubprocessError):
        return False
    return "is active" in out and "inactive" not in out


def game_running(beside=""):
    """Return a short description of the running game, or None."""
    uid = os.getuid()
    for pid in os.listdir(PROC):
        if not pid.isdigit():
            continue
        base = f"{PROC}/{pid}"
        try:
            if os.stat(base).st_uid != uid:
                continue
        except OSError:
            continue

        comm = (_read(base + "/comm") or b"").decode(errors="ignore").strip()
        cmd = _read(base + "/cmdline") or b""
        if beside and (f"AppId={beside}".encode() in cmd.split(b"\0") or f"SteamAppId={beside}".encode() in (_read(base + "/environ") or b"").split(b"\0")):
            continue  # the small one: another game beside it still counts
        if comm == "reaper" and b"AppId=" in cmd:
            return f"steam app {cmd.split(b'AppId=')[1].split(bytes(1))[0].split(b' ')[0].decode(errors='ignore')} (reaper)"  # with its number: `beside_game` looks for it
        if comm.startswith("gamescope"):
            return "gamescope"

        if env := _read(base + "/environ"):
            for item in env.split(b"\0"):
                if item.startswith(_STEAM_VARS):
                    value = item.split(b"=", 1)[1]
                    if value not in (b"", b"0"):
                        return f"steam app {value.decode(errors='ignore')} ({comm})"
                if item.startswith(b"LUTRIS_GAME_UUID=") and len(item) > 17 and comm.lower() not in _HELPERS:
                    return f"lutris game ({comm})"

        if name := _wine_game(base, cmd):
            return f"windows game ({name})"

    return "gamemode active" if _gamemode_active() else None
