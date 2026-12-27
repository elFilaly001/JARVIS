"""The rules of the brain that must hold whatever the model says. No model is needed: its answers are made up here.   python3 test/brain_test.py"""
import http.server
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
import score  # noqa: E402
from brain import examples, habits, llm, mind  # noqa: E402
from new import Hands  # noqa: E402


class Brain(unittest.TestCase):
    def setUp(self):
        self.forms, self.answer, self.asked, self.yes = [], "Well.", [], True
        for name, new in (("form", lambda *a, **k: self.forms.pop(0)), ("words", lambda *a, **k: iter([self.answer]))):
            self.addCleanup(setattr, llm, name, getattr(llm, name))
            setattr(llm, name, new)
        self.hands = Hands()
        self.file = os.path.join(tempfile.mkdtemp(), "examples.yaml")
        self.him = mind.Mind(self.hands, lambda q: self.asked.append(q) or self.yes, learned=self.file)

    def order(self, *steps, **more):
        self.forms.append({"meant": "", "kind": "order", "steps": [{"do": d, "what": w} for d, w in steps], **more})

    def test_every_action_is_known_and_none_is_too_much(self):
        self.assertTrue(all(row[0] in ("free", "ask", "own", "blocked") for row in mind.ACTIONS.values()))
        self.assertLessEqual(len(mind.REFLEX), 30)
        self.assertTrue(all(a in mind.ACTIONS for a in mind.SETTINGS["reflexes"]))
        self.assertFalse([a for a in mind.ACTIONS if any(w in a for w in ("pay", "buy", "purchase", "bank"))])
        for row in self.him.examples.rows:
            for step in row["right"]:
                self.assertIn(step.split()[0], {*mind.ACTIONS, *examples.KINDS})

    def test_what_changes_or_ends_much_has_its_own_question(self):
        for action in ("pc.shutdown", "pc.restart", "pc.sleep", "pc.trash", "update.system", "update.app", "terminal.migrate", "file.edit"):
            self.assertEqual(mind.ACTIONS[action][0], "own", action)

    def test_he_never_reads_his_form_aloud(self):
        form = '# Form\n\n- **meant**: "Nope"\n- **kind**: "talk"\n- **steps**: []\n'
        self.assertEqual(mind.aloud(form + "\n# Answer\n\nAlright then, sir."), "Alright then, sir.")
        self.forms, self.answer = [{"meant": "", "kind": "talk", "steps": []}], form
        self.assertEqual(self.him.hear("nope"), "Very well, sir.")

    def test_an_answer_is_spoken_sentence_by_sentence(self):
        said = lambda *pieces: list(mind.sentences(iter(pieces)))
        self.assertEqual(said("It is a wa", "ll. It keeps ", "rain out. Good"), ["It is a wall.", "It keeps rain out.", "Good"])
        self.assertEqual(said("Version 3.", "5 is out."), ["Version 3.5 is out."])
        self.assertEqual(said("I have opened Spotify, sir."), ["I haven't done anything for that yet, sir. What should I do?"])
        self.assertEqual(said(""), ["Very well, sir."])
        self.assertNotIn("kind", " ".join(said("# Form\n\n- **meant**: \"Nope\"\n", "- **kind**: \"talk\"\n")))

    def test_habits_are_names_only_and_only_a_hint(self):
        path = self.file + ".habits"
        him = habits.Habits(path)
        for _ in range(3):
            him.add("app.open spotify")
            him.add("music.next")
        him.add("app.open spotify")
        self.assertIn("After app.open spotify he often asks for: music.next.", him.words())
        self.assertIn("app.open spotify", habits.Habits(path).words())
        self.him.habits = habits.Habits(path)
        self.order(("search", "a present for my mother"))
        self.him.hear("search a present for my mother")
        with open(path, encoding="utf-8") as f:
            self.assertNotIn("mother", f.read())

    def test_a_habit_fades_and_a_new_one_takes_over(self):
        path, day, start = self.file + ".habits", 86400, time.mktime((2026, 6, 1, 19, 0, 0, 0, 0, -1))
        clock = [start]
        real = time.strftime
        with unittest.mock.patch.object(habits.time, "time", lambda: clock[0]), unittest.mock.patch.object(habits.time, "strftime", lambda f, t=None: real(f, t or time.localtime(clock[0]))):
            def evening(game, days):
                for _ in range(days):
                    him = habits.Habits(path)  # a restart in between changes nothing
                    him.add("app.open discord")
                    him.add(f"game.start {game}")
                    clock[0] += day
            first = lambda: (habits.Habits(path).words() + " ").split("game.start ")[1:2]
            evening("cs2", 30)
            self.assertIn("cs2", first()[0])
            evening("chess", 5)
            self.assertTrue(first()[0].startswith("cs2"))  # a few days are no new habit yet, but it is there
            self.assertIn("chess", habits.Habits(path).words())
            evening("chess", 10)
            self.assertTrue(first()[0].startswith("chess"))
            evening("chess", 30)
            self.assertNotIn("cs2", habits.Habits(path).words())
            clock[0] += 60 * day
            self.assertEqual(habits.Habits(path).words(), "")

    def test_the_background_steps_aside(self):
        """A lesson that runs is cut off when he speaks, and asked again afterwards."""
        self.doCleanups()
        served, begun = [], threading.Event()

        class Server(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                served.append(time.time())
                begun.set()
                time.sleep(1 if len(served) == 1 else 0)
                body = json.dumps({"choices": [{"message": {"content": '{"a": 1}'}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass
            handle_error = log_message
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
        server.handle_error = lambda *a: None
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with unittest.mock.patch.dict(llm.model.SETTINGS, address=f"127.0.0.1:{server.server_port}"), unittest.mock.patch.object(llm.model, "ready", lambda **k: None):
            got = []
            lesson = threading.Thread(target=lambda: got.append(llm.form([], {})), name="learn")
            lesson.start()
            begun.wait(3)
            with llm.he_first():
                before = time.time()
                self.assertEqual(llm.form([], {}), {"a": 1})
                self.assertLess(time.time() - before, 0.5)
                self.assertEqual((got, len(served)), ([], 2))
            lesson.join(3)
        server.shutdown()
        self.assertEqual((got, len(served)), ([{"a": 1}], 3))

    def test_the_computer_is_looked_at_once_for_a_thought(self):
        """27 December: "which programs listen?" was asked once for every project, and the windows were read four times: a second before each thought."""
        from body import chessgames, hands, projects
        asked = []
        folders = {"One": "/t/one", "Two": "/t/two", "Three": "/t/three"}
        with unittest.mock.patch.object(projects, "projects", lambda: folders), unittest.mock.patch.object(projects, "listeners", lambda: asked.append(1) or [(3000, "/t/two/web", "next"), (80, "/t/one", "x"), (4000, "/t/twofold", "y")]):
            self.assertEqual(projects.running(), {"Two": [3000]})
            self.assertEqual(len(asked), 1)
        looked, window = [], {"app": "google-chrome", "title": "Play Chess Online - Chess.com", "active": True, "minimized": False}
        with unittest.mock.patch.object(hands.windows, "every", lambda: looked.append(1) or [window]), unittest.mock.patch.object(projects, "running", lambda: {"Two": [3000]}), unittest.mock.patch.object(hands.music, "playing", lambda: None):
            facts = hands.Hands().facts()
            self.assertIn("Projects that run: Two.", facts)
            self.assertIn("A chess site is open", facts)
            self.assertEqual(len(looked), 1)
            self.assertIn("A chess site is open", chessgames.talk())
        there = []
        self.hands.there = lambda: there.append(1) or False
        self.order(("music.next", ""))
        self.him.hear("could you put on another tune for me")
        self.assertEqual(len(there), 1)

    def test_vram_is_the_memory_of_the_card(self):
        """27 December: "how much VRAM is used" got the temperatures, "V RAM" the normal memory."""
        self.assertTrue(mind.sounds_like("pc.health", "", "how much v ram is free"))
        self.assertFalse(mind.sounds_like("pc.health", "", "what am I to do from here"))
        from body import files, pc
        with unittest.mock.patch.object(pc, "_card", lambda: [17 * 10**9, 16 * 10**9, 5]), unittest.mock.patch.object(pc.time, "sleep"), unittest.mock.patch.dict(files.heard):
            for text, card, memory in (("How much VRAM is used?", True, False), ("how much V RAM is free", True, False), ("the V-RAM, please", True, False), ("the V. RAM", True, False), ("video memory", True, False), ("how much RAM is free", False, True), ("how much memory is used", False, True), ("VRAM and RAM", True, True)):
                files.heard["text"] = text
                said = pc.health()
                self.assertEqual(("graphics card" in said and "in use" in said, "of memory" in said), (card, memory), f"{text}: {said}")

    def test_a_new_model_gets_his_instructions_from_the_disk(self):
        """Read once and kept; from the disk the next time; read anew when they change; and never kept when another question came in between."""
        at, asked, saved = tempfile.mkdtemp(), [], [7]

        def told(path, body):
            asked.append(path.split("=")[-1].strip("/"))
            if "template" in path:
                return {"prompt": f"<{body['messages'][0]['content']}>{body['messages'][1]['content']}"}
            if "save" in path:
                open(f"{at}/{body['filename']}", "w").close()
                return {"n_saved": saved[0]}
            return {"n_restored": 7} if "restore" in path else {"tokens_evaluated": 7}
        with unittest.mock.patch.multiple(llm.model, READ=at, up=lambda: False, ready=lambda **k: None, line=lambda: ["x"]), unittest.mock.patch.dict(llm.model.SETTINGS, file=__file__), unittest.mock.patch.object(llm, "_told", told):
            for text, right, files in (("one", ["completion", "save"], 1), ("one", ["restore"], 1), ("two", ["completion", "save"], 1), ("two", ["restore"], 1)):
                asked.clear()
                llm.read(text)
                self.assertEqual((asked[2:], len(os.listdir(at))), (right, files), text)
            saved[0] = 9
            llm.read("three")
            self.assertEqual(os.listdir(at), [])

    def test_a_question_waits_for_the_instructions(self):
        order = []

        def slow(**_):
            time.sleep(0.2)
            order.append("read")
            raise llm.model.NoModel("enough")

        def reading():
            with self.assertRaises(llm.model.NoModel):
                llm.read("x")
        with unittest.mock.patch.multiple(llm.model, up=lambda: False, ready=slow):
            first = threading.Thread(target=reading)
            first.start()
            time.sleep(0.05)
            with unittest.mock.patch.object(llm.model, "ready", lambda **k: order.append("question") or (_ for _ in ()).throw(llm.model.NoModel("x"))):
                with self.assertRaises(llm.model.NoModel), llm._asked([], None, {}):
                    pass
            first.join()
        self.assertEqual(order, ["read", "question"])

    def test_another_program_waits_while_he_answers(self):
        """A test in a program of its own asked the model in between, and he stood in the queue behind it."""
        first = os.path.join(tempfile.mkdtemp(), "first")
        with unittest.mock.patch.object(llm, "FIRST", first), unittest.mock.patch.object(llm.model, "ready", side_effect=llm.model.NoModel("reached")) as ready:
            with open(first, "w", encoding="utf-8") as f:
                f.write("1")  # another program
            ended = []

            def ask():
                try:
                    with llm._asked([], None, {}):
                        pass
                except llm.model.NoModel:
                    ended.append(1)
            thread = threading.Thread(target=ask, daemon=True)
            thread.start()
            time.sleep(0.3)
            self.assertFalse(ready.called)
            os.remove(first)
            thread.join(3)
            self.assertEqual(ended, [1])

    def test_uh_is_no_reason_to_stop_listening(self):
        """27 December: after "Uh" he stopped listening, and the next three sentences were lost."""
        import jarvis
        him, heard, lines = object.__new__(jarvis.Jarvis), [], []
        him.settings, him.must_stop, him.status = {"stay_awake": 30}, lambda: False, unittest.mock.Mock()
        him._keep = lambda who, text: lines.append(text)
        him.mind = unittest.mock.Mock(form={"kind": "order"})

        def handle(text, named):
            heard.append(text)
            him.mind.form = {"kind": "noise" if "blah" in text else "order"}
            return True
        him.handle = handle

        def talk(*said):
            heard.clear()
            left = [*said[1:], ""]
            him.ears = unittest.mock.Mock(phrase=lambda stop, wait: left.pop(0))
            with unittest.mock.patch("builtins.print"):
                him.converse(said[0])
            return list(heard)
        self.assertEqual(talk("Uh", "can you start the game?", "Okay.", "skip"), ["can you start the game?", "skip"])
        self.assertEqual(talk("blah one", "skip"), ["blah one", "skip"])
        self.assertEqual(talk("blah one", "blah two", "skip"), ["blah one", "blah two"])  # people talk in the room
        self.assertEqual(talk("skip", "thank you", "pause"), ["skip"])

    def test_a_line_of_a_song_gets_no_answer(self):
        """27 December: the playlist sang "I never starved", and he asked to say it again."""
        import jarvis
        for named, plays, says in ((False, True, ""), (True, True, "Say it again?"), (False, False, "Say it again?")):
            him, said = object.__new__(jarvis.Jarvis), []
            him.voice, him.last, him.settings, him.status = None, time.time(), {}, unittest.mock.MagicMock()
            him._keep, him.say, him._heard_you = lambda *_: None, said.append, lambda named: []
            him.mind = unittest.mock.Mock(form={"kind": "unclear"}, hear=lambda text: "Say it again?")
            with unittest.mock.patch.object(jarvis, "log"), unittest.mock.patch.object(jarvis.music, "sounds", lambda plays=plays: plays), unittest.mock.patch.object(jarvis.alone, "news", lambda: ""):
                him.handle("I never starved.", named=named)
            self.assertEqual(said, [says])

    def test_a_late_yes_still_counts(self):
        """27 December: "Start garage, sir?" was not heard as a question, and the yes came after he had given up."""
        import jarvis
        ask, started, answers = "Shall I start garage, sir? Yes or no?", [], []

        def him_with(heavy=False):
            him = object.__new__(jarvis.Jarvis)
            him.voice, him.last, him.hushed, him.typing = unittest.mock.Mock(), time.time(), False, False
            him.settings, him.status, him._keep, him.say = {}, unittest.mock.MagicMock(), lambda *_: None, lambda *_: None
            him._heard_you, him._answer = lambda named: [], lambda: answers.pop(0) if answers else ""
            him.mind = unittest.mock.Mock(form=None, heavy=heavy)

            def hear(text):
                him.mind.form = {"kind": "order" if "garage" in text or "taxi" in text else "noise"}
                if him.mind.form["kind"] == "order" and him.ask(ask if "garage" in text else "Shall I start taxi, sir? Yes or no?") is True:
                    started.append(text)
                return ""
            him.mind.hear = hear
            return him

        def talk(him, *said):
            started.clear()
            with unittest.mock.patch("builtins.print"), unittest.mock.patch.object(jarvis, "log"):
                for one in said:
                    him.handle(one, named=False)
            return list(started)
        self.assertEqual(talk(him_with(), "start the garage", "become spent.", "Mm-hmm."), ["start the garage"])
        self.assertEqual(talk(him_with(), "start the garage", "yes", "yes"), ["start the garage"])  # once
        self.assertEqual(talk(him_with(), "start the garage", "no", "become spent."), [])
        self.assertEqual(talk(him_with(heavy=True), "start the garage", "yes"), [])  # deleting and the like: asked again
        him = him_with()
        self.assertEqual(talk(him, "start the garage"), [])
        him.unheard = (time.time() - 60, *him.unheard[1:])
        self.assertEqual(talk(him, "yes"), [])  # too long ago
        answers[:] = ["Uh", "I think it is a little bit of a diagnosis"]  # the video, not him
        self.assertEqual(talk(him_with(), "start the garage", "yes"), ["start the garage"])
        self.assertEqual([c.args[0] for c in him.voice.keep_low.call_args_list][:2], [True, False])  # the sound comes back

    def test_a_repair_that_changed_nothing_is_none(self):
        """27 December: 338 seconds of reading the same file, no change, and it counted as done."""
        import tempfile
        import types
        from workshop import work
        with tempfile.TemporaryDirectory() as at:
            path, tries = os.path.join(at, "a.ts"), []
            with open(path, "w") as f:
                f.write("one")

            class Step:
                def __init__(self, *_, **__): pass

                def do(self, order):
                    tries.append(order)
                    if len(tries) == 2:
                        with open(path, "w") as f:
                            f.write("two")
                    return types.SimpleNamespace(well=True, why="", said="done", seconds=1, tools=[])
            job = types.SimpleNamespace(folder=at, has_packages=False)
            fake = {"Step": Step, "Cage": unittest.mock.MagicMock(), "put_back": lambda *_: None, "check": lambda *_: "", "repairs": unittest.mock.Mock(before=lambda _: "", known=lambda _: "", key=lambda e: e)}
            with unittest.mock.patch.multiple(work, **fake):
                done = work.work(job, "", "repair it", [["true"]], rounds=2, repair=True)
            self.assertEqual((done.well, done.rounds), (True, 2))
            self.assertIn("No file was changed", tries[1])

    def test_a_game_is_found_by_a_name_that_was_only_heard(self):
        from body import chessgames
        from body.common import No
        game = lambda other: unittest.mock.Mock(headers={"White": chessgames.NAMES[0], "Black": other})
        with unittest.mock.patch.object(chessgames, "_latest", lambda n: [game("halabium"), game("DP-Maurizio")]):
            self.assertEqual(chessgames._against("Hallabium").headers["Black"], "halabium")
            self.assertRaises(No, chessgames._against, "Kasparov")

    def test_the_start_button_and_not_the_board(self):
        import numpy as np
        from body import chessplay
        page = np.full((1080, 1920, 3), 40, np.uint8)
        for y in range(8):
            for x in range(8):
                page[150 + y * 107:257 + y * 107, 280 + x * 107:387 + x * 107] = (118, 150, 86) if (x + y) % 2 else (238, 238, 210)
        self.assertEqual(chessplay.buttons(page), [])
        page[250:300, 1200:1630] = (129, 182, 76)
        page[265:285, 1300:1530] = 255  # its words
        self.assertEqual(chessplay.buttons(page), [(1200, 250, 1630, 299)])

    def test_what_he_calls_wrong_is_not_done_again_nor_learned(self):
        """27 December: "No, I said open the garage" opened another project twice, and that became a lesson."""
        self.him.said = ["He: is dor running?"]
        self.order(("project.open", "Dor"))
        self.him.hear("open dor in VS Code")
        for _ in range(2):
            self.order(("project.open", "Dor"), wrong=True)
        self.assertIn("Which one", self.him.hear("No, I said open the garage."))
        self.assertEqual(self.hands.did, [("project.open", "Dor")])
        self.assertFalse(os.path.exists(self.file) and "garage" in open(self.file).read())

    def test_an_order_he_repeats_is_done_again(self):
        """27 December: "No, I said switch to Dor" got "Which one?", because that was what had just been done."""
        self.him.said = ["He: hm"]
        self.order(("project.open", "Dor"))
        self.him.hear("open the door")
        for _ in range(2):
            self.order(("project.open", "Dor"), wrong=True)
        self.him.hear("No, I said open Dor.")
        self.assertEqual(self.hands.did, [("project.open", "Dor")] * 2)

    def test_only_broken_words_are_doubted(self):
        from brain.mind import sounds_like
        for action, what, text in (("time", "", "what day are we?"), ("music.now", "", "who's singing this?"), ("timer.set", "10 minutes", "give me ten minutes on the clock"), ("window.maximize", "chrome", "make this window bigger")):
            self.assertTrue(sounds_like(action, what, text), text)
        self.assertFalse(sounds_like("app.open", "steam", "opens too."))

    def test_a_site_that_is_being_built_has_a_name(self):
        from body import common, projects
        common.making[:] = ["bakery"]
        self.addCleanup(common.making.clear)
        with self.assertRaises(common.No) as why:
            projects.pick("bakery")
        self.assertIn("isn't finished yet", str(why.exception))

    def test_an_order_during_a_job_is_kept(self):
        from body import common
        from workshop import build
        common.busy["build"] = "building the bakery website"
        self.addCleanup(common.waiting.clear)
        build.files.heard["text"] = "use docker for its database"
        with self.assertRaises(common.No):
            build.ask_backend("bakery")
        build.next_order()
        self.assertEqual(common.waiting, [])  # still building
        del common.busy["build"]
        with unittest.mock.patch.dict(common.QUESTION, {"build.backend": lambda what: f"A back end for {what}. Shall I, sir?"}):
            build.next_order()
        self.assertEqual(common.waiting[0][0], "You asked for one more thing, sir. A back end for bakery. Shall I, sir?")

    def test_the_chess_tab_behind_another_is_found(self):
        from body import apps
        tabs, at = ["YouTube", "Home - Chess.com", "Play Chess Online - Chess.com", "Dor"], [0]

        def step(key, before, seconds):
            at[0] = (at[0] + 1) % len(tabs)
            return tabs[at[0]]
        with unittest.mock.patch.multiple(apps, _step=step, _chrome_front=lambda: {"title": tabs[at[0]]}):
            self.assertTrue(apps.walk(lambda t: "Play Chess" in t))
            self.assertEqual(at[0], 2)
            self.assertFalse(apps.walk(lambda t: "Spotify" in t))

    def test_what_worked_twice_needs_no_thought(self):
        for _ in range(2):
            self.order(("app.open", "spotify"))
            self.him.hear("open Spotify please")
        self.him.hear("Jarvis, open Spotify.")  # no form left: the model isn't asked
        self.assertEqual(self.hands.did, [("app.open", "spotify")] * 3)
        self.order(("app.close", "spotify"), wrong=True)  # "no": what it did was wrong, so he thinks again
        self.him.hear("No, I said close Spotify.")
        self.assertIsNone(self.him.known.steps("open spotify"))
        for text, step in (("open it", ("app.open", "spotify")), ("empty the trash", ("pc.trash", ""))):  # "it" is another thing every time, and what asks goes on asking
            for _ in range(2):
                self.order(step)
                self.him.hear(text)
            self.assertIsNone(self.him.known.steps(text), text)

    def test_a_short_order_of_his_own(self):
        from body import files, routines
        from body.common import No
        old, routines.FILE = routines.FILE, os.path.join(tempfile.mkdtemp(), "routines.yaml")
        self.addCleanup(setattr, routines, "FILE", old)
        self.hands.routine = routines.meant
        files.heard["text"] = "when I say movie time, open Netflix and shut down the computer"
        self.assertIn("movie time", routines.keep("movie time: open Netflix, then shut down the computer"))
        for bad in ("yes: open Steam", "skip: open Steam", "work mode: open Steam", "movie time", "movie time: my password is hello"):
            with self.assertRaises(No, msg=bad):
                routines.keep(bad)
        self.yes = False
        self.order(("site.open", "netflix"), ("pc.shutdown", ""))
        self.him.hear("Movie time, please.")
        self.assertEqual(self.hands.did, [("site.open", "netflix")])  # the heavy one kept its question, and got a no
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(routines.meant("moving time"), "")
        routines.forget("movie time")
        self.assertEqual(routines.every(), {})

    def test_a_chess_move_is_only_what_he_said(self):
        from body import chessmove
        for text, right in (("knight to f3", "knight to f3"), ("Night to F three.", "knight to f3"), ("E two to E four", "e2 to e4"), ("E to E four", "e2 to e4"), ("e four", "pawn to e4"), ("Bishop takes see six", "bishop to c6"),
                            ("e takes d5", "pawn e to d5"), ("rook a to d1", "rook a to d1"), ("king side castle", "castle king side"), ("Castle.", "castle"), ("Before", "pawn to b4"), ("PON to G three.", "pawn to g3"), ("Ponda G three.", "pawn to g3"), ("Queen DH five.", "queen to h5"), ("Rook T1.", "rook to e1"), ("Bishop takes C Sex.", "bishop to c6"),
                            ("echo four", "pawn to e4"), ("knight to foxtrot three", "knight to f3"), ("Day five.", "pawn to d5"), ("let's castle on the king side", "castle king side"), ("take his pawn on d5 with my knight", "knight to d5"), ("I want my queen on d4", "queen to d4"), ("put the rook on e1", "rook to e1")):
            self.assertEqual(chessmove.said(chessmove.parse(text)), right, text)
        for text in ("open YouTube", "knight", "the second one", "what is the best move", "I live at b4 the shop", "play a song"):
            self.assertIsNone(chessmove.parse(text), text)
        self.hands.direct = lambda text: [("chess.move", "knight to f3")] if chessmove.parse(text) else []
        self.him.hear("Knight to f3")  # no form was prepared: the model is not asked
        self.assertEqual(self.hands.did, [("chess.move", "knight to f3")])

    def test_only_a_start_button_starts_a_game(self):
        import numpy as np
        from body import chessplay, look
        page = np.full((1080, 1920, 3), (34, 37, 38), np.uint8)  # as after a game: the big green one is the review, the new game is a grey one below
        for box, colour in (((816, 879, 1189, 1655), (106, 170, 70)), ((897, 935, 1188, 1418), (58, 57, 55)), ((897, 935, 1426, 1656), (58, 57, 55))):
            page[box[0]:box[1], box[2]:box[3]] = colour
        words = {816: "Bilan", 897: "Nouvelle en 5 min"}
        self.assertEqual(len(chessplay.buttons(page)), 3)
        with unittest.mock.patch.object(look, "_pixels", lambda w: page), unittest.mock.patch.object(chessplay, "_read", lambda cut: words[816] if cut.shape[1] > 300 else words[897]):
            self.assertEqual(chessplay._start_button(None)[0][:2], (1188, 897))
            words[897] = "Revanche"
            self.assertIsNone(chessplay._start_button(None))
        for text in ("Bilan", "Game Review", "Revanche", "Essai gratuit", "Play a bot", "Analyse"):
            self.assertFalse(chessplay.STARTS.match(text), text)

    def test_a_job_in_another_program_steps_aside(self):
        import subprocess
        import tempfile
        from brain import llm
        with tempfile.TemporaryDirectory() as folder, unittest.mock.patch.object(llm, "FIRST", folder + "/first"):
            ask = lambda: subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {mind.HERE + '/..'!r}); from brain import llm; llm.FIRST = {folder + '/first'!r}; print(llm.elsewhere())"], capture_output=True, text=True, check=True).stdout.strip()
            with llm.he_first():
                self.assertFalse(llm.elsewhere())
                self.assertEqual(ask(), "True")
            self.assertEqual(ask(), "False")

    def test_a_move_written_down_is_read_the_same(self):
        from body import chessmove
        squares = [f + r for f in "abcdefgh" for r in "12345678"]
        for to in squares:
            for piece in ("pawn", "knight", "queen"):
                for at in ("", *"abcdefgh"):
                    if at != to[0] or piece != "pawn":
                        move = {"piece": piece, "at": at, "to": to, "side": ""}
                        self.assertEqual(chessmove.parse(chessmove.said(move)), move)
        self.assertEqual(chessmove.said(chessmove.parse("E to E four")), "e2 to e4")
        self.assertTrue(chessmove.fresh("Start a new game."))
        self.assertTrue(chessmove.fresh("Okay, start a new game, please."))
        self.assertFalse(chessmove.fresh("is this a new game?"))

    def test_chess_mode_hears_only_moves(self):
        import jarvis
        from body import chessmove
        him, said, told, kept = object.__new__(jarvis.Jarvis), [], [], []
        him.settings, him.chess, him.must_stop, him.tell_news = {"chess_quiet": 20}, False, lambda: False, lambda: None
        him.status = unittest.mock.Mock()
        him.say, him._keep, him.handle = told.append, lambda who, text: kept.append((who, text)), lambda text, named=True: said.append(text) or True
        words = ["Knight to F three.", "hmm, what if he takes my queen", "is dinner ready?", "E two to E four", "Jarvis, what time is it?", "resign", "", "Leave the chess mode, please."]
        him.ears = unittest.mock.Mock(phrase=lambda stop, wait: words.pop(0))
        with unittest.mock.patch.object(chessmove, "show", lambda: None), unittest.mock.patch.object(chessmove, "heard", lambda text: "x" if chessmove.parse(text) else ""):
            self.assertIn("Chess mode", him.chess_mode(""))
            him._moves()
        self.assertEqual(said, ["Knight to F three.", "E two to E four", "what time is it?", "click resign"])
        self.assertEqual(told, ["Chess mode is off, sir."])
        self.assertEqual(him.chess_mode("how"), "Say: activate chess mode, sir.")
        self.assertFalse(him.chess)
        self.assertEqual(len(kept), 3)
        self.assertFalse(him.chess)
        self.assertEqual([chessmove.whole(t) for t in ("knight to f3", "e2 to e4", "e two", "castle", "hello")], [True, True, False, False, False])
        for text, right in (("Switch to chess mode.", "how"), ("switch chess mode off", "off"), ("leaves the chess mode.", "off"), ("activate chess mod.", "on"), ("Uh starts with uh chess mo starts chess mode. Jarvis, activate chess mode.", "on"), ("activate chess", "on"), ("open chess", ""), ("activate chest mood", "on"), ("activate chess mode", "on"), ("go into the chess mode for me", "on"), ("exit chess mode", "off"), ("turn chess mode off", "off"), ("We are done with chess mode", "off"), ("what is chess mode?", ""), ("start a chess game", "")):
            self.assertEqual(chessmove.mode(text), right, text)

    def test_he_hears_of_clicking_only_where_he_may_click(self):
        seen = lambda text: self.him._messages(text, [], "")[1]["content"] + str(self.him._form(text))
        self.assertNotIn("screen.click", self.him._fixed() + seen("open the first result"))
        self.assertIn("screen.click", seen("click the first result"))
        self.hands.front = "youtube"
        self.assertIn("screen.click", seen("open the first result"))
        self.assertNotIn("chess.mode", seen("open the first result"))
        self.hands.front = "chrome"
        text = "switch to the first tab"
        best = self.him.examples.like(text, mind.SETTINGS["examples_shown"])
        for row in best:  # the most similar examples must still be the ones he sees
            if not any(step.split()[0] in self.him._hidden(text) for step in row["right"]):
                self.assertIn(row["say"], seen(text))

    def test_a_click_needs_a_word_for_it(self):
        self.assertTrue(mind.sounds_like("screen.click", "the second video", "click the second video"))
        self.assertFalse(mind.sounds_like("screen.click", "the second video", "and the second video was"))
        self.assertTrue(mind.sounds_like("chess.move", "knight to d5", "take his pawn on d5 with my knight"))
        self.assertFalse(mind.sounds_like("chess.move", "knight to f3", "the knight went home"))

    def test_clicks_only_in_three_windows_and_never_on_money(self):
        import numpy as np
        from body import click, keys, look, windows
        from body.common import No
        page = lambda title, app="google-chrome": click._page({"app": app, "title": title})
        self.assertEqual([page("lofi - YouTube - Google Chrome"), page("(3) YouTube - Google Chrome"), page("Play Chess Online - Chess.com - Google Chrome"), page("Artist - Song", "spotify")], ["youtube", "youtube", "chess.com", "spotify"])
        for title in ("youtube - Google Search - Google Chrome", "My bank - Google Chrome", "chess.com - Google Search - Google Chrome", "Inbox - Gmail - Google Chrome"):
            self.assertEqual(page(title), "", title)
        self.assertNotIn("code", [app for app, _ in keys.CLICKS])
        window = {"app": "google-chrome", "title": "x - YouTube - Google Chrome", "geom": (0, 0, 1920, 1080)}
        picture, pressed = np.zeros((1080, 1920, 3), np.uint8), []
        with unittest.mock.patch.object(windows, "front", lambda: window), unittest.mock.patch.object(look, "_pixels", lambda w: picture.copy()), unittest.mock.patch.object(look, "tap", lambda *a: pressed.append(a[2:])), \
                unittest.mock.patch.object(click, "find", lambda rgb, what: (100, 100, 200, 140)):
            def label(words, it, asked=True):
                llm.form = lambda *a, **k: {"words": words, "it": it, "asked": asked}
            for words, it, asked in (("Join", "something else", True), ("Sign in", "opens or plays something", True), ("Start Free Trial", "starts a new game", True), ("", "an advert", True), ("Shop", "a menu, tab, filter, setting or player button", False)):
                label(words, it, asked)
                with self.assertRaises(No, msg=words):
                    click.click("the button")
            for what in ("buy premium", "sign out", "delete this playlist"):
                with self.assertRaises(No, msg=what):
                    click.click(what)
            self.assertEqual(pressed, [])
            label("Resign", "a menu, tab, filter, setting or player button")
            click.click("resign")
            self.assertEqual(pressed, [])  # a question first
            from body.common import waiting
            self.assertIn("Resign", waiting.pop()[0])
            label("Lofi radio", "opens or plays something")
            with self.assertRaises(No):  # pressed, but nothing changed: said plainly
                click.time.time, old = (lambda c=iter(range(10**6)): next(c)), click.time.time
                try:
                    click.click("the second video")
                finally:
                    click.time.time = old
            self.assertEqual(pressed, [(150.0, 120.0 + click.TOP)])

    def test_a_yes_that_repeats_the_question(self):
        from voice import name
        ask = "Shall I run Taxi: its database, back end and front end, sir? Yes or no?"
        self.assertEqual(name.answer("Yes, run the back end and the front end of Taxi", ask), "yes")
        self.assertEqual(name.answer("Yes, run the back end and the front end of Dor", ask), "else")
        self.assertNotEqual(name.answer("Yes, but don't run the back end and the front end of Taxi", ask), "yes")

    def test_another_voice_is_left_alone(self):
        import numpy as np
        from voice import listen, who
        quiet = unittest.mock.patch.object(who, "log")  # the made-up voices don't belong in his real log
        quiet.start()
        self.addCleanup(quiet.stop)
        him = who.Who(os.path.join(tempfile.mkdtemp(), "v.json"))
        him._numbers = lambda sound: np.eye(3, dtype=np.float32)[0 if sound[0] > 0 else 1]
        mine, his, short = np.full(32000, 0.2, np.float32), np.full(32000, -0.2, np.float32), np.full(6400, -0.2, np.float32)
        self.assertFalse(him.stranger(his))  # nothing learned yet: everybody is heard
        self.assertFalse(him.learn([mine, mine, mine, his]))
        self.assertTrue(him.learn([mine] * 4))
        self.assertEqual([him.stranger(s) for s in (mine, his, short, None)], [False, True, False, False])
        self.assertTrue(who.Who(him.file).voice is not None)
        ears, others, heard = object.__new__(listen.Ears), [], []
        ears.who, ears.other, ears._refused = him, others.append, 0
        ears.words = lambda sound: "" if sound is None else "mine" if sound[0] > 0 else "other"
        ears._record = lambda stop, wait: heard.pop(0)
        heard[:] = [his, his, mine]
        self.assertEqual(ears.phrase(None, 5), "mine")  # the television is passed over
        self.assertEqual(len(others), 2)

        def called(*_):
            ears._after = heard.pop(0)
            return ears.words(ears._after)
        ears._wait, heard[:] = called, [his, mine]
        self.assertEqual(ears.wait(None), "mine")
        ears._refused, heard[:] = 0, [his, his]
        self.assertEqual(ears.wait(None), "other")  # called twice: a wrong guess never makes him deaf
        him._numbers = None
        self.assertFalse(him.stranger(mine))  # broken: everybody is heard
        self.assertTrue(him.forget())

    def test_no_is_no(self):
        self.yes = False
        for action in ("pc.shutdown", "docker.stop"):
            self.order((action, ""))
            self.him.hear("turn off the computer and stop docker")
        self.assertEqual((self.hands.did, len(self.asked)), ([], 2))

    def test_one_question_for_a_whole_request(self):
        self.order(("project.start", "Dor"), ("docker.start", "Dor"), ("pc.trash", ""))
        self.him.hear("run dor, start docker and empty the trash")
        self.assertEqual(len(self.asked), 2)  # one for the two, one for the trash

    def test_an_unknown_name_does_nothing(self):
        self.order(("app.open", "photoshop"))
        self.order(("app.open", "photoshop"))
        self.assertIn("?", self.him.hear("open photoshop"))
        self.assertEqual(self.hands.did, [])

    def test_it_never_says_it_did_what_it_did_not(self):
        for lie in ("Yes, sir, I did open YouTube.", "I'll play it right away.", "Right, I've closed it.", "I'll kill whatever's holding those ports, sir.", "Let me look into that, sir."):
            self.forms.append({"meant": "", "kind": "talk", "steps": []})
            self.answer = lie
            self.assertNotIn(lie, self.him.hear("something odd"))

    def test_talk_is_no_promise(self):
        for fine in ("I'll take that as a compliment, sir.", "I'll be here, sir.", "I will say, that was close.", "Let me put it this way, sir: no."):
            self.forms.append({"meant": "", "kind": "talk", "steps": []})
            self.answer = fine
            self.assertEqual(self.him.hear("something odd"), fine)

    def test_stopping_reaches_the_phone_half_too(self):
        """27 December: the app of Taxi and its back end run in folders of their own, and "stop Taxi" never looked there."""
        from body import phone, projects, vscode
        web = {"back": "/t/web-back", "front": "/t/web-front"}
        app = [("pnpm run android", "/t/app"), ("pnpm start", "/t/app"), ("pnpm run start:dev", "/t/app-back")]
        on, stopped, bases = {("pnpm start", "/t/app"): 3, ("pnpm run start:dev", "/t/app-back"): 1}, [], []
        with unittest.mock.patch.multiple(projects, pick=lambda n: ("Taxi", "/t"), parts=lambda f: web, docker_of=lambda f, p: {"/t/app-back": "/t/db"}.get(f, ""), _of=lambda base: ["db"], docker_stop=bases.append, ports_of=lambda f: []), \
                unittest.mock.patch.multiple(phone, half=lambda f: (app, "/t/app-back"), on=lambda: True, stop=lambda: stopped.append("phone")), \
                unittest.mock.patch.multiple(vscode, open_project=lambda n: None, running=lambda line, at, p: [on[line, at]] if (line, at) in on else [], interrupt=lambda n, p: stopped.append(n)):
            self.assertEqual(projects.stop("Taxi"), "")
        self.assertEqual((stopped, bases), ([3, 1, "phone"], ["/t/db"]))

    def test_noise_gets_no_answer(self):
        self.forms.append({"meant": "", "kind": "noise", "steps": [{"do": "app.close", "what": "steam"}]})
        self.assertEqual((self.him.hear("so it took a lot"), self.hands.did), ("", []))

    def test_a_name_nobody_said_is_asked_first(self):
        self.order(("app.open", "steam"))
        self.assertEqual((self.him.hear("opens too."), self.hands.did), ("Do you want me to open an app, or start it, steam, sir? Yes or no?", []))
        self.order(("app.open", "steam"))
        self.him.hear("Yes.")
        self.assertEqual(self.hands.did, [("app.open", "steam")])

    def test_a_result_decides_the_rest(self):
        self.order(("pc.health", ""), look=True)
        self.order(("app.close", "spotify"))
        self.him.hear("if the processor is warm close Spotify")
        self.assertEqual([d[0] for d in self.hands.did], ["pc.health", "app.close"])

    def test_a_correction_is_learned_and_a_no_is_not(self):
        self.order(("app.open", "claude"))
        self.him.hear("closed clothes")
        self.order(("app.close", "claude"), wrong=True)
        self.him.hear("no, I said close Claude")
        row = examples.Examples(self.file).like("closed clothes", 1)[0]
        self.assertEqual((row["say"], row["right"]), ("closed clothes", ["app.close claude"]))

    def test_nothing_kept_aside_is_an_example(self):
        aside = {examples.plain(c["say"]) for c in score.cases() if c["aside"]}
        self.assertFalse([r["say"] for r in examples.Examples(None).rows if examples.plain(r["say"]) in aside])


class PopupTest(unittest.TestCase):
    def test_follows_his_voice_and_fades(self):
        import popup
        sign, now = popup.Sign(), time.time()

        def steps(line, count=30):
            nonlocal now
            for _ in range(count):
                sign.hear(line)
                now += 0.1
                shown = sign.step(now)
            return shown
        self.assertFalse(steps("waiting"))
        sign.hear("hearing")
        self.assertTrue(steps("-20"))
        self.assertGreater(max(sign.levels), 0.8)
        steps("-99")
        self.assertLess(max(sign.levels), 0.05)
        self.assertFalse(steps("waiting"))

    def test_a_dead_sign_never_stops_him(self):
        import popup
        with unittest.mock.patch.object(popup.subprocess, "Popen", side_effect=OSError):
            popup.Popup().tell("hearing")


if __name__ == "__main__":
    unittest.main()
