# JARVIS

Your voice assistant, new from the start. He listens, understands with Qwen4 on your own graphics card, does things on this PC, and builds websites. Nothing leaves the PC.

## Start him
He starts by himself when you log in. To turn that off, write `Hidden=true` in `~/.config/autostart/jarvis.desktop`. By hand:
```bash
cd ~/Documents/JARVIS && ./start.sh
```
Only one Jarvis can run: the old one must be off. To type instead of talking:
```bash
cd ~/Documents/JARVIS && .venv/bin/python jarvis.py --text
```
While you talk with him a small circle glides in at the right of the screen, half way up, and out again when you are done: bars follow your voice, dots = he thinks, a wave = he speaks, amber with "Yes or no?" = he waits for your answer. Small and dim = he still listens, you don't need his name. It takes no clicks and no keys. `popup: false` in `voice/settings.yaml` turns it off. To see all signs:
```bash
cd ~/Documents/JARVIS && /usr/bin/python3 popup.py --show
```
The robot in the top bar shows what he does. Its menu: restart, sleep 30 minutes, wake up, show what was said.

## What you can say
| About | For example |
|---|---|
| Sites and tabs | "open YouTube", "search the weather in Rabat", "go to the first tab", "close this tab" |
| Apps and windows | "open Spotify", "minimize it", "go back to the last window", "close Discord" |
| Music and videos | "play Tame Impala", "skip", "what's playing?", "play lofi on YouTube", "pause the video" |
| Projects | "open Dor", "run the Dor project", "show it", "stop it", "install the packages" |
| Phone app | "run the android project", "start the emulator", "stop the emulator": the phone opens in a tab of VS Code |
| Files | "open the header file", "what's wrong with this file?", "change the title to ...", "undo it" |
| Papers and folders | "what does my CV say?", "read the contract I downloaded", "what's in my downloads?", "open that folder" |
| The PC | "how hot is it?", "volume 40", "lock the screen" |
| Updates | "update the system": the normal updates. "Fully update the system": also what is held back, like a new kernel. He asks first, and you type your password in the box that opens. "How does the update go?" |
| Storage | "what takes the space?", "and in the games?", "what can I delete?" |
| Time | "timer for ten minutes", "remind me at five to call Sara" |
| News and chess | "what's the news?", "tell me about the second one", "start a chess game", "let's look at my last game" |
| You | "remember that I ...", "what do you know about me?", "forget that", "I don't like purple in websites" |
| Clicking in YouTube, Spotify and Chess.com | "click the second video", "press subscribe", "click rematch", "scroll down", "full screen". In Spotify and YouTube about 2 seconds, because these apps tell him where everything is (your icons start them that way; the copies are in `~/.local/share/applications`, delete them to go back). Otherwise about 12 seconds: he looks twice before he presses |
| Chess moves on Chess.com | "knight to f3", "e2 to e4", "e takes d5", "castle". You name the move, he plays it; he never suggests one during a game |
| Short orders of your own | "when I say movie time, set the volume to 40 and open Netflix", then only "movie time"; "which routines do you have?", "forget movie time" |
| Your day | "give me my briefing": reminders, what waits for your yes, the computer, three headlines |
| Your voice | "learn my voice", "listen to everybody again" |
| Building | "make a website for a garage where people can book repairs", "add a prices page to the garage", "how far are you?", "stop building" |
| Learning | "learn Docker networking", "what have you learned by yourself?", "is what you learned up to date?". For something he has no docs of, he tells you which GitHub project he found and waits for your yes |

What you order clearly he does at once. He asks only when there is a reason: it can't be undone, it needs the internet, it goes into your project, or he isn't sure what you said ("Shall I ..., sir?"). The music stays low until you answered, and a "yes" up to 40 seconds late still counts.
While he speaks, "Jarvis, stop" silences him. What you said twice in the same words he does at once the third time, without thinking.
"Stop Taxi" stops everything of it: website, phone app, database and emulator.
While a game or a call runs, his microphone is closed and Qwen4 leaves the graphics card.
"Open" or "close" and the name of an app or a website he does without thinking, in about a second. When he has to think longer than a second he says "One moment, sir.", so you know he heard you.

When "e4" sounds like "a4" he asks; "echo four" and "alpha four" are always clear.
He clicks nowhere else than in those three. What costs money, signs in or out, deletes or is an advert he never presses; "resign", "draw" and posting something he asks first.

