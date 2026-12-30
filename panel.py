#!/usr/bin/python3
"""The answer of an endpoint and the flaws in his code, out of his way: a small card in the corner at the bottom right, and only his click on it opens the panel there. It never takes the keyboard by itself.

It goes away when the mouse and the keyboard were not in it for ten seconds, but keeps everything: Jarvis brings it back when he is asked (user, 29 December: "if the window is not focused for 10 sec close it and remember its content").
While the panel is open the signs of the circle run along its bottom ("it takes too much of the screen why not add the jarvis waves at the bottom of the window", "make it take the whole bottom like ur 1st design").

Runs with the system's Python: Jarvis starts it (body/panel.py), writes a line of JSON for everything it shall show, and reads one for every button.
A normal window can't choose its place on COSMIC: it always came in the middle (user, 29 December: "make it appear somewhere else that is not bothering"). So this lies on a layer of the screen like the dock does, through LayerShellQt, a library of the system.
The colours are those of the circle (popup.py): dark, white, amber. Red is only for what is wrong. One big thing on each page, square corners (user, 29 December: "make the window look cool ok and simple to read")."""
import ctypes
import json
import math
import os
import re
import sys
import threading
import time

os.environ.update(QT_QPA_PLATFORM="wayland", QT_WAYLAND_SHELL_INTEGRATION="layer-shell")
from PyQt5 import sip  # noqa: E402
from PyQt5.QtCore import QEvent, QObject, QPointF, QRectF, Qt, QTimer, pyqtSignal  # noqa: E402
from PyQt5.QtGui import QColor, QFont, QPainter, QPen, QPolygonF, QSyntaxHighlighter, QTextOption  # noqa: E402
from PyQt5.QtWidgets import QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget  # noqa: E402

from popup import Sign  # noqa: E402

CARD, OPEN, EDGE = (340, 76), (400, 600), 16  # the small card, the open panel, how far both stay from the edges
CLOSES = float(sys.argv[1]) if len(sys.argv) > 1 else 10  # seconds (panel_closes_after in body/settings.yaml)
AMBER, RED, SOFT = "#f5b842", "#ff6b5e", "#8f9baa"
STYLE = f"""
* {{ color: #ffffff; font-size: 13px; }}
#window, #card {{ background: #1d232b; border: 1px solid #39434f; }}
#card:hover {{ background: #242b34; }}
QStackedWidget, QScrollArea, #rows {{ background: transparent; border: none; }}
#tab {{ background: transparent; border: none; border-bottom: 2px solid transparent; padding: 6px 2px; margin-right: 16px; color: {SOFT}; font-weight: 600; }}
#tab:checked {{ color: #ffffff; border-bottom-color: {AMBER}; }}
#sign {{ background: transparent; border: none; color: {SOFT}; font-size: 20px; min-width: 30px; max-width: 30px; min-height: 30px; }}
#sign:hover {{ background: #2a323c; color: #ffffff; }}
#big {{ font-size: 36px; font-weight: 800; }}
#number {{ font-size: 28px; font-weight: 800; }}
#word {{ font-size: 16px; font-weight: 700; }}
#name {{ font-size: 15px; font-weight: 700; }}
#soft {{ color: {SOFT}; font-size: 13px; }}
#case {{ color: #d3dae2; }}
#address, #verb {{ font-family: monospace; font-size: 13px; }}
#verb {{ color: {AMBER}; }}
QLabel[colour="wrong"] {{ color: {RED}; }}
QLabel[colour="amber"] {{ color: {AMBER}; }}
QPlainTextEdit {{ background: #161b21; border: none; padding: 8px; font-family: monospace; font-size: 13px; selection-background-color: #4a5868; }}
#go, #plain {{ border: none; padding: 7px 14px; font-weight: 700; }}
#go {{ background: {AMBER}; color: #1d232b; }}
#go:hover {{ background: #ffca5e; }}
#plain {{ background: #2a323c; }}
#plain:hover {{ background: #36404c; }}
#flaw {{ background: #242b34; border: none; border-left: 4px solid {AMBER}; }}
#flaw[serious="true"] {{ border-left-color: {RED}; }}
#flaw:hover {{ background: #2d3540; }}
QScrollBar {{ background: transparent; width: 8px; height: 8px; }}
QScrollBar::handle {{ background: #39434f; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; height: 0; width: 0; }}
"""
WORDS = {2: "It works", 3: "Sent on", 4: "Refused", 5: "It broke"}
WHY = {400: "What was sent is not right", 401: "It needs a login", 403: "This login may not do that", 404: "Not found", 409: "It can't be done now", 422: "What was sent is not right", 429: "Too many calls, wait a moment"}


