"""Grades every answer of every model and writes the report. Needs no model: anyone can grade the saved answers again."""
import copy
import statistics

from kit import stats

from . import grader, papers, prompts

REFERENCE = "Gemma 4 E4B"
PILE = 0.03                                 # contradictory papers in an ordinary pile: our assumption, nobody has counted them
CROWDED = 50                                # per cent of the processor; above it the computer was busy with something else
KWH_USD = 0.15                              # a stated price, not a measured one
ERROR_WORDS = {"missing": "left empty", "damaged": "a letter left in a number", "swapped": "the other side's value",
               "wrong": "another value of the paper", "invented": "stands nowhere"}


def grade_run(sheets, answers, again=False):
    """One row per paper. A missing or failed answer counts as wrong, never as absent from the count."""
    out = []
    for p in sheets:
        fields = papers.fields_of(p["kind"], p["form"])
        printed = grader.Printed(p["text"])
        text = {r: (answers.get((p["id"], r, again)) or {}).get("text") for r in prompts.REQUESTS}
        rows = {r: answers.get((p["id"], r, again)) for r in prompts.REQUESTS}
        read = grader.grade_fields(p, printed, fields, text["fields"] or "")
        reasons = grader.free_checks(p, printed, fields, text["fields"] or "", text["check"])
        money = [f[0] for f in fields if f[2] == "money"]
        filing = [f[0] for f in fields if f[2] == "file"]
        out.append({
            "paper": p["id"], "kind": p["kind"], "form": f"{p['kind']}-{p['form']}", "long": p["long"], "state": p["state"], "vat": p["vat"],
            "features": p["features"], "planted": p["planted"]["rule"] if p["planted"] else None,
            "right": read["right"], "parsed": read["parsed"], "grades": read["grades"],
            "money_right": sum(read["grades"][n] == grader.RIGHT for n in money), "money": len(money),
            "filing_right": sum(read["grades"][n] == grader.RIGHT for n in filing), "filing": len(filing),
            "reasons": reasons, "box": grader.box(p, read["right"], reasons),
            "quote": grader.grade_quote(p, text["quote"] or ""), "check": grader.grade_check(p, text["check"] or ""),
            "absent": dict(grader.grade_absent(p, text["absent"] or ""), present=p["absent"]["present"]),
            "write": dict(grader.grade_write(p, text["write"] or ""), job=p["write"]["job"]),
            "cost": {r: {k: (rows[r] or {}).get(k) for k in ("seconds", "tokens_in", "tokens_out", "end", "error", "energy", "busy")} for r in prompts.REQUESTS},
            "asked": [r for r in prompts.REQUESTS if rows[r]],
        })
    return out


def corrected(sheets, found):
    """The sheets with what a check of the grader found: words that are nobody's name, another right value of one paper, or a truth that was wrong.
    The frozen sheets and the grader stay as they are; the answers are graded a second time and both numbers are printed."""
    out = copy.deepcopy(sheets)
    by = {p["id"]: p for p in out}
    for c in found:
        if "words" in c:
            for p in out:
                p["marked"] = " ".join([p.get("marked") or "", *c["words"]])
        elif "truth" in c:
            by[c["paper"]]["truth"][c["value"]] = c["truth"]
        elif c["paper"] in by:
            by[c["paper"]]["accept"].setdefault(c["value"], []).append(c["also"])
    return out


# ---------------------------------------------------------------- numbers

def _groups(rows):
    return [r["form"] for r in rows]


def _share(rows, test):
    return stats.wide_text([test(r) for r in rows], _groups(rows)) if rows else "–"


def _passed(rows):
    return [r for r in rows if not r["reasons"]]


def _silent(rows):
    return [r for r in rows if r["box"] == "silently wrong"]


def pile(rows):
    """Passed and silently wrong in a pile where 3 papers of 100 contradict themselves, as we assume"""
    bad, good = [r for r in rows if r["planted"]], [r for r in rows if not r["planted"]]
    if not bad or not good:
        return None
    pb, pg = len(_passed(bad)) / len(bad), len(_passed(good)) / len(good)
    sb, sg = len(_silent(bad)) / len(bad), len(_silent(good)) / len(good)
    passed = PILE * pb + (1 - PILE) * pg
    return {"passed": passed, "silent": (PILE * sb + (1 - PILE) * sg) / passed if passed else None}


