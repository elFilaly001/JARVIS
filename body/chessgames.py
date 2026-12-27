"""His FINISHED chess games, looked at by Stockfish on this computer. Never a game that is still going: that would be cheating.

chess.review   the copied game (PGN or Chess.com link), else his latest one. Up to four moments, every fact from Stockfish; the talk about it afterwards gets them through `talk()`
chess.scan     which kind of mistake comes back in his last games
Read from the internet: only his own list of finished games and one finished game by its number, both at Chess.com.
"""
import collections
import difflib
import io
import json
import re
import time
import urllib.error
import urllib.request

from . import clipboard, windows
from .common import No, SETTINGS, behind, does, number, flat

NAMES = [n.lower() for n in SETTINGS["chess"]["names"]]
_LIST = "https://api.chess.com/pub/player/{}/games/"
_ONE = re.compile(r"https://www\.chess\.com/callback/(?:live|daily)/game/\d{6,15}")
_LINK = re.compile(r"https://(?:www\.)?chess\.com/(?:game/)?(live|daily)/(?:game/)?(\d{6,15})\b")
_TCN = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!?{~}(^)[_]@#$,./&-*++="
_RESULT = {"1-0": "White won", "0-1": "Black won", "1/2-1/2": "It was a draw"}
_talk = {"text": "", "at": 0}
KINDS = {"hung": ("leaving a piece where it can simply be taken", "before every move, look whether the piece you move, and what it guarded, is still defended"),
         "allowed": ("letting a check, a capture or a threat happen", "after choosing a move, ask what checks, captures and threats your opponent has next"),
         "missed": ("missing a check or a capture that won something", "at the start of every move, look at all your checks and captures first"),
         "drift": ("quiet moves that let the position slip", "when nothing is forced, find your worst piece and improve it")}


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_, **__):
        return None


def _get(url, most=20_000_000):
    if not url.startswith("https://api.chess.com/pub/player/") and not _ONE.fullmatch(url):
        raise ValueError(url)
    end, parts, size = time.time() + 40, [], 0
    try:
        with urllib.request.build_opener(_Stay).open(urllib.request.Request(url, headers={"User-Agent": "local-assistant/2"}), timeout=12) as r:
            while part := r.read(65536):
                parts.append(part)
                size += len(part)
                if size > most or time.time() > end:
                    raise No("Chess.com is too slow just now, sir. That's their server.")
        return json.loads(b"".join(parts))
    except urllib.error.HTTPError as problem:
        raise No(f"Chess.com said no, sir: error {problem.code}.") from None
    except (OSError, ValueError):
        raise No("I couldn't reach Chess.com, sir.") from None


