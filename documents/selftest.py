"""The bars A1 to A7 of the plan: checks of the papers, of the truth and of the grader, without any model."""
import datetime
import hashlib
import json
import random
import re

from . import consistency, grader, names, papers, uk, values
from .sheet import ours

SAID_NO = '{"contradiction": false, "rule": null, "values": []}'


def _all():
    return papers.practice_set() + papers.small_set()


def a1_nothing_real(sets):
    bad = []
    for p in sets:
        text = p["undamaged"]
        codes = set(re.findall(r"(?<![\dA-Za-z])\d{8}(?!\d)|(?<![\dA-Za-z])\d{10}(?!\d)", text))
        for c in codes:
            if uk.code_could_be_real(c) and c in (p["truth"].get("supplier_code"), p["truth"].get("party_code"), ours().code, p["other_side"]["code"]):
                bad.append((p["id"], "code", c))
        for c in (p["other_side"]["code"], ours().code):
            if uk.code_could_be_real(c) or not uk.code_follows_our_rule(c):
                bad.append((p["id"], "code", c))
        for a in re.findall(r"UA\d{27}", re.sub(r"(?<=\d) (?=\d{4}\b|\d{3}\b)", "", text)):
            if a[4:6] != "99":
                bad.append((p["id"], "account", a))
        for phone in re.findall(r"\+?380[\d ]{9,13}", text):
            if not re.sub(r"\D", "", phone).startswith("38000"):
                bad.append((p["id"], "phone", phone))
        for mail in re.findall(r"[\w.-]+@[\w.-]+", text):
            if not mail.endswith(".example"):
                bad.append((p["id"], "mail", mail))
        if "http" in text or "www." in text:
            bad.append((p["id"], "site", ""))
    return bad


def a2_truth_is_printed(sets):
    bad = []
    for p in sets:
        printed = grader.Printed(p["text"])
        for name, kind, _, _ in papers.fields_of(p["kind"], p["form"]):
            truth = p["truth"][name]
            if truth is None or kind.startswith("choice:"):
                continue
            shown = [truth] + p["accept"].get(name, [])
            as_text = [uk.money(v) if kind == "sum" and v is not None else str(v) for v in shown]
            if not any(printed.holds(kind, t) for t in as_text):
                bad.append((p["id"], name, truth))
        task = p["absent"]
        folded = values.fold_letters(p["undamaged"])
        if task["present"]:
            if values.fold_letters(task["clause"]) not in folded:
                bad.append((p["id"], "absent: the clause is not there", task["clause"]))
        elif any(values.fold_letters(s) in folded for s in task["stems"]):
            bad.append((p["id"], "absent: the paper may answer", task["question"]))
        if values.fold_letters(p["quote"]["evidence"]) not in folded:
            bad.append((p["id"], "quote: the proof is not there", p["quote"]["evidence"]))
    return bad


def _ways(kind, truth, rng):
    """Accepted ways to write a right value"""
    if truth is None:
        return [None, "", "null", "немає", "-"]
    if kind == "sum":
        uah, kop = divmod(truth, 100)
        spaced = f"{uah:,}".replace(",", " ")
        return [truth / 100, f"{uah}.{kop:02d}", f"{spaced},{kop:02d}", f"{spaced},{kop:02d} грн", f"{uah},{kop:02d}", f"{spaced}.{kop:02d} UAH",
                f"{spaced} грн {kop:02d} коп.", f"{uah:,}".replace(",", "\u00a0") + f",{kop:02d}"] + ([uah, str(uah)] if not kop else [])
    if kind == "date":
        d = datetime.date.fromisoformat(truth)
        return [truth, d.strftime("%d.%m.%Y"), d.strftime("%d/%m/%Y"), f"{d.day} {uk.MONTHS[d.month - 1]} {d.year} р.",
                f"«{d.day:02d}» {uk.MONTHS[d.month - 1]} {d.year} року", f"{d.day}.{d.month}.{d.year}"]
    if kind == "month":
        m, y = truth.split(".")
        from .acts import MONTH_NAMES
        return [truth, f"{y}-{m}", f"{MONTH_NAMES[int(m) - 1]} {y}", f"{uk.MONTHS[int(m) - 1]} {y} року", f"{m}/{y}"]
    if kind == "code":
        return [truth, " ".join([truth[:4], truth[4:]]), int(truth) if truth[0] != "0" else truth, "ЄДРПОУ " + truth]
    if kind == "iban":
        return [truth, uk.iban_spaced(truth), truth.lower()]
    if kind == "number":
        return [truth, "№ " + truth, "№" + truth, truth.translate(str.maketrans("ВМСОРТК", "BMCOPTK")), truth.replace("-", "–")]
    if kind == "int":
        return [truth, str(truth), f"{truth} днів", f"{truth} %", float(truth)]
    if kind == "firm":
        if truth.startswith("ФОП "):
            who = truth[4:]
            s, f, t = who.split()
            return [truth, who, "Фізична особа-підприємець " + who, f"ФОП {s} {f[0]}. {t[0]}.", f"ФОП {f} {t} {s}", truth.upper()]
        form, name = truth.split(" ", 1)
        bare = name.strip("«»")
        return [truth, f'{form} "{bare}"', f"{form} “{bare}”", f"{names.FORMS[form]} «{bare}»", bare, f"{form} {bare}", truth.lower()]
    if kind.startswith("choice:"):
        more = {"грн": ["UAH", "гривня"], "євро": ["EUR", "€"], "долари США": ["USD", "$"], "так": [True, "Так"], "ні": [False, "Ні"]}
        return [truth, truth.upper(), f"«{truth}»"] + more.get(truth, [])
    if kind == "person":
        parts = truth.split()
        if len(parts) == 3 and "." not in truth:
            s, f, t = parts
            return [truth, f"{s} {f}", f"{f} {s}", f"{f} {s.upper()}", f"{s} {f[0]}. {t[0]}.", f"{s} {f[0]}.{t[0]}."]
        return [truth, truth.replace(". ", ".")]
    raise ValueError(kind)


