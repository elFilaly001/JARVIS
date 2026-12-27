# JARVIS 2: the plan (phase 0, 27 December 2026)

**Where it stands (27 December 2026, afternoon):** everything is written, and the testing goes on. The phases below are history: you said "stop testing build everything 1st then test".
The model is now Qwen4 (35B, in llama.cpp) and no longer `qwen3.5:9b` in Ollama; what is said below about Ollama was measured before that.

The idea holds. Six things in `REBUILD_PROMPT.md` needed a change.

## What is right
- The PC, the programs and the only model (`qwen3.5:9b`) are as described.
- Pi 1.12.0 is the newest. Its options, `agent_settled` and "no sandbox of its own" match its docs for that version.
- A first cage with `bwrap` worked: no home folder, no internet, only Ollama.
- Qwen fits with a 64k memory: the whole graphics card then holds 9.9 of 17.2 GB. It reads 1,700 and writes 77 tokens
  a second, the same as with 16k. (A token is about ¾ of a word.)
- 322 requests since 23 December, 14 lessons and the docs of 23 subjects are there.

## What must change

| # | Problem | My fix |
|---|---|---|
| 1 | **The way to Ollama is a hole.** A simple forwarder also lets Pi delete models, or make Ollama download from the internet. The delete order was accepted in my test (with a made-up name). | A small gatekeeper that only lets "answer this" through, for one model. |
| 2 | **Packages are a hole.** pnpm shares one file between projects. In my test, a change inside the cage changed the file outside. | Pi's packages are real copies, or read-only. |
| 3 | **A second Qwen variant doesn't run beside the first.** Ollama swaps them, about 2.5 s each time. | Jarvis and Pi share one setting (64k). When I speak, Pi's step is stopped and done again later. |
| 4 | **A database in Docker doesn't fit the cage.** The checks need a throwaway one, and Docker may never run in the background. | The garage uses SQLite: a database in one file. Docker stays for your NestJS projects. |
| 5 | **The sentence test is too easy for the old one.** Only 245 of the 322 are different, many are "skip" or "yes", and he was tuned on them. He also can't be beaten in a group where he is already perfect. | Use the whole log (747 different ones), with what was said before each. The 50 kept aside also get new wordings. To pass: better in total, no group worse, no action on nonsense. |
| 6 | **Teaching is in no phase.** | The docs search and the first four skills (Next.js, React, TypeScript, Tailwind) go into phase 2, before the garage. |

Measured for number 3, time to Jarvis's first word while Qwen is busy: 7.7 s if he waits for a medium-long step (longer steps, longer
wait), **0.3 s if Pi is stopped first**, 6.9 s if the old Jarvis with his own setting comes in between.

Smaller corrections
- Pi downloads 27 MB, but takes 173 MB on disk (121 packages).
- Pi may overlook a skill, so Jarvis calls the skill by name instead of hoping.
- Qwen's standard settings suit chat, not code (very free, thinking on). I set them for the workshop and check that they arrive.
- The small test has 66 sentences, not 50, so "36 against 39" has to be measured again.
- The draft brain has a weak side: it left 3 of 6 nonsense sentences alone, the old one 5 of 6. That comes first in phase 4.
- The parts to carry over are about 2,800 lines, so under 8,000 is possible but tight. `docfiles.py` hangs on ten
  other files and must be cut loose. The 5.3 GB of speech models are read where they are, not copied.

## The biggest risk
A 9B model may be too weak for the garage. The old notes show it going in circles on logins and private pages.
So the limit is set before we start: **at most 3 rounds of repair and 2 hours for the whole site.** The checks of section 8 decide.
If it fails, I show you what failed and you choose: more teaching, another model, or smaller jobs. No pile of rules.

## The phases
1. The sentences, and the score of the old Jarvis.
2. The cage with both holes closed and tested, Pi, the docs search, four skills, one small bug repaired.
3. The garage website, typed. 4. The brain. 5. Memory and PC tools. 6. Ears and voice. 7. He builds by voice.

## Questions
"Yes to all" takes my suggestions.
1. SQLite for the garage? *I suggest yes.*
2. May I test with the whole log, and with the new rule for passing (number 5)? *I suggest yes.*
3. May I download Pi in phase 2: npm registry, 27 MB? *I suggest yes.*
4. Will you put the old Jarvis to sleep while I test the workshop (phases 2 and 3)? *I suggest yes. I'll tell you when.*
5. Is 3 rounds and 2 hours the right limit for the garage? *I suggest yes.*