def _by_number(kind, n):
    import chess
    import chess.pgn
    got = _get(f"https://www.chess.com/callback/{kind}/game/{n}", 400_000).get("game") or {}
    heads = got.get("pgnHeaders") or {}
    if got.get("isFinished") is not True:
        raise No("That game is still going, sir, so I won't look at it. Ask me when it's over.")
    if not {str(heads.get(c, "")).lower() for c in ("White", "Black")} & set(NAMES):
        raise No("That isn't one of your games, sir.")
    game, board = chess.pgn.Game(), chess.Board()
    game.headers.update({k: str(heads[k]) for k in ("White", "Black", "Result") if k in heads})
    node, code = game, str(got.get("moveList", ""))
    for a, b in zip(code[::2], code[1::2]):
        a, b, promotes = _TCN.index(a), _TCN.index(b), None
        if b > 63:
            promotes = [chess.QUEEN, chess.KNIGHT, chess.BISHOP, chess.ROOK][(b - 64) // 3 % 4]
            b = a + (8 if a >= 48 else -8) + (b - 1) % 3 - 1
        move = chess.Move(a, b, promotion=promotes)
        if move not in board.legal_moves:
            raise No("I couldn't read the moves of that game, sir.")
        node = node.add_variation(move)
        board.push(move)
    return game


def _latest(count):
    """His last finished games, the oldest first."""
    import chess.pgn
    rows = []
    for name in NAMES:
        mine = []
        for month in reversed(_get(_LIST.format(name) + "archives").get("archives", [])[-3:]):
            mine += [(g.get("end_time", 0), g["pgn"]) for g in _get(month).get("games", []) if g.get("rules") == "chess" and g.get("pgn")]
            if len(mine) >= count:
                break
        rows += mine
    if not rows:
        raise No("I found no finished games of yours, sir.")
    return [chess.pgn.read_game(io.StringIO(pgn)) for _, pgn in sorted(rows)[-count:]]


def _spoken(san):
    import chess
    if san.startswith("O-O"):
        said = "castles long" if san.startswith("O-O-O") else "castles short"
    else:
        m = re.match(r"([NBRQK])?([a-h]?[1-8]?)(x)?([a-h][1-8])(?:=([NBRQ]))?", san)
        said = f"{chess.piece_name(chess.PIECE_SYMBOLS.index((m[1] or 'p').lower()))} {'takes' if m[3] else 'to'} {m[4]}" + (f", becoming a {chess.piece_name(chess.PIECE_SYMBOLS.index(m[5].lower()))}" if m[5] else "")
    return said + (", checkmate" if san.endswith("#") else ", check" if san.endswith("+") else "")


def _side(game):
    return next((c for c in ("White", "Black") if game.headers.get(c, "").lower() in NAMES), "")


def _mistakes(game, engine, seconds, least):
    """[{number, played, better, answer, loss, kind}] of his own moves that cost a lot while the game was still open."""
    import chess
    import chess.engine
    me, limit, board, found = chess.WHITE if _side(game) == "White" else chess.BLACK, chess.engine.Limit(time=seconds), game.board(), []
    info = engine.analyse(board, limit)
    for node in game.mainline():
        before, was, mover = info, board.copy(), board.turn
        board.push(node.move)
        info = engine.analyse(board, limit)
        line = before.get("pv") or []
        if mover != me or not line or line[0] == node.move:
            continue
        old, new = (i["score"].pov(me).score(mate_score=3000) for i in (before, info))
        if old - new < least or abs(old) > 1500:
            continue
        answer = (info.get("pv") or [None])[0]
        after = board.copy()
        kind = ("missed" if was.is_capture(line[0]) or was.gives_check(line[0]) else "hung" if after.is_attacked_by(not me, node.move.to_square) and not after.is_attacked_by(me, node.move.to_square)
                else "allowed" if answer and (after.is_capture(answer) or after.gives_check(answer)) else "drift")
        found.append({"number": was.fullmove_number, "played": _spoken(was.san(node.move)), "better": _spoken(was.san(line[0])), "answer": _spoken(after.san(answer)) if answer else "", "loss": old - new, "kind": kind})
    return found


def _engine():
    import chess.engine
    engine = chess.engine.SimpleEngine.popen_uci(SETTINGS["chess"]["engine"])
    engine.configure({"Threads": 4, "Hash": 128})
    return engine


def _against(who):
    """His latest game against somebody he names. A name heard by ear is never spelled right."""
    games = [g for g in _latest(40) if g]
    near = lambda g: max(difflib.SequenceMatcher(None, flat(who), flat(g.headers.get(c, ""))).ratio() for c in ("White", "Black") if g.headers.get(c, "").lower() not in NAMES)
    best = max(reversed(games), key=near)
    if near(best) < 0.6:
        raise No(f"I see no game against {who} in your last {len(games)}, sir.")
    return best


def _course(game, engine):
    """How it went, for his questions: opening, all moves, how it ended and how he stood then."""
    import chess
    import chess.engine
    board, moves = game.board(), []
    for n, move in enumerate(game.mainline_moves()):
        if n < 160:
            moves.append(f"{n // 2 + 1}. {board.san(move)}" if board.turn == chess.WHITE else board.san(move))
        board.push(move)
    opening = re.sub(r"[-_]+", " ", (game.headers.get("ECOUrl", "").rsplit("/", 1) + [""])[1]).split("...")[0].strip()
    pawns = engine.analyse(board, chess.engine.Limit(time=0.5))["score"].pov(chess.WHITE if _side(game) == "White" else chess.BLACK).score(mate_score=3000) / 100
    stood = "it was still even" if abs(pawns) < 1 else f"you stood {'better' if pawns > 0 else 'worse'} by about {min(abs(pawns), 20):.0f} pawns"
    count = (len(list(game.mainline_moves())) + 1) // 2
    return count, stood, f"Opening: {opening or 'unknown'}. {count} moves. How it ended: {game.headers.get('Termination', 'unknown')}; at the end {stood}. All moves: {' '.join(moves)}"


def _game(who=""):
    """The game he means: copied, on the screen, against somebody, or the latest."""
    import chess.pgn
    if who:
        return _against(who)
    try:
        copied = clipboard.read_text("clipboard", 20_000)
    except (OSError, RuntimeError):
        copied = ""
    if m := _LINK.match(copied.strip()):
        return _by_number(m[1], m[2])
    if re.search(r"\b1\.\s*[a-hNO]", copied) and "[Result" in copied:
        return chess.pgn.read_game(io.StringIO(copied))
    for w in windows.every():
        if "chess.com" in w["title"].lower() and (n := re.search(r"\b\d{9,15}\b", w["title"])):
            for kind in ("live", "daily"):
                try:
                    return _by_number(kind, n[0])
                except No as why:
                    if "still going" in str(why):
                        raise
    return _latest(1)[0]


@does("chess.review")
def review(who=""):
    game = _game(who)
    result = game.headers.get("Result", "*") if game else "*"
    if result not in _RESULT:
        raise No("That game isn't finished, sir, so I won't look at it.")
    if not _side(game):
        raise No("I can't see which side you played, sir. The game must carry your name on Chess.com.")
    with _engine() as engine:
        found = _mistakes(game, engine, SETTINGS["chess"]["seconds"], 120)
        count, stood, course = _course(game, engine)
    me = _side(game)
    other = re.sub(r"[^\w -]", "", game.headers.get("Black" if me == "White" else "White", ""))[:25]
    end = "It was a draw" if "/" in result else f"You {'won' if (result == '1-0') == (me == 'White') else 'lost'}"
    top = sorted(sorted(found, key=lambda m: -m["loss"])[:4], key=lambda m: m["number"])
    gave_up = f"{NAMES[0]} won" not in game.headers.get("Termination", "").lower() and "resign" in game.headers.get("Termination", "").lower() and end == "You lost"
    _talk.update(at=time.time(), text=f"HIS CHESS GAME, finished, looked at by Stockfish ({end} with {me.lower()} against {other}). These are all the facts; never add a move, a square or a piece to them. Asked what was played, say it from here in plain words. "
                 f"Talk about ONE moment at a time, ask what his idea was, go on when he says next:\n{course}\nBig mistakes of his:{'' if top else ' none'}\n" + "\n".join(
        f"- move {m['number']}: he played {m['played']}. Better: {m['better']}. The answer to his move: {m['answer'] or 'nothing special'}. It cost about {m['loss'] / 100:.0f} pawns. Kind: {KINDS[m['kind']][0]}. To take along: {KINDS[m['kind']][1]}." for m in top))
    if not top:
        return f"{end} against {other}, sir{f': you resigned after {count} moves' if gave_up else f', in {count} moves'}. I found no big mistake, and at the end {stood}."
    first = top[0]
    return f"{end} against {other}, sir. {'One moment is' if len(top) == 1 else f'{len(top)} moments are'} worth a look. Move {first['number']}: you played {first['played']}. What was your idea there?"


def talk(now=None):
    """The facts of the last game or scan, for half an hour. now = the windows, when they were just looked at."""
    live = any("chess" in w["title"].lower() for w in (windows.every() if now is None else now))
    return "\n".join(filter(None, (_talk["text"] if time.time() - _talk["at"] < 1800 else "", "A chess site is open: never say what to play or who stands better in a game that is going on, that would be cheating. General ideas are fine, and so is everything about the finished game above." if live else "")))


@does("chess.scan")
def scan(what):
    count = max(3, min(number(what, 10), 20))

    def work():
        games, kinds, wins, worst = _latest(count), collections.Counter(), 0, {}
        with _engine() as engine:
            for game in games:
                if game is None or not _side(game) or game.headers.get("Result") not in _RESULT:
                    continue
                wins += (game.headers["Result"] == "1-0") == (_side(game) == "White") and "/" not in game.headers["Result"]
                for m in _mistakes(game, engine, 0.06, 150):
                    kinds[m["kind"]] += 1
                    worst.setdefault(m["kind"], m)
        if not kinds:
            return f"I went through your last {len(games)} games, sir, and nothing keeps coming back. Well played."
        kind, times = kinds.most_common(1)[0]
        _talk.update(at=time.time(), text=f"A look at his last {len(games)} chess games, {wins} won. Mistakes by kind: " + "; ".join(f"{KINDS[k][0]}: {n} times" for k, n in kinds.most_common()) + f". To train: {KINDS[kind][1]}. Add no other chess facts.")
        return f"In your last {len(games)} games, sir, the mistake that comes back most is {KINDS[kind][0]}: {times} times. To train: {KINDS[kind][1]}."
    behind("chess", f"going through your last {count} games", work)
    return f"I'm going through your last {count} games, sir. It takes a minute or two."