def tell(**what):
    print(json.dumps(what, ensure_ascii=False), flush=True)


def label(text="", kind="", wrap=False):
    out = QLabel(text, objectName=kind, wordWrap=wrap, textFormat=Qt.PlainText)
    if wrap:
        out.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)  # a long word must not make it wider than the panel
    return out


def colour(one, name):
    one.setProperty("colour", name)
    one.style().polish(one)


def box(*inside, down=True, space=8, edge=0, into=None):
    """Things below or beside each other. None = the room that is left."""
    out = into or QWidget()
    lay = (QVBoxLayout if down else QHBoxLayout)(out)
    lay.setSpacing(space)
    lay.setContentsMargins(edge, edge, edge, edge)
    for one in inside:
        lay.addStretch(1) if one is None else lay.addWidget(one)
    return out


def button(text, does, kind):
    out = QPushButton(text, objectName=kind, focusPolicy=Qt.TabFocus)
    out.clicked.connect(lambda _=False: does())
    return out


class Click(QFrame):
    """Something with words in it that is one big button."""

    def __init__(self, does, kind):
        super().__init__(objectName=kind, cursor=Qt.PointingHandCursor)
        self.does = does

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.does()


class Paint(QSyntaxHighlighter):
    """JSON in colours: names soft, texts white, numbers and yes or no amber."""

    def highlightBlock(self, line):
        for m in re.finditer(r'("(?:[^"\\]|\\.)*")(\s*:)?|\b(?:true|false|null)\b|-?\b\d+(?:\.\d+)?\b', line[:2000]):
            if m[2] or not m[1]:
                self.setFormat(m.start(), len(m[0]), QColor(SOFT if m[2] else AMBER))


class Code(QPlainTextEdit):
    def __init__(self, editable):
        super().__init__(readOnly=not editable, tabChangesFocus=True)  # Tab goes on to the button
        self.setWordWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        self.setContextMenuPolicy(Qt.NoContextMenu)  # a menu of its own has no place on this layer
        self.paint = Paint(self.document())

    def fill(self, what):
        self.setPlainText((what if isinstance(what, str) else json.dumps(what, indent=2, ensure_ascii=False))[:200_000])


def inside(got):
    """What came back, in a few words."""
    if isinstance(got, list):
        return f"{len(got)} item{'s' * (len(got) != 1)}"
    if isinstance(got, dict):
        lists = [f"{len(v)} {k}" for k, v in got.items() if isinstance(v, list)]
        return ", ".join(lists[:2]) or "1 record"
    return "an empty answer" if got in (None, "") else "text"


