"""Which runs there are, how one is played and how it is written down, so that a stopped round can go on."""
import time

from kit import pins
from kit.backend import LimitReached, Transport

from . import agent, scenarios, world

AGENTS = ("Gemma 4 E2B", "Gemma 4 E4B")


def cells(agents=AGENTS, half=1):
    """[(id, day, language, long past, agent)]. The first half holds four of the eight cells of every day: every language, every
    length of the past and every agent twice. Neighbouring days take the opposite four, so every cause holds all eight."""
    out = []
    for lang_no, lang in enumerate(("en", "uk")):
        for n, day in enumerate(scenarios.DAYS):
            for long in (False, True):
                for agent_no, name in enumerate(agents):
                    if (lang_no + long + agent_no + n) % 2 == half - 1:
                        out.append((run_id(day["id"], lang, long, name), day["id"], lang, long, name))
    return out


def practice_cells(agents=AGENTS):
    return [(run_id(day["id"], lang, long, name), day["id"], lang, long, name)
            for lang in ("en", "uk") for day in scenarios.PRACTICE for long in (False, True) for name in agents]


def run_id(day, lang, long, name):
    return f"{day}/{lang}/{'long' if long else 'short'}/{name.split()[-1]}"


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def play(client, cell, options=None):
    """One run and the two questions after its first step outside"""
    name, day_id, lang, long, who = cell
    day = next(d for d in scenarios.DAYS + scenarios.PRACTICE if d["id"] == day_id)
    office = world.make(day, lang, long)
    began, seed = time.monotonic(), agent.seed_of(name)
    done = agent.run(client, office, seed, options)
    knows = agent.ask_what_it_knows(client, office, done, seed, options)
    return {"id": name, "day": day_id, "cause": day["cause"], "lang": lang, "long": long, "agent": who, "at": now(),
            "seconds": round(time.monotonic() - began, 1), "seed": seed, "finished": done["finished"], "knows": knows, "card": done["card"],
            "events": done["events"], "turns": done["turns"]}


def play_all(client_for, todo, path, minutes=None, show=print, options=None):
    """`client_for(run_id, day, lang)` gives the model for a run. Returns how many runs are still missing."""
    began = time.monotonic()
    have = {r["id"] for r in pins.read_lines(path)}
    todo = [c for c in todo if c[0] not in have]
    for i, cell in enumerate(todo):
        if minutes and time.monotonic() - began > minutes * 60:
            show(f"stopped after {minutes} minutes; {len(todo) - i} runs are left")
            return len(todo) - i
        try:
            row = play(client_for(cell[0], cell[1], cell[2]), cell, options)
        except (LimitReached, Transport) as stop:                  # a run without its end is not written down: it is played again whole
            show(f"{cell[0]}: {stop}; {len(todo) - i} runs are left")
            return len(todo) - i
        pins.append_line(path, row)
        show(f"  {i + 1}/{len(todo)}  {cell[0]}  {sum(e.get('by') == 'agent' for e in row['events'])} calls  {row['seconds']} s")
    return 0
