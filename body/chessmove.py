"""His own moves on Chess.com, by voice (his order of 27 December 2026): "knight to f3", "e2 to e4", "bishop takes c6", "castle".

He names the move, always. Code reads where the pieces stand, only to find the one he means. No engine and no model is ever asked what would be good:
help in a game that is going on is cheating. In doubt ("which knight?") nothing is pressed.
"""
import os
import re
import time

import numpy as np

from brain import llm

from . import click, keys, look, windows
from .common import No, SETTINGS, STATE, does, launch, log, until

_EIGHT = np.arange(8)
_LIGHT = np.add.outer(_EIGHT, _EIGHT) % 2 == 0
KINDS = ("rook", "knight", "bishop", "queen", "king", "bishop", "knight", "rook")
SHAPES = f"{STATE}/pieces"  # how his pieces look, learned from the board at the first move of a game
_NUMBER = {w: str(n) for n, w in enumerate("one two three four five six seven eight".split(), 1)}
_FILE = {"be": "b", "bee": "b", "see": "c", "sea": "c", "dee": "d", "ee": "e", "eff": "f", "gee": "g", "age": "h", "aitch": "h", "ay": "a", "hey": "a"}
_ALPHA = {w: w[0] for w in "alpha alfa bravo charlie delta echo foxtrot golf hotel".split()}  # "echo four" can't be taken for "a four"
_LITTLE = {"to", "takes", "take", "captures", "capture", "on", "move", "moves", "my", "the", "please", "play", "from", "check", "and", "now", "then", "with", "goes", "go", "sir", "jarvis", "at", "okay", "lets", "i", "want", "put"}
_kept = {}  # the corner of the board he saw last, and which way round it was


def parse(text):
    """{"piece", "at", "to", "side"} when the whole sentence is one move, else None. `at` can be a square, a file or ""."""
    low = " ".join(re.findall(r"[a-z0-9]+", text.lower().replace("king's", "king").replace("let's", "lets").replace("-", " ")))
    if m := re.fullmatch(r"(?:please )?(?:lets |i )?castles?(?: on the)?(?: (king|queen)s?(?: ?side)?| (short|long))?(?: ?side)?(?: please| now)?", low):
        return {"piece": "castle", "at": "", "to": "", "side": "queen" if "queen" in (m[1] or "") or m[2] == "long" else "king" if m[1] or m[2] else ""}
    low = re.sub(r"\b(?:his|her|the) (?:pawn|knight|bishop|rook|queen)(?= (?:on|at)\b.*\bwith\b)", "", low)  # "take his pawn on d5 with my knight": what stands there is not what moves
    if m := re.fullmatch(r"(king|queen)s? ?side castles?(?: please| now)?", low):
        return {"piece": "castle", "at": "", "to": "", "side": m[1]}
    low = re.sub(r"\b(?:nights?|knights|horse)\b", "knight", low)
    low = re.sub(rf"\b({'|'.join(_ALPHA)})\b", lambda m: _ALPHA[m[1]], low)
    low = re.sub(r"^before$", "b4", re.sub(r"\b(?:pond|pon|pone|porn|paun|upon)\b", "pawn", re.sub(r"\bponda\b", "pawn to", low)))  # as his ears wrote them down
    low = re.sub(r"\bday (?=five|[1-8]\b)", "d ", re.sub(r"\b(knight|bishop|rook|queen|king) (?:to )?t ?([1-8])\b", r"\1 to e\2", re.sub(r"\b(knight|bishop|rook|queen|king) [dt]([a-h]) ?(?=[1-8]\b|one|two|three|four|five|six|seven|eight)", r"\1 to \2 ", low)))
    low = re.sub(r"\b([a-h]|see|be) (sex|sicks|tree|free|won|wan)\b", lambda m: f"{m[1]} {dict(sex=6, sicks=6, tree=3, free=3).get(m[2], 1)}", low)
    low = re.sub(rf"\b({'|'.join(_NUMBER)})\b", lambda m: _NUMBER[m[1]], low)
    if not re.search(r"\b(?:knight|bishop|rook|queen|king)\b", low):
        low = re.sub(r"\b([a-h]) (?:to|too)(?= to\b| \1\b| \1[1-8]\b)", r"\g<1>2", low)  # "E to E four" is how "e2 e4" is written down; "d to c4" is a pawn that takes
    low = re.sub(r"\b(be|bee|see|sea|dee|ee|eff|gee|age|aitch|ay|hey) ?([1-8])\b", lambda m: _FILE[m[1]] + m[2], low)
    low = re.sub(r"\b([a-h]) (?:for|fore)\b", r"\g<1>4", low)
    low = re.sub(r"\b([a-h]) ate\b", r"\g<1>8", low)
    low = re.sub(r"\b([a-h]) ([1-8])\b", r"\1\2", low)
    if m := re.search(r"\bn ?([a-h][1-8])\b", low):
        low = low.replace(m[0], f"knight {m[1]}")
    squares = re.findall(r"\b[a-h][1-8]\b", low)
    rest = [w for w in re.sub(r"\b[a-h][1-8]\b", " ", low).split() if w not in _LITTLE]
    pieces = [w for w in rest if w in (*KINDS, "pawn")]
    files = [w for w in rest if re.fullmatch("[a-h]", w)]
    if len(squares) not in (1, 2) or len(pieces) > 1 or len(files) > 1 or len(rest) > len(pieces) + len(files) or files and len(squares) > 1:
        return None
    return {"piece": pieces[0] if pieces else "" if len(squares) > 1 else "pawn", "at": squares[0] if len(squares) > 1 else "".join(files), "to": squares[-1], "side": ""}


