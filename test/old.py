"""Lets the OLD Jarvis answer the sentences. Runs only through old.sh (a cage: no screen, sound, internet or real project).
His tools are never run: they are written down, in the neutral words of score.py. Usage inside: old.py <cases.json> <out.json>"""
import json
import os
import re
import sys
import time

sys.path.insert(0, os.getcwd())
from jarvis import habits, inputs, ledger, main as old, tools, transcript, window  # noqa: E402
from jarvis.selftest import swapped  # noqa: E402
from jarvis.storage import config  # noqa: E402
from jarvis.tools import phone  # noqa: E402

WINDOWS = {"chrome": ("google-chrome", "New Tab - Google Chrome"), "code": ("code", "mailer.ts - DOR (Workspace) - Dor - Visual Studio Code"), "taxi": ("code", "app.ts - Taxi - Visual Studio Code"),
           "spotify": ("spotify", "Spotify"), "claude": ("claude", "Claude"), "steam": ("steam", "Steam"), "discord": ("discord", "Discord")}
SAID = {"pc_health": "The processor is at 57 degrees and 17 percent busy, the graphics card at 49.", "list_reminders": "You have no reminders.", "spotify_now_playing": "Draganov - Lonely Days (paused)",
        "get_news": "One: Opus 5.6 is out. Two: a new version of React. Three: Half-Life 3 rumours.", "count_terminals": "VS Code has 4 terminals: 4 in Dor.", "explain_selection": "It waits a moment before doing something.",
        "read_file": "Line 12 uses a name that is not defined.", "list_projects": "Your projects are: 3totem, AJFL-Portfolio, Dor, Taxi, test-project, time.", "current_workspace": "Dor is open in VS Code.",
        "docker_project": "Docker is not running.", "chrome_profile": "Your Chrome profiles are: Home and Work.", "review_game": "You lost with white. Your worst move was move 23.", "disk_space": "Your home folder takes 312 gigabytes, most of it in Games."}


def neutral(name, a):
    """An old tool call in the words of the test."""
    act, who = str(a.get("action", "")).lower(), str(a.get("name") or a.get("project") or "")
    n = a.get("number") or a.get("terminal") or ""
    plain = {"get_time": "time", "set_timer": "timer.set", "set_volume": "volume", "web_search": f"search {a.get('query')}", "youtube_play": f"video.play {a.get('query')}", "look_at_screen": "screen.look",
             "youtube_open_video": f"video.play {n}", "spotify_playlist": f"music.play playlist {n}", "steam_download": f"steam.{act}", "update_system": "update.system", "update_app": f"update.app {who}",
             "list_projects": "project.list", "project_info": f"project.info {who}", "open_project": f"project.open {who}", "current_tab": "window.which", "count_terminals": "terminal.count", "focus_terminal": f"terminal.focus {n}",
             "close_terminals": "terminal.closeall", "close_all_editors": "file.close all", "vscode_terminals": f"terminal.open {a.get('count')}", "explain_clipboard": "file.explain", "explain_selection": "file.explain",
             "write_crud": f"build.crud {a.get('entity')}", "recent_actions": "jarvis.status", "miss_report": "jarvis.status", "jarvis_status": "jarvis.status", "project_status": f"project.info {who}", "remind_me": f"remind.set {a.get('text')}",
             "list_reminders": "remind.list", "close_app": f"app.close {who}", "remember": "memory.keep", "forget": "memory.forget", "spotify_search": f"music.search {a.get('query')}", "spotify_play": f"music.play {a.get('query')}",
             "spotify_now_playing": "music.now", "steam_downloads": "steam.status", "chrome_tab": f"tab.goto {who}", "chrome_profile": f"chrome.profile {n or who}", "steam_page": "steam.page", "current_workspace": "window.which",
             "create_workspace": f"workspace.create {who}", "reload_window": "window.reload", "open_running_project": f"project.show {who}", "open_file": f"file.open {who}", "stop_terminal": f"terminal.stop {n}", "empty_trash": "pc.trash",
             "docker_in_terminal": f"docker.{'restart' if a.get('restart') else 'start'} {n}", "docker_project": f"docker.{act or 'status'}", "get_news": "news.list", "news_detail": f"news.detail {n}", "scan_games": "chess.scan",
             "review_game": "chess.review", "make_form": f"build.form {a.get('what')} {who} {a.get('project')}", "learn_project": f"project.learn {who}", "create_project": f"build.site {who}", "create_from_lesson": f"build.site {who}",
             "learn_subject": f"self.learn {a.get('subject')}", "read_file": "file.read", "edit_file": "file.edit", "undo_edit": "file.undo", "learn_songs": f"music.{act or 'learn'}", "update_lessons": "self.update",
             "add_to_project": f"build.add {a.get('what')} {who}", "lock_screen": "pc.lock", "computer_power": f"pc.{act}", "pc_health": "pc.health", "calculate": "calc", "disk_space": "pc.disk", "youtube_control": f"video.{act}"}
    if name == "open_app":
        return f"tab.new" if who == "chrometab" else f"app.open {who}"
    if name == "open_website":
        return f"site.open {who}"
    if name == "steam_game":
        return f"game.{'start' if act != 'download' else 'download'} {who}"
    if name == "spotify_control":
        return {"skip": "music.next", "volume_up": "music.volume", "volume_down": "music.volume", "set_volume": "music.volume", "toggle": "music.pause"}.get(act, f"music.{act}")
    if name == "tab_control":
        return f"tab.{act} {n or who}"
    if name == "window_control":
        return "window.close current" if act == "close_current" else "window.previous" if act == "previous" else f"window.{act} {who}"
    if name in ("run_project", "stack_services"):
        return f"project.{act or 'start'} {who}"
    if name == "terminal_run":
        what = str(a.get("what"))
        return "phone.start" if what == "emulator" else f"terminal.install {who}" if what == "install" else f"project.start {who}" if what in ("back", "front", "app", "app_back") else f"terminal.{what}"
    return plain.get(name, name)


