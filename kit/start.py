"""Starts a model for one piece of a run, writes down what ran and when, and stops the model afterwards."""
import json
import os
import time

from . import pins
from .backend import Client, Limit, LocalServer, program_version
from .busy import Busy
from .energy import Meter


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def slug(name):
    return "".join(c.lower() if c.isalnum() else "-" for c in name).strip("-")


def log(path, measure, name, set_name, missing, why, when=None):
    """Every start on scored data, also the ones that were stopped. Written before the first request."""
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("# Every start on scored data\n\nAlso the stopped ones. Written by `measure.py` before the first request of each start.\n\n"
                    "| Time, UTC | Measure | Model | Set | Still to get | Why it was started |\n|---|---|---|---|---|---|\n")
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(f"| {when or now()} | {measure} | {name} | {set_name} | {missing} | {why} |\n")


def facts_of(folder):
    path = os.path.join(folder, "run.json")
    return pins.read_json(path) if os.path.exists(path) else {"started": now(), "cold_starts": []}


def with_model(args, folder, context, options, settings, work, say=print):
    """`work(client, meter)` asks the questions and returns how many are still missing. What ran goes to run.json."""
    os.makedirs(folder, exist_ok=True)
    path, facts, meter = os.path.join(folder, "run.json"), facts_of(folder), Meter()
    meter.busy = Busy(rented=getattr(args, "print_answers", False))
    try:
        if args.model:
            facts.update(file=os.path.basename(args.model), sha256=args.sha256, program="llama.cpp " + "; ".join(program_version(args.server)),
                         settings=json.dumps({"context": context, "server options": options, **settings, "requests at a time": 1}))
            meter.start()
            meter.busy.start()
            with LocalServer(args.server, args.model, context=context, port=args.port, options=options, log=os.path.join(folder, "server.log")) as server:
                facts["cold_starts"].append(server.cold_start)
                facts.update(command=server.shown_command(), card=meter.card or "–")
                pins.write_json(path, facts)
                say(f"{args.name}: the model was ready in {server.cold_start} s")
                left = work(server.client(timeout=900), meter)
        else:
            limit = Limit(args.max_usd, args.usd_in, args.usd_out, args.usd_hour) if args.max_usd else None
            client = Client(args.url, args.served_model, os.environ.get("OPEN_MEASURES_KEY"), args.allow_remote, limit, 600, json.loads(args.extra or "{}"))
            facts.update(file=args.served_model, sha256="–", program=args.url if not client.local else "this computer", settings=json.dumps(settings), card="–")
            left = work(client, None)
            if limit:
                facts["by the price list, $"] = round(facts.get("by the price list, $", 0) + limit.total(), 6)
    finally:
        meter.stop()
        meter.busy.stop()
    facts["ended"] = now() if not left else None
    pins.write_json(path, facts)
    return left
