"""Writes the job for a rented graphics card: the papers of measure A, the same model file, one commit of this repository.

The job format is the one of the Nosana network (version 0.1). Everything that could change is pinned: the image by its digest,
the model by its revision and once more by its fingerprint inside the run, the code by its commit. The card's owner can see
what the job sees, so only invented papers may go there. A rented machine gives back nothing but its log; the answers travel in
it as numbered lines, and `measure.py unpack` takes them out.
"""
import json
import re

IMAGE = "ghcr.io/ggml-org/llama.cpp@sha256:907e437b0de4a6ea4eee6471a3b85ed961999179518571f400386b30cc3c6bb4"     # full-cuda, build b13597, 2026-12-22
SERVER = "/app/llama-server"
FOLDER = "/models/"
ROOM = 1.25                                # the file itself plus context and working memory
KEEP = 10                                  # minutes between our own stop and the end of the booking


def memory_gb(model):
    return max(6, round(model["bytes"] / 1e9 * ROOM + 1))


def command(model, name, repository, commit, minutes, options=()):
    """What runs in the container, as one line for bash. `name` is the row of the report. It must differ from every row that is
    published already: the clone holds the published answers, and a run under an old name would find nothing left to ask."""
    if not re.fullmatch(r"[\w .,()-]+", name):
        raise ValueError("the name of the row may hold letters, digits, spaces, dots, commas, brackets and hyphens")
    if not re.fullmatch(r"https://[\w.-]+/[\w./-]+", repository):
        raise ValueError("the address of the repository looks wrong")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("a full commit of 40 signs is needed")
    run = ["python3", "-I", "-B", "measure.py", "papers", "--server", SERVER, "--model", FOLDER + model["file"], "--out", "results",
           "--name", f"'{name}'", "--minutes", str(minutes - KEEP), "--print-answers", "--why", "'a rented card'", *options]
    return " && ".join([
        "nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader",           # no card, no run
        f"{SERVER} --list-devices | grep CUDA",                                                    # the program sees the card: never on the processor
        f"git clone --quiet {repository} /tmp/open-measures", "cd /tmp/open-measures", f"git checkout --quiet {commit}", " ".join(run)])


def job(model, name, repository, commit, minutes=60, options=()):
    return {
        "version": "0.1",
        "type": "container",
        "meta": {"trigger": "cli", "system_resources": {"required_vram": memory_gb(model)}},
        "ops": [{
            "type": "container/run",
            "id": "open-measures",
            "args": {
                "image": IMAGE,
                "gpu": True,
                "entrypoint": ["/bin/bash", "-c"],
                "cmd": [command(model, name, repository, commit, minutes, options)],
                "resources": [{"type": "HF", "repo": model["repo"], "revision": model["revision"], "files": [model["file"]], "target": FOLDER}],
            },
        }],
    }


def text(*args, **options):
    return json.dumps(job(*args, **options), ensure_ascii=False, indent=2)