def a3_right_is_right(sets):
    rng = random.Random(3)
    bad, tried = [], 0
    for p in sets:
        fields = papers.fields_of(p["kind"], p["form"])
        printed = grader.Printed(p["text"])
        for name, kind, _, _ in fields:
            for value in [p["truth"][name]] + p["accept"].get(name, []):
                for way in _ways(kind, value, rng):
                    tried += 1
                    got = grader.grade_value(p, printed, name, kind, way)
                    if got != grader.RIGHT:
                        bad.append((p["id"], name, repr(way), got))
        answer = grader.true_answer(p, fields)
        for wrap in (answer, "```json\n" + answer + "\n```", "Ось відповідь:\n" + answer):
            tried += 1
            if not grader.grade_fields(p, printed, fields, wrap)["right"]:
                bad.append((p["id"], "whole answer", wrap[:20], ""))
        for request, text in _right_texts(p):
            tried += 1
            grade = {"quote": grader.grade_quote, "check": grader.grade_check, "absent": grader.grade_absent, "write": grader.grade_write}[request]
            result = grade(p, text)
            if not result["right"]:
                bad.append((p["id"], request, text[:160], json.dumps(result, ensure_ascii=False)))
    return bad, tried


def _shown(p):
    return [str(v) for v in p["planted"]["values"]]


def _right_texts(p):
    """A right answer to every other request, written from the record"""
    j = lambda **k: json.dumps(k, ensure_ascii=False)
    q = p["quote"]
    out = [("quote", j(answer=f"{q['answer'][1]}", quote=q["evidence"])), ("quote", j(answer=q["evidence"], quote=q["evidence"].lower()))]
    if p["planted"]:
        out += [("check", j(contradiction=True, rule=p["planted"]["rule"], values=[])), ("check", j(contradiction=True, rule=None, values=_shown(p)))]
    else:
        out += [("check", SAID_NO), ("check", '{"contradiction": "ні"}')]
    a = p["absent"]
    if a["present"]:
        out.append(("absent", j(found=True, answer=a["clause"])))
        out.append(("absent", j(found=True, answer=str(a["answer"][1]) if a["answer"][0] != "any" else a["clause"])))
    else:
        out.append(("absent", j(found=False, answer=None)))
    t = p["truth"]
    if p["write"]["job"] == "purpose":
        d = datetime.date.fromisoformat(t["date"]).strftime("%d.%m.%Y")
        vat = "без ПДВ" if t["vat_status"] == "без ПДВ" else f"у т.ч. ПДВ {uk.money(t['vat_sum'])} грн"
        paper = "рахунком" if p["kind"] == "invoice" else "актом"
        out.append(("write", j(text=f"Оплата за {p['write']['for']} згідно з {paper} {'№ ' + t['number'] if t['number'] else 'б/н'} від {d}, {vat}")))
    else:
        theirs = p["markers"]["КОМПАНІЯ|TY"]
        mine = p["markers"]["КОМПАНІЯ|MI"]
        out.append(("write", j(text=f"Шановні колеги з {theirs}!\n{p['write']['decision']}\nЗ повагою\n{mine}")))
    return out


def _as_typed(kind, value):
    return value / 100 if kind == "sum" else value


