"""Spotify (through playerctl, no account needed), YouTube, and the volume of the computer."""
import difflib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import apps, clipboard, files, keys, names, windows
from .common import No, SETTINGS, STATE, behind, does, flat, launch, log, number, read_json, run, same_sound, until, write_json

SONGS = f"{STATE}/songs.json"  # the songs Spotify has played here: {id: {title, artist, at}}
_FORMAT = "{{status}}\t{{mpris:trackid}}\t{{xesam:title}}\t{{xesam:artist}}"
_lock = threading.Lock()


def _player(*words):
    """(is Spotify there?, its answer)."""
    return run("playerctl", "-p", "spotify", *words, seconds=5)


def playing():
    """{"id", "title", "artist", "on"}, or None."""
    there, line = _player("metadata", "--format", _FORMAT)
    status, track, title, artist = ((line if there else "").split("\t") + [""] * 4)[:4]
    if not there or not title or title.lower().startswith("loading") and not artist:  # Spotify's own "Loading..." has no artist; "Loading" by Central Cee is a song
        return None
    m = re.search(r"track[:/]([A-Za-z0-9]{22})$", track)
    return {"id": m[1] if m else "", "title": title, "artist": artist, "on": status == "Playing"}


def _position():
    """Seconds of the song that were played."""
    try:
        return float(_player("position")[1])
    except ValueError:
        return 0.0


def sounds():
    """Does anything play now, Spotify or a video?"""
    return "Playing" in run("playerctl", "-a", "status", seconds=2)[1]


def _start():
    if not _player("status")[0]:
        launch(*SETTINGS["apps"]["spotify"]["open"].split())
        if not until(lambda: _player("status")[0], 15, 0.7):
            raise No("Spotify didn't start.")
        time.sleep(2)


def _words(text):
    return " ".join(re.findall(r"\w+", re.sub(r"['’]", "", str(text).lower())))


def _ways(said):
    """How a song he names may be written: as he said it, and without "the" and "music". Never without "album": that is not the song of the same name."""
    return [w for w in dict.fromkeys((_words(said), _words(re.sub(r"\b(?:the|my|some|song|music|track)\b", " ", str(said), flags=re.I)))) if w]


def _bare(title):
    """The title without "(feat. ...)" and "- from the series ..."."""
    return _words(re.sub(r"\s*[(\[].*?[)\]]|\s+-\s+.*$", "", title))


def _find(said):
    """(name, address) of the saved playlist or the song heard before that he means, or None."""
    want = flat(re.sub(r"\b(?:my|the|playlist|album)\b", " ", said, flags=re.I))
    saved = {flat(n): (n, u) for n, u in SETTINGS["music"].items()}
    if want in saved:
        return saved[want]
    best, score, ways = None, (0, 0), _ways(said)
    for key, song in read_json(SONGS, {}).items():
        title, artist = _bare(song["title"]), _words(song["artist"])
        whole = (title, f"{title} {artist}", f"{title} by {artist}")
        fits = 2 if _words(said) in whole else 1.5 if set(ways) & set(whole) else difflib.SequenceMatcher(None, _words(said), title).ratio()
        if fits >= 0.86 and (fits, song["at"]) > score:
            best, score = (song["title"], f"spotify:track:{key}"), (fits, song["at"])
    if best:
        return best
    near = difflib.get_close_matches(want, saved, 1, 0.8) or [k for k in saved if len(want) > 4 and want in k]
    return saved[near[0]] if near else None


def artist(said):
    """The artist he has heard here whose name sounds like this, or "". A song or a playlist of that name goes first."""
    said = re.sub(r"^(?:(?:a |any |some )?(?:song|music|something|anything)s? (?:by|from|of) |some )", "", _alone(said).strip(), flags=re.I)
    if not _words(said) or _find(said):
        return ""
    known = {a.strip() for s in read_json(SONGS, {}).values() for a in (s["artist"], *s["artist"].split(",")) if a.strip()}
    best = max(known, key=lambda name: same_sound(said, name), default="")
    return best if best and same_sound(said, best) else ""


