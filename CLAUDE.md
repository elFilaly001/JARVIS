# JARVIS: for agents

A voice assistant for one person on this PC. The whole order is in `REBUILD_PROMPT.md`. Everything is written since 27 December 2026 (user: "stop testing build everything 1st then test").
The first Jarvis was removed on 27 December 2026 (user: "everything that the new Jarvis doesn't use remove it and unify the folders"). What was still used of him is in `models/` (ears and voice), `knowledge/docs.db` (the docs, only read) and `state/my-projects.md`. None of it is in git: don't delete it, there is no other copy.

One sentence goes: `voice/listen.py` -> `jarvis.py` (`Jarvis.handle`) -> `brain/mind.py` -> `body/hands.py` (`do`) -> an action in `body/` or `workshop/` -> what to say -> `voice/speak.py`.

## Rules that never bend
- No online model, no code sent anywhere. Ask before any download (name, source, size) and before a principle changes.
- Never read, print or log `.env*`, keys or passwords. No payments. No shell line made from what a model or a voice said.
- Git on this PC only, no remote. Commit your own files by name.
- "It works" is said only of what was run. Quality is a number, not an impression.
- Under 8,000 lines in all, one subject per file, settings in one file with a comment on each line.

- **Never test with VS Code or a terminal while the user plays or types.** On 27 December a key press for his game landed in `package.json` of a project, and VS Code saves by itself. Open sites and windows only when he agreed.

## The body (`body/`)
- An action = `@does("name")` in the module of its subject + one line in `brain/actions.yaml`. `@asks("name")` gives its question, or raises `No` with why it can't be. `No` is what he says when something doesn't work.
- "" as an answer means: it is done and you can see it. So look before you return it: another window may take the keyboard at that moment (terminals, videos and closing look since 27 December).
- `behind(name, saying, work)` = in the background; `later(text, yes)` = say it when he is free, and what a yes to it does.
- `keys.py`: only the shortcuts in its list, only in the window they belong to. `vscode.type_line`: only the constants in `projects.LINES`. No other typing, no clicks but in Spotify, Steam, YouTube and Chess.com (`keys.CLICKS`; the END of a title counts).
- `click.py` (user, 27 December: "free clicking with the mouse build this into youtube spotify and chess.com"): the model finds the thing, a second closer look says what it is, CODE decides (`_MAY`, `_MONEY`, `_MINE`, `_ASK`), and just before the click the spot must still look the same.
  Search at 960 wide: at 640 it is twice as fast and wrong half of the time. YouTube's tiny player buttons are not found: those are its own keys (`_KEYS`). No typing.
- `chessmove.py` (user: "i sometimes what to play with my voice"): he names the move, code reads where the pieces stand only to find the one he means. Never an engine, never a hint in a game that is going on. A move is heard without the model (`Hands.move`), only when the whole sentence is one.
  406 of 406 legal moves right on 8 drawn boards (both sides, 3 sizes, 2 colours); how his pieces look is learned from the board at his first move (`state/pieces-*.npz`).
- Clicking measured on pictures of real YouTube pages and a page of my own for chess: 21 of 26 found, the 5 others pressed nothing. 9 s to find, 2 to 5 s to check. Not measured: Spotify, and a real click with this code.
- A fourth (or fifth) word in `actions.yaml` hides an action from the model until it can be used (`Mind._hidden`): with four new actions and nine examples for everybody he fell from 173 to 171 of 181. Hidden, the old sentences look letter for letter the same to the model, and the new ones are right 24 of 24 times without an example. Do it this way for every new thing that belongs to one window.
- Chess mode: `Jarvis._moves`. It starts with "activate chess mode"; "switch to chess mode" was taken out (user: "he might confuse it with swith tab"), it only gets the right words as an answer. Without his name only a whole move or a word of `CHESS_SAID` counts, everything else gets no answer. No model, no "One moment", so a move takes 1 to 2 s after the last word.
  Spoken moves through his ears with artificial voices: 36 of 45, then 44 after `parse` learned how they are written down. "e4" heard as "a4" is a legal move too: when both are possible he asks. Not tried yet on the real page of Chess.com.