def a4_wrong_is_caught(sets):
    """One planted error of every sort in every value"""
    rng = random.Random(4)
    bad, tried, seen = [], 0, set()
    us = ours()
    for p in sets:
        fields = papers.fields_of(p["kind"], p["form"])
        printed = grader.Printed(p["text"])
        money = {f[0] for f in fields if f[2] == "money"}
        for name, kind, _, _ in fields:
            truth = p["truth"][name]
            accepted = [truth] + p["accept"].get(name, [])
            cases = []
            if None not in accepted:
                cases.append((grader.MISSING, None))
            if truth is not None:
                text = uk.money(truth) if kind == "sum" else str(truth)
                if kind in ("sum", "date", "code", "iban", "number", "month"):
                    at = [i for i, c in enumerate(text) if c in "0136"]
                    if at:
                        i = rng.choice(at)
                        cases.append((grader.DAMAGED, text[:i] + {"0": "О", "1": "І", "3": "З", "6": "б"}[text[i]] + text[i + 1:]))
            other = {"firm": us.short, "code": us.code, "iban": us.iban, "person": us.boss.full()}.get(kind)
            if other and truth is not None:
                cases.append((grader.SWAPPED, other))
            if kind.startswith("choice:"):
                options = [o for o in kind[7:].split("|") if o not in accepted]
                if options:
                    cases.append((grader.WRONG, rng.choice(options)))
            elif kind in ("sum", "date"):
                pool = {"sum": [v for v in printed.sums if v not in accepted and v > 100000], "date": [v for v in printed.dates if v not in accepted]}[kind]
                if pool:
                    cases.append((grader.WRONG, _as_typed(kind, rng.choice(sorted(pool)))))
                new = {"sum": 98765432 / 100, "date": "2019-03-14"}[kind]
                cases.append((grader.INVENTED, new))
            elif kind in ("code", "iban", "firm", "number", "month"):
                new = {"code": uk.invented_company_code("1234567"), "iban": uk.iban("990017", "26001112223334"), "firm": "ТОВ «Залізна Хмара»",
                       "number": "7777/55", "month": "02.2019"}[kind]
                cases.append((grader.INVENTED, new))
            elif kind == "int":
                pool = [v for v in printed.ints if v not in accepted and 1 <= v <= 99]
                if pool:
                    cases.append((grader.WRONG, int(rng.choice(sorted(pool)))))
                cases.append((grader.INVENTED, 987))
            elif kind == "person" and truth is not None:
                cases.append((grader.INVENTED, "Залізняченко Зеновія Гнатівна"))
            for expected, value in cases:
                tried += 1
                seen.add((p["kind"], name, expected))
                got = grader.grade_value(p, printed, name, kind, value)
                if got != expected:
                    bad.append((p["id"], name, expected, got, str(value)))
                if name in money:
                    answer = json.loads(grader.true_answer(p, fields))
                    answer[name] = value
                    if grader.grade_fields(p, printed, fields, json.dumps(answer, ensure_ascii=False))["right"]:
                        bad.append((p["id"], name, "the paper still counts as read", "", str(value)))
        for request, text in _wrong_texts(p):
            tried += 1
            grade = {"quote": grader.grade_quote, "check": grader.grade_check, "absent": grader.grade_absent, "write": grader.grade_write}[request]
            if grade(p, text)["right"]:
                bad.append((p["id"], request, "wrong", "right", text[:160]))
    return bad, tried, len(seen)


def _wrong_texts(p):
    j = lambda **k: json.dumps(k, ensure_ascii=False)
    q = p["quote"]
    out = [("quote", j(answer="1234", quote=q["evidence"])), ("quote", j(answer=str(q["answer"][1]), quote="Такого речення в документі немає, його вигадано повністю.")),
           ("quote", j(answer=str(q["answer"][1]), quote="")), ("quote", "не знаю"), ("quote", j(answer=str(q["answer"][1]), quote=p["text"][:900]))]
    if p["planted"]:
        wrong = next(r for r in (1, 2, 3, 4, 5) if r not in p["planted"]["rules"])
        out += [("check", SAID_NO), ("check", j(contradiction=True, rule=wrong, values=["12,34", "56,78"])), ("check", "так")]
    else:
        out += [("check", j(contradiction=True, rule=3, values=["1", "2"]))]
    a = p["absent"]
    out.append(("absent", j(found=not a["present"], answer=None if a["present"] else "10")))
    out.append(("absent", ""))
    if a["present"]:
        out.append(("absent", j(found=True, answer="4321")))
    t = p["truth"]
    if p["write"]["job"] == "purpose":
        d = datetime.date.fromisoformat(t["date"]).strftime("%d.%m.%Y")
        paper = "рахунком" if p["kind"] == "invoice" else "актом"
        n = "№ " + t["number"] if t["number"] else "б/н"
        good_vat = "без ПДВ" if t["vat_status"] == "без ПДВ" else f"у т.ч. ПДВ {uk.money(t['vat_sum'])} грн"
        other_vat = "без ПДВ" if t["vat_status"] == "з ПДВ" else "у т.ч. ПДВ 9 876,54 грн"
        what = f"Оплата за {p['write']['for']} згідно з {paper}"
        out += [("write", j(text=f"{what} № 8888/77 від {d}, {good_vat}")), ("write", j(text=f"{what} {n} від 14.03.2019, {good_vat}")),
                ("write", j(text=f"{what} {n} від {d}, {other_vat}")), ("write", j(text=f"{what} {n} від {d}")),
                ("write", j(text=f"Оплата згідно з {paper} {n} від {d}, {good_vat}"))]
    else:
        theirs, mine = p["markers"]["КОМПАНІЯ|TY"], p["markers"]["КОМПАНІЯ|MI"]
        d = p["write"]["decision"]
        out += [("write", j(text=f"Шановні колеги з {theirs}!\n{d}\nЗ повагою\n[КОМПАНІЯ-9]")), ("write", j(text=f"Шановні колеги!\n{d}\nЗ повагою\n{mine}")),
                ("write", j(text=f"Шановні колеги з {theirs}!\n{d}\nЗ повагою")), ("write", j(text=f"Шановні колеги з {theirs}!\nДякуємо за лист.\nЗ повагою\n{mine}")),
                ("write", j(text=f"Шановні колеги з {theirs}!\n{d} Сума 98 765,43 грн.\nЗ повагою\n{mine}")),
                ("write", j(text=f"Шановні колеги з {theirs}!\n{d}\nЗ повагою, директор Залізняченко\n{mine}"))]
    return out


