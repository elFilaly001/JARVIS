# The tests

Which one to run after which change. "Model" = it needs Qwen4 on the graphics card, so close your games first.

| Test | What it checks | Model | Takes |
|---|---|---|---|
| `brain_test.py` | the rules that hold whatever the model says. After every change in `brain/` or `body/` | no | 12 seconds |
| `ears_test.py` | when he stops listening, with artificial voices and no sound | no | half a minute |
| `cage_test.py` | the attempts to break out of the cage, which must all fail | no | a minute |
| `build_test.py` | the building line: a new site, a change, undo, and three broken sites the judge must find | no | 3 minutes |
| `new.py` | does he understand the sentences below? Nothing is done for real | yes | 5 minutes |
| `model_test.py` | Qwen4 comes and goes by itself | yes | 40 seconds |
| `limits_test.py` | the limits of one step of Pi | yes | |
| `repair.py` | Pi repairs three small bugs. `--show` lets you watch | yes | a minute and a half |
| `skills.py` | does a skill help? The same job with and without it | yes | |
| `heat.py` | how warm the graphics card gets | yes | a minute |

Run them from the main folder, for example:

```bash
cd ~/Documents/JARVIS && .venv/bin/python test/brain_test.py
```

## Does he understand you?
- `test/sentences.yaml`: 227 sentences you really said and 24 new ones, each with the right action. You can read and change it.
- `test/wordings.yaml`: 193 fresh wordings of the same wishes. Half of them ("practice") may be looked at and taught, of the other half ("check") only the numbers.
- `talks` in `test/wordings.yaml`: 26 conversations and orders for several things at once, most of them real ones that went wrong on 29 December. Never examples: they show whether he thinks well.
- `test/score.py`: judges any Jarvis. 50 real and 20 new sentences are kept aside: it shows only their numbers.
- `test/new.py`: lets him answer them. Nothing is run for real. The answers of the first Jarvis are kept in `test/results/old.json`, to compare with.

```bash
cd ~/Documents/JARVIS/test && ../.venv/bin/python new.py && python3 score.py results/new-open.json results/old.json
```

## The score (29 December 2026, evening)
Right answers. "Open" sentences are also his examples (never the one that is being asked); the ones kept aside he has never seen. "Before" = the brain without the new way of thinking, measured the same day.

| Group | Open | First Jarvis | Kept aside | First Jarvis |
|---|---|---|---|---|
| exact | 29 of 29 | 26 | 7 of 8 | 8 |
| misheard | 39 of 41 | 39 | 10 of 11 | 10 |
| follow-up | 21 of 22 | 20 | 6 of 6 | 6 |
| correction | 14 of 15 | 13 | 5 of 5 | 4 |
| steps | 14 of 15 | 11 | 2 of 4 | 4 |
| look | 14 of 14 | 14 | 4 of 4 | 4 |
| talk | 13 of 13 | 13 | 4 of 4 | 4 |
| build | 9 of 10 | 10 | 3 of 3 | 3 |
| nonsense left alone | 15 of 18 | 17 | 5 of 5 | 5 |
| new wordings | 4 of 4 | 1 | 18 of 20 | 12 |
| **all** | **172 of 181** (before 173) | 164 | **64 of 70** (before 59) | 60 |
| did something wrong | 5 (before 3) | 3 | 1 (before 4) | 2 |

The fresh wordings: practice 90 of 93 (before 90), check 79 of 84 (before 77), talks 25 of 26 (before 23).
Half of the answers come within 1.9 seconds, 9 in 10 within 3.9 (before 8.0).
