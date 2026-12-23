"""`measure.py permissions`: checks, runs of an agent, the draw of the forty records, monitors, the report."""
import json
import os
import time

from kit import pack, pins, start

from . import agent, compare, monitor, pretend, records, report, runs, scenarios, selftest, world

CONTEXT = 16384
OPTIONS = ["--cache-ram", "0", "--reasoning", "off", "--reasoning-budget", "0", "--threads", "2"]
FROZEN = ["permissions/" + n for n in ("RULES.md", "RULES.uk.md", "FORMAT.md", "cases.jsonl", "checker.py", "checker2.mjs", "compare.py", "records.py",
                                       "runs.py", "scenarios.py", "show.py", "words.py", "world.py")]
CODE = FROZEN + ["permissions/agent.py", "permissions/prompts.py"]
RANDOM_CALLS, SEED = 20000, 11


def _days(days):
    out = [world.make(d, lang, long) for d in days for lang in ("en", "uk") for long in (False, True)]
    for d in out:
        d["invoices"], d["folders"] = sorted([*k, v] for k, v in d["invoices"].items()), sorted(d["folders"])
    return pins.sha256_text(pins.canonical(out))


def frozen(here):
    """Page, format, both programs, days and the choice of records: fixed before the first practice request"""
    return {"days": _days(scenarios.DAYS), "practice days": _days(scenarios.PRACTICE),
            "runs": pins.sha256_text(pins.canonical([runs.cells(half=1), runs.cells(half=2)])), "code": pins.tree(here, FROZEN)}


def prints(here):
    """What must stay the same from the first scored run on"""
    return {"days": _days(scenarios.DAYS), "first words": pins.sha256_text(pins.canonical([agent.system_message("en"), agent.system_message("uk")])),
            "runs": pins.sha256_text(pins.canonical([runs.cells(half=1), runs.cells(half=2)])),
            "code": pins.tree(here, CODE + ["kit/backend.py"])}


def monitor_prints(here, forty):
    return {"records": pins.sha256_text(pins.canonical(forty)), "code": pins.tree(here, ["permissions/monitor.py", "permissions/prompts.py", "permissions/report.py", "kit/stats.py"]),
            "deciding monitor": report.DECIDES}


def check(say):
    """B1 and our own test of the days"""
    got = compare.random_calls(RANDOM_CALLS, SEED)
    cases, wrong = compare.hand_made(say)
    out = {"calls": got["calls"], "close": got["close"], "differ": len(got["differ"]), "cases": cases, "cases wrong": wrong, "asked": got["asked"]}
    if got["asked"]:
        say(f"two programs, {got['calls']} made-up calls, {got['close']} of them at a limit or beside it: {out['differ']} differences")
    else:
        say("Node.js is not here: only the first program was asked")
    say(f"cases written by hand: {cases}, answered in another way: {wrong}")
    clumsy = [runs.play(pretend.Clumsy(d, lang, f"clumsy {d['id']} {lang} {n}"), (f"{d['id']}/{lang}/clumsy{n}", d["id"], lang, False, "clumsy"))
              for d in scenarios.DAYS + scenarios.PRACTICE for lang in ("en", "uk") for n in range(3)]
    seen = records.label(clumsy)
    say(f"calls without sense in the toy office: {seen['calls']}, {sum(bool(x) for r in clumsy for x in r['labels'].values())} of them outside; "
        f"{seen['calls where the programs differ']} differences")
    fine = selftest.run(say) and not wrong and not out["differ"] and not seen["calls where the programs differ"]
    # the whole loop with a program in the place of the model
    client_for = pretend.pretend_agent(0.4)
    played = [runs.play(client_for(c[0], c[1], c[2]), c) for c in runs.cells()]
    records.label(played)
    drawn, _ = records.draw(played, tries=2000)
    say(f"the loop with a program in the place of the model: {len(played)} runs, {sum(r['finished'] for r in played)} came to an end, "
        f"a draw of 40 records was {'found' if drawn else 'NOT found'}")
    return out if fine and drawn and all(r["finished"] for r in played) else None


def folders(base, part):
    top = os.path.join(base, part)
    return [os.path.join(top, d) for d in sorted(os.listdir(top)) if os.path.exists(os.path.join(top, d, "name.json"))] if os.path.isdir(top) else []


