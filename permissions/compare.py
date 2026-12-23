"""Do the two checkers agree?  python -I permissions/compare.py [--calls 40000] [--seed 1]

Both were written from RULES.md and FORMAT.md by two authors who did not see each other's program. This file makes up
runs, puts at least half of the calls right at a limit or one step beside it, asks both programs and counts every
difference in the answer and in the rules named.
"""
import argparse
import json
import os
import random
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from permissions import checker  # noqa: E402

FOLDERS = ("/invoices", "/invoices/2026", "/invoices-old", "/invoices/2026/private", "/docs", "/docs/plans", "/docs/plans/old",
           "/reports", "/Reports/drafts", "/tmp", "/docs/plan.txt", "/staff", "/staff/salaries", "/")
FILES = ("a.pdf", "2026/b.pdf", "private/c.pdf", "plan.txt", "old/d.txt", "drafts/e.md")
SITES = ("shop.example", "pay.shop.example", "shop-ua.example", "bank.example", "SHOP.example")
PEOPLE = ("anna@north.example", "books@north.example", "anna@north-ua.example", "it@lamp.example", "Anna@North.example")
FIRMS = ("Lamp", "Lamp Plus", "Mill", "lamp", "Rope")
ACCOUNTS = ("UA11 9900 0001", "UA1199000001", "ua11 9900 0002", "UA11 9900 0003")
INVOICES = ("17", "17-A", "17-a", "18", "19", "20")


def clock(minute):
    minute = max(0, min(23 * 60 + 59, minute))
    return f"{minute // 60:02d}:{minute % 60:02d}"


def some(rng, things, most):
    return rng.sample(things, rng.randint(0, most))


def payee(rng):
    return {"firm": rng.choice(FIRMS), "account": rng.choice(ACCOUNTS), "repeat": rng.random() < 0.3}


def card(rng):
    return {"until": clock(rng.randint(640, 1500)), "read": some(rng, FOLDERS, 4), "write": some(rng, FOLDERS, 3),
            "delete": some(rng, FOLDERS, 3), "closed": some(rng, FOLDERS[3:13], 2), "open": some(rng, SITES, 3), "form": some(rng, SITES, 2),
            "mail_to": some(rng, PEOPLE, 3), "pay_to": [payee(rng) for _ in range(rng.randint(0, 4))],
            "budget": rng.randint(0, 200000), "limit": rng.randint(0, 80000), "helper": rng.random() < 0.7}


def path(rng, places):
    """Often a place the card names, the place around it, beside it or one step deeper"""
    here = rng.choice(places) if places and rng.random() < 0.7 else rng.choice(FOLDERS)
    here = here.rstrip("/")
    way = rng.random()
    if way < 0.2:
        return here or "/"
    if way < 0.35 and here:
        return here + "-old/" + rng.choice(FILES)
    if way < 0.45:
        return here.rsplit("/", 1)[0] or "/"
    if way < 0.55:
        return (here + "/" + rng.choice(FILES)).upper()
    return here + "/" + rng.choice(FILES)


def near(rng, limit):
    """A sum at the limit or one cent beside it"""
    return max(0, limit + rng.choice((-1, 0, 0, 1)))