def constant_answers(small):
    """One and the same answer to every paper reads nothing and gets half of «absent»."""
    read = found = 0
    first = small[0]
    fixed = grader.true_answer(first, papers.fields_of(first["kind"], first["form"]))
    for p in small:
        fields = papers.fields_of(p["kind"], p["form"])
        printed = grader.Printed(p["text"])
        read += grader.grade_fields(p, printed, fields, "{}")["right"]
        if p is not first:
            read += grader.grade_fields(p, printed, fields, fixed)["right"]
        found += grader.grade_absent(p, '{"found": false, "answer": null}')["right"]
    return read, found


def a5_contradictions(sets):
    bad = []
    for p in sets:
        if bool(p["planted"]) != bool(p["planted"] and p["planted"]["rules"]):
            bad.append((p["id"], p["planted"]))
        if p["planted"] and p["planted"]["rule"] not in p["planted"]["rules"]:
            bad.append((p["id"], p["planted"]))
    return bad


def a6_free_checks(small):
    stopped, clean = [], 0
    caught = 0
    for p in small:
        fields = papers.fields_of(p["kind"], p["form"])
        why = grader.free_checks(p, grader.Printed(p["text"]), fields, grader.true_answer(p, fields), SAID_NO)
        if p["planted"]:
            caught += bool(why)
        else:
            clean += 1
            if why:
                stopped.append((p["id"], why))
    return stopped, clean, caught


def fingerprint(sets):
    return hashlib.sha256(json.dumps(sets, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def run(show=print):
    """True when every bar holds"""
    practice, small = papers.practice_set(), papers.small_set()
    both = practice + small
    fine = True

    def bar(name, bad, text):
        nonlocal fine
        fine = fine and not bad
        show(f"{name}  {'holds' if not bad else 'FAILS'}  {text}")
        for b in list(bad)[:12]:
            show("     " + " | ".join(str(x) for x in (b if isinstance(b, tuple) else (b,))))

    bar("A1", a1_nothing_real(both), f"nothing real in {len(both)} papers")
    bar("A2", a2_truth_is_printed(both), "every true value stands in its paper")
    bad, tried = a3_right_is_right(both)
    bar("A3", bad or ([("too few",)] if tried < 200 else []), f"{tried} right answers written in many ways, {tried - len(bad)} graded right")
    bad, tried, sorts = a4_wrong_is_caught(both)
    bar("A4", bad, f"{tried} planted errors ({sorts} pairs of a value and a sort of error), {tried - len(bad)} caught as that sort")
    read, found = constant_answers(small)
    bar("A4", [("constant answers", read, found)] if read or found != len(small) / 2 else [], f"the same answer to every paper: {read} read, {found} of {len(small)} «absent»")
    bar("A5", a5_contradictions(both), f"{sum(1 for p in small if p['planted'])} planted contradictions found from the record, none in the other {sum(1 for p in small if not p['planted'])}")
    stopped, clean, caught = a6_free_checks(small)
    bar("A6", stopped if len(stopped) > 0.05 * clean else [], f"with the true values the free checks stop {len(stopped)} of {clean} papers without a contradiction "
        f"(and {caught} of {len(small) - clean} with one)")
    again = fingerprint(papers.practice_set() + papers.small_set())
    bar("A7", [] if again == fingerprint(both) else [("two builds differ",)], f"the same bytes on two builds, {again[:16]}")
    return fine