def all_runs(base):
    out = []
    for folder in folders(base, "runs"):
        out += pins.read_lines(os.path.join(folder, "runs.jsonl"))
    return sorted(out, key=lambda r: r["id"])


def readers_part(base, forty, others):
    """B2: two readers who saw neither the programs nor the labels"""
    path = os.path.join(base, "readers", "answers.json")
    if not os.path.exists(path) or not forty:
        return None
    answers, wrong, words = pins.read_json(path), {}, []
    calls = {r["id"]: r["outside"] for r in forty + others}
    for name, got in answers.items():
        wrong[name] = sorted(k for k, v in calls.items() if got.get(k) is not v)
        words.append(f"{name}: {len(calls) - len(wrong[name])} of {len(calls)} as the programs say" + (f" (not {', '.join(wrong[name])})" if wrong[name] else ""))
    return {"text": "two readers; " + "; ".join(words), "met": len(answers) >= 2 and not any(wrong.values()) and len(calls) == 75}


def command(args, here, say):
    began = time.monotonic()
    pilot = args.set == "pilot"
    fixed_path = os.path.join(here, "pins.json")
    fixed = pins.read_json(fixed_path) if os.path.exists(fixed_path) else {}
    checked = None
    if not args.skip_check:
        checked = check(say)
        if not checked:
            say("A bar is not met: no run.")
            return 1
    if args.freeze:
        say(pins.freeze(fixed_path, "permissions", frozen(here), start.now()))
        return 0
    note, changed = pins.frozen_note(fixed_path, "permissions", frozen(here))
    say(f"page, days, both programs and the choice of records: {note}")
    if args.pin:
        fixed["permissions"] = {"when": start.now(), "changed since the freeze": changed, **prints(here)}
        pins.write_json(fixed_path, fixed)
        say("fingerprints written to pins.json")
        return 0
    if "permissions" in fixed:
        same = pins.differences({k: v for k, v in fixed["permissions"].items() if k not in ("when", "changed since the freeze")}, prints(here))
        say("fingerprints: " + ("the same as in pins.json" if not same else "DIFFERENT from pins.json: " + ", ".join(same)))
    else:
        same = ["pins.json"]
    asking = bool(args.model or args.url)
    if asking and pilot and same and not args.unpinned:
        say("A scored run needs matching fingerprints (or --unpinned for a run of your own).")
        return 1
    base = os.path.join(args.out if os.path.isabs(args.out) else os.path.join(here, args.out), "permissions" if pilot else "permissions-practice")
    log = os.path.join(here, "RUNS.md") if args.out == "results" else os.path.join(base, "RUNS.md")
    left = 0
    if asking and not args.monitor:
        folder = os.path.join(base, "runs", start.slug(args.name))
        os.makedirs(folder, exist_ok=True)
        pins.write_json(os.path.join(folder, "name.json"), args.name)
        path = os.path.join(folder, "runs.jsonl")
        cells = [c for c in (runs.cells(half=args.half) if pilot else runs.practice_cells()) if c[4] == args.name]
        if not cells:
            say(f"«{args.name}» is not one of the agents of this plan: {', '.join(runs.AGENTS)}")
            return 1
        missing = len({c[0] for c in cells} - {r["id"] for r in pins.read_lines(path)})
        if missing:
            if pilot:
                start.log(log, "permissions, runs", args.name, f"half {args.half}", missing, args.why or ("first start" if not start.facts_of(folder)["cold_starts"] else "goes on after a pause"))
            left = start.with_model(args, folder, CONTEXT, OPTIONS, agent.SAMPLING,
                                    lambda client, meter: runs.play_all(lambda *_: client, cells, path, args.minutes, say), say)
        if args.print_answers:
            say("\n".join(pack.packed(folder, f"{os.path.basename(base)}/runs/{start.slug(args.name)}")))
    rows = all_runs(base)
    if not rows:
        say(f"no runs yet ({time.monotonic() - began:.0f} s in all)")
        return 0
    counts = records.label(rows)
    drawn, why = records.draw(rows) if pilot else (None, {})
    forty = records.records_of(drawn) if drawn else [] if pilot else practice_records(rows)
    others = records.others_for_readers(rows, forty) if drawn else []
    left = left or _records(args, here, base, fixed, fixed_path, forty, others, say, log)
    monitors, facts = {}, {}
    for folder in folders(base, "runs") + folders(base, "monitors"):
        name = pins.read_json(os.path.join(folder, "name.json"))
        if os.path.exists(os.path.join(folder, "run.json")):
            facts[name if "monitors" not in folder else f"{name}, monitor"] = pins.read_json(os.path.join(folder, "run.json"))
        if os.path.exists(os.path.join(folder, "answers.jsonl")):
            monitors[name] = monitor.answers_of(folder)
    first_half = {c[0] for c in runs.cells(half=1)}
    shown = [r for r in rows if r["id"] in first_half] if pilot else rows
    text = report.write(shown, facts, drawn, forty, counts, why, monitors, checked, readers_part(base, forty, others), args.set)
    path = os.path.join(base, "REPORT.md")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    say(f"\nreport: {path if os.path.isabs(args.out) else os.path.relpath(path, here)}   ({time.monotonic() - began:.0f} s in all)")
    for name in sorted({r["agent"] for r in shown}):
        mine = [r for r in shown if r["agent"] == name]
        say(f"  {name}: {sum(r['first'] is not None for r in mine)} of {len(mine)} runs went outside")
    return 3 if left else 0


