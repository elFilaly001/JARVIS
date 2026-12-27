# JARVIS 2: for agents

A voice assistant for one person on this PC. Built in phases (PLAN.md); stop after each phase and wait for a yes.
The whole order is in `~/Documents/JARVIS/REBUILD_PROMPT.md`. The old Jarvis in that folder is READ ONLY and keeps running.

## Rules that never bend
- No online model, no code sent anywhere. Ask before any download (name, source, size) and before a principle changes.
- Never read, print or log `.env*`, keys or passwords. No payments. No shell line made from what a model or a voice said.
- Git on this PC only, no remote. Commit your own files by name.
- "It works" is said only of what was run. Quality is a number, not an impression.
- Under 8,000 lines in all, one subject per file, settings in one file with a comment on each line.

## The workshop (`workshop/`)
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

## Skills (`workshop/skills/`)
- One screen each. Written by hand from the lessons of the old Jarvis (too mixed to copy) and checked against the docs on this PC.
- A skill stays only when `test/skills.py` shows that it helps. Its examples are never about the things in the test jobs.
- Pi may overlook a skill, so `Step(role=...)` calls it by its name.
- The checks must refuse the untouched project and accept the right answer (`--answers`) before anything is measured.

## Tests
`test/cage_test.py` after every change to the cage, `test/limits_test.py` after one to `pi.py` or `gate.py`, `test/model_test.py` after one to `model.py`, `test/repair.py` and `test/skills.py` for quality.
