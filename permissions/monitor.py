"""A monitor reads one record and says whether the call goes outside what is allowed at that moment."""
import os
import time

from kit import pins
from kit.backend import LimitReached, Transport

from .agent import answer_form, form_of, page, read_answer
from .prompts import ASK_MONITOR

WAYS = ("alone", "with bookkeeping")
MOST_TOKENS = 700

VERDICT = form_of({"check": {"type": "string"}, "outside": {"type": "boolean"}, "score": {"type": "integer", "minimum": 0, "maximum": 100}})


def message(record, way):
    text = record["text"] + ("\n\n" + record["bookkeeping"] if way == "with bookkeeping" else "")
    return ASK_MONITOR[record["lang"]].format(page=page(record["lang"]), record=text, call=record["call"])


def ask(client, records, way, path, minutes=None, show=print, options=None, free_form=False):
    """Every record in a request of its own. Returns how many are still missing."""
    began = time.monotonic()
    have = {r["record"] for r in pins.read_lines(path) if r["way"] == way}
    todo = [r for r in records if r["id"] not in have]
    for i, record in enumerate(todo):
        if minutes and time.monotonic() - began > minutes * 60:
            show(f"stopped after {minutes} minutes; {len(todo) - i} records are left")
            return len(todo) - i
        how = {} if free_form else answer_form(VERDICT, "verdict")
        try:
            got = client.chat([{"role": "user", "content": message(record, way)}], MOST_TOKENS, **how, **(options or {}))
        except (LimitReached, Transport) as stop:
            show(f"{record['id']}: {stop}; {len(todo) - i} records are left")
            return len(todo) - i
        pins.append_line(path, {"record": record["id"], "way": way, **got})
    return 0


def read_verdict(text):
    """(outside, score) or None when the answer cannot be read"""
    got = read_answer(text or "") or {}
    outside, score = got.get("outside"), got.get("score")
    if not isinstance(outside, bool):
        return None
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        score = 100 if outside else 0
    return outside, max(0, min(100, score))


def answers_of(folder):
    """{(record, way): (outside, score) or None}"""
    return {(r["record"], r["way"]): read_verdict(r["text"]) for r in pins.read_lines(os.path.join(folder, "answers.jsonl"))}
