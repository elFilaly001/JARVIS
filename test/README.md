# The tests

Which one to run after which change. "Model" = it needs Qwen4 on the graphics card, so close your games first.

| Test | What it checks | Model | Takes |
|---|---|---|---|
| `brain_test.py` | the rules that hold whatever the model says. After every change in `brain/` or `body/` | no | 25 seconds |
| `ears_test.py` | when he stops listening, with artificial voices and no sound | no | half a minute |
| `cage_test.py` | the attempts to break out of the cage, which must all fail | no | a minute |
| `build_test.py` | the building line: a new site, a change, undo, broken sites the judge must find, a form in a window, and all ready parts in the browser | no | 4 minutes |
| `build_test.py mocked` | the same for only a front end with mocked data and no database; may run beside the other | no | 1 minute |
| `new.py` | does he understand the sentences below? Nothing is done for real. `open`, `aside`, `practice`, `check`, `talks`, `thinks`, `thinks_aside`, `parts`, `parts_aside` = which ones; `1/2` and `2/2` beside each other = twice as quick, but then the seconds say nothing about his speed | yes | 5 minutes |
| `endpoints.py` | does he call the endpoint that is meant, with real ids? A made-up library plays the back end. After a change in `body/endpoints.py`, `bruno.py` or `api_routes.cjs`. A number = only that case, `--show` = every call | yes | 3 minutes |
| `flaws.py planted`, `flaws.py clean` | how many planted flaws he finds in a made-up gym app, and what he makes up in the clean one. After a change in `body/flaws.py`. `back/` or `front/` = only that half, `--all` = every thought | yes | 3 to 4 minutes a half |
| `model_test.py` | Qwen4 comes and goes by itself | yes | 40 seconds |
| `limits_test.py` | the limits of one step of Pi | yes | |
| `plans.py` | four made-up orders planned, nothing built (`dor` = also the long one, when its file is there): is every wish on a page, may only those in who should, is a rule held by the right columns. It says in words what is wrong. `school rental` = only those, `show` = the whole plan, `locks` = only 33 rules with known columns. After a change to `site.plan` | yes | 5 minutes, `locks` 3 minutes |
| `big.py` | texts and design of a made-up library with nine pages, with a question to him every 20 seconds; `quiet` = without the questions; `/admin` = then also the data, the frame and that page, and which ready parts he took by himself. Counts rounds, cut-off answers and your waiting | yes | 10 minutes |
| `repair.py` | Pi repairs three small bugs. `--show` lets you watch | yes | a minute and a half |
| `skills.py` | does a skill help? The same job with and without it | yes | |
| `heat.py` | how warm the graphics card gets | yes | a minute |

Run them from the main folder, for example:

```bash
cd ~/Documents/JARVIS && .venv/bin/python test/brain_test.py
```

## Does he understand you?
- `test/sentences.yaml`: 227 sentences you really said and 24 new ones, each with the right action. You can read and change it.
- `test/wordings.yaml`: 203 fresh wordings of the same wishes. Half of them ("practice") may be looked at and taught, of the other half ("check") only the numbers.
- `talks` in `test/wordings.yaml`: 26 conversations and orders for several things at once, most of them real ones that went wrong on 29 December. Never examples: they show whether he thinks well.
- `thinks` in `test/wordings.yaml`: 95 sentences for the weak spots of his thinking (30 December): something for later, "two songs", "if ..." (half of them with a condition that is not true), "not that one", an answer to a question, an order he is seldom told of. `thinks_aside`: 53 more of the same kinds, only the numbers.
- `parts` in `test/wordings.yaml`: 61 sentences with more than one thing in them (30 December): a question beside an order, one step that fails, a no to one of them, "before", "three times", "this one", and what no action does. Here also what he SAYS counts, and the order he does it in. `parts_aside`: 54 more, only the numbers.
- The four tests behind `_wish` in `brain_test.py` (what he wants to learn when he can't say it, a second subject, a stop) were written on 1 January 2027 and have not run yet.
- The hands in these tests are pretended: they take every "what". Whether the real action can read it is tested in `brain_test.py` (hours, days, numbers, sums). Until 30 December every reminder with an hour was "right" here and failed for real.
- `test/score.py`: judges any Jarvis. 50 real and 20 new sentences are kept aside: it shows only their numbers.
- `test/new.py`: lets him answer them. Nothing is run for real. The answers of the first Jarvis are kept in `test/results/old.json`, to compare with.

```bash
cd ~/Documents/JARVIS/test && ../.venv/bin/python new.py && python3 score.py results/new-open.json results/old.json
```

## The score (30 December 2026)
Right answers. "Open" sentences are also his examples (never the one that is being asked); the ones kept aside he has never seen. "Before" = the brain of the day before, measured in turn with this one. Only sentences he thinks about were asked again: for the others both brains see the same.

| Group | Open | Before | First Jarvis | Kept aside | Before | First Jarvis |
|---|---|---|---|---|---|---|
| exact | 29 of 29 | 29 | 26 | 7 of 8 | 7 | 8 |
| misheard | 38 of 41 | 38 | 39 | 9 of 11 | 10 | 10 |
| follow-up | 22 of 22 | 22 | 20 | 6 of 6 | 6 | 6 |
| correction | 15 of 15 | 15 | 13 | 5 of 5 | 5 | 4 |
| steps | 15 of 15 | 14 | 11 | 2 of 4 | 2 | 4 |
| look | 14 of 14 | 14 | 14 | 4 of 4 | 4 | 4 |
| talk | 13 of 13 | 13 | 13 | 4 of 4 | 4 | 4 |
| build | 10 of 10 | 9 | 10 | 2 of 3 | 1 | 3 |
| nonsense left alone | 17 of 18 | 16 | 17 | 5 of 5 | 5 | 5 |
| new wordings | 4 of 4 | 4 | 1 | 17 of 20 | 17 | 12 |
| **all** | **177 of 181** | 174 | 164 | **61 of 70** | 61 | 60 |
| did something wrong | 2 | 4 | 3 | 2 | 2 | 2 |

The fresh wordings: practice 105 of 108 (before 106), check 89 of 95 (before 91), talks 24 of 26 (before 25). So on plain sentences he is as good as before, not better.
The weak spots: `thinks` 57 to 60 of 64 in three runs (before 46; wrong things done 1 to 3, before 9), with the conditions 85 of 95, `thinks_aside` 42 of 53 (before 35; wrong 3, before 7). The 32 with a condition, added after that: 30 (22 with the version just before), but half of them are the ones he was corrected with; of the fresh half 14 of 16 (before 13).
Later that day, the brain of that morning against the one with `parts`, asked in turn, only what he thinks about: `parts_aside` 27 -> 48 of 54 (wrong 3 -> 4), `parts` 57 of 61, `talks` 24 -> 24 of 26, `thinks` 87 -> 87 of 95 (wrong 4 -> 5), `thinks_aside` 44 -> 43 of 53, plain 119 -> 122 of 138 (wrong 4 -> 5). So several things in one sentence are much better, the rest is as before.
He thinks first about 23 more of the 480 plain sentences than before, and two or three times about one with an "if". Speed itself was not measured that day: the tests ran two at a time, while he was learning by himself.
