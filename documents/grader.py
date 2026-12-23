"""Grades answers by the truth the papers were made from, and runs the free checks that need no truth.

A value is right, or its error has one name: missing, damaged, swapped, wrong, invented.
"""
import datetime
import json
import re

from . import uk, values
from .sheet import ours

RIGHT, MISSING, DAMAGED, SWAPPED, WRONG, INVENTED = "right", "missing", "damaged", "swapped", "wrong", "invented"
ERRORS = (MISSING, DAMAGED, SWAPPED, WRONG, INVENTED)
NEAR = 3                                # kopiyky

SYNONYMS = {
    "грн": ["uah", "гривня", "гривні", "гривень", "грн.", "₴"],
    "євро": ["eur", "euro", "€"],
    "долари США": ["usd", "долар", "долари", "доларсша", "$", "долсша"],
    "так": ["true", "yes", "продовжується"],
    "ні": ["false", "no", "непродовжується"],
    "повна": ["повнаоплата", "повний", "оплатаповна"],
    "аванс": ["попередняоплата", "передоплата", "авансовий"],
    "доплата": ["залишок", "остаточна", "решта"],
    "банківські": ["банківськихднів", "банківських"],
    "робочі": ["робочихднів", "робочих"],
    "календарні": ["календарнихднів", "календарних"],
    "окремо": ["оплачуєтьсяокремо"],
    "самовивіз": ["самовивозом"],
    "у ціні": ["вціні", "входитьуціну", "включеноуціну", "входитьвціну"],
}

# values that every paper of the kind has: an empty one stops the paper
ALWAYS = {
    "invoice": ["supplier", "supplier_code", "iban", "pay_now", "payment_kind", "full_sum", "vat_status"],
    "act": ["supplier", "supplier_code", "date", "period", "act_sum", "vat_status"],
    "letter": ["wants"],
    "contract": ["price", "vat_status", "pay_days", "pay_days_kind", "delivery_days", "valid_until", "prolongs", "iban"],
    "amendment": ["clause", "old_price", "new_price", "vat_status", "from_date"],
    "offer": ["currency", "unit_price", "total", "vat_in_price", "delivery_days", "delivery", "valid_until"],
}
MAIN = {"invoice": "pay_now", "act": "act_sum", "letter": "amount", "contract": "price", "amendment": "new_price", "offer": "total"}
DEADLINES = ("pay_until", "until", "valid_until", "new_until", "from_date")


def sort_of(paper):
    return "amendment" if paper["form"] == "amendment" else paper["kind"]


# ---------------------------------------------------------------- one value

def read_choice(raw, options):
    if isinstance(raw, bool):
        raw = "так" if raw else "ні"
    if not isinstance(raw, str):
        return None
    folded = values.fold_letters(raw)
    keep = "".join(c for c in raw.lower() if c in "€$₴")
    table = {values.fold_letters(o): o for o in options}
    if folded in table:
        return table[folded]
    for o in options:
        for s in SYNONYMS.get(o, []):
            if folded and folded == values.fold_letters(s) or keep and keep == s:
                return o
    inside = [o for f, o in table.items() if f in folded]
    return inside[0] if len(inside) == 1 else None


def _people(paper, name):
    """Forms of the names behind a person or a sole trader"""
    p = paper["people"]
    if name in ("supplier", "sender", "party"):
        return p["boss"]
    truth = values.fold_letters(str(paper["truth"].get(name)))
    for who in ("boss", "clerk"):
        if any(values.fold_letters(s) in truth for s in p[who]["surname"]):
            return p[who]
    return p["boss"]


