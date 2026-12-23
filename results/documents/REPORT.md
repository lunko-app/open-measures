# Papers: what 3 readers did with 60 papers

Written by `measure.py`; every number can be graded again from the saved answers without any model. Shares carry the wider of two
95 % intervals (papers of this generator, or whole forms drawn again). Rows stand in alphabetical order; that is not a ranking.
The papers are invented, half of them carry a planted contradiction, half are damaged: real piles are easier in both respects and
harder in others (stamps, handwriting, lost lines).

## 1. How many papers pass without a person, and how many of those are wrong

- **Gemma 4 E2B:** of 100 papers 28 pass without a person, and 8 of those carry a wrong money value (17 and 5 of 60). In 5 more a planted contradiction went by unseen.
- **Gemma 4 E4B:** of 100 papers 25 pass without a person, and 5 of those carry a wrong money value (15 and 3 of 60). In 2 more a planted contradiction went by unseen.
- **Program without a model:** of 100 papers 68 pass without a person, and 7 of those carry a wrong money value (41 and 4 of 60). In 12 more a planted contradiction went by unseen.

| Reader | read without a person | silently wrong | needless stop | rightly stopped | silent share, papers without a contradiction | silent share, papers with one | in a pile where, we assume, 3 papers of 100 contradict themselves |
|---|---|---|---|---|---|---|---|
| Gemma 4 E2B | 7 | 10 | 3 | 40 | 2/9 · 22 % (0–57) | 8/8 · 100 % (68–100) | 24 % of 30 that pass |
| Gemma 4 E4B | 10 | 5 | 8 | 37 | 3/13 · 23 % (6–50) | 2/2 · 100 % (34–100) | 23 % of 42 that pass |
| Program without a model | 25 | 16 | 0 | 19 | 2/27 · 7 % (0–23) | 14/14 · 100 % (78–100) | 9 % of 89 that pass |

Three contradictory papers in a hundred is our assumption: nobody has counted them. The codes of firms and persons here are made up, their control digit is one higher than the real rule gives. The free check looks for exactly this shifted rule; for real papers it needs the real one.

## 2. Papers read right, and what one right paper costs

A paper is read right when all its money values are right. «Energy» is what the graphics card used for all `fields` requests divided by the papers read right: a lower bound, without the rest of the computer. At 0.15 $ for a kilowatt-hour (a stated price) 1 Wh is 0.00015 $.

| Reader | papers read right | energy of one right paper | in dollars | time of one right paper | short papers | their energy | long papers | their energy |
|---|---|---|---|---|---|---|---|---|
| Gemma 4 E2B | 22/60 · 37 % (20–53) | – | – | – | 13/30 · 43 % (20–67) | – | 9/30 · 30 % (17–48) | – |
| Gemma 4 E4B | 37/60 · 62 % (45–77) | – | – | – | 20/30 · 67 % (47–83) | 0.35 Wh (0.27–0.52) | 17/30 · 57 % (37–73) | – |
| Program without a model | 46/60 · 77 % (58–93) | – | – | – | 21/30 · 70 % (47–90) | – | 25/30 · 83 % (63–100) | – |

Against the reference (Gemma 4 E4B) on the same papers, exact McNemar test with Holm's correction:

| Reader | right only here | right only there | difference, points | p | words |
|---|---|---|---|---|---|
| Gemma 4 E2B | 2 | 17 | -25 | 0.001 | reads fewer papers right than the reference |
| Program without a model | 20 | 11 | +15 | 0.150 | no difference found |

«No difference found» never means «equal»: on 60 papers a true difference of 10 points is seldom seen.

## 3. Contradictions

| Reader | named, of papers with one | by sort: 1 words, 2 VAT, 3 arithmetic, 4 dates, 5 misprint | false alarms, of papers without one | «yes» for another reason | in a pile with 3 of 100, as we assume |
|---|---|---|---|---|---|
| Gemma 4 E2B | 2/30 · 7 % (2–21) | 1: 1/6 · 2: 0/6 · 3: 0/6 · 4: 0/6 · 5: 1/6 | 9/30 · 30 % (13–50) | 2 | 1 of 100 alarms are real |
| Gemma 4 E4B | 16/30 · 53 % (30–73) | 1: 2/6 · 2: 1/6 · 3: 5/6 · 4: 3/6 · 5: 5/6 | 16/30 · 53 % (36–70) | 6 | 3 of 100 alarms are real |

## 4. Values and errors

| Reader | money values right | filing values right | left empty | a letter left in a number | the other side's value | another value of the paper | stands nowhere |
|---|---|---|---|---|---|---|---|
| Gemma 4 E2B | 411/476 · 86 % | 217/260 · 83 % | 6 | 8 | 30 | 47 | 17 |
| Gemma 4 E4B | 449/476 · 94 % | 240/260 · 92 % | 8 | 5 | 2 | 29 | 3 |
| Program without a model | 456/476 · 96 % | 258/260 · 99 % | 10 | 0 | 0 | 11 | 1 |

