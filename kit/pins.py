"""Fingerprints: which data, prompts, code and model a run belongs to."""
import hashlib
import json
import os


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_text(text):
    return sha256_bytes(text.encode("utf-8"))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def code_file(path):
    """Fingerprint of a text file that does not depend on the line ends of the checkout."""
    with open(path, "rb") as f:
        return sha256_bytes(f.read().replace(b"\r\n", b"\n"))


def tree(root, names):
    return {name: code_file(os.path.join(root, name)) for name in sorted(names)}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def differences(fixed, seen, path=""):
    """Where two sets of fingerprints differ"""
    if isinstance(fixed, dict) and isinstance(seen, dict):
        return [d for k in sorted(set(fixed) | set(seen)) for d in differences(fixed.get(k), seen.get(k), f"{path}/{k}")]
    return [] if fixed == seen else [path or "/"]


def freeze(path, measure, seen, when):
    """Before the first practice request: written once, never again"""
    fixed = read_json(path) if os.path.exists(path) else {}
    frozen = fixed.setdefault("frozen before the practice", {})
    if measure in frozen:
        return "frozen already at " + frozen[measure]["when"]
    frozen[measure] = {"when": when, **seen}
    write_json(path, fixed)
    return f"frozen at {when}"


def frozen_note(path, measure, seen):
    """One line for every later start"""
    frozen = (read_json(path) if os.path.exists(path) else {}).get("frozen before the practice", {}).get(measure)
    if not frozen:
        return "nothing is frozen yet", None
    changed = differences({k: v for k, v in frozen.items() if k != "when"}, seen)
    return (f"unchanged since {frozen['when']}" if not changed else f"CHANGED since {frozen['when']}: " + ", ".join(changed)), changed


def write_json(path, value):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, ensure_ascii=False, indent=1, sort_keys=False)
        f.write("\n")


def read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def append_line(path, value):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(value, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def read_lines(path):
    if not os.path.exists(path):
        return []
    out = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out