## What he does by himself
- **Reads** text, PDF and Word files in Documents, Downloads and on the Desktop, when you ask. Files whose name says password, key or token he leaves alone, and passwords inside others are hidden from him.
- **Storage:** he measures and tells. He never deletes a file; only the trash, after his question.
- **Learns:** after 20 quiet minutes he practises for 30 to 60 minutes a day (`learn_minutes_a_day` in `workshop/settings.yaml`): first what stands in his plan (`state/learn-plan.json`), then a subject you asked about or a package your projects use, from docs on this PC he hasn't read yet. "What have you learned?" also tells what comes next.
- **New versions:** once a week (`check_versions_days` in `workshop/settings.yaml`) he looks whether the packages of your projects have a newer version, tells you, and learns what changed. He never updates your projects. To do it at once, say "check for new versions of what you learned". He sets himself jobs, types the code, and only what he gets wrong twice becomes a lesson, if he can do it afterwards. His lessons go along when he writes code for you. For the internet he asks you first.
- **Habits:** every order you often give, and what follows what, has a score: +1 each time you do it, and half of it is gone after 10 days without it. So he follows you when your habits change (`habit_days` in `brain/settings.yaml`). It helps him when he hears you badly; he never does something because of it alone.
- **Knows your voice**, once he learned it: you say five sentences after him. The television and other people are then left alone. Only numbers are kept, no recording. One very short word ("yes") can't be judged and always counts. If he ever ignores you, call him again within half a minute: the second time he always comes.
- **Warns** you when the disk or the memory is nearly full, or when it gets too hot.

## Your files
| File | What stands in it |
|---|---|
| `state/about_you.md` | what you asked him to remember |
| `state/taste.md` | what you like in websites: read for every site |
| `state/skills/` | what he learned himself: jobs he got wrong, with the right code, one folder a subject |
| `state/repairs.json` | mistakes he made while building, how often, and what helped. He hears them before the next job |
| `state/routines.yaml` | your own short orders, one line each: `movie time: set the volume to 40, then open netflix` |
| `state/my_voice.json` | your voice in 256 numbers. Delete it and he listens to everybody |
| `state/habits.json` | what you often ask, with its score and the last day; only names of apps, sites and projects |
| `state/curious.json` | subjects you asked about, and questions he had no answer to |
| `state/talk.txt`, `state/actions.log` | what was said, what he did. "(not for me?)" = he heard something and wasn't sure it was his name; "(another voice?)" = he thinks it wasn't you |
| `state/known.json` | what he does without thinking, and how often it was right |
| `state/jobs/<name>/trace.txt` | every step of a website he builds: when one takes long, the reason stands there |
| `body/settings.yaml`, `brain/settings.yaml`, `voice/settings.yaml`, `workshop/settings.yaml` | everything you can set, with a note on each line |

You can read and change all of them.

### A backup

His ears, his voice and all he has learned about you exist only on this disk. Plug in a USB disk (3 GB) and give its folder; the next time only what is new is copied:

```bash
cd ~/Documents/JARVIS && .venv/bin/python backup.py /media/sno7i/YOUR-DISK
```

Your keys are not in it.

## How a website is made
1. He tells you the plan in two sentences and begins. He asks first only when you said it as a question ("can you build ...?").
2. A writer makes the texts, a designer the look, a coder the pages, one at a time. The project set-up, the database door and the login are ready code.
3. Code decides whether it is finished: it opens every page in a real browser, sends every form, asks for the same thing six times at the same moment, and tries to get in as a stranger. It also looks as a visitor does: can I see what I chose, do I see that it worked, must I type it all again after a refusal?
4. It goes into a new folder in Documents with a `jarvis.md` that says what it is and what is still open. "Undo it" puts it in the trash.

A project you have already is worked on in a copy. You hear what changed, "show me" opens the lines, and only your yes brings it in. Only a new design for one page ("change the design of the login page") goes in by itself as soon as it works; "undo it" takes it back.

**Adding to a site.** "Add a chart to the admin page", "add a table", "add a calendar under the form", "add a gallery", "add a login", also questions, prices, reviews or a search. Each takes the colours, letters and corners of that site and shows its real data. He asks once, when it is finished, whether it may go in.

**Photos and icons.** Real photos from the internet, never drawings: from Pixabay, Pexels and Openverse, icons from Iconify. He looks at them, and of the good ones he takes the one closest in size to its place. Also "use real photos on the home page of garage".
Only general words like "car engine" go out, never your name or your project. For Pixabay he needs a key: make a free account there, open pixabay.com/api/docs and paste the key into `state/pixabay.key` (Pexels the same way in `state/pexels.key`, when it gives out keys again). Without it he has only Openverse, with ten searches a day. Where each photo is from stands in `public/pictures/credits.json` of the site.

**Layouts.** No site gets the layout of an earlier one. It may come back only when you ask for it ("like my garage") or leave it to him ("do what you want with the layout"). "Change the layout" gives a site another one.