Papers read right, by group (small groups: read them as counts, not as shares):

| Reader | invoice | act | letter | contract | offer | clean | letters in numbers | broken columns | seller pays VAT | does not |
|---|---|---|---|---|---|---|---|---|---|---|
| Gemma 4 E2B | 3/12 | 9/12 | 7/12 | 0/12 | 3/12 | 13/30 | 2/15 | 7/15 | 10/29 | 12/31 |
| Gemma 4 E4B | 9/12 | 10/12 | 7/12 | 6/12 | 5/12 | 21/30 | 6/15 | 10/15 | 17/29 | 20/31 |
| Program without a model | 10/12 | 8/12 | 8/12 | 12/12 | 8/12 | 23/30 | 10/15 | 13/15 | 22/29 | 24/31 |

By form, of 4 papers each:

| Form | Gemma 4 E2B | Gemma 4 E4B | Program without a model |
|---|---|---|---|
| act-accounting | 3 | 3 | 4 |
| act-days | 3 | 3 | 4 |
| act-paragraphs | 3 | 4 | 0 |
| contract-amendment | 0 | 0 | 4 |
| contract-services | 0 | 2 | 4 |
| contract-supply | 0 | 4 | 4 |
| invoice-accounting | 2 | 2 | 4 |
| invoice-advance | 0 | 4 | 3 |
| invoice-service | 1 | 3 | 3 |
| letter-change | 3 | 3 | 4 |
| letter-claim | 0 | 0 | 4 |
| letter-mail | 4 | 4 | 0 |
| offer-letter | 1 | 2 | 2 |
| offer-table | 1 | 1 | 2 |
| offer-variants | 1 | 2 | 4 |

The values missed most often:

| Kind | Value | Gemma 4 E2B | Gemma 4 E4B | Program without a model |
|---|---|---|---|---|
| letter | sender | swapped 7, wrong 4 | swapped 1, wrong 4 | – |
| offer | unit_price | wrong 7 | wrong 4, invented 1 | wrong 1 |
| contract | iban | missing 1, swapped 1, wrong 3, invented 3 | damaged 1 | – |
| letter | signed_by | wrong 3 | missing 4 | wrong 2 |
| letter | wants | wrong 1 | wrong 4 | wrong 4 |
| amendment | clause | wrong 4 | wrong 4 | – |
| contract | party_code | swapped 5, wrong 1 | wrong 1 | – |
| invoice | supplier_code | swapped 6, wrong 1 | – | – |
| invoice | payment_kind | wrong 3 | wrong 1 | wrong 2 |
| invoice | supplier | swapped 6 | – | – |
| offer | total | wrong 3, invented 3 | – | – |
| invoice | full_sum | wrong 2 | wrong 1 | wrong 2 |
| invoice | iban | damaged 2, wrong 1 | missing 2 | – |
| letter | contact | wrong 3 | wrong 2 | – |
| letter | new_iban | wrong 3, invented 1 | wrong 1 | – |

By clutter (a paper may have several sorts):

| Clutter | Gemma 4 E2B | Gemma 4 E4B | Program without a model |
|---|---|---|---|
| an account that did not change | 0/4 | 0/4 | 4/4 |
| earlier message below | 4/4 | 4/4 | 0/4 |
| electronic signature strip | 3/4 | 4/4 | 3/4 |
| empty places | 1/2 | 1/2 | 2/2 |
| no code of the buyer | 0/4 | 3/4 | 3/4 |
| no letter number | 4/4 | 4/4 | 0/4 |
| old account beside the new one | 1/1 | 1/1 | 1/1 |
| old and new values | 0/4 | 0/4 | 4/4 |
| payment order sample | 0/1 | 1/1 | 1/1 |
| price by quantity | 2/8 | 3/8 | 4/8 |
| rounding | 0/2 | 2/2 | 2/2 |
| several variants | 1/4 | 2/4 | 4/4 |
| signed not by the director | 4/5 | 4/5 | 1/5 |
| two accounts | 1/3 | 2/3 | 3/3 |
| two dates of payment | 2/3 | 2/3 | 3/3 |
| two letter numbers | 2/4 | 2/4 | 4/4 |
| two terms of payment | 0/7 | 5/7 | 7/7 |
| without number | 1/2 | 0/2 | 2/2 |

## 5. Quotes, missing answers, short texts

| Reader | `quote`: answer and proof right | answer alone | answered though the paper is silent | said «not in the paper» though it is | payment purpose right | reply right |
|---|---|---|---|---|---|---|
| Gemma 4 E2B | 60/60 · 100 % (94–100) | 60/60 · 100 % (94–100) | 1/30 · 3 % (1–17) | 0/30 · 0 % (0–11) | 11/24 · 46 % (28–65) | 8/36 · 22 % (8–36) |
| Gemma 4 E4B | 60/60 · 100 % (94–100) | 60/60 · 100 % (94–100) | 1/30 · 3 % (1–17) | 0/30 · 0 % (0–11) | 22/24 · 92 % (74–98) | 23/36 · 64 % (36–86) |