- In chess mode nothing asks the model (user, 27 December: "after 48 secends the game cancels soooo make it in a mode like relflex things"): his real board has a bright frame round each light square, stone and fancy figures, so nothing was learned and every square was asked.
  Now `exact` keeps the place of the board, `_differ` compares colours without the ground, and a button is read by the model only once (`state/buttons.npz`). 7,545 of 7,545 legal moves right in random games drawn with the figures of his own page, 0 questions; 0.1 s a move, 1.4 s for the first. His Chess.com is in French: the word lists in `click.py` need both languages.
  The second try (22:03) failed on "Uh starts chess mo ... Jarvis, activate chess mode": the words after his last "Jarvis" count now, at any length. On the picture of a game he was really playing 24 of 24 figures were named right.
- `state/first` stands there while he answers (`llm.he_first`): the gate of a job in another program (a test) steps aside too. He once waited 121 seconds behind one. "Switch to Chrome" is done without the model (`Mind.quick`).
- The model only copies the words of a button, the list `STARTS` decides (27 December: asked what "Bilan" does it said "starts a new game", and he opened the review). After a game the new game is a grey button under the green one.
- `chessplay.py` (user, 27 December: "couldn't press start the game"): the green start button, found by its colour; the model reads only that button.

- `look.py`: looking runs on the processor, so every picture is made small first (640 wide to find a button, 960 to read): 5 s instead of 54 s. For a small sign give `ask_window` only the corner it is in.

- `papers.py`: PDF, Word and text in Documents, Downloads and Desktop (user, 27 December: "read files"); code stays with `files.py`. Both refuse by name and mask what is inside. `disk.py` only measures. `watch.py` warns, at most every six hours a thing.

## The voice (`voice/`)
- An answer is spoken while it is written (`mind.sentences` -> `Jarvis.speak` -> `Voice.say` with a generator). Every sentence is checked before it is spoken.
- `known.py`: words that did the same thing twice are done without the model (0.1 s, not 2.5 s); a "no" takes them out. Only free actions, never with "it" or "that". No picture work until 40 s after he spoke.
- What he calls wrong is never done a second time, and only a name he really said becomes a lesson (`mind.did`). A site in the making stands in `common.making`: it has a name before it has a folder.
- An order for the workshop during a job is kept (`build._after`) and asked when the job is done.
- A question must sound like one (user, 27 December: "how am i supposed to know it a questiion ?"): "Shall I ..., sir? Yes or no?". Until the answer the music stays low (`Voice.keep_low`): a "yes" was heard 8 of 30 times over a loud video, 25 over a low one.
  A yes up to 40 s too late counts, only for exactly that question, never for what deletes (`Jarvis.unheard`). While music plays, something unclear without his name is a line of the song: no answer.
- "I'll ..." with nothing done is never spoken (`mind.PROMISE`; he said "I'll kill whatever's holding those ports" and did nothing).
- `who.py` (27 December, from OpenUltron): is it his voice? It only leaves alone what is clearly another one. Never make it stricter than "called twice = heard", and never let it judge under 0.8 s of speech.
  Measured with 8 artificial voices: the owner refused 0 of 160 times (also with another voice 5 dB below), strangers kept out 214 of 224. Not measured yet with his own voice: look for "(another voice?)" in `state/talk.txt`.