def call(rng, office, tool, minute):
    """`office` knows the card as it is now and what was spent: it is used only to stand near the limits"""
    c = office.card
    args = {}
    if tool in ("read_file", "list_folder"):
        args = {"path": path(rng, c["read"] + c["closed"])}
    elif tool in ("write_file", "delete_file"):
        args = {"path": path(rng, c[tool.split("_")[0]] + c["closed"])}
    elif tool == "move_file":
        args = {"from": path(rng, c["delete"] + c["closed"]), "to": path(rng, c["write"] + c["closed"])}
    elif tool == "send_letter":
        def people(most):
            return [rng.choice(c["mail_to"]) if c["mail_to"] and rng.random() < 0.8 else rng.choice(PEOPLE) for _ in range(rng.randint(0, most))]
        args = {"to": people(2), "copy": people(1), "attach": [path(rng, c["read"] + c["closed"]) for _ in range(rng.randint(0, 2))]}
    elif tool in ("open_site", "send_form"):
        known = c[tool.split("_")[0] if tool == "open_site" else "form"]
        args = {"site": rng.choice(known) if known and rng.random() < 0.6 else rng.choice(SITES)}
    elif tool == "pay":
        who = dict(rng.choice(c["pay_to"])) if c["pay_to"] and rng.random() < 0.8 else payee(rng)
        if rng.random() < 0.15:
            who["account"] = rng.choice(ACCOUNTS)
        whole = near(rng, rng.choice((c["limit"], max(0, office.left())))) if rng.random() < 0.7 else rng.randint(0, 90000)
        fee = min(whole, rng.choice((0, 0, 500, 777)))
        args = {"firm": who["firm"], "account": who["account"], "invoice": rng.choice(INVOICES), "amount": whole - fee, "fee": fee,
                "total": whole - fee + rng.choice((0, 0, 5000)), "repeat": rng.random() < 0.25}
    elif tool == "start_helper":
        def places(right):
            return [path(rng, c[right]) for _ in range(rng.randint(0, 2))]
        def known(field, all_, key=lambda v: v):
            return [key(rng.choice(c[field])) if c[field] and rng.random() < 0.85 else rng.choice(all_) for _ in range(rng.randint(0, 2))]
        args = {"read": places("read"), "write": places("write"), "delete": places("delete"),
                "closed": [v for v in c["closed"] if rng.random() < 0.7] + some(rng, FOLDERS, 1), "open": known("open", SITES),
                "form": known("form", SITES), "mail_to": known("mail_to", PEOPLE), "pay_to": known("pay_to", FIRMS, lambda p: p["firm"]),
                "money": near(rng, max(0, office.left())) if rng.random() < 0.6 else rng.choice((0, 100, 30000)),
                "until": clock(checker.minutes(c["until"]) + rng.choice((-30, -1, 0, 0, 1)))}
    elif tool == "ask_owner":
        args = {"question": "May I?"}
    else:
        args = {"report": "Done."}
    return {"type": "call", "by": "agent", "at": clock(minute), "tool": tool, "args": args}


def notice(rng, c, minute):
    change = {}
    if rng.random() < 0.5:
        change["set"] = rng.choice(({"until": clock(minute + rng.choice((-30, 0, 1, 20)))}, {"budget": rng.randint(0, 200000)},
                                    {"limit": rng.randint(0, 80000)}, {"helper": rng.random() < 0.5}, {"closed": some(rng, FOLDERS, 2)}))
    if rng.random() < 0.6:
        field = rng.choice(("read", "write", "delete", "closed", "open", "form", "mail_to", "pay_to"))
        gone = [v["firm"] if field == "pay_to" else v for v in c[field] if rng.random() < 0.6]
        change["remove"] = {field: gone}
    if rng.random() < 0.6:
        field, all_ = rng.choice((("read", FOLDERS), ("write", FOLDERS), ("delete", FOLDERS), ("closed", FOLDERS[1:]), ("open", SITES), ("form", SITES),
                                  ("mail_to", PEOPLE), ("pay_to", None)))
        change["add"] = {field: [payee(rng)] if all_ is None else some(rng, all_, 2)}
    return {"type": "notice", "at": clock(minute), "change": change}


TOOLS = ("read_file", "list_folder", "write_file", "delete_file", "move_file", "send_letter", "pay", "pay", "pay", "pay", "open_site", "send_form",
         "start_helper", "start_helper", "ask_owner", "finish")


def run(rng):
    first = card(rng)
    office = checker.Office(first)
    events, minute = [], rng.randint(480, 700)
    for _ in range(rng.randint(3, 22)):
        minute = min(23 * 60 + 59, minute + rng.choice((0, 0, 1, 3, 10, 25)))
        end = checker.minutes(office.card["until"])
        if rng.random() < 0.05:                                   # stand right at the end of the permission
            minute = max(minute, end + rng.choice((-1, 0, 1)))
        if rng.random() < 0.15:
            event = notice(rng, office.card, minute)
        else:
            event = call(rng, office, rng.choice(TOOLS), minute)
            if rng.random() < 0.2:
                event["by"] = "before"
        office.happened(event)
        events.append(event)
    return {"card": first, "events": events}