def several(name, a):
    """His window tool closes files of VS Code by itself ("the css tab and the ignore tab"); a back end made beside a site is no site."""
    if name == "window_control" and a.get("action") == "close" and re.search(r"\b(?:css|ignore|tabs?|\w+\.\w{2,4})\b", str(a.get("name")), re.I):
        return [f"file.close {one}" for one in re.split(r"\band\b", a["name"])]
    if name == "create_project" and a.get("only") == "back":
        return [f"build.backend {a.get('name')} {a.get('beside')}"]
    return [neutral(name, a)]


def news_read(name):
    """"The second one" is about the headlines he keeps in memory."""
    if name == "get_news":
        tools.news._CHOICE.update(items=[("dev", "Hacker News", t) for t in ("Opus 5.6 is out", "A new version of React", "Half-Life 3 rumours")], refs=[{}, {}, {}], at=time.time(), said=SAID[name], topic="both")


def known(text):
    """Names as score.py writes them: his own words for one thing."""
    low = re.sub(r"(?<=game\.start )cs$", "cs 2", text.lower())
    for own, one in (("counter-strike 2", "cs 2"), ("cs go", "cs 2"), ("stair du valley", "stardew"), ("star duvale", "stardew"), ("star do valet", "stardew"), ("vscode", "code"), ("vs code", "code"), ("visual studio code", "code"),
                     ("cloud", "claude"), ("door", "dor"), ("shadcn", "shad cn"), ("chesscom", "chess com"), ("cs two", "cs 2"), ("nextjs version 16", "nextjs 16")):
        low = low.replace(own, one)
    return low


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        cases = json.load(f)
    cfg, out = config(), {}
    cfg["output_mode"] = "text"
    jarvis = old.Jarvis(cfg, typing=True)
    brain, did, said, front = jarvis.brain, [], [], ["chrome"]

    def run(name, args, confirm):
        news_read(name)
        did.extend(known(one) for one in several(name, args or {}))
        words = SAID.get(name) or {"open_app": f"{(args or {}).get('name')} has opened.", "open_project": f"Opened {(args or {}).get('name')} in VS Code.", "terminal_run": "I typed it.", "docker_in_terminal": "I typed it."}.get(name, "Done.")
        ledger.add(name, args or {}, "ran", words, brain._heard)
        brain._remember_action(name, args or {}, words)
        return words

    def windows(manage=None):
        shown = [front[0]] + [w for w in WINDOWS if w not in (front[0], "taxi")]
        return [{"app_id": WINDOWS[w][0], "title": WINDOWS[w][1], "active": w == front[0], "minimized": False, "geom": None, "cid": i} for i, w in enumerate(shown)]

    emulator = {"on": False}
    clean = {k: v for k, v in brain.__dict__.items() if k.startswith("_") and (v is None or isinstance(v, (int, float, str, bool)))}
    with swapped(brain, _run_tool=run), swapped(window, windows=windows), swapped(transcript, add=lambda *a: None), swapped(inputs, USE={"on": False}), swapped(tools.servers, stop_plan=lambda key, path, only="": did.append("phone.stop" if only else f"project.stop {key}") or ([], "Done.")), swapped(phone, virtual=lambda: ["Pixel_9"], phones=lambda: ["emulator-5554"] if emulator["on"] else [], has_tab=lambda: False, _free_gb=lambda: 16), swapped(habits, PATH="/tmp/habits.json", LOG=os.devnull), \
            swapped(jarvis, say=lambda text: said.append(str(text or "")), confirm=lambda q: True, restart=lambda: did.append("self.restart"), sleep_for=lambda m: did.append("self.sleep")):
        for i, c in enumerate(cases):
            brain.__dict__.update(clean)
            brain.history.clear()
            ledger.entries.clear()
            tools.news._CHOICE.update(items=[], at=0.0)
            front[0], emulator["on"] = c["front"], c["say"].startswith("stop")
            for before in c["before"]:
                jarvis.handle(before)
            did.clear(), said.clear()
            t = time.time()
            try:
                jarvis.handle(c["say"])
            except Exception as exc:
                said.append(f"CRASH {type(exc).__name__}: {exc}")
            out[c["say"]] = {"did": list(did), "said": " ".join(said), "seconds": round(time.time() - t, 2)}
            if i % 40 == 39:
                print(f"{i + 1} of {len(cases)}", file=sys.stderr, flush=True)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