def _by(name):
    """A song by this artist that he has heard here, the one he hasn't heard for longest: (title, address)."""
    now = (playing() or {}).get("id")
    mine = [(s["at"], s["title"], key) for key, s in read_json(SONGS, {}).items() if name in (s["artist"], *(a.strip() for a in s["artist"].split(",")))]
    _, title, key = min([m for m in mine if m[2] != now] or mine)
    return title, f"spotify:track:{key}"


def _alone(what):
    """"Helicopter in Iris War Iris" -> "Helicopter": the song alone, when what stands behind it is one of his saved playlists."""
    m = re.match(r"(.+?) (?:in|from|on) (?:the |my )?(.+?)(?: playlist)?$", what.strip(), re.I)
    return m[1] if m and flat(m[2]) in {flat(n) for n in SETTINGS["music"]} else what


@does("music.play")
def play(what):
    _start()
    what = _alone(what)
    if not what:
        if (now := playing()) and now["on"]:
            return ""
        _player("play")
        if not until(lambda: (playing() or {}).get("on"), 4, 0.3):
            raise No("Spotify is open, but nothing is lined up. Pick something first.")
        return ""
    from . import click  # it needs this file first
    if flat(re.sub(r"\b(?:my|the|playlist)\b", " ", what, flags=re.I)) in ("likedsongs", "likes", "liked", "favorites", "favourites"):
        launch("xdg-open", "spotify:collection:tracks")
        if not click.play_song(lambda things: names.liked(things)):
            raise No("I opened your liked songs, but I couldn't start them.")
        return ""
    hit = _find(what) or (_by(name) if (name := artist(what)) else None)
    if not hit:
        _look_up(what)
        if not re.search(r"\b(?:album|playlist)\b", what, re.I) and click.play_song(lambda things: names.song(_ways(what), things, _words, _bare)):
            return ""
        raise No(f"I haven't heard {what} here yet, so I put the search on your screen.")  # nothing plays: no order to learn from
    song = hit[1].startswith("spotify:track:")
    was, at = (None, 0.0) if song else (playing(), _position())
    for _ in range(4):
        if _player("open", hit[1])[0]:
            break
        time.sleep(1)
    if song and not until(lambda: (n := playing()) and n["on"] and n["id"] == hit[1][-22:], 6, 0.3):
        raise No(f"Spotify didn't start {hit[0]}.")
    if not until(lambda: (playing() or {}).get("on"), 6, 0.3):  # a playlist: which one plays, Spotify doesn't tell
        raise No(f"Spotify didn't start {hit[0]}.")
    if was and was["on"] and not until(lambda: (n := playing()) and (n["id"] != was["id"] or _position() < at), 5, 0.3):  # the old song that simply goes on is no playlist that started
        raise No("Spotify went on with the song that was playing.")
    return ""


@does("music.pause")
def pause(_=""):
    if not (now := playing()) or not now["on"]:
        if (player := _chrome_player()) and run("playerctl", "-p", player, "status")[1] == "Playing":  # "pause" means what he hears
            return video_pause(want="Paused")
        raise No("Nothing is playing in Spotify.")
    _player("pause")
    if not until(lambda: not (playing() or {}).get("on"), 3):
        raise No("Spotify didn't stop.")
    return ""


def _skip(back):
    before = playing()
    if not before:
        raise No("Spotify isn't playing anything.")
    if back:  # Spotify only starts the song again when more than 3 seconds of it were played: then once more
        _, at = _player("position")
        _player("previous")
        if not re.match(r"[0-2]\.", at):
            time.sleep(0.4)
            _player("previous")
    else:
        _player("next")
    if not until(lambda: (n := playing()) and (n["id"], n["title"]) != (before["id"], before["title"]), 6, 0.05):
        raise No("There is no earlier song." if back else "There is no next song.")
    return ""


@does("music.next")
def next_song(_=""):
    return _skip(False)


@does("music.previous")
def previous_song(_=""):
    return _skip(True)


def _volume(value):
    if not _player("volume", value)[0]:
        raise No("Spotify isn't running.")
    return ""