class Place:
    """Where a window stands. LayerShellQt has no Python of its own, so its few functions are called by their names in the library."""
    _names = {"get": "3getEP7QWindow", "anchors": "10setAnchorsE6QFlagsINS0_6AnchorEE", "margins": "10setMarginsERK8QMargins", "keys": "24setKeyboardInteractivityENS0_21KeyboardInteractivityE", "layer": "8setLayerENS0_5LayerE"}

    def __init__(self):
        library = ctypes.CDLL("libLayerShellQtInterface.so.5")
        self.call = {name: getattr(library, "_ZN12LayerShellQt6Window" + real) for name, real in self._names.items()}
        self.call["get"].restype = ctypes.c_void_p

    def put(self, window):
        """In the corner at the bottom right."""
        window.winId()  # now it has a window of the screen, not shown yet
        it = self._of(window)
        self.call["anchors"](it, 2 | 8)
        self.call["margins"](it, (ctypes.c_int * 4)(0, EDGE, EDGE, EDGE))  # left, top, right, bottom
        self.call["layer"](it, 2)  # above the windows, below a full-screen one and below the circle
        self.keys(window, False)

    def keys(self, window, on):
        """Can it be typed in? COSMIC gives the keyboard to everything that says so the moment it comes, so it says it only when the mouse is in it."""
        self.call["keys"](self._of(window), 2 if on else 0)

    def _of(self, window):
        return ctypes.c_void_p(self.call["get"](ctypes.c_void_p(sip.unwrapinstance(window.windowHandle()))))


class Waves(QWidget):
    """What the circle shows, from edge to edge along the bottom of the open panel, drawn like the first sign he had: bars that run outwards, three dots, a long wave. A quiet line while nothing is said."""
    GAP = 9.5  # from bar to bar

    def __init__(self):
        super().__init__()
        self.setFixedHeight(56)
        self.sign, self.clock = Sign(), QTimer(self, interval=33, timeout=self.update)
        self.sign.levels = [0.0] * (int(OPEN[0] / self.GAP) + 1)

    def hear(self, what):
        self.sign.hear(str(what))
        self.clock.start()

    def paintEvent(self, _):
        now, face, levels = time.time(), self.sign.face, self.sign.levels
        if not self.sign.step(now):
            self.clock.stop()
        seen, wide, middle, t = min(1.0, max(0.0, self.sign.seen)), self.width(), self.height() / 2, now - self.sign.since
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#161b21"))
        p.setOpacity(1 - seen)
        p.fillRect(QRectF(0, middle - 0.5, wide, 1), QColor("#39434f"))
        p.setOpacity(seen)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(AMBER if face == "asking" else "#ffffff"))
        if face == "thinking":
            for i in (-1, 0, 1):
                p.drawEllipse(QPointF(wide / 2 + i * 18, middle - 5 * max(0, math.sin(t * 5 - i * 0.8))), 4, 4)
        elif face == "speaking":
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor("#ffffff"), 3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            loud = 15 * (0.65 + 0.35 * math.sin(t * 4.1))
            p.drawPolyline(QPolygonF([QPointF(x, middle + loud * (0.35 + 0.65 * math.sin(x / wide * math.pi)) * math.sin(x / 13 - t * 9)) for x in range(-2, wide + 4, 2)]))
        else:
            left = 0
            if face == "asking":
                font = QFont(self.font())
                font.setPixelSize(15)
                font.setBold(True)
                p.setFont(font)
                p.setPen(QColor(AMBER))
                p.drawText(QRectF(16, 0, 100, 2 * middle), Qt.AlignVCenter, "Yes or no?")
                p.setPen(Qt.NoPen)
                left = 112
            count = int((wide - left) / 2 / self.GAP)
            for i in range(-count, count + 1):
                high = max(4, 3.5 + 40 * levels[abs(i)] * (1 - 0.5 * abs(i) / count) + 1.5 * math.sin(t * 3 - abs(i) * 0.7))  # it breathes a little: he is there
                p.drawRoundedRect(QRectF((left + wide) / 2 + i * self.GAP - 2, middle - high / 2, 4, high), 2, 2)


