# JARVIS 2

Your voice assistant, new from the start. He listens, understands with Qwen4 on your own graphics card, does things on this PC, and builds websites. Nothing leaves the PC.

## Start him
```bash
cd ~/Documents/JARVIS-2 && ./start.sh
```
Only one Jarvis can run: the old one must be off. To type instead of talking:
```bash
cd ~/Documents/JARVIS-2 && .venv/bin/python jarvis.py --text
```
The robot in the top bar shows what he does. Its menu: restart, sleep 30 minutes, wake up, show what was said.

## What you can say
| About | For example |
|---|---|
| Sites and tabs | "open YouTube", "search the weather in Rabat", "go to the first tab", "close this tab" |
| Apps and windows | "open Spotify", "minimize it", "go back to the last window", "close Discord" |
| Music and videos | "play Tame Impala", "skip", "what's playing?", "play lofi on YouTube", "pause the video" |
| Projects | "open Dor", "run the Dor project", "show it", "stop it", "install the packages" |
| Files | "open the header file", "what's wrong with this file?", "change the title to ...", "undo it" |
| The PC | "how hot is it?", "volume 40", "what takes the space?", "lock the screen" |
| Time | "timer for ten minutes", "remind me at five to call Sara" |
| News and chess | "what's the news?", "tell me about the second one", "let's look at my last game" |
| You | "remember that I ...", "what do you know about me?", "forget that", "I don't like purple in websites" |
| Building | "make a website for a garage where people can book repairs", "add a prices page to the garage", "how far are you?", "stop building" |
| Learning | "learn Docker networking", "is what you learned up to date?" |

He asks once before he starts, stops, writes or deletes something. While he speaks, "Jarvis, stop" silences him.
While a game or a call runs, his microphone is closed and Qwen4 leaves the graphics card.

## Your files
| File | What stands in it |
|---|---|
| `state/about_you.md` | what you asked him to remember |
| `state/taste.md` | what you like in websites: read for every site |
| `state/skills/` | what he learned himself, one page a subject |
| `state/repairs.json` | mistakes he made and what helped |
| `state/talk.txt`, `state/actions.log` | what was said, what he did |
| `body/settings.yaml`, `brain/settings.yaml`, `voice/settings.yaml`, `workshop/settings.yaml` | everything you can set, with a note on each line |

You can read and change all of them.

## How a website is made
1. He tells you the plan in two sentences and asks once.
2. A writer makes the texts, a designer the look, a coder the pages, one at a time. The project set-up, the database door and the login are ready code.
3. Code decides whether it is finished: it opens every page in a real browser, sends every form, asks for the same thing six times at the same moment, and tries to get in as a stranger.
4. It goes into a new folder in Documents with a `jarvis.md` that says what it is and what is still open. "Undo it" puts it in the trash.

A project you have already is worked on in a copy. You hear what changed, "show me" opens the lines, and only your yes brings it in.

## The workshop
Here the coding agent Pi works, with Qwen4 on your own graphics card. It works in a cage: it sees one folder, a COPY of the project, and nothing
else of your computer. No internet, no home folder, no passwords. When it is done, Jarvis tests the result himself, shows what changed, and
only your yes brings it over. "Undo it" puts everything back.

| What | File |
|---|---|
| Settings: which model, how long, how much memory | `workshop/settings.yaml` |
| Qwen4 itself: 28 GB of files, and `download.sh` to get them again | `~/Models/qwen4/` |
| What Pi knows of each subject, one page each | `workshop/skills/` |
| The attempts to break out, which must all fail | `test/cage_test.py` |

```bash
cd ~/Documents/JARVIS-2 && python3 test/cage_test.py
```
```bash
cd ~/Documents/JARVIS-2 && python3 test/repair.py --show
```
The building line without the model (3 minutes): a new site, a change, undo, and three broken sites the judge must find:
```bash
cd ~/Documents/JARVIS-2 && .venv/bin/python test/build_test.py
```
`test/repair.py` lets Pi repair three small bugs while you watch (about a minute and a half; the old Jarvis should sleep meanwhile).

Qwen4 takes almost the whole graphics card (16 of 17 GB). It loads by itself when a job starts, and leaves after 5 quiet minutes or at once when a game
starts. To free the card yourself:

```bash
cd ~/Documents/JARVIS-2 && python3 -m workshop.model stop
```

It also pauses by itself when the card gets warm (75 degrees) and goes on at 65. Both numbers are in `workshop/settings.yaml`.

## When he gets it wrong
Say it: "no, I meant ...". He remembers it, in `state/examples.yaml`. You can read and change that file.

## The test
- `test/sentences.yaml`: 227 sentences you really said and 24 new ones, each with the right action. You can read and change it.
- `test/score.py`: judges any Jarvis. 50 real and 20 new sentences are kept aside: it shows only their numbers.
- `test/old.sh`: lets the old Jarvis answer them, on a throwaway copy without screen, sound or internet. Nothing is run for real.

```bash
cd ~/Documents/JARVIS-2/test && ./old.sh && python3 score.py results/old.json
```

## The number to beat (27 December 2026)
| Group | Right | Asked back | Did nothing useful | Did something wrong |
|---|---|---|---|---|
| exact | 34 of 37 (91%) | 2 | 1 | 0 |
| misheard | 49 of 52 (94%) | 0 | 1 | 2 |
| follow-up | 26 of 28 (92%) | 1 | 1 | 0 |
| correction | 17 of 20 (85%) | 2 | 1 | 0 |
| steps | 15 of 19 (78%) | 0 | 3 | 1 |
| look | 18 of 18 (100%) | 0 | 0 | 0 |
| talk | 17 of 17 (100%) | 0 | 0 | 0 |
| build | 13 of 13 (100%) | 0 | 0 | 0 |
| nonsense | 22 of 23 (95%) | 0 | 0 | 1 |
| **all real ones** | 211 of 227 (92%) | 5 | 7 | 4 |
| **new wordings** | 13 of 24 (54%) | 1 | 9 | 1 |

A second run gave the same total within 1 sentence. Rules without the model answered 172 of the 251.