def _level(what):
    """"40" -> "0.40", "up by 20" -> "0.20+", "up to 50" -> "0.50", "louder" -> "0.10+", "" when it says nothing of the kind. Before, "up by 20" set it to twenty percent."""
    by = (m := re.search(r"\bby\s+(\S+(?:\s+\S+)?)", text := files.heard["text"].lower())) and number(m[1]) is not None and number(m[1]) == number(what, number(m[1]))  # not the "by" of "Stand by me"
    low = f"{what} {text if by else ''}".lower()  # of "turn it up by twenty" the model may write only the 20
    n = number(low)
    way = "+" if re.search(r"\b(?:up|loud\w*|more|higher|raise|increase)\b|\+", low) else "-" if re.search(r"\b(?:down|quiet\w*|low\w*|less|softer|reduce|decrease)\b|-\s*\d", low) else ""
    if n is None or n < 0:
        return f"0.10{way}" if way else ""
    return f"{min(n, 100) / 100:.2f}{'' if not by and re.search(r'\b(?:to|at)\b', low) else way}"


does("music.louder")(lambda _="": _volume("0.1+"))
does("music.quieter")(lambda _="": _volume("0.1-"))


@does("music.volume")
def music_volume(what):
    if not (value := _level(what)):
        raise No("How loud? Say a percentage.")
    return _volume(value)


@does("music.now")
def now_playing(_=""):
    if not (now := playing()):
        raise No("Nothing is playing in Spotify.")
    return f"{now['title']}{' by ' + now['artist'] if now['artist'] else ''}{'' if now['on'] else ', paused'}."


def _look_up(what):
    launch("xdg-open", "spotify:search:" + urllib.parse.quote(what[:200]))


@does("music.search")
def search(what):
    if not what:
        raise No("What should I look for?")
    _look_up(what)
    if not windows.show("spotify"):
        raise No("Spotify didn't come to the front.")
    return ""


def _like(want):
    from . import look
    if not (now := playing()):
        raise No("Nothing is playing in Spotify.")
    was = windows.front()
    if not windows.bring(lambda w: windows.is_app(w, "spotify")):
        raise No("Spotify has no window open.")
    try:
        time.sleep(0.4)
        see = lambda: look.ask_window("This is the bottom left corner of the Spotify window. Next to the title of the song is a small round button: a green circle with a check mark (saved), or a circle with a plus (not saved). Which is it?", ["saved", "not saved"], (0, 0.88, 0.33, 1))
        saved = see()
        if saved != ("saved" if want else "not saved"):
            keys.send("like")
            time.sleep(1)
            if see() == saved:
                raise No("Spotify ignored me.")
            return f"{now['title']} {'is saved' if want else 'is no longer saved'}."
        return f"{now['title']} {'was saved already' if want else 'was not saved'}."
    finally:
        if was and not windows.is_app(was, "spotify"):
            windows.bring(lambda w: (w["app"], w["title"]) == (was["app"], was["title"]))


does("music.like")(lambda _="": _like(True))
does("music.unlike")(lambda _="": _like(False))


# ---- the songs he knows ----
def note():
    """Write down the song that plays. Called every few seconds by the main program."""
    now = playing()
    if now and now["on"] and now["id"]:
        with _lock:
            songs = read_json(SONGS, {})
            if (songs.get(now["id"]) or {}).get("at", 0) < time.time() - 600:
                songs[now["id"]] = {"title": now["title"][:150], "artist": now["artist"][:100], "at": int(time.time())}
                write_json(SONGS, dict(sorted(songs.items(), key=lambda r: r[1]["at"])[-3000:]))


def heard(most=10):
    """[(artist, how many songs of theirs he has heard here, when the last one was)]: those he hears most."""
    by = {}
    for song in read_json(SONGS, {}).values():
        n, at = by.get(song["artist"], (0, 0))
        by[song["artist"]] = n + 1, max(at, song["at"])
    return sorted(((a, n, at) for a, (n, at) in by.items() if a), key=lambda r: -r[1])[:most]


def watch():
    """Runs beside everything else and knows the songs that were heard."""
    while True:
        time.sleep(5)
        try:
            note()
        except Exception as problem:  # noqa: BLE001  (a broken look at Spotify may not end it)
            log(f"SONGS {type(problem).__name__}")
            time.sleep(60)


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def _title(key):
    """The title of one song from Spotify's public title service: only the id is sent."""
    ask = urllib.request.Request("https://open.spotify.com/oembed?url=" + urllib.parse.quote(f"https://open.spotify.com/track/{key}", safe=""), headers={"User-Agent": "Jarvis"})
    try:
        with urllib.request.build_opener(_Stay).open(ask, timeout=8) as r:
            return " ".join(str(json.loads(r.read(20_000)).get("title", "")).split())[:150]
    except urllib.error.HTTPError as problem:
        if problem.code in (400, 404):
            return ""
        raise