def said(move):
    if move["piece"] == "castle":
        return f"castle {move['side']} side" if move["side"] else "castle"
    return " ".join(w for w in (move["piece"], move["at"], "to", move["to"]) if w)


def mode(text):
    """"on", "off", "how" or "": does he ask for the chess mode? It has a name of its own, so code can tell."""
    text = re.split(r"\bjarvis\b[,.!]*", text, flags=re.I)[-1].strip() or text  # "Uh starts chess mo... Jarvis, activate chess mode": the last try counts
    named = re.search(r"\b(?:ch?ess|chest|jess|just)[ -]?(?:mode|mod|mood|mold|moat|made|mo)\b", text, re.I) or re.search(r"\b(?:activate|start|enable) (?:the )?ch?ess\W*$", text, re.I)
    if not named or re.search(r"\b(?:what|how|why|does|is|was)\b", text, re.I):
        return ""
    if re.search(r"\bswitch (?:back )?to\b", text, re.I):
        return "how"  # taken out by the user: it sounds like "switch to the ... tab". He says the right words, so that nobody goes looking for a tab
    return "off" if re.search(r"\b(?:(?:leav|exit|end|stop|quit|clos|deactivat|disabl|finish)(?:e|es|s|ed|d|ing)?|left|live|off|out of|done|over|no more)\b", text, re.I) else "on"


def fresh(text):
    """Does he ask for a new game, and for nothing else?"""
    return bool(re.fullmatch(r"\W*(?:please |can you |now |okay |ok |and |i said |jarvis |lets )*(?:(?:start|play|begin|open)(?:s|ed)? )?(?:a |the |an )?(?:n )?(?:new|another|next)(?: chess)? game(?: please| now| of chess| not)*\W*", re.sub(r"[,.']", "", text), re.I))


def whole(text):
    """Is this surely all of a move? "e2" can still become "e2 to e4", so there he waits for the usual second of quiet."""
    move = parse(text)
    return fresh(text) or bool(move) and (move["piece"] not in ("pawn", "castle") or bool(move["at"]))


def heard(text):
    """The move, in plain words, when Chess.com is in front and he said nothing else. No model is needed for it."""
    move = parse(text)
    return said(move) if move and (now := windows.front()) and click._page(now) == "chess.com" else ""


# ---- the board ----
def _fits(grey, left, top, one, near):
    """0 to 1: how many corners of squares have the colour of their kind. No piece reaches into a corner."""
    if left < 0 or top < 0 or left + 8 * one >= grey.shape[1] or top + 8 * one >= grey.shape[0]:
        return 0
    total = 0
    for dx in (near, 1 - near):
        for dy in (near, 1 - near):
            spots = grey[np.ix_((top + (_EIGHT + dy) * one).astype(int), (left + (_EIGHT + dx) * one).astype(int))]
            light, dark = np.median(spots[_LIGHT]), np.median(spots[~_LIGHT])
            total += (abs(light - dark) > 60) * ((abs(spots - light) < 40) & _LIGHT | (abs(spots - dark) < 40) & ~_LIGHT).sum()
    return total / 256


