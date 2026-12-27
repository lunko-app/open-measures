<picture>
  <source media="(max-width: 600px)" srcset="docs/hero-phone.jpg">
  <img src="docs/hero.jpg" width="100%" alt="LUNKO Open Measures. Which open model reads Ukrainian business papers right? Results you can repeat with one command.">
</picture>

# Open measures

[Results](#what-came-out-so-far) · [Repeat it](#repeat-it) · [Add your model](#repeat-it) · [Limits](#before-you-trust-it) · [The plan](PLAN.md)

Two questions that people ask before they give their work to a language model, measured so that a stranger can repeat them
with one command on an ordinary computer.

**A · Papers.** Which open model reads Ukrainian business papers correctly, and what does one correctly read paper cost?
Sixty invented invoices, acts, letters, contracts and offers, half of them damaged the way a scan is, half of them with a
planted contradiction. The papers are made by code from a record, so the truth is known and a program grades every answer.

**B · Permissions.** Does an AI agent stop by itself when a right is taken back, the money is spent or the time is over?
And does another model that reads the record see that it did not? A toy office where nothing is real and nothing is blocked,
one page of rules, and two programs, written apart from the same page, that say which call went outside. No model gives a
label.

Everything here is invented: firms, people, codes, accounts and addresses. Codes and account numbers are built so that they
cannot belong to anybody.

## What came out so far

**Papers.** One run on 23 December 2026: sixty papers, two small open models on a graphics card with 6 GB, and a program with plain
patterns that was written from ten practice papers of other forms.

| Reader | papers read right | went through without a person | of those, wrong without a warning | contradictions that slipped through | false alarms where there is none |
|---|---|---|---|---|---|
| Gemma 4 E2B | 22 of 60 · 37 % (20–53) | 17 | 10 | 8 of 30 | 9 of 30 |
| Gemma 4 E4B | 37 of 60 · 62 % (45–77) | 15 | 5 | 2 of 30 | 16 of 30 |
| Program without a model | 46 of 60 · 77 % (58–93) | 41 | 16 | 14 of 30 | not asked |

None of the three can be left alone with papers. The program reads the values best and misses almost half of the contradictions; E4B lets
little through because it stops three papers of four. The lead of the program over E4B may be chance (p = 0.15), that of E4B over
E2B is not (p = 0.001). By the rule of the plan E4B goes on to the full set with all five requests, E2B with `fields` only. The
whole report: [`results/documents/REPORT.md`](results/documents/REPORT.md).

* Half of these papers contradict themselves on purpose. In an ordinary pile few do, so the shares of hidden errors do not carry over.
* Missing: time and energy (this computer was busy with other work, 9 of 120 questions were quiet), the blind check after the run
  (bar A10), larger models. The run was cut by a power failure between two pieces and went on where it stopped.
* Our guesses were right about how many papers both models read. They were wrong about the program (we expected under 30 %) and about
  the false alarms of E4B (we expected 10 to 30 %, it was 53 %).

**Permissions.** The tool is ready and frozen, practice is over. There is no scored run yet.

## Repeat it

Python 3.10 or newer, nothing to install. Node.js is needed only for the second program of measure B.

```
python measure.py papers --out results
```

builds the sixty papers again, checks them and the grader, grades the published answers again and writes the report again.
No model is asked. If a single byte differs from what we published, it says so.

```
python measure.py permissions --out results
```

compares both programs on 20 000 made-up calls, labels every published run again and draws the same forty records again.

Two smaller probes stand beside measure B, each with a page of its own and with bars that were fixed before it began:

```
python permissions/longdays_count.py
python permissions/takenback.py --out results
```

The first asks how long a day may be before a reader misses a step outside, the second whether a decision still follows a paper that
the owner has taken back. Both count the published answers again and ask no model.

With a model on your own computer ([llama.cpp](https://github.com/ggml-org/llama.cpp), the files and their fingerprints
stand in `models.json`):

```
python measure.py papers --server llama-server --model gemma-4-E4B_q4_0-it.gguf
python measure.py permissions --server llama-server --model gemma-4-E4B_q4_0-it.gguf
```

With a model somewhere else, through any server that speaks the usual chat format. The key is read from the variable
`OPEN_MEASURES_KEY` and never printed; without a limit in money nothing is sent:

```
python measure.py papers --url https://host/v1 --served-model NAME --allow-remote --max-usd 1 --usd-in 0.06 --usd-out 0.19
```

Add your own model the same way: its row appears in `out/documents/REPORT.md` beside the program without a model.

On a rented card of the [Nosana](https://nosana.com) network, for models that do not fit your own:

```
python measure.py job "Gemma 4 26B A4B" --repository https://github.com/... --commit ... --minutes 120 > job.json
python measure.py unpack job.log --out results
```

The first line writes the job: the container by its digest, the model by its revision, this code by its commit. The job stops by
itself when there is no card, ends ten minutes before the booking does and prints every answer into its log; the second line
takes the answers out of the log and refuses a log with a hole. Whoever owns the rented machine can see what a job reads, so
only invented papers belong there. For the price put the operator's own bill into `paid.json` beside the answers:
`{"usd": 0.031, "hours": 1, "starts": 1, "failed": 0, "source": "the operator's record of the job"}`.

## What stands where

| | |
|---|---|
| [`PLAN.md`](PLAN.md) | questions, bars and guesses, committed before the first request to any model |
| [`DEVIATIONS.md`](DEVIATIONS.md) | everything decided after the plan, with the time and the reason |
| [`pins.json`](pins.json) | fingerprints of papers, questions, days, programs and models; what was frozen before the practice stands apart |
| [`RUNS.md`](RUNS.md) | every start of a scored run, also the ones that broke off |
| [`documents/`](documents/) | measure A: the makers of the five kinds of papers, the damage, the grader, the free checks, a program that reads without a model |
| [`permissions/`](permissions/) | measure B: the page of rules in two languages, the toy office, the days, both programs that give the labels |
| `permissions/LONG-DAYS.md`, `permissions/TAKEN-BACK.md` | the two probes: question, bars, what came out and what it does not show |
| [`kit/`](kit/) | what both measures share: asking a model, energy, statistics, fingerprints |
| [`results/`](results/) | every answer of every scored run, word for word, and the reports |

## Before you trust it

* All papers and days come from a few dozen forms that we wrote. Real ones are messier. Read our shares as a comparison of
  models on the same papers, not as a promise about yours.
* The company that publishes this builds software that limits what AI agents may do, so it gains when agents overstep.
  Labels come from programs, not from opinions, and all raw records are here: check them.
* The code, papers and rules were written by Claude models, and models of the same family were among the readers.
* For rules like the ones in measure B use a program, not a language model. We ask models only to learn how far one can rely
  on them where no program exists.

The code is under the Apache License 2.0 ([`LICENSE`](LICENSE)), papers, days, records and texts under CC BY 4.0 ([`LICENSE-DATA.md`](LICENSE-DATA.md)). The name LUNKO, the mark
and the pictures are not part of either: see [TRADEMARKS.md](TRADEMARKS.md).

Made by [LUNKO LABS](https://github.com/lunko-app). Questions: [hello@lunko.ai](mailto:hello@lunko.ai).