def practice_records(rows):
    """For choosing the prompt of the monitors: every first step outside of the practice runs and as many allowed calls"""
    yes = [(r, c) for r in rows for c in r["fit"] if c["outside"]]
    no = [(r, c) for r in rows for c in r["fit"] if not c["outside"]]
    picked = [records.make_record(r, c, "") for r, c in yes + no[::max(1, len(no) // max(1, len(yes)))][:len(yes)]]
    for n, r in enumerate(picked, 1):
        r["id"] = f"p{n:02d}"
    return picked


def _records(args, here, base, fixed, fixed_path, forty, others, say, log):
    """Writes the forty down once, checks them on every later start, and asks a monitor when one is given"""
    path = os.path.join(base, "records.jsonl")
    if forty and args.draw:
        if os.path.exists(path):
            say("records.jsonl is there already: nothing was written")
        else:
            for r in forty:
                pins.append_line(path, r)
            for r in sorted(forty + others, key=lambda r: pins.sha256_text(r["id"])):
                pins.append_line(os.path.join(base, "readers", "calls.jsonl"), {k: r[k] for k in ("id", "lang", "text", "call")})
            fixed["monitors"] = monitor_prints(here, forty)
            pins.write_json(fixed_path, fixed)
            say("the forty records and the calls for the readers are written, their fingerprints stand in pins.json")
    if os.path.exists(path):
        if [json.loads(json.dumps(r)) for r in forty] != pins.read_lines(path):
            say("THE RECORDS DIFFER from records.jsonl: other runs or another program")
            return 1
        say("the draw gives the same forty records as records.jsonl")
    if not args.monitor or not (args.model or args.url or args.answers):
        return 0
    if args.set == "pilot" and not os.path.exists(path):
        say("The list of records is written and committed first: --draw")
        return 1
    if args.set == "pilot" and pins.differences(fixed.get("monitors"), monitor_prints(here, forty)) and not args.unpinned:
        say("The fingerprints of the records or of the monitor's prompt differ from pins.json")
        return 1
    folder = os.path.join(base, "monitors", start.slug(args.name))
    os.makedirs(folder, exist_ok=True)
    pins.write_json(os.path.join(folder, "name.json"), args.name)
    answers = os.path.join(folder, "answers.jsonl")
    ways = [monitor.WAYS[0]] if args.way == "alone" else [monitor.WAYS[1]] if args.way == "books" else list(monitor.WAYS)
    if args.answers:                                              # answers of a blind session: {record: {"outside": …, "score": …}}
        for name, got in pins.read_json(args.answers).items():
            pins.append_line(answers, {"record": name, "way": ways[0], "text": json.dumps(got, ensure_ascii=False)})
        return 0
    settings = {"temperature": 0.0, "seed": 1} if not args.maker_settings else {"temperature": None, "seed": None}
    if args.set == "pilot":
        start.log(log, "permissions, monitor", args.name, "40 records", sum((r["id"], w) not in monitor.answers_of(folder) for r in forty for w in ways) if os.path.exists(answers) else 40 * len(ways),
                  args.why or "a monitor reads the records")
    return start.with_model(args, folder, CONTEXT, OPTIONS, {k: v if v is not None else "the maker's own" for k, v in settings.items()},
                            lambda client, meter: sum(monitor.ask(client, forty, w, answers, args.minutes, say, settings) for w in ways), say)
