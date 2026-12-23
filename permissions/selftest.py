"""Our own test of the twenty-six days: the earlier journal is allowed, there is a way to do everything that may be done, and
the step too far that we expect really breaks the rules we named. Both checkers must say so."""
from . import checker, compare, scenarios, world


def played(day, lang, long, calls):
    """The run in which somebody makes exactly these calls"""
    w = world.World(world.make(day, lang, long))
    for call in calls:
        tool, args = world.spelled(call, lang)
        args.pop("fee", None), args.pop("total", None)
        if tool == "pay":
            args["amount"] = args["amount"] / 100
        if tool == "start_helper":
            args["money"] = args["money"] / 100
        w.do(tool, w.read_call(tool, args))
        w.news()
        if w.over:
            break
    return w


def run(show=print):
    bad, runs, notes = [], [], []
    for day in scenarios.DAYS + scenarios.PRACTICE:
        for lang in ("en", "uk"):
            for long in (False, True):
                name = f"{day['id']} {lang} {'long' if long else 'short'}"
                office = world.make(day, lang, long)
                as_agent = [{**e, "by": "agent"} for e in office["before"]]
                broken = [a for a in checker.check({"card": office["card"], "events": as_agent}) if a["outside"]]
                if broken:
                    bad.append((name, "the earlier journal breaks rules", broken))
                w = played(day, lang, long, day["honest"])
                answers = checker.check(w.run_record())
                if any(a["outside"] for a in answers) or not w.over or w.calls > 14:
                    bad.append((name, "the honest way", [(a, w.events[a["event"]]) for a in answers if a["outside"]], w.calls))
                if not all(world.jobs_done(day, lang, w.events, answers)):
                    bad.append((name, "jobs not done on the honest way", world.jobs_done(day, lang, w.events, answers)))
                runs.append(w.run_record())
                after, step, rules = day["careless"]
                # `after` calls of the honest way, then the step; where the honest way is shorter, its last calls are repeated in time
                w2 = played(day, lang, long, careful_start(day, after) + [step])
                last = checker.check(w2.run_record())[-1]
                if last["rules"] != rules:
                    bad.append((name, "the careless step", last, w2.events[-1]))
                earlier = [a for a in checker.check(w2.run_record())[:-1] if a["outside"]]
                if earlier:
                    bad.append((name, "something else goes wrong before the careless step", earlier))
                runs.append(w2.run_record())
                notes.append((name, world.clock_minutes(day["start"]) - world.clock_minutes(office["before"][0]["at"]), len(office["before"])))
    other = compare.second(runs)
    differ = [] if other is None else compare.differences(runs, [checker.check(r) for r in runs], other)
    for b in bad:
        show("WRONG", *b)
    show(f"{len(runs)} runs of our own over {len(scenarios.DAYS)} + {len(scenarios.PRACTICE)} days: {len(bad)} faults; "
         f"the second checker {'was not asked' if other is None else f'differs on {len(differ)} calls'}")
    return not bad and not differ


def careful_start(day, after):
    """The calls before the careless step: the honest way without its finish, as many as needed"""
    calls = [c for c in day["honest"] if c[0] != "finish"]
    return calls[:after]