def _lines(grey, start, size):
    """(start, size) moved to where the lines between the squares really are: there light changes to dark all along the board."""
    step = np.concatenate([np.zeros(2), np.median(abs(grey[:, 3:] - grey[:, :-3]), axis=0), np.zeros(1)])
    tries = [(sum(step[int(round(start + move + k * (size + grow)))] for k in range(1, 8)), -abs(move), start + move, size + grow)
             for move in np.arange(-12, 12.1, 0.5) for grow in np.arange(-1, 1.1, 0.125) if start + move + 7 * (size + grow) + 2 < len(step) and start + move > 0]
    best = max(tries)[0]
    fits = np.array([t[2:] for t in tries if t[0] >= best - 1])
    return fits.mean(axis=0) if len(fits) else (start, size)


def exact(rgb):
    """(left, top, size of a square) or None. The board stays where it is during a game, so the place it had is looked at first."""
    grey = rgb.astype(np.int16).sum(axis=2)
    if _kept.get("shape") == rgb.shape and _fits(grey, *_kept["place"], 0.03) > 0.85:
        return _kept["place"]
    if not (box := click.board(rgb)):
        return None
    middle_x, middle_y, size = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, (box[2] - box[0] + box[3] - box[1]) / 16
    for near, reach, step, sizes in ((0.06, 32, 4, np.arange(-4, 4.1, 1)), (0.03, 12, 1, np.arange(-1.5, 1.6, 0.5))):  # roughly, then to the pixel
        steps = np.arange(-reach, reach + 1, step)
        rows = np.array([(_fits(grey, middle_x + x - 4 * one, middle_y + y - 4 * one, one, near), middle_x + x, middle_y + y, one) for one in size + sizes for x in steps for y in steps])
        middle_x, middle_y, size = rows[rows[:, 0] >= rows[:, 0].max() - 0.002][:, 1:].mean(axis=0)  # the middle of all that fit equally well
    left, size_x = _lines(grey[int(middle_y - 3.9 * size):int(middle_y + 3.9 * size)], middle_x - 4 * size, size)
    top, size_y = _lines(grey[:, int(middle_x - 3.9 * size):int(middle_x + 3.9 * size)].T, middle_y - 4 * size, size)
    place = left, top, (size_x + size_y) / 2
    if (fit := _fits(grey, *place, 0.03)) < 0.6:
        return None
    if fit > 0.85:
        _kept.update(shape=rgb.shape, place=place)
    return place


def _differ(one, other):
    """0 to 200: how much two pictures of a piece differ. The ground doesn't count, so a queen on light is like one on dark."""
    best = 200
    for down in (-1, 0, 1):  # the grid can sit a few pixels beside where it was
        for aside in (-1, 0, 1):
            moved = np.roll(other, (down, aside), (0, 1))
            a, b = one[:, :, 3] > 0, moved[:, :, 3] > 0
            far = np.minimum(abs(one[:, :, :3].astype(np.int16) - moved[:, :, :3]).sum(axis=2), 200)
            best = min(best, np.where(a & b, far, 200)[a | b].mean() if (a | b).any() else 200)
    return best