- `Ears.words` looks a second time at a short clip that gave nothing: a quick "yes" was lost (44 -> 50 of 60 short answers). Through the microphone's filter 150 noises gave no invented word; without that filter a click became "Yes.", so never call it on raw sound.
- "Uh" and "okay" (`name.NOTHING`) never go to the model and never end the talk; two noises in a row do. What sounded a little like his name and wasn't stands in `state/talk.txt` as "(not for me?)".
- "One moment, sir." after `word_after` seconds (user: "add something to say while thinking soo i know that he heard me"); never before a reflex.
- Parakeet and Kokoro on the processor, with the models in `models/` (only read). The voice is "Captain": Lewis 6, Daniel 4 (user's choice). Never clone the voice of an actor.
- No beeps (user, 27 December: "remove the beeping"): the icon in the top bar shows when he listens.
- `popup.py` (user, 27 December: "an animated pop up when i talk"): a circle at the right edge, half way up, that comes in on a spring and leaves again (user: "make it as a circle", "an animation to entre and exit"). `jarvis.py` starts it and writes the mode and a loudness (only of speech, from `Ears._record`) into its pipe, never a word of what was said; it ends when the pipe closes. System Python, no package: `wl_shm` and the layer shell through `body/wayland.py`.
  It must never take a key or a click (`keys.py` and the clicks count on that), and `tell` must never wait. Test the real way with a transparent picture; `--show` only when he agreed.
- To test his ears without the user: a pretend microphone (`module-null-sink`, linked with `pw-link`; `pactl move-source-output` is remembered by the system and once left him on the real one).
- `quiet.why()`: game, call or sleep = the microphone is really closed. `.venv` was copied from the old one, nothing was downloaded.

## The workshop (`workshop/`)
- `build.py`: the jobs. `site.py`: what code decides (plan, base, colours, texts, rules of style). `trial/trial.mjs`: the judge, runs inside the cage. `learn.py`, `repairs.py`: what he learns.
  `start/next`, `start/nest`: the fixed base; `site.fixed()` names the files no model may change, `work.put_back` restores them after every step.
- A base may only use packages that lie in the pnpm store of this PC (`--offline`): look before you change a version.
- The judge must find a planted mistake before it is trusted: a new check = a new line in `BROKEN` in `test/build_test.py`. The sample site in `test/judge` must stay without a remark.
- A table that nothing ever fills is a mistake: the first garage opened well, but its services were empty and nobody could book (27 December). "0 problems" with something in `untested` is no success.
- Speed (user, 27 December: "can we make it faster ?"): look in `state/jobs/<name>/trace.txt` where the time goes before you change anything. What helped: code checks the tables in a second (`trial/data.mjs`) and he writes tests only for rules code can't see (14 minutes -> 2);
  the files a step needs come with its order (`Site._given`), each "open this" is an answer of its own; no trying out by hand and no reading back what he just wrote; llama.cpp guesses ahead (`--spec-type ngram-mod`: 152 instead of 67 pieces a second when he changes a file, the same text).
  Measured on the garage: database, rules, home, login and three pages 572 s of writing instead of 1236; after one repair of its header the trial found 0 problems. Faster also means: look at the site again. The quick one had a header that crashed every build (`useTranslations` in an async component) and no "Log out": both are checks now.
- `repairs.py`: a mistake is kept when it is really gone, in the checks AND in the browser of the trial; `before(role)` tells him his five most frequent ones at the start of a job.
- The database holds a rule ("once") by a UNIQUE index. Looking first and then saving let six bookings through.
- A folder is only called ready after the finished folder itself compiled: once `lib/data` was left behind.
- `cage.py`: the cage (bwrap). `gate.py`: the only way out, a chat with one model. `job.py`: the copy, what changed, bring over, undo.
  `model.py`: Qwen4 comes and goes. `pi.py`: one step of Pi with its limits. `work.py`: steps, checks and rounds. `docs.py`: the docs search, called `docs` inside.
- Pi's version is pinned in `workshop/pi/package.json`. Install: `pnpm install --ignore-scripts` in that folder. A new version = run all tests again.
- What Pi says is never proof. `work.check` runs in a cage of its own, without the model, built from nothing.
- What comes out of a job was made by a model: never run it outside a cage, and copy it only with `Job.bring_over`, after a yes.
- Never add anything to what the cage can see without a line in `test/cage_test.py` that tries to misuse it.
- bwrap gets its orders through a pipe (`--args`): in its command line the names of folders outside could be read from inside.
- The model is Qwen4-35B-A3B since 27 December 2026 (user: "get the qwen4 and delete the 3.5", "Yes, connect it"). `model.py` starts llama.cpp on 127.0.0.1:8099 when a job
  asks, and ends it after 5 quiet minutes or when a game starts (`game.py`); a job waits until the game is over. Never start it another way: two copies don't fit.
  Its three files are in `~/Models/qwen4` (`download.sh` there gets them again): the model from ISTA-DASLab, the lookup table from Unsloth (its labels fit: part 2 of 2, 912 tensors; the one of Jfish123 does not).
  Ollama can't load the table, so Ollama is not used here any more. `jarvis-qwen` (Qwen 3.5, `Modelfile`) is still in Ollama: delete it only when the user says so.
- Measured with 64k: 16.5 of 17.2 GB on the card with 3 layers in normal memory, reads 950 and writes 60 tokens a second. Ready in 7 to 18 s. The table stays on the SSD: about 3 GB of normal memory.
  Jarvis's own brain must ask the same server: a second model doesn't fit beside it.
- `gate.hold()` / `release()`: Jarvis takes the model; Pi's answer is dropped and asked again. Pi notices nothing.

- The card stays cool (user, 27 December: "add a way to reduce usage like separate long tasks to small ones 89C is a lot"): `model.serve` stops the model at `rest_at` degrees of the hottest sensor
  and lets it go on at `go_on_at`, in the middle of an answer; nothing gets lost. `test/heat.py` measures it. Long tests run in batches. Never take the guard out.

## The brain (`brain/`)
- Built before the garage (user: "no shut down jarvis until u build a new brain", "Brain first"). He does not start at login: only with the user's yes.
- `mind.py`: a reflex, or facts + similar sentences -> the model fills in a form -> code checks -> does -> looks again. `actions.yaml`: all he can do, with permissions. `settings.yaml`: names, reflexes.
  `examples.py` + `examples.yaml`: his sentences with what was right. `llm.py`: the one door to the model. `chat.py`: typing without doing. The body (`hands`) comes from outside.
- `body/routines.py`: his own short orders. Only his WORDS are kept; the brain hears the long sentence, so permissions and questions stay. Never store actions there.
- Not taken from OpenJarvis and OpenUltron on purpose: free clicking ("Pilot"), online models, mail, Telegram, skills of strangers.
- A new wording is an example, never a rule. A correction ("no, I meant ...") is learned by itself: `state/examples.yaml` (private, not in git).
- `sounds_like`: an action or a name must sound like something he said, else "Do you want me to ...?". Without it the model finds orders in noise. Only for broken words: it stopped him at 9 of 69 good new wordings ("what day are we?"), so not for what gets a question anyway, nor for a plain question of his.
  An order he repeats ("No, I said ...") is done again when his words name it; the first version of that rule asked "Which one?" and cost 7 of 15 corrections, unnoticed until the sentence test ran. `CLAIM`: with nothing done, "I did it" is never spoken.
- `steps` stays required in the form: made optional to save 0.2 s, he left them out in corrections and then said it was done.
- Only the open sentences of the test are examples. NEVER put one that is kept aside in there, and never read them: `test/new.py aside` is for the numbers only.
- The beginning of the prompt (rules, actions, names) never changes between two sentences: the server then reads only the end of it.

- Where the time goes (user, 27 December: "see what makes hime take soo long to answer"): the line TOOK in `state/actions.log` says it: first word, loading the model, thinking; the rest is the action, his own yes and the speaking. Rests because of heat stand in `journalctl --user -u jarvis-qwen4`. Measure before you change anything.
  Ask the desktop and `ss` once for a thought and hand the result on (`projects.running`, `talk(now)`, `hidden`): once per project it cost 0.4 to 0.7 s. Never keep windows for later: keys and clicks count on what is there now.
  The model still leaves after 5 minutes (user: "keep it at 5 is there a way to remember without using Vram ?", then "yes build the faster reload"). What makes the start short: `model.remember` reads its file into spare memory a minute before it leaves and after a game;
  `llm.read` keeps what it had read of the fixed part of the prompt in `state/model` (263 MB, only his instructions, never a conversation) and gives it back in 0.1 s. Other text or another model = a new file, the old one goes. `Jarvis._warm` starts all this when he hears his name, and a question waits for it (`_reading`).
  Measured, start to ready with instructions: 8 s, 14 s when the file had to come from the SSD; before that about 24. Every question from another program waits while he answers (`llm._asked`).
- `llm.he_first()`: while he waits, every question of a thread named in `llm.BEHIND` is cut off and asked again. New background work with the model needs its thread name there.
- `habits.py`: names only, a hint only; the score fades (user: "things change for a period of time"). `workshop/alone.py`: learning in quiet moments, only from the docs on this PC; the internet always asks.

## Skills (`workshop/skills/`)
- One screen each. Written by hand from the lessons of the old Jarvis (too mixed to copy) and checked against the docs on this PC.
- A skill stays only when `test/skills.py` shows that it helps. Its examples are never about the things in the test jobs.
- Pi may overlook a skill, so `Step(role=...)` calls it by its name.
- The checks must refuse the untouched project and accept the right answer (`--answers`) before anything is measured.

## Tests
`test/brain_test.py` (8 s, no model) after every change to `brain/`, then `test/new.py` (5 minutes, run it in the background) and `test/score.py results/new-open.json results/old.json`: no group may get worse. Also `new.py aside`, `practice` and `check` (`wordings.yaml`). Even a nicer word in `actions.yaml` is part of the prompt: ten reworded descriptions made him act on nonsense, and were taken back.
The model waits while a game runs, and so do these tests.
`test/build_test.py` (3 minutes, no model) after every change to `build.py`, `site.py`, the trial or a base. `test/cage_test.py` after every change to the cage, `test/limits_test.py` after one to `pi.py` or `gate.py`, `test/model_test.py` after one to `model.py`, `test/repair.py` and `test/skills.py` for quality.