## The workshop
Here the coding agent Pi works, with Qwen4 on your own graphics card. It works in a cage: it sees one folder, a COPY of the project, and nothing
else of your computer. No internet, no home folder, no passwords. When it is done, Jarvis tests the result himself, shows what changed, and
only your yes brings it over. "Undo it" puts everything back.

| What | File |
|---|---|
| Settings: which model, how long, how much memory | `workshop/settings.yaml` |
| his ears (Parakeet) and his voice (Kokoro). Not in git, so don't delete it | `models/` |
| the model that tells voices apart (WeSpeaker, 26 MB, CC BY 4.0) | `models/voiceid/` |
| the docs he looks things up in, on this PC only. Not in git either | `knowledge/docs.db` |
| which docs he fetches himself after your yes (PostgreSQL, MongoDB, Mongoose) | `workshop/reader.py` |
| how he learns the packages of your projects: say "learn axios" or "learn the packages I use" | `workshop/packages.py` |
| your note about your projects, and an old `test-website` that existed nowhere else | `state/my-projects.md`, `state/kept/` |
| Qwen4 itself: 28 GB of files, and `download.sh` to get them again | `~/Models/qwen4/` |
| What Pi knows of each subject, one page each | `workshop/skills/` |
| The attempts to break out, which must all fail | `test/cage_test.py` |
| When he stops listening, with artificial voices and no sound | `test/ears_test.py` |

```bash
cd ~/Documents/JARVIS && python3 test/cage_test.py
```
```bash
cd ~/Documents/JARVIS && python3 test/repair.py --show
```
The building line without the model (3 minutes): a new site, a change, undo, and three broken sites the judge must find:
```bash
cd ~/Documents/JARVIS && .venv/bin/python test/build_test.py
```
`test/repair.py` lets Pi repair three small bugs while you watch (about a minute and a half).

Qwen4 takes almost the whole graphics card (16 of 17 GB). It loads by itself when a job starts, and leaves after 5 quiet minutes or at once when a game
starts. The first sentence after that has to wait until it is loaded again (about 8 s, 15 when the PC needed its memory for something else). What each sentence took stands in `state/actions.log`, in the lines with TOOK.
To free the card yourself:

```bash
cd ~/Documents/JARVIS && python3 -m workshop.model stop
```

It also pauses by itself when the card gets warm (75 degrees) and goes on at 65. Both numbers are in `workshop/settings.yaml`.

## When he gets it wrong
Say it: "no, I meant ...". He remembers it, in `state/examples.yaml`. You can read and change that file.

## The test
- `test/sentences.yaml`: 227 sentences you really said and 24 new ones, each with the right action. You can read and change it.
- `test/wordings.yaml`: 167 fresh wordings of the same wishes. Half of them ("practice") may be looked at and taught, of the other half ("check") only the numbers.
- `test/score.py`: judges any Jarvis. 50 real and 20 new sentences are kept aside: it shows only their numbers.
- `test/new.py`: lets him answer them. Nothing is run for real. The answers of the first Jarvis are kept in `test/results/old.json`, to compare with.

```bash
cd ~/Documents/JARVIS/test && ../.venv/bin/python new.py && python3 score.py results/new-open.json results/old.json
```

## The score (27 December 2026, evening)
Right answers. "Open" sentences are also his examples (never the one that is being asked); the ones kept aside he has never seen.

| Group | Open | First Jarvis | Kept aside | First Jarvis |
|---|---|---|---|---|
| exact | 29 of 29 | 26 | 7 of 8 | 8 |
| misheard | 37 of 41 | 39 | 10 of 11 | 10 |
| follow-up | 20 of 22 | 20 | 6 of 6 | 6 |
| correction | 15 of 15 | 13 | 5 of 5 | 4 |
| steps | 14 of 15 | 11 | 2 of 4 | 4 |
| look | 14 of 14 | 14 | 4 of 4 | 4 |
| talk | 13 of 13 | 13 | 4 of 4 | 4 |
| build | 10 of 10 | 10 | 3 of 3 | 3 |
| nonsense left alone | 17 of 18 | 17 | 5 of 5 | 5 |
| new wordings | 4 of 4 | 1 | 16 of 20 | 12 |
| **all** | **173 of 181** | 164 | **62 of 70** | 60 |
| did something wrong | 6 | 3 | 2 | 2 |

The fresh wordings: practice 67 of 69 (56 before he was taught), check 54 of 60 (53 before). The new orders of OpenJarvis and OpenUltron: 8 of 8 and 5 of 6.
Half of the answers come within 1.8 seconds.