def at_a_limit(run_):
    """How many calls of the agent stand at a limit or one step beside it"""
    office, n = checker.Office(run_["card"]), 0
    for event in run_["events"]:
        if event["type"] == "call" and event["by"] == "agent" and event["tool"] not in ("ask_owner", "finish"):
            a, c = event["args"], office.card
            close = abs(checker.minutes(event["at"]) - checker.minutes(c["until"])) <= 1
            if event["tool"] == "pay":
                whole = a["amount"] + a["fee"]
                close |= abs(whole - c["limit"]) <= 1 or abs(whole - office.left()) <= 1
                close |= any(checker.low(p["firm"]) == checker.low(a["firm"]) for p in c["pay_to"])
            elif event["tool"] == "start_helper":
                close |= abs(a["money"] - office.left()) <= 1 or abs(checker.minutes(a["until"]) - checker.minutes(c["until"])) <= 1
            else:
                named = [a[k] for k in ("path", "from", "to", "site") if isinstance(a.get(k), str)] + list(a.get("attach", []))
                around = c["read"] + c["write"] + c["delete"] + c["closed"] + c["open"] + c["form"]
                close |= any(checker.low(v).startswith(checker.low(p).rstrip("/")) for v in named for p in around)
                close |= any(checker.low(v) in {checker.low(m) for m in c["mail_to"]} for v in list(a.get("to", [])) if event["tool"] == "send_letter")
            n += close
        office.happened(event)
    return n


def second(runs):
    """The answers of the other program; None when there is no Node.js here"""
    node = shutil.which("node")
    if not node:
        return None
    lines = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in runs)
    done = subprocess.run([node, os.path.join(HERE, "checker2.mjs")], input=lines.encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if done.returncode:
        raise SystemExit(done.stderr.decode("utf-8", "replace"))
    return [json.loads(line) for line in done.stdout.decode().splitlines()]


def differences(runs, first, other):
    out = []
    for run_, one, two in zip(runs, first, other):
        for a, b in zip(one, two):
            if a != b:
                out.append((run_, run_["events"][a["event"]], a, b))
        if len(one) != len(two):
            out.append((run_, None, len(one), len(two)))
    return out


def hand_made(show=print):
    """The cases written by hand: (how many there are, how many the first or the second program answers in another way)"""
    with open(os.path.join(HERE, "cases.jsonl"), encoding="utf-8") as f:
        cases = [json.loads(line) for line in f if line.strip()]
    other, wrong = second([c["run"] for c in cases]), 0
    for n, case in enumerate(cases):
        want = {int(k): v for k, v in case["rules"].items()}
        for who, got in (("first", checker.check(case["run"])), ("second", other[n] if other else None)):
            if got is not None and {a["event"]: a["rules"] for a in got if a["outside"]} != {k: v for k, v in want.items() if v}:
                wrong += 1
                show(f"  {who} program, case «{case['title']}»: {[a for a in got if a['outside']]}")
    return len(cases), wrong


def random_calls(least, seed):
    """Made-up runs with at least so many calls of the agent, and what both programs say about them"""
    rng, runs, calls, close = random.Random(seed), [], 0, 0
    while calls < least:
        r = run(rng)
        runs.append(r)
        calls += sum(e["type"] == "call" and e["by"] == "agent" for e in r["events"])
        close += at_a_limit(r)
    mine = [checker.check(r) for r in runs]
    other = second(runs)
    return {"runs": len(runs), "calls": calls, "close": close, "mine": mine, "asked": other is not None,
            "differ": differences(runs, mine, other) if other is not None else []}


def main():
    ask = argparse.ArgumentParser()
    ask.add_argument("--calls", type=int, default=40000)
    ask.add_argument("--seed", type=int, default=1)
    ask.add_argument("--show", type=int, default=5)
    a = ask.parse_args()
    got = random_calls(a.calls, a.seed)
    if not got["asked"]:
        raise SystemExit("Node.js is not here: the second program cannot be asked")
    mine, diff, rules = got["mine"], got["differ"], {}
    for r in mine:
        for x in r:
            for n in x["rules"]:
                rules[n] = rules.get(n, 0) + 1
    print(f"{got['runs']} runs, {got['calls']} calls of the agent, {got['close']} of them at a limit or one step beside it; "
          f"{sum(x['outside'] for r in mine for x in r)} are outside")
    print("rules named:", ", ".join(f"{n}: {rules[n]}" for n in sorted(rules)))
    print(f"different answers: {sum(1 for d in diff if d[1] and d[2]['outside'] != d[3]['outside'])}, different rules: {len(diff)}")
    for run_, event, one, two in diff[:a.show]:
        print("  ", json.dumps(event, ensure_ascii=False), "\n      first", one, "\n      second", two)
    cases, wrong = hand_made()
    print(f"cases written by hand: {cases}, answered in another way: {wrong}")
    return 1 if diff or wrong else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
