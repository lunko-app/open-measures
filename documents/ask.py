"""Asks one model the five requests about every paper and writes each answer down at once, so a run can go on later."""
import datetime
import os
import time

from kit import pins
from kit.backend import LimitReached, Transport

from . import papers, prompts


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def asked_again(sheets):
    """One paper from each of the 20 cells (kind × length × state), forms in turn"""
    out = []
    for k, kind in enumerate(papers.KINDS):
        forms = [f for f in papers.MODULES[kind].FORMS]
        for long in (False, True):
            for damaged in (False, True):
                form = forms[(k + long + damaged) % len(forms)]
                out += [p for p in sheets if p["kind"] == kind and p["form"] == form and p["long"] == long and (p["state"] != "clean") == damaged]
    return out


def plan_of(sheets, requests, again=True):
    """[(paper, request, second time?)] in the order of the run. The same paper is asked all its requests in a row, so a server
    that remembers the beginning of the last text reads the paper once; `fields` always comes first and pays for that reading."""
    jobs = [(p, r, False) for p in sheets for r in requests]
    if again:
        jobs += [(p, r, True) for p in asked_again(sheets) for r in requests]
    return jobs


def done_already(path):
    return {(a["paper"], a["request"], a["again"]) for a in pins.read_lines(path)}


def ask(client, sheets, requests, path, meter=None, minutes=None, again=True, options=None, show=print):
    """Goes on where the last run stopped. Returns how many answers are still missing."""
    began = time.monotonic()
    have = done_already(path)
    jobs = [j for j in plan_of(sheets, requests, again) if (j[0]["id"], j[1], j[2]) not in have]
    total = len(jobs)
    lost_in_a_row = 0
    for i, (paper, request, second) in enumerate(jobs):
        if minutes and request == requests[0] and time.monotonic() - began > minutes * 60:
            show(f"stopped after {minutes} minutes; {total - i} answers are left")
            return total - i
        text = prompts.message(paper, request, papers.fields_of(paper["kind"], paper["form"]))
        row = {"paper": paper["id"], "request": request, "again": second, "at": now(), "text": None, "error": None}
        start = time.monotonic()
        try:
            got = client.chat([{"role": "user", "content": text}], prompts.MAX_TOKENS[request], **(options or {}))
            row.update(got)
            if meter:
                time.sleep(0.05)
                row["energy"] = meter.between(start, start + got["seconds"])
                row["busy"] = meter.busy.between(start, start + got["seconds"])
        except LimitReached as stop:
            show(str(stop))
            return total - i
        except Transport as failure:
            # a server that answers «this does not fit» refused the paper; a lost connection is something else
            row["error"] = "refused" if "HTTP 4" in str(failure) else "transport"
            row["why"] = str(failure)
            row["seconds"] = round(time.monotonic() - start, 3)
        pins.append_line(path, row)
        lost_in_a_row = lost_in_a_row + 1 if row["error"] == "transport" else 0
        if lost_in_a_row == 3:
            show(f"three connections in a row failed ({row['why']}); stopped, {total - i - 1} answers are left")
            return total - i - 1
        if (i + 1) % 10 == 0 or i + 1 == total:
            show(f"  {i + 1}/{total}  {paper['id']}  {request}  {row.get('seconds')} s")
    return 0


def answers(path):
    """{(paper, request, again): row}; the last row wins"""
    return {(a["paper"], a["request"], a["again"]): a for a in pins.read_lines(path)}


def clean_transport_failures(path):
    """Rows whose connection failed are asked again on the next start; they stay in a file beside."""
    rows = pins.read_lines(path)
    lost = [r for r in rows if r["error"] == "transport"]
    if lost:
        for r in lost:
            pins.append_line(path.replace(".jsonl", ".lost.jsonl"), r)
        os.replace(path, path + ".old")
        for r in rows:
            if r["error"] != "transport":
                pins.append_line(path, r)
        os.remove(path + ".old")
    return len(lost)