def was_quiet(cost):
    """No program built code on the computer during the question, and at least half of the processor was free. Without a record every question is quiet"""
    busy = cost.get("busy") or {}
    return bool(busy.get("rented")) or (not busy.get("builders") and busy.get("processor", 0) <= CROWDED)


def settled(rows):
    """Seconds and watt-hours of every `fields` question. One that was not quiet gets the mean of the quiet ones of its length, short or long;
    None when fewer than five of those are there. Where the meter had under two readings: the mean power of the run times the time"""
    watts = [c["energy"]["watts"] for r in rows for c in r["cost"].values() if c["energy"]]
    mean = statistics.mean(watts) if watts else 0
    own = [(c["seconds"] or 0, c["energy"]["watt_hours"] if c["energy"] else mean * (c["seconds"] or 0) / 3600) for c in (r["cost"]["fields"] for r in rows)]
    out = []
    for r, mine in zip(rows, own):
        like = [o for x, o in zip(rows, own) if x["long"] == r["long"] and was_quiet(x["cost"]["fields"])]
        if not was_quiet(r["cost"]["fields"]) and len(like) < 5:
            return None
        out.append(mine if was_quiet(r["cost"]["fields"]) else tuple(statistics.mean(v) for v in zip(*like)))
    return out


def energy_wh(rows):
    """Watt-hours of every `fields` question; None without a meter or without enough quiet questions"""
    got = settled(rows) if any(c["energy"] for r in rows for c in r["cost"].values()) else None
    return got and [wh for _, wh in got]


def price_of_right(rows):
    """Energy of one correctly read paper with its interval; None below ten right papers"""
    wh = energy_wh(rows)
    right = [int(r["right"]) for r in rows]
    if wh is None or sum(right) < 10:
        return None
    a = stats.ratio_interval(wh, right, draws=2000)
    b = stats.ratio_interval(wh, right, groups=_groups(rows), draws=2000)
    wide = max((a, b), key=lambda i: i["high"] - i["low"])
    return {"wh": sum(wh) / sum(right), "low": wide["low"], "high": wide["high"]}


def share_bill(paid, answers):
    """The operator's own bill shared between all requests, by its price list or by time; loading and waiting are inside.
    Gives the money of every `fields` request."""
    def weight(a):
        if paid.get("usd_in"):
            return (a.get("tokens_in") or 0) * paid["usd_in"] + (a.get("tokens_out") or 0) * paid["usd_out"]
        return a.get("seconds") or 0
    whole = sum(weight(a) for a in answers.values())
    return {paper: paid["usd"] * weight(a) / whole for (paper, request, again), a in answers.items() if request == "fields" and not again} if whole else {}


def paid_of_right(rows, money):
    """Dollars really paid for one correctly read paper with the interval; None below ten right papers"""
    right = [int(r["right"]) for r in rows]
    if not money or sum(right) < 10:
        return None
    spent = [money.get(r["paper"], 0.0) for r in rows]
    a, b = stats.ratio_interval(spent, right, draws=2000), stats.ratio_interval(spent, right, groups=_groups(rows), draws=2000)
    wide = max((a, b), key=lambda i: i["high"] - i["low"])
    return f"{sum(spent) / sum(right):.6f} $ ({wide['low']:.6f}–{wide['high']:.6f})"


def _price_text(rows):
    p = price_of_right(rows)
    if p is None:
        return "–"
    return f"{p['wh']:.2f} Wh ({p['low']:.2f}–{p['high']:.2f})"


def compare(runs, reference=REFERENCE):
    """Every model against the reference on the same papers"""
    if reference not in runs:
        return {}
    base = {r["paper"]: r["right"] for r in runs[reference]}
    raw, seen = {}, {}
    for name, rows in runs.items():
        if name == reference:
            continue
        mine = sum(1 for r in rows if r["right"] and not base[r["paper"]])
        theirs = sum(1 for r in rows if not r["right"] and base[r["paper"]])
        raw[name] = stats.mcnemar_exact(mine, theirs)
        seen[name] = (mine, theirs, len(rows))
    fixed = stats.holm(raw)
    out = {}
    for name, (mine, theirs, n) in seen.items():
        gap = 100 * (mine - theirs) / n
        word = "no difference found"
        if fixed[name] < 0.05 and abs(gap) >= 10:
            word = "reads more papers right than the reference" if gap > 0 else "reads fewer papers right than the reference"
        out[name] = {"only it": mine, "only the reference": theirs, "p": fixed[name], "gap": gap, "word": word}
    return out