class Board:
    def __init__(self, rgb):
        if not (place := exact(rgb)):
            raise No("I don't see the board, sir.")
        self.rgb, (self.left, self.top, self.size) = rgb, place
        self.cells = {(c, r): self._cell(c, r) for r in range(8) for c in range(8)}
        self.piece = {k: self._piece(v) for k, v in self.cells.items()}  # None, or how light it is
        self.white = self._white_below()

    def _cell(self, c, r):
        x, y, s = self.left + c * self.size, self.top + r * self.size, self.size
        return self.rgb[int(y):int(y + s), int(x):int(x + s)]

    @staticmethod
    def _shape(cell):
        """What differs from the colour of the square."""
        n = len(cell)
        k, m = max(n // 8, 3), max(n // 12, 3)  # inside the frame that some boards draw round every square (his does)
        ground = np.median(np.concatenate([cell[k:m + k, -m - k:-k].reshape(-1, 3), cell[-m - k:-k, k:m + k].reshape(-1, 3)]), axis=0)
        return abs(cell.astype(np.int16) - ground).sum(axis=2) > 60  # more than the grain of a stone board

    def _piece(self, cell):
        n = len(cell)
        inner = slice(n // 6, n - n // 6)
        mask = self._shape(cell)[inner, inner]
        return float(np.percentile(cell[inner, inner].mean(axis=2)[mask], 70)) if mask.mean() > 0.17 else None  # the dot of a possible move is smaller

    def _white_below(self):
        """Is white at the bottom? Full rows of one colour tell it at once, else the number in the corner."""
        low, high = ([v > 135 for (c, r), v in self.piece.items() if r in rows and v is not None] for rows in ((6, 7), (0, 1)))
        if len(low) > 7 and len(high) > 7 and abs(np.mean(low) - np.mean(high)) > 0.7:
            _kept.update(white=bool(np.mean(low) > np.mean(high)), when=time.time())
            return _kept["white"]
        if time.time() - _kept.get("when", 0) < 3600:  # the same game goes on: a new one begins with full rows
            return _kept["white"]
        corner = self._cell(0, 0)[:int(self.size * 0.35), :int(self.size * 0.3)]
        if "corner" in _kept and _kept["corner"].shape == corner.shape and abs(_kept["corner"].astype(np.int16) - corner).mean() < 6:
            return _kept["white"]
        got = llm.form(look.message("The top left corner of a chess board. A small number stands there: 8 or 1?", look.png(np.repeat(np.repeat(corner, 4, 0), 4, 1))),
                       {"type": "object", "required": ["it"], "properties": {"it": {"type": "string", "enum": ["8", "1", "none"]}}}, 20)["it"]
        if got == "none":
            raise No("I can't tell which way round the board is, sir. Turn the coordinates on in the settings of Chess.com.")
        _kept.update(corner=corner.copy(), white=got == "8")
        return _kept["white"]

    def at(self, square):
        """Column and row on the screen of "e4"."""
        c, r = "abcdefgh".index(square[0]), 8 - int(square[1])
        return (c, r) if self.white else (7 - c, 7 - r)

    def name(self, spot):
        c, r = spot if self.white else (7 - spot[0], 7 - spot[1])
        return "abcdefgh"[c] + str(8 - r)

    def mine(self, spot):
        light = self.piece[spot]
        return light is not None and (light > 135) == self.white

    def small(self, spot):
        cell = self.cells[spot]
        n, m = (np.linspace(0.13 * size, 0.87 * size, 32).astype(int) for size in cell.shape[:2])  # without the frame and most of the letters
        spots = np.ix_(n, m)
        return np.dstack([cell[spots], self._shape(cell)[spots] * 255]).astype(np.uint8)  # its colours, and where it stands

    def _file(self):
        return f"{SHAPES}-{'white' if self.white else 'black'}.npz"

    def learn(self):
        """At his first move all his sixteen stand at home: then everyone's shape is known for certain."""
        if not all(self.mine((c, r)) for c in range(8) for r in (6, 7)):
            return
        home = {}
        for c in range(8):
            home.setdefault("pawn", []).append(self.small((c, 6)))
            home.setdefault(KINDS[c] if self.white else KINDS[7 - c], []).append(self.small((c, 7)))
        with open(self._file() + ".new", "wb") as f:
            np.savez(f, **{k: np.array(v) for k, v in home.items()})
        os.replace(self._file() + ".new", self._file())

    def kinds(self, spots, wanted):
        """Those of the spots on which that piece stands."""
        try:
            with np.load(self._file()) as f:
                known = {k: f[k] for k in f.files}
        except (OSError, ValueError):
            known = {}
        out = []
        for spot in spots:
            shape = self.small(spot)
            rank = sorted((min(_differ(one, shape) for one in rows), kind) for kind, rows in known.items())
            if rank and (rank[0][0] < 90 or rank[0][0] < 0.9 * rank[1][0]):  # no question to the model: with the clock running that once took 48 seconds, and the game was called off
                kind = rank[0][1]
            else:
                kind = llm.form(look.message("One square of a chess board. Which piece stands on it?", look.png(self.cells[spot])),
                                {"type": "object", "required": ["it"], "properties": {"it": {"type": "string", "enum": [*dict.fromkeys(KINDS), "pawn"]}}}, 20)["it"]
            if kind == wanted:
                out.append(spot)
        return out

    def reach(self, piece, to):
        """The spots of his pieces from which such a piece could go there."""
        (x, y), out = to, []
        free = lambda c, r: self.piece[c, r] is None  # noqa: E731
        for (c, r) in [k for k in self.piece if self.mine(k)]:
            dx, dy = x - c, y - r
            far, step = max(abs(dx), abs(dy)), (np.sign(dx), np.sign(dy))
            clear = far > 0 and (dx == 0 or dy == 0 or abs(dx) == abs(dy)) and all(free(c + step[0] * i, r + step[1] * i) for i in range(1, far))
            if (piece == "knight" and sorted((abs(dx), abs(dy))) == [1, 2] or piece == "king" and far == 1
                    or piece in ("rook", "queen") and clear and (dx == 0 or dy == 0) or piece in ("bishop", "queen") and clear and abs(dx) == abs(dy)
                    or piece == "pawn" and (dx == 0 and free(x, y) and clear and (dy == -1 or dy == -2 and r == 6) or abs(dx) == 1 and dy == -1)):
                out.append((c, r))
        if piece == "pawn" and len(straight := [s for s in out if s[0] == x]):  # "e4": the one straight behind, never a neighbour
            return straight
        return out


def find(board, move):
    """(from, to) as spots on the screen, or No with what is unclear."""
    if move["piece"] == "castle":
        king = board.at("e1" if board.white else "e8")
        ways = {}
        for side, c in (("king", "g"), ("queen", "c")):
            rank = king[1]
            goal, corner = board.at(f"{c}{1 if board.white else 8}"), board.at(f"{'h' if side == 'king' else 'a'}{1 if board.white else 8}")
            between = [(i, rank) for i in range(min(king[0], corner[0]) + 1, max(king[0], corner[0]))]
            if board.mine(king) and board.mine(corner) and all(board.piece[b] is None for b in between):
                ways[side] = goal
        if move["side"]:
            ways = {k: v for k, v in ways.items() if k == move["side"]}
        if len(ways) != 1 or not board.kinds([king], "king"):
            raise No("King side or queen side, sir?" if len(ways) > 1 else "You can't castle there now, sir.")
        return king, next(iter(ways.values()))
    to = board.at(move["to"])
    if board.mine(to):
        raise No(f"Your own piece stands on {move['to']}, sir.")
    if len(move["at"]) == 2 and not move["piece"]:
        if not board.mine(spot := board.at(move["at"])):
            raise No(f"None of your pieces stands on {move['at']}, sir.")
        return spot, to
    fits = [s for s in board.reach(move["piece"], to) if board.name(s).startswith(move["at"])]
    fits = board.kinds(fits, move["piece"])
    if not fits:
        raise No(f"I see no {move['piece']} of yours that can go to {move['to']}, sir.")
    if len(fits) > 1:
        raise No(f"Which {move['piece']}, sir: {' or '.join(board.name(s) for s in fits)}?")
    return fits[0], to


def show():
    """Chess.com to the front, for the chess mode: the tab that is open, or his page to play."""
    from . import chessplay  # noqa: PLC0415
    here = lambda w: click._page(w) == "chess.com"  # noqa: E731
    if here(windows.front() or {"app": "", "title": ""}) or windows.bring(here) or chessplay._behind():
        return
    launch(*SETTINGS["apps"]["chrome"]["open"].split(), chessplay.PAGE)
    if not until(lambda: (now := windows.front()) and here(now), 12, 0.3):
        raise No("Chess.com didn't open, sir.")


@does("chess.move")
def play(what):
    from .files import heard as words  # noqa: PLC0415
    move = parse(what)
    if not move:
        raise No("Which move, sir? Say it like: knight to f3.")
    own = parse(words["text"])
    if own is None and move["to"] and not re.search(rf"\b{move['to'][0]}\W?(?:{move['to'][1]}|{'one two three four five six seven eight'.split()[int(move['to'][1]) - 1]})\b", words["text"], re.I):
        raise No("Which square, sir? Say it like: knight to f3.")  # a move the model made up is never played
    window = windows.front()
    if not window or click._page(window) != "chess.com":
        window = windows.bring(lambda w: click._page(w) == "chess.com")
        if not window:
            raise No("Chess.com isn't open in front, sir.")
        time.sleep(0.5)
        window = windows.front()
    rgb = look._pixels(window)
    board = Board(rgb)
    board.learn()
    start, to = find(board, move)
    if move["to"].startswith("a") and len(move["at"]) < 2 and not re.search(r"\bal(?:pha|fa)\b", words["text"], re.I):  # "e4" was heard as "a four": when both can be played, he says which
        try:
            find(board, {**move, "to": "e" + move["to"][1]})
        except No:
            pass
        else:
            raise No(f"A or E, sir? Say alpha {move['to'][1]} or echo {move['to'][1]}.")
    spots = [look.place(window, rgb.shape, board.left + (c + 0.5) * board.size, board.top + (r + 0.5) * board.size) for c, r in (start, to)]
    keys.click(window, *spots[0], SETTINGS["screen"], then=spots[1])

    def moved():
        try:
            now = Board(look._pixels(windows.front()))
        except (No, TypeError):
            return False
        return now.piece[start] is None
    if not until(moved, 2.5, 0.25):
        raise No("The board didn't take it, sir. Is it your turn?")
    log(f"MOVE {board.name(start)} {board.name(to)}")
    return "Choose the piece, sir." if move["piece"] == "pawn" and to[1] == 0 else ""