class Panel(QObject):
    told = pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        self.now, self.used = {}, 0.0
        self.waves, self.place = Waves(), Place()
        self.card, self.whole = self._card(), self._whole()
        for one in (self.card, self.whole):
            self.place.put(one)
        self.whole.installEventFilter(self)
        self.told.connect(self.fill)
        self.watch = QTimer(self, interval=250, timeout=self._watch)

    def _show(self, one):
        """The card, the panel, or None: away, with everything kept."""
        was = self.whole.isVisible()
        self.used = time.monotonic()
        for other in (self.card, self.whole):
            if other is not one:
                other.hide()
        if one and not one.isVisible():
            self.place.keys(one, False)
            one.show()
        self.watch.start() if one else self.watch.stop()
        if was != (one is self.whole):
            tell(do="opened", **{"is": not was})

    def _watch(self):
        """Is he in it, with the mouse or the keyboard?"""
        one = self.whole if self.whole.isVisible() else self.card
        if one.underMouse() or one.isActiveWindow():
            self.used = time.monotonic()
        elif time.monotonic() - self.used >= CLOSES:
            self._show(None)

    def eventFilter(self, one, event):
        if event.type() == QEvent.Enter:
            self.place.keys(one, True)
        return False

    # ---- the small card ----
    def _card(self):
        self.few, self.short, self.about = label("", "number"), label("", "name"), label("", "soft")
        out = Click(self.unfold, "card")
        box(self.few, box(None, self.short, self.about, None, space=2), None, button("×", self.away, "sign"), down=False, space=14, edge=12, into=out)
        out.setFixedSize(*CARD)
        return out

    def _say(self, few, short, about, bad):
        """What the card says; too long is cut with dots."""
        self.few.setText(few)
        colour(self.few, "wrong" if bad else "")
        self.few.adjustSize()
        room = CARD[0] - self.few.sizeHint().width() - 116
        for one, text in ((self.short, short), (self.about, about)):
            one.ensurePolished()
            one.setText(one.fontMetrics().elidedText(text, Qt.ElideRight, room))

    def unfold(self):
        self._show(self.whole)

    def fold(self):
        self._show(self.card)

    def away(self):
        self._show(None)

    # ---- the whole panel ----
    def _whole(self):
        self.pages, self.tabs, group = QStackedWidget(), {}, QButtonGroup(self)
        for n, (name, text, page) in enumerate((("call", "Endpoint", self._call_page()), ("flaws", "Flaws", self._flaws_page()))):
            self.pages.addWidget(page)
            self.tabs[name] = tab = button(text, lambda n=n: self.pages.setCurrentIndex(n), "tab")
            tab.setCheckable(True)
            group.addButton(tab)
        page = box(box(*self.tabs.values(), None, button("–", self.fold, "sign"), button("×", self.away, "sign"), down=False, space=2), self.pages, space=8, edge=15)
        out = box(page, self.waves, space=0, edge=1, into=QFrame(objectName="window"))  # the waves take the whole width
        out.setFixedSize(*OPEN)
        return out

    def _call_page(self):
        self.number, self.word, self.why = label("", "big"), label("", "word"), label("", "soft", wrap=True)
        self.verb, self.address = label("", "verb"), label("", "address", wrap=True)
        self.verb.setAlignment(Qt.AlignTop)
        self.sent, self.got, self.count = Code(True), Code(False), label("", "soft")
        self.send = button("Send again", self.again, "go")
        self.body = box(label("You can change what is sent", "soft"), self.sent)
        head = box(self.number, box(None, self.word, self.why, None, space=2), down=False, space=18)
        line = box(self.verb, self.address, down=False, space=12)
        line.layout().setStretch(1, 1)
        head.layout().setStretch(1, 1)
        out = box(head, line, self.body, box(self.send, button("Open the code", self.open, "plain"), None, down=False, space=10), box(label("Answer", "word"), self.count, None, down=False, space=10), self.got, space=10)
        out.layout().setStretch(5, 1)
        return out

    def _flaws_page(self):
        self.many, self.sort, self.hint = label("0", "big"), label("Nothing checked yet", "word", wrap=True), label("", "soft", wrap=True)
        self.list = QScrollArea(widgetResizable=True, horizontalScrollBarPolicy=Qt.ScrollBarAlwaysOff, focusPolicy=Qt.NoFocus)
        head = box(self.many, box(None, self.sort, self.hint, None, space=2), down=False, space=18)
        head.layout().setStretch(1, 1)
        out = box(head, self.list, space=10)
        out.layout().setStretch(1, 1)
        return out

    def again(self):
        self.why.setText("Sending ...")
        tell(do="again", address=self.now.get("address", ""), body=self.sent.toPlainText() if self.now.get("sent") is not None else "")

    def open(self):
        if self.now.get("place"):
            tell(do="open", file=self.now["place"][0], line=self.now["place"][1])

    # ---- what Jarvis tells ----
    def fill(self, what):
        if what["kind"] == "sign":
            return self.waves.hear(what["what"])
        if what["kind"] == "back":
            return self._show(self.whole)
        if what["kind"] == "note":
            return self.why.setText(what["text"])
        {"call": self.call, "flaws": self.flaws}[what["kind"]](what)
        self.tabs[what["kind"]].click()
        self._show(self.whole if self.whole.isVisible() else self.card)  # open stays open, small stays small

    def call(self, it):
        self.now, bad = it, it["status"] >= 400
        word = WORDS.get(it["status"] // 100, "")
        self.number.setText(str(it["status"]))
        self.word.setText(word)
        for one in (self.number, self.word):
            colour(one, "wrong" if bad else "")
        self.why.setText(", ".join(filter(None, (it["why"] or WHY.get(it["status"], ""), it["name"], f"{it['ms']} ms"))))
        self.verb.setText(it["verb"])
        self.address.setText(re.sub(r"([/?&=])", "\\1\u200b", it["address"]))  # it may break after these
        self.body.setVisible(it["sent"] is not None)
        self.send.setVisible(it["verb"] != "DELETE")  # what is gone is gone
        self.sent.fill(it["sent"] if it["sent"] is not None else "")
        self.sent.setFixedHeight(min(140, 36 + self.sent.blockCount() * self.sent.fontMetrics().lineSpacing()))
        self.count.setText(inside(it["got"]))
        self.got.fill(it["got"] if it["got"] is not None else "")
        self._say(str(it["status"]), word, f"{it['verb']} {re.sub(r'^https?://[^/]+', '', it['address'])}", bad)

    def flaws(self, it):
        rows = it["rows"]
        bad = sum(f["serious"] for f in rows)
        plural = "s" * (len(rows) != 1)
        self.many.setText(str(len(rows)))
        colour(self.many, "wrong" if bad else "")
        self.sort.setText(f"flaw{plural} in {it['name']}" + (f", {bad} serious" if bad else ""))
        self.hint.setText("Click one to open its line. Red is serious. Amber is often only a detail, and he can be wrong.")
        out = []
        for n, flaw in enumerate(rows, 1):
            row = Click(lambda flaw=flaw: tell(do="open", file=flaw["file"], line=flaw["line"]), "flaw")
            row.setProperty("serious", bool(flaw["serious"]))
            count = label(str(n), "word")
            count.setAlignment(Qt.AlignTop)
            count.setFixedWidth(26)
            colour(count, "wrong" if flaw["serious"] else "amber")
            words = box(label(flaw["what"], "name", wrap=True), label(flaw["happens"], "case", wrap=True), label(f"{os.path.basename(flaw['place'])}  line {flaw['line']}", "soft"), space=6)
            box(count, words, down=False, space=6, edge=11, into=row).layout().setStretch(1, 1)
            out.append(row)
        rows = box(*out, None)
        rows.setObjectName("rows")
        self.list.setWidget(rows)  # the old list goes with it
        self._say(str(len(out)), f"flaw{plural} in {it['name']}", f"{bad} serious, click to read" if bad else "Click to read", bad)


def main():
    app = QApplication(["jarvis"])
    app.setQuitOnLastWindowClosed(False)
    app.setFont(QFont("Open Sans"))
    app.setStyleSheet(STYLE)
    panel = Panel()

    def listen():
        for line in sys.stdin:
            panel.told.emit(json.loads(line))
        os._exit(0)  # Jarvis is gone

    threading.Thread(target=listen, daemon=True).start()
    app.exec_()
    sys.stdout.flush()
    os._exit(0)  # the reader still waits for a line


if __name__ == "__main__":
    main()