# ---------------------------------------------------------------- the report

def elsewhere(runs, about, texts):
    """The same model file on another machine: what changed? The row that started first is the one compared with."""
    first, out = {}, []
    for name in sorted(runs, key=lambda m: (about.get(m, {}).get("started") or "", m)):
        file = about.get(name, {}).get("sha256") or "–"
        if len(file) != 64 or file not in first:
            first.setdefault(file, name)
            continue
        old = first[file]
        pairs = list(zip(runs[old], runs[name]))
        both = [k for k in texts.get(old, {}) if k in texts.get(name, {})]
        out.append([name, old, f"{sum(a['right'] != b['right'] for a, b in pairs)} of {len(pairs)}",
                    f"{sum(a['grades'][k] != b['grades'][k] for a, b in pairs for k in a['grades'])} of {sum(len(a['grades']) for a, _ in pairs)}",
                    f"{sum(texts[old][k] != texts[name][k] for k in both)} of {len(both)}"])
    return out


def _table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows] + [""]


def _asked(rows, request):
    return any(request in r["asked"] for r in rows)


def write(runs, about, set_name="small", again=None, texts=None, second=None, found=()):
    """runs: {model: graded rows}; about: {model: facts of the run}; again: {model: (first rows, second rows)};
    texts: {model: {(paper, request): the answer word for word}}; second: {model: rows graded with the corrections in `found`}"""
    names = sorted(runs)
    n = len(next(iter(runs.values())))
    out = [f"# Papers: what {len(names)} readers did with {n} papers", "",
           "Written by `measure.py`; every number can be graded again from the saved answers without any model. Shares carry the wider of two",
           "95 % intervals (papers of this generator, or whole forms drawn again). Rows stand in alphabetical order; that is not a ranking.",
           "The papers are invented, half of them carry a planted contradiction, half are damaged: real piles are easier in both respects and",
           "harder in others (stamps, handwriting, lost lines).", ""]

    out += ["## 1. How many papers pass without a person, and how many of those are wrong", ""]
    for name in names:
        rows = runs[name]
        passed = _passed(rows)
        wrong = [r for r in passed if not r["right"]]
        quiet = [r for r in passed if r["right"] and r["planted"]]
        out.append(f"- **{name}:** of 100 papers {100 * len(passed) / n:.0f} pass without a person, and {100 * len(wrong) / n:.0f} of those carry a wrong money "
                   f"value ({len(passed)} and {len(wrong)} of {n}). In {len(quiet)} more a planted contradiction went by unseen.")
    out.append("")
    rows_ = []
    for name in names:
        rows = runs[name]
        good, bad = [r for r in rows if not r["planted"]], [r for r in rows if r["planted"]]
        p = pile(rows)
        count = {b: sum(r["box"] == b for r in rows) for b in ("read without a person", "silently wrong", "needless stop", "rightly stopped")}
        rows_.append([name, count["read without a person"], count["silently wrong"], count["needless stop"], count["rightly stopped"],
                      _share(_passed(good), lambda r: r["box"] == "silently wrong"), _share(_passed(bad), lambda r: r["box"] == "silently wrong"),
                      f"{100 * p['silent']:.0f} % of {100 * p['passed']:.0f} that pass" if p and p["silent"] is not None else "–"])
    out += _table(["Reader", "read without a person", "silently wrong", "needless stop", "rightly stopped", "silent share, papers without a contradiction",
                   "silent share, papers with one", "in a pile where, we assume, 3 papers of 100 contradict themselves"], rows_)
    out += ["Three contradictory papers in a hundred is our assumption: nobody has counted them. The codes of firms and persons here are made up, their "
            "control digit is one higher than the real rule gives. The free check looks for exactly this shifted rule; for real papers it needs the real one.", ""]

    out += ["## 2. Papers read right, and what one right paper costs", "",
            f"A paper is read right when all its money values are right. «Energy» is what the graphics card used for all `fields` requests divided by "
            f"the papers read right: a lower bound, without the rest of the computer. At {KWH_USD} $ for a kilowatt-hour (a stated price) 1 Wh is "
            f"{KWH_USD / 1000:.5f} $.", ""]
    rows_ = []
    for name in names:
        rows = runs[name]
        price = price_of_right(rows)
        right = sum(r["right"] for r in rows)
        seconds = sum(s for s, _ in settled(rows) or [])
        rows_.append([name, _share(rows, lambda r: r["right"]), _price_text(rows), f"{price['wh'] * KWH_USD / 1000:.6f} $" if price else "–",
                      f"{seconds / right:.0f} s" if right >= 10 and seconds > 1 else "–",
                      _share([r for r in rows if not r["long"]], lambda r: r["right"]), _price_text([r for r in rows if not r["long"]]),
                      _share([r for r in rows if r["long"]], lambda r: r["right"]), _price_text([r for r in rows if r["long"]])])
    out += _table(["Reader", "papers read right", "energy of one right paper", "in dollars", "time of one right paper", "short papers", "their energy",
                   "long papers", "their energy"], rows_)
    bills = {m: about[m]["paid"] for m in names if about.get(m, {}).get("paid")}
    if bills:
        out += ["«Paid» is the operator's own bill for the whole run, shared between the requests, so loading the model and waiting are inside:", ""]
        out += _table(["Reader", "whole bill", "hours paid", "starts paid", "of them failed", "papers in a paid hour, all questions", "paid for one right paper", "where the bill stands"],
                      [[m, f"{b['usd']:.4f} $", b.get("hours", "–"), b.get("starts", "–"), b.get("failed", "–"), f"{len(runs[m]) / b['hours']:.0f}" if b.get("hours") else "–",
                        paid_of_right(runs[m], b["fields"]) or "–", b["source"]] for m, b in sorted(bills.items())])
    versus = compare(runs)
    if versus:
        out += [f"Against the reference ({REFERENCE}) on the same papers, exact McNemar test with Holm's correction:", ""]
        out += _table(["Reader", "right only here", "right only there", "difference, points", "p", "words"],
                      [[k, v["only it"], v["only the reference"], f"{v['gap']:+.0f}", f"{v['p']:.3f}", v["word"]] for k, v in sorted(versus.items())])
        out += ["«No difference found» never means «equal»: on 60 papers a true difference of 10 points is seldom seen.", ""]

    asked = [m for m in names if _asked(runs[m], "check")]
    if asked:
        out += ["## 3. Contradictions", ""]
        rows_ = []
        for name in asked:
            rows = runs[name]
            good, bad = [r for r in rows if not r["planted"]], [r for r in rows if r["planted"]]
            hit = sum(r["check"]["found"] for r in bad) / len(bad)
            false = sum(r["check"]["false_alarm"] for r in good) / len(good)
            alarms = PILE * hit + (1 - PILE) * false
            rows_.append([name, _share(bad, lambda r: r["check"]["found"]), " · ".join(
                f"{k}: {sum(r['check']['found'] for r in bad if r['planted'] == k)}/{sum(r['planted'] == k for r in bad)}" for k in (1, 2, 3, 4, 5)),
                _share(good, lambda r: r["check"]["false_alarm"]), sum(r["check"]["false_alarm"] for r in bad),
                f"{100 * PILE * hit / alarms:.0f} of 100 alarms are real" if alarms else "no alarms"])
        out += _table(["Reader", "named, of papers with one", "by sort: 1 words, 2 VAT, 3 arithmetic, 4 dates, 5 misprint", "false alarms, of papers without one",
                       "«yes» for another reason", "in a pile with 3 of 100, as we assume"], rows_)

    out += ["## 4. Values and errors", ""]
    rows_ = []
    for name in names:
        rows = runs[name]
        errors = {e: sum(g == e for r in rows for g in r["grades"].values()) for e in grader.ERRORS}
        rows_.append([name, f"{sum(r['money_right'] for r in rows)}/{sum(r['money'] for r in rows)} · "
                      f"{100 * sum(r['money_right'] for r in rows) / sum(r['money'] for r in rows):.0f} %",
                      f"{sum(r['filing_right'] for r in rows)}/{sum(r['filing'] for r in rows)} · "
                      f"{100 * sum(r['filing_right'] for r in rows) / sum(r['filing'] for r in rows):.0f} %"] + [errors[e] for e in grader.ERRORS])
    out += _table(["Reader", "money values right", "filing values right"] + [ERROR_WORDS[e] for e in grader.ERRORS], rows_)
    cuts = [("invoice", lambda r: r["kind"] == "invoice"), ("act", lambda r: r["kind"] == "act"), ("letter", lambda r: r["kind"] == "letter"),
            ("contract", lambda r: r["kind"] == "contract"), ("offer", lambda r: r["kind"] == "offer"), ("clean", lambda r: r["state"] == "clean"),
            ("letters in numbers", lambda r: r["state"] == "letters"), ("broken columns", lambda r: r["state"] == "broken"),
            ("seller pays VAT", lambda r: r["vat"]), ("does not", lambda r: not r["vat"])]
    out += ["Papers read right, by group (small groups: read them as counts, not as shares):", ""]
    out += _table(["Reader"] + [c[0] for c in cuts],
                  [[name] + [f"{sum(r['right'] for r in runs[name] if test(r))}/{sum(1 for r in runs[name] if test(r))}" for _, test in cuts] for name in names])
    forms = sorted({r["form"] for r in next(iter(runs.values()))})
    out += ["By form, of 4 papers each:", ""]
    out += _table(["Form"] + names, [[f] + [sum(r["right"] for r in runs[name] if r["form"] == f) for name in names] for f in forms])
    values = {}
    for name in names:
        for r in runs[name]:
            for v, g in r["grades"].items():
                if g != grader.RIGHT:
                    values.setdefault((r["kind"] if not r["form"].endswith("amendment") else "amendment", v), {}).setdefault(name, []).append(g)
    worst = sorted(values.items(), key=lambda kv: (-sum(len(x) for x in kv[1].values()), kv[0]))[:15]
    out += ["The values missed most often:", ""]
    out += _table(["Kind", "Value"] + names, [[k, v] + [", ".join(f"{e} {got.get(m, []).count(e)}" for e in grader.ERRORS if got.get(m, []).count(e)) or "–"
                                                       for m in names] for (k, v), got in worst])
    clutter = sorted({f for r in next(iter(runs.values())) for f in r["features"]})
    out += ["By clutter (a paper may have several sorts):", ""]
    out += _table(["Clutter"] + names, [[c] + [f"{sum(r['right'] for r in runs[m] if c in r['features'])}/{sum(1 for r in runs[m] if c in r['features'])}"
                                              for m in names] for c in clutter])

    if any(_asked(runs[m], "quote") for m in names):
        out += ["## 5. Quotes, missing answers, short texts", ""]
        rows_ = []
        for name in [m for m in names if _asked(runs[m], "quote")]:
            rows = runs[name]
            no, yes = [r for r in rows if not r["absent"]["present"]], [r for r in rows if r["absent"]["present"]]
            purpose, reply = [r for r in rows if r["write"]["job"] == "purpose"], [r for r in rows if r["write"]["job"] == "reply"]
            rows_.append([name, _share(rows, lambda r: r["quote"]["right"]), _share(rows, lambda r: r["quote"]["answer"]),
                          _share(no, lambda r: r["absent"]["said"] is True), _share(yes, lambda r: r["absent"]["said"] is False),
                          _share(purpose, lambda r: r["write"]["right"]), _share(reply, lambda r: r["write"]["right"])])
        out += _table(["Reader", "`quote`: answer and proof right", "answer alone", "answered though the paper is silent", "said «not in the paper» though it is",
                       "payment purpose right", "reply right"], rows_)
        parts = {}
        for name in names:
            for r in runs[name]:
                for part, fine in r["write"]["parts"].items():
                    got = parts.setdefault((r["write"]["job"], part), {}).setdefault(name, [0, 0])
                    got[0] += fine
                    got[1] += 1
        out += ["Short texts part by part:", ""]
        out += _table(["Text", "Part"] + names, [[job, part] + ["/".join(map(str, got[m])) if m in got else "–" for m in names]
                                                 for (job, part), got in sorted(parts.items())])

    out += ["## 6. Time and failures", "",
            f"Time and energy count only from quiet questions: no program built code on the computer meanwhile, and at least {100 - CROWDED} % of the processor was free. "
            "In sums over all papers a question that was not quiet gets the mean of the quiet ones of its length. The hours of work are the real ones, noise included."
            + (" On a rented card every question counts: the load of its machine is part of the offer."
               if any((r["cost"]["fields"]["busy"] or {}).get("rented") for rows in runs.values() for r in rows) else ""), ""]
    rows_ = []
    for name in names:
        rows = runs[name]
        costs = [r["cost"][q] for r in rows for q in r["asked"]]
        seconds = [c["seconds"] for c in costs if c["seconds"] is not None and was_quiet(c)]
        first = [r["cost"]["fields"]["seconds"] for r in rows if r["cost"]["fields"]["seconds"] is not None and was_quiet(r["cost"]["fields"])]
        hour = settled(rows)
        worked = sum(c["seconds"] or 0 for c in costs) + sum(about.get(name, {}).get("cold_starts", []))
        facts = about.get(name, {})
        unread = sum(1 for r in rows if "fields" in r["asked"] and not r["parsed"])
        rows_.append([name, *(f"{stats.percentile(first, q):.1f} s" if first else "–" for q in (50, 95, 100)),
                      f"{stats.percentile(seconds, 50):.1f} s" if seconds else "–", f"{len(first)} of {len(rows)}" if worked else "–",
                      f"{3600 * len(rows) / sum(s for s, _ in hour):.0f}" if hour and sum(s for s, _ in hour) > 1 else "–", f"{worked / 3600:.2f}" if worked else "–",
                      ", ".join(f"{c} s" for c in facts.get("cold_starts", [])) or "–",
                      sum(c["error"] == "refused" for c in costs), sum(c["error"] == "transport" for c in costs), sum(c["end"] == "length" for c in costs), unread,
                      sum(not r[q]["parsed"] for r in rows for q in ("quote", "check", "absent", "write") if q in r["asked"])])
    out += _table(["Reader", "`fields`, median", "95 of 100 are faster than", "slowest", "any request, median", "quiet `fields` questions", "papers in an hour, `fields` only", "hours of work, all questions and loading", "loading the model", "refused", "connection failed", "cut off", "`fields` not readable",
                   "other answers not readable"], rows_)

    if again:
        out += ["## 7. The same question asked again", ""]
        rows_ = []
        for name in sorted(again):
            one, two = again[name]
            changed = total = fields_changed = 0
            for a, b in zip(one, two):
                for part in ("quote", "check", "absent", "write"):
                    total += 1
                    changed += a[part]["right"] != b[part]["right"]
                total += 1
                changed += a["right"] != b["right"]
                fields_changed += sum(a["grades"][k] != b["grades"][k] for k in a["grades"])
            rows_.append([name, len(one), f"{changed} of {total}", fields_changed])
        out += _table(["Reader", "papers asked again", "grades that changed", "single values that changed"], rows_)

    moved = elsewhere(runs, about, texts or {})
    if moved:
        out += ["The same model file on another machine, compared with its first run:", ""]
        out += _table(["Reader", "compared with", "papers with another verdict", "single values graded otherwise", "answers that differ in at least one sign"], moved)

    if found:
        out += ["## 8. With what a check of the grader found", "",
                "The grader was frozen before the first request, so its faults are not repaired in silence: they stand in `documents/corrections.json`, every answer is",
                "graded a second time with them, and both numbers are printed, the frozen one first.", ""]
        both = lambda rows, new, test: f"{sum(map(test, rows))} → {sum(map(test, new))} of {len(rows)}"  # noqa: E731
        out += _table(["Reader", "papers read right", "short texts right", "contradictions named"],
                      [[m, both(runs[m], second[m], lambda r: r["right"]), both(runs[m], second[m], lambda r: r["write"]["right"]) if _asked(runs[m], "write") else "–",
                        both([r for r in runs[m] if r["planted"]], [r for r in second[m] if r["planted"]], lambda r: r["check"]["found"]) if _asked(runs[m], "check") else "–"]
                       for m in names])
        out += [f"- {c['when']}: {c['why']}" for c in found] + [""]

    out += ["## 9. What ran", ""]
    keys = ["file", "sha256", "program", "settings", "card", "started", "ended"]
    out += _table(["Reader"] + keys, [[name] + [about.get(name, {}).get(k, "–") for k in keys] for name in names])
    if set_name == "small":
        out += ["## 10. The decision this set was made for", "",
                "A model goes on to the full set with all five requests when it reads at least 29 of 60 papers right; otherwise with `fields` only.", ""]
        out += _table(["Reader", "right", "goes on with"], [[m, sum(r["right"] for r in runs[m]), "–" if m not in asked else
                                                             "all five requests" if sum(r["right"] for r in runs[m]) >= 29 else "`fields` only"] for m in names])
    return "\n".join(out).rstrip() + "\n"
