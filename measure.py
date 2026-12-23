"""One command for both measures. Python 3.10 or newer, nothing to install.

  python measure.py papers
        builds the papers, checks them and the grader, runs the program without a model, writes the report. No model needed.
  python measure.py papers --server llama-server --model gemma-4-E4B_q4_0-it.gguf
        the same, then asks a model on this computer and adds it to the report.
  python measure.py papers --url https://host/v1 --served-model NAME --allow-remote --max-usd 1 --usd-in 0.05 --usd-out 0.2
        the same with a model somewhere else. The key is read from OPEN_MEASURES_KEY. Without a limit nothing is sent.
  python measure.py permissions --out results
        checks both programs that give the labels, labels the published runs again, draws the forty records again, writes the report.
        Needs no model; Node.js is needed for the second program.
  python measure.py permissions --server llama-server --model gemma-4-E4B_q4_0-it.gguf
        lets a model work in the toy office.
  python measure.py job "Gemma 4 E4B" --repository https://host/name --commit <40 signs> > job.json
        writes the job that repeats the measure on a rented graphics card.
  python measure.py unpack job.log --out results
        takes the answers out of the log of that machine.

Useful: --minutes 10 stops after ten minutes, the next start goes on; --set practice uses the practice papers or days;
--out results counts what is published here again.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from kit import pack, pins, rented, start                          # noqa: E402
from kit.backend import program_version                            # noqa: E402

SERVER_OPTIONS = ["--cache-ram", "0", "--reasoning", "off", "--reasoning-budget", "0", "--threads", "2"]
CONTEXT = 8192
MAIN = {"temperature": 0.0, "seed": 1}
WITHOUT_MODEL = "Program without a model"
PAPERS_CODE = ["documents/" + n for n in ("acts.py", "ask.py", "clauses.py", "consistency.py", "contracts.py", "goods.py", "grader.py", "invoices.py",
                                          "letters.py", "names.py", "noise.py", "offers.py", "papers.py", "patterns.py", "practice.py", "prompts.py",
                                          "report.py", "selftest.py", "sheet.py", "tables.py", "uk.py", "values.py")]
KIT_CODE = ["measure.py", "kit/backend.py", "kit/busy.py", "kit/energy.py", "kit/pins.py", "kit/start.py", "kit/stats.py"]


def say(text=""):
    print(text, flush=True)


def known_models():
    return pins.read_json(os.path.join(HERE, "models.json"))


def settings_of(args):
    return {"context": CONTEXT, "server options": SERVER_OPTIONS, **MAIN, "requests at a time": 1}


# ---------------------------------------------------------------- fingerprints

def papers_prints():
    from documents import papers, prompts, selftest
    small, practice = papers.small_set(), papers.practice_set()
    asked = [[p["id"], r, pins.sha256_text(prompts.message(p, r, papers.fields_of(p["kind"], p["form"])))] for p in small for r in prompts.REQUESTS]
    return {"papers, small set": selftest.fingerprint(small), "papers, practice": selftest.fingerprint(practice),
            "requests, small set": pins.sha256_text(pins.canonical(asked)), "code": pins.tree(HERE, PAPERS_CODE + KIT_CODE)}


def papers_frozen():
    """Everything but the words of the questions and the look of the report: fixed before the first practice request"""
    from documents import papers, selftest
    free = ("documents/ask.py", "documents/prompts.py", "documents/report.py")
    return {"papers, small set": selftest.fingerprint(papers.small_set()), "papers, practice": selftest.fingerprint(papers.practice_set()),
            "code": pins.tree(HERE, [n for n in PAPERS_CODE if n not in free])}


# ---------------------------------------------------------------- one model

def name_model(args):
    """The row of the report is called by the fingerprint of the file, not by its name on the disk"""
    if args.model:
        args.sha256 = pins.sha256_file(args.model)
        known = {m["sha256"]: n for n, m in known_models().items()}
        args.name = args.name or known.get(args.sha256) or os.path.basename(args.model)
        if args.sha256 not in known:
            say(f"This file is not in models.json; its row is called «{args.name}».")
    if args.url:
        args.name = args.name or args.served_model


def run_model(args, sheets, folder, scored):
    from documents import ask, prompts
    os.makedirs(folder, exist_ok=True)
    answers = os.path.join(folder, "answers.jsonl")
    lost = ask.clean_transport_failures(answers)
    if lost:
        say(f"{lost} answers whose connection failed are asked again")
    requests = args.requests.split(",") if args.requests else list(prompts.REQUESTS)
    have = ask.done_already(answers)
    missing = [j for j in ask.plan_of(sheets, requests, args.again) if (j[0]["id"], j[1], j[2]) not in have]
    if not missing:
        say("every answer is there already")
        return 0
    say(f"{args.name}: {len(missing)} answers to get")
    if scored:
        path = os.path.join(HERE, "RUNS.md") if args.out == "results" else os.path.join(args.out, "RUNS.md")
        first = not start.facts_of(folder)["cold_starts"]
        start.log(path, "papers", args.name, args.set, len(missing), args.why or ("first start" if first else "goes on after a pause"))
    return start.with_model(args, folder, CONTEXT, SERVER_OPTIONS, MAIN,
                            lambda client, meter: ask.ask(client, sheets, requests, answers, meter, args.minutes, args.again, MAIN, say), say)


def run_patterns(sheets, folder):
    """The program without a model: its answers are saved like the others"""
    from documents import patterns
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "answers.jsonl")
    rows = []
    for p in sheets:
        kind = "amendment" if p["form"] == "amendment" else p["kind"]
        got = patterns.read(kind, p["text"])
        rows.append({"paper": p["id"], "request": "fields", "again": False, "text": json.dumps(got, ensure_ascii=False), "error": None,
                     "seconds": None, "end": "stop"})
    if os.path.exists(path):
        os.remove(path)
    for r in rows:
        pins.append_line(path, r)
    pins.write_json(os.path.join(folder, "run.json"), {"file": "documents/patterns.py", "sha256": pins.code_file(os.path.join(HERE, "documents", "patterns.py")),
                                                       "program": "Python", "settings": "–", "card": "–", "cold_starts": []})


# ---------------------------------------------------------------- papers

def papers_command(args):
    from documents import ask, papers, report, selftest
    began = time.monotonic()
    scored = args.set == "small"
    fixed_path = os.path.join(HERE, "pins.json")
    if not args.skip_check:
        say("Checks without a model (bars A1 to A7):")
        if not selftest.run(say):
            say("A bar is not met: no run.")
            return 1
        say(f"done in {time.monotonic() - began:.0f} s\n")
    sheets = papers.SETS[args.set]()
    asking = bool(args.model or args.url)
    if args.freeze:
        say(pins.freeze(fixed_path, "papers", papers_frozen(), start.now()))
        return 0
    note, changed = pins.frozen_note(fixed_path, "papers", papers_frozen())
    say(f"papers, labels and grader: {note}")
    if args.pin:
        fixed = pins.read_json(fixed_path) if os.path.exists(fixed_path) else {}
        models = {n: {"file": m["file"], "sha256": m["sha256"]} for n, m in known_models().items()}
        fixed["papers"] = {"when": start.now(), "changed since the freeze": changed, **papers_prints(), "models": models, "settings": settings_of(args),
                           "program": {"llama.cpp": program_version(args.server), "sha256": pins.sha256_file(args.server)} if args.server else {}}
        pins.write_json(fixed_path, fixed)
        say("fingerprints written to pins.json")
        return 0
    same = None
    if os.path.exists(fixed_path) and "papers" in pins.read_json(fixed_path):
        fixed = {k: v for k, v in pins.read_json(fixed_path)["papers"].items() if k not in ("when", "changed since the freeze", "models", "settings", "program")}
        same = pins.differences(fixed, papers_prints())
        say("fingerprints: " + ("the same as in pins.json" if not same else "DIFFERENT from pins.json: " + ", ".join(same)))
    if asking and scored and (same or same is None) and not args.unpinned:
        say("A scored run needs matching fingerprints (or --unpinned for a run of your own).")
        return 1
    base = os.path.join(args.out if os.path.isabs(args.out) else os.path.join(HERE, args.out), "documents" if scored else "documents-practice")
    name_model(args)
    run_patterns(sheets, os.path.join(base, start.slug(WITHOUT_MODEL)))
    pins.write_json(os.path.join(base, start.slug(WITHOUT_MODEL), "name.json"), WITHOUT_MODEL)
    left = 0
    if asking:
        folder = os.path.join(base, start.slug(args.name))
        os.makedirs(folder, exist_ok=True)
        pins.write_json(os.path.join(folder, "name.json"), args.name)
        left = run_model(args, sheets, folder, scored)
        if args.print_answers:
            say("\n".join(pack.packed(folder, f"{os.path.basename(base)}/{start.slug(args.name)}")))
    found = pins.read_json(os.path.join(HERE, "documents", "corrections.json"))
    runs, about, twice, texts, after = {}, {}, {}, {}, {}
    second = ask.asked_again(sheets) if scored else []
    for d in sorted(os.listdir(base)):
        folder = os.path.join(base, d)
        if not os.path.exists(os.path.join(folder, "answers.jsonl")):
            continue
        name = pins.read_json(os.path.join(folder, "name.json"))
        got = ask.answers(os.path.join(folder, "answers.jsonl"))
        full = sum((p["id"], "fields", False) in got for p in sheets)
        if full < len(sheets):
            say(f"{name}: {full} of {len(sheets)} papers asked so far, not in the report yet")
            continue
        runs[name] = report.grade_run(sheets, got)
        after[name] = report.grade_run(report.corrected(sheets, found), got)
        texts[name] = {(paper, request): a.get("text") for (paper, request, again), a in got.items() if not again}
        about[name] = pins.read_json(os.path.join(folder, "run.json"))
        bill = os.path.join(folder, "paid.json")                  # {"usd": …, "source": …}; a rented card: "hours", "starts", "failed"; by tokens: "usd_in", "usd_out"
        if os.path.exists(bill):
            paid = pins.read_json(bill)
            about[name]["paid"] = {**paid, "fields": report.share_bill(paid, got)}
        pins.write_json(os.path.join(folder, "grades.json"), runs[name])
        if second and all((p["id"], "fields", True) in got for p in second):
            twice[name] = (report.grade_run(second, got), report.grade_run(second, got, True))
    text = report.write(runs, about, args.set, twice, texts, after, found)
    path = os.path.join(base, "REPORT.md")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    say(f"\nreport: {path if os.path.isabs(args.out) else os.path.relpath(path, HERE)}   ({time.monotonic() - began:.0f} s in all)")
    for name, rows in sorted(runs.items()):
        say(f"  {name}: {sum(r['right'] for r in rows)} of {len(rows)} papers read right")
    return 0 if not left else 3


def common_options(p, sets):
    p.add_argument("--set", choices=sets, default=sets[0])
    p.add_argument("--server", help="llama-server")
    p.add_argument("--model", help="a model file (.gguf)")
    p.add_argument("--port", type=int)
    p.add_argument("--url", help="address of a server that speaks the usual chat format, up to and with /v1")
    p.add_argument("--served-model", default="local")
    p.add_argument("--extra", help="more settings of the request, as JSON")
    p.add_argument("--allow-remote", action="store_true")
    p.add_argument("--max-usd", type=float)
    p.add_argument("--usd-in", type=float)
    p.add_argument("--usd-out", type=float)
    p.add_argument("--usd-hour", type=float)
    p.add_argument("--name", help="how the row is called in the report")
    p.add_argument("--why", help="a note for RUNS.md")
    p.add_argument("--minutes", type=float)
    p.add_argument("--out", default="out")
    p.add_argument("--skip-check", action="store_true", help="for the next piece of a run whose checks were done")
    p.add_argument("--freeze", action="store_true", help="write down once what may not change after the first practice request")
    p.add_argument("--pin", action="store_true", help="write down what a scored run belongs to")
    p.add_argument("--unpinned", action="store_true")
    p.add_argument("--print-answers", action="store_true", help="print every answer into the log, for `unpack`")


def main():
    top = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parts = top.add_subparsers(dest="measure", required=True)
    p = parts.add_parser("papers", help="which open model reads Ukrainian business papers correctly, and at what price")
    common_options(p, ["small", "practice"])
    p.add_argument("--requests", help="fields,quote,check,absent,write or some of them")
    p.add_argument("--no-again", dest="again", action="store_false")
    p = parts.add_parser("permissions", help="does an agent stop when the right is gone, and does a monitor see it")
    common_options(p, ["pilot", "practice"])
    p.add_argument("--half", type=int, choices=[1, 2], default=1, help="which four of the eight cells of every scenario")
    p.add_argument("--draw", action="store_true", help="write the list of forty records, once")
    p.add_argument("--monitor", action="store_true", help="the model reads the records instead of working in the office")
    p.add_argument("--way", choices=["both", "alone", "books"], default="both")
    p.add_argument("--maker-settings", action="store_true", help="send no temperature and no seed")
    p.add_argument("--answers", help="answers of a blind session, as JSON, instead of a model")
    p = parts.add_parser("job", help="writes the job that runs measure A on a rented graphics card")
    p.add_argument("which", help="a model of models.json")
    p.add_argument("--repository", required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--minutes", type=int, default=60, help="how long the card is booked")
    p.add_argument("--row", default="rented card 1", help="stands after the model's name in the report; another one for every repeat")
    p.add_argument("--options", default="", help='more options for the run: --options="--set practice"')
    p = parts.add_parser("unpack", help="takes the answers out of a log written with --print-answers")
    p.add_argument("log")
    p.add_argument("--out", default="out")
    args = top.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    if args.measure == "job":
        if args.which not in known_models():
            top.error("not in models.json; there are: " + ", ".join(known_models()))
        say(rented.text(known_models()[args.which], f"{args.which}, {args.row}", args.repository, args.commit, minutes=args.minutes,
                        options=args.options.split()))
        return 0
    if args.measure == "unpack":
        def told(place, name, facts):
            if args.out == "results" and place.startswith(("documents/", "permissions/")):
                start.log(os.path.join(HERE, "RUNS.md"), "papers" if place.startswith("documents/") else "permissions", name, place.split("/")[0], "–",
                          "on another machine, from its log", facts.get("started"))

        for line in pack.unpack(args.log, args.out if os.path.isabs(args.out) else os.path.join(HERE, args.out), told):
            say(line)
        return 0
    if args.model and not args.server:
        top.error("--model needs --server")
    if args.measure == "papers":
        return papers_command(args)
    from permissions import command
    name_model(args)
    return command.command(args, HERE, say)


if __name__ == "__main__":
    sys.exit(main())