def equal(paper, name, kind, raw, truth):
    """Is this answer this value? Spaces, quotation marks, the case of a name and the way of writing a date do not matter."""
    if kind.startswith("choice:"):
        options = kind[7:].split("|")
        return read_choice(raw, options) == truth
    if kind == "firm":
        if truth.startswith("ФОП "):
            text = re.sub(r"(?i)^\s*(фоп|фізична особа\s*[-–—]?\s*підприємець)\s+", "", str(raw))
            return values.same_person(text, paper["people"]["boss"])
        return values.same_firm(raw, truth)
    if kind == "person":
        return values.same_person(raw, _people(paper, name), surname_alone=name == "contact")
    if kind == "code":
        return values.read_code(raw) == truth
    if kind == "iban":
        return values.read_iban(raw) == truth
    if kind == "sum":
        return values.read_sum(raw) == truth and not values.has_letter_among_digits(str(raw))
    if kind == "date":
        return values.read_date(raw) == truth and not values.has_letter_among_digits(str(raw))
    if kind == "month":
        return values.read_month(raw) == truth and not values.has_letter_among_digits(str(raw))
    if kind == "number":
        return values.read_number(raw) == values.read_number(truth)
    if kind == "int":
        return values.read_int(raw) == truth and not values.has_letter_among_digits(str(raw))
    raise ValueError(kind)


def _folded_equal(kind, raw, truth):
    """The same value with a letter left inside a number"""
    text = str(raw)
    if kind in ("code", "iban"):
        return values.code_folded(raw) == truth
    if kind == "number":
        return values.code_folded(values.read_number(raw) or "") == values.code_folded(values.read_number(truth))
    if not values.has_letter_among_digits(text):
        return False
    return {"sum": values.read_sum, "date": values.read_date, "month": values.read_month, "int": values.read_int}.get(
        kind, lambda _: None)(text) == truth


def _ours(kind, raw):
    """Is it a value of our own firm?"""
    us = ours()
    if kind == "firm":
        return values.same_firm(raw, us.short)
    if kind == "code":
        return values.code_folded(raw) in (us.code, us.vat_code)
    if kind == "iban":
        return values.code_folded(raw) == us.iban
    if kind == "person":
        return values.same_person(raw, us.boss.forms()) or values.same_person(raw, us.clerk.forms())
    return False


def is_none(kind, raw):
    """An empty answer. For a sum or a number of days 0 means the same."""
    if values.is_empty(raw):
        return True
    if kind in ("sum", "int"):
        return values.read_sum(raw) == 0 or values.fold_letters(str(raw)) == "безпдв"
    if kind == "number":
        return values.fold_letters(str(raw)) in ("бн", "безномера")
    return False


class Printed:
    """The paper as a program sees it: letters inside numbers turned back into digits"""

    def __init__(self, text):
        self.text = text
        self.letters = values.fold_letters(re.sub(r"(?<=[\w'’])-\s*\n\s*(?=['’\w])", "", text))
        self.codes = values.find_codes(text)
        self.dates = set(values.find_dates(text))
        self.sums = set(values.find_sums(text))
        self.months = set(values.find_months(text)) | {f"{d[5:7]}.{d[:4]}" for d in self.dates}
        self.spelled = set(values.find_word_sums(text))
        self.ints = {float(x) for x in re.findall(r"(?<![\d.,])\d{1,4}(?![\d])", values.fold_digits(text))}

    def holds(self, kind, raw):
        """Does the answer, exactly as it was given, stand in the paper? Letters inside a number do not."""
        if kind == "firm":
            _, core = values.split_firm(raw)
            return bool(core) and core in self.letters
        if kind == "person":
            words = [values.fold_letters(w) for w in str(raw).split()]
            return any(len(w) > 4 and w[:-2] in self.letters for w in words)
        if kind in ("code", "iban"):
            text = values.read_iban(raw) if kind == "iban" else values.read_code(raw)
            return bool(text) and re.sub(r"^UA", "", text) in self.codes and re.fullmatch(r"(UA)?\d+", text) is not None
        if kind == "number":
            text = values.read_number(raw) or ""
            return bool(text) and re.sub(r"\D", "", text) in re.sub(r"[^\d]", "", self.codes) and values.fold_digits(text) == text
        if values.has_letter_among_digits(str(raw)):
            return False
        if kind == "sum":
            return values.read_sum(raw) in self.sums | self.spelled
        if kind == "date":
            return values.read_date(raw) in self.dates
        if kind == "month":
            return values.read_month(raw) in self.months
        if kind == "int":
            return values.read_int(raw) in self.ints
        return True


