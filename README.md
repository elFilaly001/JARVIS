# JARVIS

A voice assistant for your Linux PC. You say "Jarvis, ..." and he opens apps, plays music, runs your projects, answers questions and builds websites.
He thinks with Qwen4 on your own graphics card. No cloud AI: what you say, your files and your code stay on your PC. Only when he looks something up do [a few search words](#good-to-know) go out.

> **Before you install him:** he was made for one person on one PC, with Pop!_OS and an AMD card. The download addresses were checked on 28 December 2026, but nobody has gone through all the steps on a fresh PC yet. He understands and speaks English only.

**Install:** [What you need](#what-you-need) · [Step 1: type to him](#step-1-type-to-him) · [Step 2: talk to him](#step-2-talk-to-him) · [Step 3: let him build websites](#step-3-let-him-build-websites) · [Make him yours](#make-him-yours)

**Use:** [Your first five minutes](#your-first-five-minutes) · [What you can say](#what-you-can-say) · [Good to know](#good-to-know) · [Building websites](#building-websites) · [What he does by himself](#what-he-does-by-himself) · [When something is wrong](#when-something-is-wrong)

**Change:** [Change something](#change-something) · [How the repo is built](#how-the-repo-is-built) · [Your files](#your-files) · [Backup](#backup)

## What you need

| | |
|---|---|
| Graphics card | 16 GB of memory, with Vulkan. Tried only on an AMD Radeon RX 7800 XT |
| Memory | 32 GB is what he was tried with |
| Disk | about 35 GB free, on an SSD |
| System | Pop!_OS 24.04 with the COSMIC desktop. On another desktop he can't see or switch windows, and the circle on the screen may be missing |
| Python | 3.12 |
| Apps | Google Chrome (the `.deb` from Google, not Flatpak) and VS Code. If you use them: Spotify, Steam, Docker with Compose, the Android SDK |

**Heat:** he pauses Qwen4 when the card gets hot, but he reads the temperature the way AMD cards give it. If yours gives none there, as with NVIDIA's own driver, this protection does nothing. Watch the temperature yourself.

## Step 1: type to him

After this step you can type to him, without a microphone.

**1. The programs**

```bash
sudo apt install git curl python3-venv python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 python3-pyqt5 qtwayland5 layer-shell-qt gir1.2-ayatanaappindicator3-0.1 libportaudio2 libvulkan1 mesa-vulkan-drivers vulkan-tools bubblewrap playerctl pulseaudio-utils wireplumber alsa-utils poppler-utils stockfish yt-dlp
```

**2. Jarvis.** Keep this folder: he takes every other folder in `~/Documents` for one of your projects.

```bash
git clone https://github.com/elFilaly001/JARVIS.git ~/Documents/JARVIS
```

**3. The Python packages**, in the versions he was tested with

```bash
cd ~/Documents/JARVIS && python3 -m venv .venv && .venv/bin/python -m pip install numpy==2.5.5 pyyaml==6.0.5 sounddevice==0.5.6 onnxruntime==1.32.0 "onnx-asr[cpu,hub]==0.13.0" openwakeword==0.4.0 kokoro-onnx==0.6.1 chess==2.0.0
```

**4. llama.cpp**, which runs the model (30 MB)

```bash
mkdir -p ~/Models/llama.cpp/b13729 && curl -fL https://github.com/ggml-org/llama.cpp/releases/download/b13729/llama-b13729-bin-ubuntu-vulkan-x64.tar.gz | tar xz -C ~/Models/llama.cpp/b13729
```

**5. Qwen4** (3 files, 28 GB). If it stops, run it again: it goes on where it was.

```bash
mkdir -p ~/Models/qwen4 && cd ~/Models/qwen4 && curl -fL --remote-name-all -C - \
  https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/resolve/5b8788d17dd22efd7ba0b78c05ac2d02ce35a121/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf \
  https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/3260a77d6f04ad2a5b227b1915b6a1d148140fad/UD-IQ3_XXS/Qwen4-35B-A3B-UD-IQ3_XXS-00002-of-00002.gguf \
  https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/resolve/5b8788d17dd22efd7ba0b78c05ac2d02ce35a121/mmproj-Qwen4-35B-A3B-BF16.gguf
```

Check that they arrived whole. It must say OK three times:

```bash
cd ~/Models/qwen4 && sha256sum -c - <<'END'
6c9edd5ee7913f23bb57160408b0f9c7acf9d92354b84dcaba7bdbc0a0e5b033  Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf
419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4  Qwen4-35B-A3B-UD-IQ3_XXS-00002-of-00002.gguf
93d26db1c905ea7fe0635cd85ff7622c477b94dc5d6fbe3f9926a14ad123d69a  mmproj-Qwen4-35B-A3B-BF16.gguf
END
```

**6. An empty library.** He looks things up in `knowledge/docs.db`, a collection of programming docs that is not in this repo. Without the file, learning and building stop with an error. With an empty one they start, but he finds no docs in it.

```bash
cd ~/Documents/JARVIS && mkdir -p knowledge && .venv/bin/python -c 'import sqlite3; sqlite3.connect("knowledge/docs.db").execute("create virtual table if not exists docs using fts5(body, heading, page, source unindexed, boost unindexed, tokenize=\"porter unicode61\")")'
```

**7. Try him.** He does what you type for real. `quit` ends it. The first answer takes longer, because the model has to load.

```bash
cd ~/Documents/JARVIS && .venv/bin/python jarvis.py --text
```

## Step 2: talk to him

**1. His ears:** Parakeet, which turns speech into text (2.5 GB)

```bash
cd ~/Documents/JARVIS && HF_HOME="$PWD/models/hf" .venv/bin/python -c 'from huggingface_hub import snapshot_download as get; get("istupakov/parakeet-tdt-0.6b-v2-onnx", allow_patterns=["config.json", "vocab.txt", "encoder-model.onnx*", "decoder_joint-model.onnx"])'
```

**2. His voice:** Kokoro (350 MB)

```bash
cd ~/Documents/JARVIS && curl -fL --create-dirs --output-dir models/kokoro --remote-name-all https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
```

**3. What tells your voice from others:** WeSpeaker (27 MB)

```bash
cd ~/Documents/JARVIS && curl -fL --create-dirs --output-dir models/voiceid -O https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM/resolve/main/voxceleb_resnet34_LM.onnx
```

**4. Your microphone.** Open [start.sh](start.sh) and delete the line that begins with `amixer -c 1`: it sets the volume of one certain microphone. He also keeps the microphone at 46 percent; that is `mic_volume` in [voice/settings.yaml](voice/settings.yaml), and 0 leaves it alone.

**5. Start him**

```bash
cd ~/Documents/JARVIS && ./start.sh
```

**6. Start him at every login**, if you want that:

```bash
mkdir -p ~/.config/autostart && printf '[Desktop Entry]\nType=Application\nName=Jarvis\nExec=%s/Documents/JARVIS/start.sh\nTerminal=false\n' "$HOME" > ~/.config/autostart/jarvis.desktop
```

To stop that again, delete `~/.config/autostart/jarvis.desktop`.

## Step 3: let him build websites

Only needed if you want him to build or change websites. You need Node 24 and `pnpm`. A Node from nvm he finds by himself, the newest one.

**1. The coding agent**

```bash
cd ~/Documents/JARVIS/workshop/pi && pnpm install --ignore-scripts
```

**2. The packages of a website.** He never downloads any while he builds, so they must be on your PC first. This fetches them once, in a temporary folder:

```bash
T=$(mktemp -d) && cp -r ~/Documents/JARVIS/workshop/start/next ~/Documents/JARVIS/workshop/start/nest "$T" && (cd "$T/next" && pnpm add --ignore-scripts recharts@^3.11.3 @tanstack/react-table@^9.3.8 @fullcalendar/react@^7.2.0 temporal-polyfill@^1.0.7 @daypicker/react@^10.0.3 embla-carousel-react@^8.6.0) && (cd "$T/nest" && pnpm install --ignore-scripts)
```

**3. Photos**, if you want more than ten searches a day: make a free account at Pixabay, open pixabay.com/api/docs and paste your key into `state/pixabay.key` (Pexels: `state/pexels.key`).

## Make him yours

The settings in this repo are those of the person who made him. Change these before you use him every day:

| What | Where |
|---|---|
| your apps and sites | `apps:` and `sites:` in [body/settings.yaml](body/settings.yaml), and the same names in [brain/settings.yaml](brain/settings.yaml) |
| your Spotify playlists | `music:` in the same two files |
| the size of your screen, or he clicks in the wrong place | `screen:` in [body/settings.yaml](body/settings.yaml) |
| your name on Chess.com | `chess:` in [body/settings.yaml](body/settings.yaml) |
| folders with a database he may start and stop | `docker:` in [body/settings.yaml](body/settings.yaml) |
| other words for a name | `other_names:` in [brain/settings.yaml](brain/settings.yaml) |

Your projects need no setting: every folder in `~/Documents` is one. He talks to you like a friend, not like a butler: [brain/manner.yaml](brain/manner.yaml) says how.

**For quick clicks** in Spotify and Chrome, let Jarvis open them, or start them with `--force-renderer-accessibility`. Without it he has to look at the screen, which takes about 12 seconds and not 2.

## Your first five minutes

1. Wait for a short "Ready." or "I'm up." (he doesn't always say the same).
2. Say **"Jarvis, open YouTube"**. A small circle glides in at the right of the screen: he hears you.
3. Go on without his name. He listens for 90 seconds after each answer: "play lofi", "volume 40".
4. Ask about your work: "open the shop project and start it" (shop = a folder in `~/Documents`), "what is this project for?".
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

| You want to | Do this |
|---|---|
| restart him, for example after a change | say "Jarvis, restart yourself", or the robot in the top bar > Restart Jarvis |
| have quiet for a while | say "go to sleep", or the robot > Sleep 30 minutes. Back with Wake up |
| give orders without saying "Jarvis" | say "focus mode". He then also tells you when a project that was running goes down. While music plays or you sing, say his name. "Stop focus mode" ends it |
| silence him while he speaks | say "Jarvis, stop" |

## What you can say

These are examples, not commands to learn by heart. Say it your own way.

**The computer**

| About | For example |
|---|---|
| Apps and windows | "open Spotify", "open a new VS Code window", "switch to Chrome", "minimize it", "go back to the last window", "close Discord" |
| Sites and tabs | "open YouTube", "search the weather in London", "go to the first tab", "close this tab" |
| Games | "open CS2", "how far are the downloads?" |
| The PC | "how hot is it?", "volume 40", "lock the screen" |
| Storage | "what takes the space?", "and in the games?", "what can I delete?" |
| Updates | "update the system"; "fully update the system" also takes what is held back, like a new kernel. He asks first, and you type your password in the box of the system |

**Your work**

| About | For example |
|---|---|
| Projects | "open the shop project", "run the shop project", "show it", "stop it", "install the packages" |
| What a project is | "what is this project for?", "what is the shop project made with?" |
| Phone app | "run the android project", "start the emulator", "stop the emulator" |
| Files | "open the header file", "what's wrong with this file?", "change the title to ...", "undo it" |
| Your endpoints (NestJS) | select a function in a controller and say "test this endpoint", or "get me all the orders", "try it without a name", "test it again" |
| Flaws in your code | "look for flaws in the shop project", "check the login code for flaws", then "show me the second one", "how do I fix it?" |
| Papers and folders | "what does my CV say?", "read the contract I downloaded", "what's in my downloads?" |
| Building | "make a website for a garage where people can book repairs", "just the front end, with mocked data", "add a prices page to the garage", "add a navbar", "make the side bar collapse", "add a contact form in a pop-up", "how far are you?", "stop building", "go on with the unfinished website", "delete the unfinished website" |
| Learning | "learn Docker networking", "learn the packages I use", "what did you learn about NestJS?", "stop learning". When you don't know what you are looking for: "I want to learn something new but I don't know what", "where do I start with electronics?" He names two or three ways, and "I don't know" lets him choose |

**When you don't know what you want**

Just say how it is. He picks one thing, tells you why, and a "yes" does it. "No, something else" gets you another one.

| You say | He recommends, for example |
|---|---|
| "I'm bored", "what should I play?", "CS or Stardew, I can't decide" | the game you haven't touched for a month |
| "put something calm on", "surprise me" | an artist you like, and plays it at once: you left only the choice to him |
| "what should I work on now?" | the project with the most unfinished files |
| "it doesn't work", "it's so slow today" | he looks first (the error in your terminal, what the computer is busy with), then says what he would do |

**When you have to find something out first**

Tell him what you are after, however unclear: "I'd like to keep bees but I know nothing about it". He says that he looks it up, searches the internet, and names whose pages he reads. Then he recommends one thing, tells you who says so and how sure that is, and asks the one thing only you can know. When he has to search, an answer takes about a minute, sometimes longer.

- Answer as you like: "both", "it depends", "no idea", a worry, a question back. For four minutes whatever you say counts as an answer, and for 15 minutes he can still come back to it. An order in between doesn't end it. While music plays, say his name first.
- What he finds counts only when the words really stand on the page. It can still be wrong or old, so check what costs you money. He keeps his notes for 45 days in `state/research`, with the address of each page.

**Free time and your day**

| About | For example |
|---|---|
| Music and videos | "play Tame Impala", "play my liked songs", "add this song to my gym playlist", "take it out of the playlist", "skip", "what's playing?", "play lofi on YouTube", "pause the video" |
| Clicking in YouTube, Spotify and Chess.com | "click the second video", "press subscribe", "scroll down", "full screen" |
| Chess.com | "start a chess game", "knight to f3", "e takes d5", "castle", "let's look at my last game" |
| Time | "timer for ten minutes", "stop both timers", "remind me at five to call Sara", "remind me on Friday at half past nine to pay the rent", "what day is the fifth of January?", "how many days until March?". He can remind you, but he can't do something else for you later: "shut down in one hour" he refuses |
| News and your day | "what's the news?", "tell me about the second one", "give me my briefing" |
| You | "remember that I ...", "what do you know about me?", "forget that", "I don't like purple in websites" |
| Your own short orders | "when I say movie time, set the volume to 40 and open Netflix", then only "movie time" |

A name of an artist needn't be heard perfectly: "Team Team Paula" plays Tame Impala, when Jarvis has heard a song of theirs on this computer before. He then plays one of those songs. An artist he has never heard here, he searches for.

All he can do stands in [brain/actions.yaml](brain/actions.yaml), one line each.

## Good to know

- **The internet.** The model runs only on your PC. When he has to find something out he searches by himself (DuckDuckGo; Mwmbl and Wikipedia when it doesn't answer) and opens up to six pages at a time. What goes out: a few search words, without your name, your mail address, the names of your projects, code or files; no account, no cookies. What it is about does stand in them, also a place you name, and a project that is called like an ordinary word. Wikidata is asked who is behind the sites he found. The sites do see your internet address, as with every visit. `search_web: false` in [brain/settings.yaml](brain/settings.yaml) turns it off.
- **When he asks.** What you order clearly he does at once. He asks "Should I ...?" when it can't be undone, wants to learn from the internet, goes into your project, or when he isn't sure what you said. A "yes" up to 40 seconds late still counts. You can also take a part ("only the first one") or ask for something else ("no, open Chrome").
- **Games and calls.** His microphone is closed and Qwen4 leaves the graphics card until you are done.
- **How fast**, measured on the PC he was made on. "Open" or "close" and a name takes about a second. Half of what he has to think about comes within 1.8 seconds. After five quiet minutes Qwen4 leaves the card, and the next question waits 8 to 15 seconds for it.
- **Heat.** Qwen4 pauses when the card reaches 75 degrees and goes on at 65.
- **Timers and reminders** survive a restart. What comes due during a game or a call he says afterwards, with the hour it was for.
- **Stopping a project.** "Stop the shop project" stops everything of it: website, phone app, database and emulator.
- **Clicks.** About 2 seconds in Spotify and YouTube, about 12 where he has to look at the screen. He never presses what costs money, signs in or out, deletes or is an advert. "Resign", "draw" and posting something he asks first.
- **Chess.** You name the move, he plays it. He never suggests one during a game. When "e4" sounds like "a4" he asks; "echo four" and "alpha four" are always clear.
- **Your files.** He reads text, PDF and Word in Documents, Downloads and on the Desktop when you ask. Files named password, key or token he leaves alone, and passwords inside others are hidden from the model. He never deletes a file; only the trash, after his question.

## Testing endpoints and finding flaws

**An endpoint.** Your back end must be running. Select its function in the controller (or in the service) and say "test this endpoint", or say what you want from it.

- **Ids he finds himself.** For `/orders/:id` he first asks your own back end for the orders and takes the one you named, or the first that fits. He never makes one up, unless you ask for a wrong one.
- **Your login comes from Bruno.** Save a request called "Login" in the Bruno collection with the name of the project. He sends it once and keeps the session in memory. The password goes only to your own back end: the model, the window and the log never get it. Bodies you saved there he uses too. Collections are looked for in `~/Documents/bruno` (`bruno:` in `body/settings.yaml`).
- **What changes something he asks first**, with what he will send. Before he deletes, he names the record. A mail address you didn't name or save becomes one at example.com.
- **"Test it again"** takes the last one with the same values, until he restarts. "Again, but without the name" works too. What changes something he asks about once more after ten minutes.
- **A small card** at the bottom right shows the result. Click it for the whole answer; change the body there and press "Send again".

**Flaws.** He reads the code part by part in the background, about 20 seconds a file, and looks at every finding a second time before he tells you. The same card lists them; a click on one opens its line. What didn't change is not read again. He finds many, not all, and can be wrong: in an app without a known flaw he still named three small ones. The red ones are worth your time first. Nothing is changed in your code. When you start a game he waits, and goes on afterwards.

**The card and its panel** never take your keyboard, and go away when you were not in them for 10 seconds (`panel_closes_after` in `body/settings.yaml`). Nothing is lost: say "show the results again", or choose "Show the last result" at the robot in the top bar. It is kept until Jarvis restarts. While the panel is open, his waves run along its bottom instead of in the circle.

## Building websites

This needs [step 3](#step-3-let-him-build-websites).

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

Where each photo is from stands in `public/pictures/credits.json` of the site.

The coding agent (Pi) works in a cage: it sees a copy of one project and nothing else. No internet, no home folder, no passwords.

## What he does by himself

- **Learns**, 30 to 60 minutes a day, after 20 quiet minutes. He sets himself jobs and types the code; what he gets wrong twice becomes a lesson, if he can do it afterwards. He reads the docs in `knowledge/docs.db`; for the internet he asks first. What he learned he tells when you ask for it, or for your briefing. What you ask him to learn comes first, a second subject waits for the first, and after "stop learning" he begins nothing by himself for the rest of the day.
- **Looks for new versions** once a week, of the packages your projects use. He learns what changed, and tells it when you ask what he learned. He never updates a project.
- **Learns your habits.** What you often ask helps him when he hears you badly. It fades after about ten days, so he follows you when you change.
- **Does it without thinking** the third time, when you said the same words twice.
- **Asks for the full update** once a day, when the computer is on between 5 and 11 in the morning. Nothing starts before your yes, and you type your password. The hour is `update_before` in `body/settings.yaml`; 0 turns it off.
- **Warns you** when the disk or the memory is nearly full, or when it gets too hot.

## When something is wrong

| What you see | What to do |
|---|---|
| He does the wrong thing | say "no, I meant ...". It is kept in `state/examples.yaml`, which you can change |
| He doesn't react | look at the robot in the top bar: a game, a call or sleep closes his microphone. Call him twice within half a minute: the second time he always comes |
| He hears you badly or ignores you | open `state/talk.txt`. "(not for me?)" = he wasn't sure it was his name; "(another voice?)" = he thinks it wasn't you; "(focus, left alone)" and "(focus, you sang)" = in focus mode it didn't sound like an order. Then say "learn my voice" again |
| "Something went wrong there. It's in my log." | `state/actions.log`, the last lines. If he crashed: `state/jarvis.log` |
| He says nothing sensible, or Qwen4 doesn't start | `journalctl --user -u jarvis-qwen4` says why: often a missing file or too little memory on the card |
| "a package isn't on this computer yet" | do part 2 of [step 3](#step-3-let-him-build-websites) |
| He is slow | the lines with TOOK in `state/actions.log` say where the time went |
| A website takes long | `state/jobs/<name>/trace.txt` holds every step |
| "Jarvis is running already." | only one can run. Restart him with the robot in the top bar |
| You need the graphics card | the command below |

```bash
cd ~/Documents/JARVIS && .venv/bin/python -m workshop.model stop
```

## Change something

After a change say "restart yourself". If the new code doesn't load, he keeps the old one running and tells you.

| You want | Change |
|---|---|
| another voice, speed, how long he listens, the circle off | [voice/settings.yaml](voice/settings.yaml) |
| how he talks: his character, how funny he is, and the short things he says ("One moment.", "Good night.") | [brain/manner.yaml](brain/manner.yaml) |
| a new app or site | `apps:` or `sites:` in [body/settings.yaml](body/settings.yaml), and its name in the same list in [brain/settings.yaml](brain/settings.yaml) |
| a new playlist | `music:` in the same two files |
| another word for a name ("code" = VS Code) | `other_names:` in [brain/settings.yaml](brain/settings.yaml) |
| what he does at once, without thinking ("skip", "open Spotify") | [brain/orders.yaml](brain/orders.yaml). Its first lines say how a line is read |
| he thinks too long, or too little | `sure_enough:` in [brain/settings.yaml](brain/settings.yaml) |
| how he finds something out: what he looks for, whom he believes, how he tells you | [workshop/skills/researching/SKILL.md](workshop/skills/researching/SKILL.md), one page. Keep its headings |
| he shall not search the internet | `search_web:` in [brain/settings.yaml](brain/settings.yaml) |
| a small game he may think beside | `beside_game:` in [workshop/settings.yaml](workshop/settings.yaml), its number in Steam. His microphone stays closed while you play |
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

On a new PC with the empty `docs.db`, some of its 257 tests fail: they look for pages in the docs.

Which test belongs to which change, and how well he understands (173 of 181 sentences of the person he was made for): [test/README.md](test/README.md). The rules for who changes the code, a person or an AI: [CLAUDE.md](CLAUDE.md).

## How the repo is built

One sentence goes this way:

```
your voice -> voice/listen.py -> jarvis.py -> brain/mind.py -> body/hands.py -> an action -> voice/speak.py -> his answer
              hears               the way      understands     does it         body/ or workshop/
```

| Folder or file | What is in it |
|---|---|
| `jarvis.py`, `start.sh` | the program, and what starts it again after a crash |
| `tray.py`, `popup.py`, `panel.py` | the robot in the top bar, the circle on the screen, the card and panel for endpoints and flaws |
| `voice/` | ears and voice |
| `brain/` | understanding: what he can do, his examples, the door to the model |
| `body/` | doing things on this PC, one subject per file |
| `workshop/` | building websites and learning: the cage, the judge, skills and the base of a new site |
| `test/` | the tests, with their own [README](test/README.md) |
| `backup.py` | the copy to a USB disk |
| `PLAN.md`, `REBUILD_PROMPT.md` | history: how he was planned |

Not in git, and only on your disk:

| Folder | What is in it |
|---|---|
| `models/` | his ears (Parakeet), his voice (Kokoro) and what tells voices apart (WeSpeaker). 2.7 GB |
| `knowledge/docs.db` | the docs he looks things up in; empty after a new installation |
| `state/` | all he knows about you, his logs and his jobs |
| `.venv/` | the Python packages |
| `~/Models/qwen4/` | Qwen4, 28 GB |

## Your files

He makes them while you use him. All of them are yours to read and change.

| File in `state/` | What stands in it |
|---|---|
| `about_you.md` | what you asked him to remember |
| `taste.md` | what you like in websites: read for every site |
| `routines.yaml` | your own short orders, one line each: `movie time: set the volume to 40, then open netflix` |
| `examples.yaml` | what you corrected |
| `my_voice.json` | your voice in 256 numbers, no recording. Delete it and he listens to everybody |
| `habits.json`, `known.json` | what you often ask, and what he does without thinking |
| `skills/`, `repairs.json` | what he learned, and the mistakes he made while building |
| `learn-plan.json`, `curious.json` | what he learns next, and what he had no answer to |
| `talk.txt`, `actions.log` | what was said, and what he did |
| `morning-update` | the day he last asked for the full update by himself |

Some of these appear only when they are first needed.

## Backup

What he learned about you exists only on your disk. Plug in a USB disk with 5 GB free and give its folder. The next time only what is new is copied.

```bash
cd ~/Documents/JARVIS && .venv/bin/python backup.py /media/$USER/YOUR-DISK
```

Your keys are not in it. To bring it back, copy the folder to `~/Documents/JARVIS` and do parts 1, 3, 4 and 5 of [step 1](#step-1-type-to-him) and part 1 of [step 3](#step-3-let-him-build-websites).