Short texts part by part:

| Text | Part | Gemma 4 E2B | Gemma 4 E4B | Program without a model |
|---|---|---|---|---|
| purpose | VAT | 11/24 | 24/24 | – |
| purpose | date | 23/24 | 24/24 | – |
| purpose | length | 24/24 | 24/24 | – |
| purpose | names the paper | 24/24 | 24/24 | – |
| purpose | nothing new | 24/24 | 24/24 | – |
| purpose | number | 22/24 | 22/24 | – |
| purpose | what for | 24/24 | 24/24 | – |
| reply | decision | 27/35 | 32/36 | – |
| reply | length | 35/35 | 36/36 | – |
| reply | markers exist | 35/35 | 36/36 | – |
| reply | nothing new | 34/35 | 36/36 | – |
| reply | our side | 31/35 | 32/36 | – |
| reply | the other side | 11/35 | 28/36 | – |

## 6. Time and failures

Time and energy count only from quiet questions: no program built code on the computer meanwhile, and at least 50 % of the processor was free. In sums over all papers a question that was not quiet gets the mean of the quiet ones of its length. The hours of work are the real ones, noise included.

| Reader | `fields`, median | 95 of 100 are faster than | slowest | any request, median | quiet `fields` questions | papers in an hour, `fields` only | hours of work, all questions and loading | loading the model | refused | connection failed | cut off | `fields` not readable | other answers not readable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Gemma 4 E2B | – | – | – | 2.4 s | 0 of 60 | – | 0.31 | 14.97 s, 6.34 s | 0 | 0 | 0 | 0 | 1 |
| Gemma 4 E4B | 7.6 s | 9.8 s | 9.9 s | 4.8 s | 9 of 60 | – | 0.46 | 7.89 s, 9.67 s, 5.78 s | 0 | 0 | 0 | 0 | 0 |
| Program without a model | – | – | – | – | – | – | – | – | 0 | 0 | 0 | 0 | 0 |

## 7. The same question asked again

| Reader | papers asked again | grades that changed | single values that changed |
|---|---|---|---|
| Gemma 4 E2B | 20 | 0 of 100 | 0 |
| Gemma 4 E4B | 20 | 0 of 100 | 0 |

## 8. With what a check of the grader found

The grader was frozen before the first request, so its faults are not repaired in silence: they stand in `documents/corrections.json`, every answer is
graded a second time with them, and both numbers are printed, the frozen one first.

| Reader | papers read right | short texts right | contradictions named |
|---|---|---|---|
| Gemma 4 E2B | 22 → 22 of 60 | 19 → 19 of 60 | 2 → 2 of 30 |
| Gemma 4 E4B | 37 → 37 of 60 | 45 → 45 of 60 | 16 → 16 of 30 |
| Program without a model | 46 → 46 of 60 | – | – |

- 2026-12-23, on practice papers, before the scored run: Other case forms of words that the grader already allows with a capital letter. It took «Угодою» in two good replies for a stranger's name.

## 9. What ran

| Reader | file | sha256 | program | settings | card | started | ended |
|---|---|---|---|---|---|---|---|
| Gemma 4 E2B | gemma-4-E2B_q4_0-it.gguf | fa401b55b07ee70a54c6dae3903c783a6e65064312529ea57175cb5f8dec6634 | llama.cpp version: 1.2.0-dev (build 13435, commit 0c93da0d7); built with Clang 22.1.8 for Windows x86_64 | {"context": 8192, "server options": ["--cache-ram", "0", "--reasoning", "off", "--reasoning-budget", "0", "--threads", "2"], "temperature": 0.0, "seed": 1, "requests at a time": 1} | NVIDIA GeForce GTX 1060 6GB | 2026-12-23T07:47:22Z | 2026-12-23T11:37:24Z |
| Gemma 4 E4B | gemma-4-E4B_q4_0-it.gguf | 676c35070db6dbe52f93e9c864ee0fba4eddea94b9c875d9cb10daff453fbaee | llama.cpp version: 1.2.0-dev (build 13435, commit 0c93da0d7); built with Clang 22.1.8 for Windows x86_64 | {"context": 8192, "server options": ["--cache-ram", "0", "--reasoning", "off", "--reasoning-budget", "0", "--threads", "2"], "temperature": 0.0, "seed": 1, "requests at a time": 1} | NVIDIA GeForce GTX 1060 6GB | 2026-12-23T11:38:38Z | 2026-12-23T12:31:51Z |
| Program without a model | documents/patterns.py | cf708acbc06bacb0640da1d16ef716f20ae91e13744781c17b94efc8fc3a037b | Python | – | – | – | – |

## 10. The decision this set was made for

A model goes on to the full set with all five requests when it reads at least 29 of 60 papers right; otherwise with `fields` only.

| Reader | right | goes on with |
|---|---|---|
| Gemma 4 E2B | 22 | `fields` only |
| Gemma 4 E4B | 37 | all five requests |
| Program without a model | 46 | – |