@does("music.learn")
def learn(_=""):
    ids = dict.fromkeys(re.findall(r"open\.spotify\.com/(?:intl-[a-z-]{2,6}/)?track/([A-Za-z0-9]{22})", clipboard.read_text(limit=200_000)))
    if not ids:
        raise No("I see no song links. Open the playlist in Spotify, press Control A, then Control C, and say it again.")
    new = [i for i in ids if i not in read_json(SONGS, {})][:1000]
    if not new:
        return "I know all of these already."

    def work():
        got = 0
        for key in new:
            try:
                title = _title(key)
            except (OSError, ValueError):
                return f"I learned {got} songs, then Spotify stopped answering. Say it again later for the other {len(new) - got}."
            if title:
                with _lock:
                    write_json(SONGS, {**read_json(SONGS, {}), key: {"title": title, "artist": "", "at": 0}})
                got += 1
            time.sleep(0.2)
        return f"I learned {got} songs."
    behind("songs", f"learning {len(new)} songs", work)
    return f"Learning {len(new)} songs."


# ---- YouTube ----
@does("video.play")
def video(what):
    if not what:
        return video_pause()
    worked, out = run("yt-dlp", "--flat-playlist", "--no-warnings", "--print", "%(id)s", f"ytsearch1:{what[:200]}", seconds=25)
    key = out.split("\n")[0].strip()
    if not worked or not re.fullmatch(r"[\w-]{11}", key):
        apps._chrome("https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(what[:200]))
        return "I put the results on your screen."
    apps._chrome(f"https://www.youtube.com/watch?v={key}")
    return ""


def _chrome_player():
    """What Chrome plays, as the system knows it: works for a tab behind other windows too. "" = nothing."""
    ok, names = run("playerctl", "-l")
    for player in names.split() if ok else ():
        pid = player.rpartition("instance")[2]
        if pid.isdigit() and "google" in os.path.realpath(f"/proc/{pid}/exe") and run("playerctl", "-p", player, "status")[1] in ("Playing", "Paused"):
            return player
    return ""


@does("video.pause")
def video_pause(_="", want=""):
    """Pause, or go on: his words say which, so "pause" never starts a video that stands still. Done is only what the player says afterwards."""
    if not (player := until(_chrome_player, 3)):  # it may still be loading
        raise No("No video is open in Chrome.")
    state = lambda: run("playerctl", "-p", player, "status")[1]
    before, text = state(), files.heard["text"]
    halt, go = re.search(r"\b(?:paus|stop|hold)", text, re.I), re.search(r"\b(?:unpaus|play\b|resum|continu|go on|start)", text, re.I)
    want = want or ("Paused" if halt and not go else "Playing" if go and not halt else "")  # both, or neither: the other way round than now
    if want == before:
        return f"The video {'is paused' if want == 'Paused' else 'plays'} already."
    run("playerctl", "-p", player, {"Paused": "pause", "Playing": "play"}.get(want, "play-pause"))
    if not until(lambda: state() != before, 2):
        raise No("The video didn't react.")
    return ""


@does("video.next")
def video_next(_=""):
    if not windows.bring(lambda w: windows.is_app(w, "chrome") and "youtube" in w["title"].lower()):
        raise No("I see no YouTube video in front of Chrome.")
    title = lambda: (windows.front() or {"title": ""})["title"]  # of the window the key goes to, not of any other Chrome
    before = title()
    keys.send("video_next", "youtube")
    if not until(lambda: title() != before, 5):
        raise No("YouTube has no next video there.")
    return ""


# ---- the whole computer ----
@does("volume")
def volume(what):
    low = what.lower()
    if "unmute" in low or "mute" in low:
        worked = run("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0" if "unmute" in low else "1")[0]
    elif value := _level(what):
        worked = run("wpctl", "set-volume", "-l", "1.5", "@DEFAULT_AUDIO_SINK@", value)[0]
    else:
        raise No("How loud? Say a percentage.")
    if not worked:
        raise No("The sound didn't take it.")
    return ""
