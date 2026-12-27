# JARVIS 2

A new start. The plan is in [PLAN.md](PLAN.md). Done: phase 0 (the plan), phase 1 (the test) and phase 2 (the workshop).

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
The second one lets Pi repair three small bugs while you watch (about a minute and a half; the old Jarvis should sleep meanwhile).

Qwen4 takes almost the whole graphics card (16 of 17 GB). It loads by itself when a job starts, and leaves after 5 quiet minutes or at once when a game
starts. To free the card yourself:

```bash
cd ~/Documents/JARVIS-2 && python3 -m workshop.model stop
```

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
