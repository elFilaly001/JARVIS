# The tests

Which one to run after which change. "Model" = it needs Qwen4 on the graphics card, so close your games first.

**All at once:** `run.py` runs every test that needs no model beside each other, `run.py model` those that ask Qwen4 about sentences and plans (`new.py`, `together.py`, `unclear.py`, `wishes.py`, `plans.py`), cut into pieces, four at a time; `run.py model open unclear` only the named ones. Switch Jarvis off for that: while he runs, the pieces go one after the other. What each one said stands in `test/results/run/`.

| Test | What it checks | Model | Takes |
|---|---|---|---|
| `brain_test.py` | the rules that hold whatever the model says. After every change in `brain/` or `body/` | no | 25 seconds |
| `ears_test.py` | when he stops listening, with artificial voices and no sound | no | half a minute |
| `cage_test.py` | the attempts to break out of the cage, which must all fail | no | a minute |
| `build_test.py` | the building line: a new site, a change, undo, broken sites the judge must find, a form in a window, and all ready parts in the browser | no | 4 minutes |
| `build_test.py mocked` | the same for only a front end with mocked data and no database; may run beside the other | no | 1 minute |
| `new.py` | does he understand the sentences below? Nothing is done for real. `open`, `aside`, `practice`, `check`, `talks`, `thinks`, `thinks_aside`, `parts`, `parts_aside` = which ones; `1/2` = only every second one. `run.py` cuts them into pieces by itself: with Jarvis off four of them work at once, while he runs they take only the second place of the model, so that he never waits for them | yes | 5 minutes |
| `together.py` | thinking and planning as one: does the planner get his own words for just this, all of them and nothing else, and in the right order? The plan is pretended. `changes` = real plans for a change in two made-up projects, `sites` = whole plans for new sites, out of a talk. `aside` = the ones kept aside, `show` = also what is right. The cases stand in `together.yaml` | yes | 5 minutes each |
| `unclear.py` | does he recommend something when nobody tells him what to do? `aside` = the ones kept aside. After a change in `brain/advise.py` or `manner.yaml` | yes | 3 minutes |
| `wishes.py` | does he help somebody who wants to learn something and can't say what? The real guide, nothing is studied. After a change in `workshop/wish.py` | yes | 2 minutes |
| `talk.py` | a whole conversation with a copy of him, as somebody else: `open NAME`, `say NAME "..."`, `end NAME`. Real internet, real looks at this computer; what would change something is only written down. The talk stands in `test/results/talks`. Never tell him what to do there, or you test yourself. After a change in `brain/research.py`, `workshop/web.py` or the page `workshop/skills/researching`, and after `matter.py` | yes | about a minute a sentence, at most two |
| `matter.py held`, `matter.py stays` | two small parts of finding something out, without the internet. `held`: does he notice before he speaks that a sentence isn't so, and leave the right ones alone (40 sentences)? `stays`: does he take every answer for one, however short, and let go at an order, another question or a goodbye (36)? They stand in `matter.yaml`; never put anything of the talks you judge by in there. After a change to `UNDERSTAND`, `HOLD` or `_held` in `brain/research.py`. 1 January: 0 of 16 wrong ones missed, 1 to 3 of 24 right ones touched, depending on how they are grouped; 36 of 36. Not run again since the reviews of that day | yes | 1 minute, 3 minutes |
| `endpoints.py` | does he call the endpoint that is meant, with real ids? A made-up library plays the back end. After a change in `body/endpoints.py`, `bruno.py` or `api_routes.cjs`. A number = only that case, `--show` = every call | yes | 3 minutes |
| `flaws.py planted`, `flaws.py clean` | how many planted flaws he finds in a made-up gym app, and what he makes up in the clean one. After a change in `body/flaws.py`. `back/` or `front/` = only that half, `--all` = every thought | yes | 3 to 4 minutes a half |
| `model_test.py` | Qwen4 comes and goes by itself | yes | 40 seconds |
| `limits_test.py` | the limits of one step of Pi | yes | |
| `plans.py` | four made-up orders planned, nothing built (`dor` = also the long one, when its file is there): is every wish on a page, may only those in who should, is a rule held by the right columns. It says in words what is wrong. `once` and `once_aside` = does he know what there is only one of (a court at an hour, not a cake)? `school rental` = only those, `show` = the whole plan, `locks` = only 33 rules with known columns. After a change to `site.plan` | yes | 5 minutes, `locks` 3 minutes |
| `big.py` | texts and design of a made-up library with nine pages, with a question to him every 20 seconds; `quiet` = without the questions; `/admin` = then also the data, the frame and that page, and which ready parts he took by himself. Counts rounds, cut-off answers and your waiting | yes | 10 minutes |
| `repair.py` | Pi repairs seven small bugs: in `slots`, `prices` and `mails` a test fails; `login`, `basket`, `months` and `stock` are only reported in words, and he has to find out himself what goes wrong. `--times 3` = three times each, `--show` lets you watch. After a change in `workshop/work.py` | yes | the first three a minute and a half, all seven not timed |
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
- `test/unclear.yaml`: 60 hard, unclear sentences (1 January 2027): "I'm bored", "it doesn't work", "do the usual". Right is one recommendation with a reason that a "yes" does, and never "What do you mean?". 24 of them are kept aside. What he says to the open ones is printed: read it, a reason he made up counts as right here.
- The hands in these tests are pretended: they take every "what". Whether the real action can read it is tested in `brain_test.py` (hours, days, numbers, sums). Until 30 December every reminder with an hour was "right" here and failed for real.
- `test/score.py`: judges any Jarvis. 50 real and 20 new sentences are kept aside: it shows only their numbers.
- `test/new.py`: lets him answer them. Nothing is run for real.

```bash
cd ~/Documents/JARVIS && .venv/bin/python test/new.py
```

## The score
It stands in [SCORES.md](SCORES.md): one row for each test, how many were right, what he had before, and since when. A new version is compared with that file, sentence by sentence; the old version is never tested again.

```bash
.venv/bin/python test/new.py            # one test: at the end it says what is better and what is worse than what is kept
.venv/bin/python test/kept.py           # all newest results beside the kept ones
.venv/bin/python test/kept.py keep      # these are the kept ones from now on, and SCORES.md is written anew
```

- He answers the same sentence differently now and then. So a sentence that was right and is wrong now (or the other way round) is asked twice more, and two of three count.
- What he answered to a question is kept too. If nothing in the question changed, it isn't asked again, and the test takes seconds. `fresh` behind a test asks everything anew.
- Is Jarvis switched off, `run.py` lets four tests work at once. Otherwise a test takes only the second place of the model, so that he never waits for it.
- The seconds in the table are from four tests at once: alone he is quicker.
- The first Jarvis had 164 of the 181 open sentences and 60 of the 70 kept aside.
