# JARVIS

A voice assistant for one person on one Linux PC. You say "Jarvis, ..." and he opens apps, plays music, runs your projects, answers questions and builds websites.
He thinks with Qwen4 on your own graphics card. No cloud AI: what you say, your files and your code stay on this PC.

**Contents:** [Start](#start-him) · [Your first five minutes](#your-first-five-minutes) · [What you can say](#what-you-can-say) · [Good to know](#good-to-know) · [Building websites](#building-websites) · [Learning](#what-he-does-by-himself) · [When something is wrong](#when-something-is-wrong) · [Change something](#change-something) · [How the repo is built](#how-the-repo-is-built) · [Your files](#your-files) · [Backup](#backup) · [Another PC](#setting-him-up-on-another-pc)

## Start him

He starts by himself when you log in. By hand:

```bash
cd ~/Documents/JARVIS && ./start.sh
```

To type instead of talking:

```bash
cd ~/Documents/JARVIS && .venv/bin/python jarvis.py --text
```

| You want to | Do this |
|---|---|
| restart him, for example after a change | say "Jarvis, restart yourself", or the robot in the top bar > Restart Jarvis |
| have quiet for a while | say "go to sleep", or the robot > Sleep 30 minutes. Back with Wake up |
| not start him at login | write `Hidden=true` in `~/.config/autostart/jarvis.desktop` |

## Your first five minutes

1. Wait for "Ready when you are, sir."
2. Say **"Jarvis, open YouTube"**. A small circle glides in at the right of the screen: he hears you.
3. Go on without his name. He listens for 30 seconds after each answer: "play lofi", "volume 40".
4. Ask about your work: "open the Dor project and start it", "what is this project for?".
5. Say **"learn my voice"** and repeat five sentences. After that he leaves the television and other people alone.
6. When he gets it wrong, tell him: **"no, I meant ..."**. He remembers it.

What the circle shows:

| Sign | He |
|---|---|
| bars that follow your voice | hears you |
| dots | thinks |
| a wave | speaks |
| amber, "Yes or no?" | waits for your answer |
| small and dim | still listens, you don't need his name |

## What you can say

These are examples, not commands to learn by heart. Say it your own way.

**The computer**

| About | For example |
|---|---|
| Apps and windows | "open Spotify", "open a new VS Code window", "switch to Chrome", "minimize it", "go back to the last window", "close Discord" |
| Sites and tabs | "open YouTube", "search the weather in Rabat", "go to the first tab", "close this tab" |
| Games | "open CS2", "how far are the downloads?" |
| The PC | "how hot is it?", "volume 40", "lock the screen" |
| Storage | "what takes the space?", "and in the games?", "what can I delete?" |
| Updates | "update the system"; "fully update the system" also takes what is held back, like a new kernel. He asks first, and you type your password in the box of the system |

**Your work**

| About | For example |
|---|---|
| Projects | "open Dor", "run the Dor project", "show it", "stop it", "install the packages" |
| What a project is | "what is this project for?", "what is the Taxi project made with?" |
| Phone app | "run the android project", "start the emulator", "stop the emulator" |
| Files | "open the header file", "what's wrong with this file?", "change the title to ...", "undo it" |
| Papers and folders | "what does my CV say?", "read the contract I downloaded", "what's in my downloads?" |
| Building | "make a website for a garage where people can book repairs", "add a prices page to the garage", "how far are you?", "stop building" |
| Learning | "learn Docker networking", "learn the packages I use", "what have you learned by yourself?" |

**Free time and your day**

| About | For example |
|---|---|
| Music and videos | "play Tame Impala", "play my liked songs", "add this song to Zho Pro Max", "take it out of the playlist", "skip", "what's playing?", "play lofi on YouTube", "pause the video" |
| Clicking in YouTube, Spotify and Chess.com | "click the second video", "press subscribe", "scroll down", "full screen" |
| Chess.com | "start a chess game", "knight to f3", "e takes d5", "castle", "let's look at my last game" |
| Time | "timer for ten minutes", "remind me at five to call Sara" |
| News and your day | "what's the news?", "tell me about the second one", "give me my briefing" |
| You | "remember that I ...", "what do you know about me?", "forget that", "I don't like purple in websites" |
| Your own short orders | "when I say movie time, set the volume to 40 and open Netflix", then only "movie time" |

All he can do stands in [brain/actions.yaml](brain/actions.yaml), one line each.

## Good to know

- **When he asks.** What you order clearly he does at once. He asks "Shall I ..., sir?" when it can't be undone, needs the internet, goes into your project, or when he isn't sure what you said. A "yes" up to 40 seconds late still counts.
- **Silence him.** "Jarvis, stop".
- **Games and calls.** His microphone is closed and Qwen4 leaves the graphics card until you are done.
- **How fast.** "Open" or "close" and a name takes about a second. Half of what he has to think about comes within 1.8 seconds. After five quiet minutes Qwen4 leaves the card, and the next question waits 8 to 15 seconds for it.
- **Heat.** Qwen4 pauses when the card reaches 75 degrees and goes on at 65.
- **Stopping a project.** "Stop Taxi" stops everything of it: website, phone app, database and emulator.
- **Clicks.** About 2 seconds in Spotify and YouTube, about 12 where he has to look at the screen. He never presses what costs money, signs in or out, deletes or is an advert. "Resign", "draw" and posting something he asks first.
- **Chess.** You name the move, he plays it. He never suggests one during a game. When "e4" sounds like "a4" he asks; "echo four" and "alpha four" are always clear.
- **Your files.** He reads text, PDF and Word in Documents, Downloads and on the Desktop when you ask. Files named password, key or token he leaves alone, and passwords inside others are hidden from the model. He never deletes a file; only the trash, after his question.

## Building websites

1. He tells you the plan in two sentences and begins. He asks first only when you said it as a question ("can you build ...?").
2. A writer makes the texts, a designer the look, a coder the pages. The set-up, the database door and the login are ready code.
3. Code decides whether it is finished: it opens every page in a real browser, sends every form, asks for the same thing six times at once, and tries to get in as a stranger.
4. It goes into a new folder in Documents, with a `jarvis.md` that says what it is and what is still open. "Undo it" puts it in the trash.

| You say | What happens |
|---|---|
| "add a chart to the admin page", also a table, calendar, gallery, login, prices, reviews | he works in a copy, in the colours of that site, and asks once before it goes in. "Show me" opens the changed lines |
| "change the design of the login page" | only that page changes, and it goes in as soon as it works. "Undo it" takes it back |
| "change the layout" | another layout. No site gets that of an earlier one, unless you say "like my garage" or "do what you want with the layout" |
| "use real photos on the home page of garage" | photos from Pixabay, Pexels and Openverse, icons from Iconify. Only general words like "car engine" go out |

For Pixabay he needs a free key: make an account there, open pixabay.com/api/docs and paste the key into `state/pixabay.key` (Pexels: `state/pexels.key`). Without it he has only Openverse, with ten searches a day. Where each photo is from stands in `public/pictures/credits.json` of the site.

The coding agent (Pi) works in a cage: it sees a copy of one project and nothing else. No internet, no home folder, no passwords.

## What he does by himself

- **Learns**, 30 to 60 minutes a day, after 20 quiet minutes. He sets himself jobs and types the code; what he gets wrong twice becomes a lesson, if he can do it afterwards. The docs are on this PC; for the internet he asks first.
- **Looks for new versions** once a week, of the packages your projects use. He tells you and learns what changed. He never updates a project.
- **Learns your habits.** What you often ask helps him when he hears you badly. It fades after about ten days, so he follows you when you change.
- **Does it without thinking** the third time, when you said the same words twice.
- **Warns you** when the disk or the memory is nearly full, or when it gets too hot.

## When something is wrong

| What you see | What to do |
|---|---|
| He does the wrong thing | say "no, I meant ...". It is kept in `state/examples.yaml`, which you can change |
| He doesn't react | look at the robot in the top bar: a game, a call or sleep closes his microphone. Call him twice within half a minute: the second time he always comes |
| He hears you badly or ignores you | open `state/talk.txt`. "(not for me?)" = he wasn't sure it was his name; "(another voice?)" = he thinks it wasn't you. Then say "learn my voice" again |
| "Something went wrong there, sir. It's in my log." | `state/actions.log`, the last lines. If he crashed: `state/jarvis.log` |
| He is slow | the lines with TOOK in `state/actions.log` say where the time went |
| A website takes long | `state/jobs/<name>/trace.txt` holds every step |
| "Jarvis is running already." | only one can run. Restart him with the robot in the top bar |
| You need the graphics card | the command below |

```bash
cd ~/Documents/JARVIS && python3 -m workshop.model stop
```

## Change something

After a change say "restart yourself". If the new code doesn't load, he keeps the old one running and tells you.

| You want | Change |
|---|---|
| another voice, speed, how long he listens, the circle off | [voice/settings.yaml](voice/settings.yaml) |
| a new app or site | `apps:` or `sites:` in [body/settings.yaml](body/settings.yaml), and its name in the same list in [brain/settings.yaml](brain/settings.yaml) |
| a new playlist | `music:` in the same two files |
| another word for a name ("door" = Dor) | `other_names:` in [brain/settings.yaml](brain/settings.yaml) |
| a new project | nothing: every folder in Documents is one |
| a database he may start and stop | `docker:` in [body/settings.yaml](body/settings.yaml) |
| when he learns, heat, limits of a job | [workshop/settings.yaml](workshop/settings.yaml) |

Every line in these files has a note.

**Something new he can do** takes three steps:

1. In the file of its subject in `body/`, write a function with `@does("subject.name")` above it. It returns what he says, or `""` when you can see that it is done.
2. Give it one line in [brain/actions.yaml](brain/actions.yaml).
3. Run the first test below, then `test/new.py`: a new line may not make him worse at the old sentences.

```bash
cd ~/Documents/JARVIS && .venv/bin/python test/brain_test.py
```

Which test belongs to which change, and how well he understands (173 of 181 sentences): [test/README.md](test/README.md). The rules for who changes the code, a person or an AI: [CLAUDE.md](CLAUDE.md).

## How the repo is built

One sentence goes this way:

```
your voice -> voice/listen.py -> jarvis.py -> brain/mind.py -> body/hands.py -> an action -> voice/speak.py -> his answer
              hears               the way      understands     does it         body/ or workshop/
```

| Folder or file | What is in it |
|---|---|
| `jarvis.py`, `start.sh` | the program, and what starts it again after a crash |
| `tray.py`, `popup.py` | the robot in the top bar, the circle on the screen |
| `voice/` | ears and voice |
| `brain/` | understanding: what he can do, his examples, the door to the model |
| `body/` | doing things on this PC, one subject per file |
| `workshop/` | building websites and learning: the cage, the judge, skills and the base of a new site |
| `test/` | the tests, with their own [README](test/README.md) |
| `backup.py` | the copy to a USB disk |
| `PLAN.md`, `REBUILD_PROMPT.md` | history: how he was planned |

Not in git, and only on this disk:

| Folder | What is in it |
|---|---|
| `models/` | his ears (Parakeet), his voice (Kokoro) and what tells voices apart (WeSpeaker). 2.7 GB |
| `knowledge/docs.db` | the docs he looks things up in |
| `state/` | all he knows about you, his logs and his jobs |
| `.venv/` | the Python packages |
| `~/Models/qwen4/` | Qwen4, 27 GB. `download.sh` in there gets it again |

## Your files

All of them are yours to read and change.

| File in `state/` | What stands in it |
|---|---|
| `about_you.md` | what you asked him to remember |
| `taste.md` | what you like in websites: read for every site |
| `my-projects.md` | your note about your projects |
| `routines.yaml` | your own short orders, one line each: `movie time: set the volume to 40, then open netflix` |
| `examples.yaml` | what you corrected |
| `my_voice.json` | your voice in 256 numbers, no recording. Delete it and he listens to everybody |
| `habits.json`, `known.json` | what you often ask, and what he does without thinking |
| `skills/`, `repairs.json` | what he learned, and the mistakes he made while building |
| `learn-plan.json`, `curious.json` | what he learns next, and what he had no answer to |
| `talk.txt`, `actions.log` | what was said, and what he did |

Some of these appear only when they are first needed.

## Backup

His ears, his voice, the docs and all he learned about you exist only on this disk. Plug in a USB disk with 5 GB free and give its folder. The next time only what is new is copied.

```bash
cd ~/Documents/JARVIS && .venv/bin/python backup.py /media/$USER/YOUR-DISK
```

Your keys are not in it. To bring it back, copy the folder to `~/Documents/JARVIS` and install the packages (below).

## Setting him up on another PC

He is made for one PC, and a fresh set-up was never tried: take this as a list of what he needs, not as an installer. A clone from git alone doesn't run, because `models/` and `knowledge/` are not in it. Take them from a backup.

- **System:** Linux with Wayland and the COSMIC desktop (Pop!_OS), Python 3.12, a graphics card with about 17 GB. llama.cpp runs on it through Vulkan.
- **Programs:** `bwrap`, `playerctl`, `pactl` and `wpctl`, `amixer`, `pdftotext`, `git`, Node 24 with `pnpm`, Docker with Compose, Google Chrome, VS Code. For some things also Spotify, Steam, `stockfish` and the Android SDK.
- **Python packages in `.venv`:** `numpy`, `pyyaml`, `sounddevice`, `onnxruntime`, `onnx_asr`, `openwakeword`, `kokoro_onnx`, `chess`, `yt_dlp`. The icon and the circle use the system's own Python, with GTK, AyatanaAppIndicator3 and cairo.
- **The model:** Qwen4 and llama.cpp at the paths in [workshop/settings.yaml](workshop/settings.yaml).
- **The coding agent:**

```bash
cd ~/Documents/JARVIS/workshop/pi && pnpm install --ignore-scripts
```

- **Yours, not mine:** apps, sites, playlists, the size of the screen, Docker folders and the Chess.com name in `body/settings.yaml`, and the folder of your projects in `brain/settings.yaml`. `start.sh` sets the volume of one certain microphone (`amixer -c 1`): change or remove that line.