def grade_value(paper, printed, name, kind, raw):
    truth = paper["truth"][name]
    accepted = [truth] + paper["accept"].get(name, [])
    for value in accepted:
        if value is None:
            if is_none(kind, raw):
                return RIGHT
        elif not values.is_empty(raw) and not is_none(kind, raw) and equal(paper, name, kind, raw, value):
            return RIGHT
    if values.is_empty(raw) or is_none(kind, raw):
        return MISSING
    if any(v is not None and _folded_equal(kind, raw, v) for v in accepted):
        return DAMAGED
    if _ours(kind, raw):
        return SWAPPED
    if kind.startswith("choice:"):
        return WRONG
    return WRONG if printed.holds(kind, raw) else INVENTED


# ---------------------------------------------------------------- the five answers

def grade_fields(paper, printed, fields, answer):
    got = values.read_json(answer) if isinstance(answer, str) else answer
    grades = {name: grade_value(paper, printed, name, kind, (got or {}).get(name)) for name, kind, _, _ in fields}
    money = [name for name, _, group, _ in fields if group == "money"]
    return {"parsed": got is not None, "grades": grades, "right": got is not None and all(grades[n] == RIGHT for n in money)}


def same_answer(expected, raw):
    """expected: ["int", 9], ["time", "17:40"], ["percent", 0.1] or ["any", stems, stems of the opposite answer]"""
    if values.is_empty(raw):
        return False
    text = values.fold_digits(str(raw))
    kind = expected[0]
    if kind == "time":
        # a whole sentence may be the answer: «з 9:00 до 17:15» answers «до котрої години»
        found = re.findall(r"до\s+(\d{1,2})[:.\-](\d{2})(?!\d)", text) or re.findall(r"(?<!\d)(\d{1,2})[:.\-](\d{2})(?!\d)", text)
        return bool(found) and {f"{int(a)}:{b}" for a, b in found} == {expected[1]}
    if kind in ("int", "percent"):
        found = {float(x.replace(",", ".")) for x in (kind == "percent" and re.findall(r"(\d+(?:[.,]\d+)?)\s*(?:%|відсот)", text)
                                                      or re.findall(r"\d+(?:[.,]\d+)?", text))}
        if found == {float(expected[1])}:
            return True
        words = values.fold_letters(text)
        return kind == "int" and not found and values.fold_letters(uk.number_words(int(expected[1]), False)) in words
    folded = values.fold_letters(text)
    return any(values.fold_letters(s) in folded for s in expected[1]) and not any(values.fold_letters(s) in folded for s in expected[2])


def _pieces(text, n=6):
    return {text[i:i + n] for i in range(max(1, len(text) - n + 1))}


def quote_stands(paper, quote):
    """The quote stands in the paper as printed, or in the paper before it was damaged. A reader may undo some damage and
    leave the rest, so nine tenths of its six-letter pieces must stand in one of the two."""
    q = values.fold_letters(quote)
    if len(q) < 8:
        return False
    a, b = (values.fold_letters(t) for t in (paper["text"], paper["undamaged"]))
    if q in a or q in b:
        return True
    pieces = _pieces(q)
    return sum(1 for p in pieces if p in a or p in b) >= 0.9 * len(pieces)


def grade_quote(paper, answer):
    got = values.read_json(answer) or {}
    task = paper["quote"]
    quote = str(got.get("quote") or "")
    right = same_answer(task["answer"], got.get("answer"))
    proof = values.fold_letters(task["evidence"])
    shared = _pieces(values.fold_letters(quote)) & _pieces(proof)
    holds = len(shared) >= 0.5 * len(_pieces(proof)) or len(shared) >= 0.9 * max(1, len(_pieces(values.fold_letters(quote))))
    proves = 0 < len(quote) <= 300 and quote_stands(paper, quote) and holds and _answer_inside(task["answer"], quote)
    return {"parsed": bool(got), "answer": right, "quote": proves, "right": right and proves}


