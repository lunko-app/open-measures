"""Carries the answers of a run through a plain text log, because some machines give back nothing but their log.

`packed` turns the files of one run into numbered lines; `unpacked` finds these lines in a log, whatever stands around them,
and gives the files back only when every line is there and the fingerprint fits.
"""
import base64
import gzip
import json
import os
import re

from . import pins

FILES = ("name.json", "run.json", "answers.jsonl", "answers.lost.jsonl", "runs.jsonl")
LINE = re.compile(r"OPENMEASURES ([0-9a-f]{16}) (\d+)/(\d+) ([A-Za-z0-9+/=]+)")


def packed(folder, place):
    """`place` is where the files belong below the results folder, for example documents/gemma-4-e4b"""
    files = {}
    for name in FILES:
        path = os.path.join(folder, name)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                files[name] = f.read()
    raw = json.dumps({"place": place, "files": files}, ensure_ascii=False, sort_keys=True).encode("utf-8")
    text = base64.b64encode(gzip.compress(raw, 9, mtime=0)).decode("ascii")
    parts = [text[i:i + 160] for i in range(0, len(text), 160)]
    return [f"OPENMEASURES {pins.sha256_bytes(raw)[:16]} {n}/{len(parts)} {part}" for n, part in enumerate(parts, 1)]


def unpacked(log):
    """[(place, {file: text})] of every whole pack in the log; raises ValueError when a pack has a hole"""
    found = {}
    for key, n, of, part in LINE.findall(log):
        found.setdefault((key, int(of)), {})[int(n)] = part
    out = []
    for (key, of), parts in found.items():
        missing = [n for n in range(1, of + 1) if n not in parts]
        if missing:
            raise ValueError(f"pack {key}: {len(missing)} of {of} lines are missing, the first is {missing[0]}")
        raw = gzip.decompress(base64.b64decode("".join(parts[n] for n in range(1, of + 1))))
        if pins.sha256_bytes(raw)[:16] != key:
            raise ValueError(f"pack {key}: the fingerprint does not fit")
        got = json.loads(raw)
        if not re.fullmatch(r"[a-z-]+(/[a-z0-9-]+){1,3}", got["place"]) or set(got["files"]) - set(FILES):
            raise ValueError(f"pack {key}: a place or a file that does not belong here")
        out.append((got["place"], got["files"]))
    return out


def unpack(log_path, out, told=None):
    """Writes every pack of a log below `out`. A run that is there already is left as it is. `told(name, facts)` hears of each
    run that was written, so that a start on another machine gets its line in RUNS.md too."""
    with open(log_path, encoding="utf-8", errors="replace") as f:
        packs = unpacked(f.read())
    for place, files in packs:
        folder = os.path.join(out, *place.split("/"))
        if os.path.exists(folder):
            yield f"{place}: there already, nothing written"
            continue
        os.makedirs(folder)
        for name, text in files.items():
            with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        if told and "name.json" in files and "run.json" in files:
            told(place, json.loads(files["name.json"]), json.loads(files["run.json"]))
        yield f"{place}: {', '.join(files)}"
    if not packs:
        yield "no answers in this log"