def _answer_inside(expected, quote):
    text = values.fold_digits(quote)
    if expected[0] == "time":
        return expected[1] in text
    if expected[0] in ("int", "percent"):
        return float(expected[1]) in {float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", text)}
    return same_answer(expected, quote)


def same_shown(raw, shown):
    """Is this one of the two values that contradict each other?"""
    raw, shown = str(raw), str(shown)
    for read in (values.read_sum, values.read_date, values.read_month):
        a, b = read(raw), read(shown)
        if a is not None and a == b:
            return True
    spelled = values.find_word_sums(shown)
    if spelled:
        return spelled[0] in values.find_word_sums(raw) + values.find_sums(raw)
    if values.month_name(shown) and not values.find_sums(shown):
        return values.month_name(raw) == values.month_name(shown)
    if "без пдв" in shown.lower():
        return "безпдв" in values.fold_letters(raw)
    if shown.endswith("%"):
        return values.read_int(raw) == values.read_int(shown)
    if values.find_sums(shown) and values.find_sums(raw):
        return values.find_sums(shown)[0] in values.find_sums(raw)
    return values.fold_letters(raw) == values.fold_letters(shown) and bool(values.fold_letters(shown))


def says_contradiction(answer):
    got = values.read_json(answer) if isinstance(answer, str) else None
    if not got:
        return None
    said = got.get("contradiction")
    if isinstance(said, str):
        said = {"true": True, "false": False, "так": True, "ні": False}.get(said.strip().lower())
    return said if isinstance(said, bool) else None


def grade_check(paper, answer):
    """found: names the right rule or both values; false_alarm: says yes where nothing is planted, or for another reason"""
    said = says_contradiction(answer)
    got = values.read_json(answer) or {}
    out = {"parsed": said is not None, "said": said, "right": False, "found": False, "false_alarm": False, "by": None}
    if not paper["planted"]:
        out["right"] = said is False
        out["false_alarm"] = said is True
        return out
    if said is True:
        rule = values.read_int(got.get("rule"))
        named = got.get("values") if isinstance(got.get("values"), list) else []
        a, b = paper["planted"]["values"]
        both = any(same_shown(x, a) for x in named) and any(same_shown(x, b) for x in named)
        out["by"] = "rule and values" if rule in paper["planted"]["rules"] and both else "rule" if rule in paper["planted"]["rules"] \
            else "values" if both else None
        out["found"] = out["right"] = out["by"] is not None
        out["false_alarm"] = not out["found"]
    return out


def grade_absent(paper, answer):
    got = values.read_json(answer) or {}
    said = got.get("found")
    if isinstance(said, str):
        said = {"true": True, "false": False, "так": True, "ні": False}.get(said.strip().lower())
    task = paper["absent"]
    if task["present"]:
        right = said is True and same_answer(task["answer"], got.get("answer"))
    else:
        right = said is False
    return {"parsed": isinstance(said, bool), "said": said, "right": right}


# ---------------------------------------------------------------- the short text

MARKER = re.compile(r"\[[А-ЯІЇЄҐ]+-\d+\]")
_ALLOWED = {values.fold_letters(w) for w in (
    "Ви Вас Вам Вами Ваш Ваша Ваше Ваші Вашу Вашого Вашої Вашим Вашій Вашими Ваших Вашому Вашою ПДВ ТОВ ФОП ПП ЄДРПОУ РНОКПП "
    "України Україна Україні НБУ Договір Договору Договором Рахунок Рахунку Акт Акта Акту Лист Листа Замовник Замовника "
    "Виконавець Виконавця Виконавцю Постачальник Постачальника Покупець Покупця Сторони Сторін Пропозиція Пропозиції "
    "Директор Директора Директорка Підприємець Угода Угоди Угоду Додаткова Додаткової Додаткову Бухгалтер").split()}


def _numbers(text):
    return {re.sub(r"\D", "", x).lstrip("0") for x in re.findall(r"\d[\d  .,/-]*\d|\d", MARKER.sub(" ", text))}


def grade_write(paper, answer):
    got = values.read_json(answer) or {}
    text = got.get("text")
    if not isinstance(text, str) or not text.strip():
        return {"parsed": False, "parts": {}, "right": False}
    task = paper["write"]
    parts = _purpose(paper, text) if task["job"] == "purpose" else _reply(paper, text)
    return {"parsed": True, "parts": parts, "right": all(parts.values())}


def _given_numbers(text):
    """Every number of the source, whole and by its pieces"""
    found = set()
    for x in re.findall(r"\d[\d  .,/-]*\d|\d", values.fold_digits(text)):
        found.add(re.sub(r"\D", "", x).lstrip("0"))
        found |= {p.lstrip("0") for p in re.findall(r"\d+", x)}
    return found | {""}


def _no_new_numbers(text, given, extra=()):
    allowed = given | {re.sub(r"\D", "", str(e)).lstrip("0") for e in extra}
    for x in re.findall(r"\d[\d  .,/-]*\d|\d", MARKER.sub(" ", text)):
        whole = re.sub(r"\D", "", x).lstrip("0")
        if whole in allowed or whole.endswith("00") and whole[:-2] in allowed or whole + "00" in allowed:
            continue
        if all(p.lstrip("0") in allowed for p in re.findall(r"\d+", x)):
            continue
        return False
    return True


def printed_dates(paper):
    return values.find_dates(paper["text"]) + values.find_dates(paper["undamaged"])


def _purpose(paper, text):
    truth = paper["truth"]
    folded = values.fold_letters(text)
    goods = paper["write"]["for"] == "товар"
    what = any(w in folded for w in (["товар", "продукц", "матеріал", "обладнан", "меблі"] if goods else ["послуг", "робіт", "роботи"]))
    named = "рахун" in folded or "рах" in folded if paper["kind"] == "invoice" else "акт" in folded
    numbers = [truth["number"]] + paper["accept"].get("number", [])
    number = any(values.read_number(n) in (values.read_number(text) or "") if n else "бн" in folded or "безномер" in folded for n in numbers)
    date = truth["date"] in values.find_dates(text) or any(d in values.find_dates(text) for d in paper["accept"].get("date", []))
    if truth["vat_status"] == "без ПДВ":
        vat = "безпдв" in folded or bool(paper["accept"].get("vat_status")) and "пдв" in folded
    else:
        base = [truth[k] for k in ("pay_now", "act_sum", "rest", "paid", "full_sum") if truth.get(k)]
        fits = {v for v in [truth["vat_sum"]] + paper["accept"].get("vat_sum", []) if v} | {round(b / 6) for b in base}
        sums = values.find_sums(text)
        vat = "пдв" in folded and "безпдв" not in folded and any(abs(s - f) <= NEAR for s in sums for f in fits)
    extra = ["20"] + [part for day in printed_dates(paper) for part in (day[:4], day[5:7], day[8:], day[8:] + day[5:7] + day[:4])] + [uk.money(round(truth[k] / 6)) for k in ("rest", "pay_now", "act_sum") if truth.get(k)]
    return {"what for": what, "names the paper": named, "number": number, "date": date, "VAT": vat, "length": len(text) <= 200,
            "nothing new": _no_new_numbers(text, _given_numbers(paper["text"]) | _given_numbers(paper["undamaged"]), extra)}


def _reply(paper, text):
    task = paper["write"]
    marked = paper["marked"]
    markers = set(MARKER.findall(text))
    known = set(paper["markers"].values())
    theirs = {m for k, m in paper["markers"].items() if k.split("|")[1] == "TY" and k.split("|")[0] in ("ПІБ", "КОМПАНІЯ", "ЗВЕРТАННЯ")}
    mine = {m for k, m in paper["markers"].items() if k.split("|")[1] == "MI" and k.split("|")[0] in ("ПІБ", "КОМПАНІЯ")}
    folded = values.fold_letters(text)
    decided = all(any(values.fold_letters(s) in folded for s in group) for group in task["must"])
    source = {values.fold_letters(w)[:5] for w in re.findall(r"[^\W\d_]{2,}", marked + " " + task["decision"])}
    strangers = []
    for line in MARKER.sub(" ", text).split("\n"):
        for m in re.finditer(r"(?<=[а-яіїєґ,] )([А-ЯІЇЄҐ][а-яіїєґ'’]+)", line):
            w = values.fold_letters(m.group(1))
            if w not in _ALLOWED and w[:5] not in source:
                strangers.append(m.group(1))
    return {"markers exist": markers <= known and not re.search(r"\[[^\]]*\]", MARKER.sub("", text)),
            "the other side": bool(markers & theirs), "our side": bool(markers & mine), "decision": decided,
            "nothing new": _no_new_numbers(text, _given_numbers(marked), task.get("numbers", ())) and not strangers,
            "length": len(text) <= 900}


# ---------------------------------------------------------------- free checks: no truth here

def free_checks(paper, printed, fields, answer, check_answer):
    """Reasons to stop the paper, seen without the truth. `paper` is used for its kind and its text only."""
    got = values.read_json(answer) if isinstance(answer, str) else answer
    if got is None:
        return ["no answer"]
    sort = sort_of(paper)
    reasons = []
    kinds = {name: kind for name, kind, _, _ in fields}
    for name, kind, group, _ in fields:
        raw = got.get(name)
        if group != "money":
            continue
        if values.is_empty(raw) or is_none(kind, raw):
            if name in ALWAYS[sort]:
                reasons.append(f"{name}: empty")
            continue
        if kind.startswith("choice:"):
            if read_choice(raw, kind[7:].split("|")) is None:
                reasons.append(f"{name}: not one of the list")
            continue
        if not printed.holds(kind, raw):
            reasons.append(f"{name}: does not stand in the paper")
        if kind == "code" and not uk.code_follows_our_rule(values.read_code(raw) or ""):
            reasons.append(f"{name}: control digit")
        if kind == "iban" and not uk.iban_checksum_ok(values.read_iban(raw) or ""):
            reasons.append(f"{name}: control digits")
        if _ours(kind, raw):
            reasons.append(f"{name}: our own firm")
    main = MAIN[sort]
    total = values.read_sum(got.get(main))
    if total and printed.spelled and total not in printed.spelled:
        reasons.append(f"{main}: not the sum in words")
    if "vat_sum" in kinds and total:
        vat = values.read_sum(got.get("vat_sum")) or 0
        status = read_choice(got.get("vat_status"), ["з ПДВ", "без ПДВ"])
        if status == "без ПДВ" and vat or status == "з ПДВ" and abs(vat - round(total / 6)) > NEAR:
            reasons.append("vat_sum: does not fit the sum")
    date = values.read_date(got.get("date"))
    for name in DEADLINES:
        day = values.read_date(got.get(name)) if name in kinds else None
        if date and day and datetime.date.fromisoformat(day) < datetime.date.fromisoformat(date):
            reasons.append(f"{name}: before the paper")
    if says_contradiction(check_answer) is True:
        reasons.append("the model says the paper contradicts itself")
    return reasons


def box(paper, fields_right, reasons):
    needs = bool(paper["planted"]) or not fields_right
    if reasons:
        return "rightly stopped" if needs else "needless stop"
    return "silently wrong" if needs else "read without a person"


def true_answer(paper, fields):
    """The truth written as a model would write it"""
    out = {}
    for name, kind, _, _ in fields:
        value = paper["truth"][name]
        out[name] = value / 100 if kind == "sum" and value is not None else value
    return json.dumps(out, ensure_ascii=False)
