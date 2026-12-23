"""Finds contradictions in a paper from its record: the values as they were printed, by name.

This program never sees what was planted. It shows that a planted contradiction is really in the paper and that the
other papers hold none. Rules: 1 figures and words, 2 VAT, 3 arithmetic, 4 dates and months, 5 one value printed twice.
"""
import datetime
import re

from . import values
from .noise import strip_tags, tagged

NEAR = 3                    # kopiyky: rounding is no contradiction
MAIN = {"invoice": "pay_now", "act": "act_sum", "letter": "amount", "contract": "price", "offer": "total"}
SAME = ("sum", "date", "code", "iban", "number", "month")


def _read(kind, value):
    if kind == "sum":
        return values.read_sum(value)
    if kind == "date":
        return values.read_date(value)
    if kind in ("code", "iban"):
        return values.bare(value)
    if kind == "month":
        return values.read_month(value) or values.month_name(value)
    if kind == "number":
        return values.read_number(value)
    return value


def prints(text):
    """{name: [values as printed]}"""
    out = {}
    for name, kind, _, value in tagged(text):
        out.setdefault(name, []).append(_read(kind, value) if kind in SAME else value)
    return out


def _day(iso):
    return datetime.date.fromisoformat(iso) if iso else None


def broken_rules(kind, form, text, pays_vat, vat_above=False):
    """pays_vat: whether the seller of this paper pays VAT; vat_above: VAT is added to the sum, not held in it"""
    p = prints(text)
    kinds = {name: k for name, k, _, _ in tagged(text)}
    one = {k: v[0] for k, v in p.items()}
    rules = set()

    def near(a, b, slack=NEAR):
        return a is None or b is None or abs(a - b) <= slack

    # 5: the same value printed twice in two ways
    for name, found in p.items():
        if name not in ("x", "line", "period", "month") and kinds[name] in SAME and len(set(found)) > 1:
            rules.add(5)

    # 1: words and figures
    main = "new_price" if form == "amendment" else MAIN[kind]
    spelled = set(values.find_word_sums(strip_tags(text)))
    if main in p and spelled and spelled != set(p[main]):
        rules.add(1)

    # 2: VAT against the sum it belongs to, and against a seller who does not pay it
    vat = one.get("vat_sum", one.get("vat"))
    base = one.get(main)
    if vat is not None and not pays_vat:
        rules.add(2)
    if vat is not None and pays_vat and all(not near(vat, round(v * 0.2) if vat_above else round(v / 6)) for v in p[main]):
        rules.add(2)
    if len(set(p.get("vat_sum", []))) > 1 and any(not near(v, round(base / 6)) for v in p["vat_sum"]):
        rules.add(2)

    # 3: arithmetic
    lines = sum(p.get("line", [])) or None
    net_vat = one.get("net_vat")
    if kind == "invoice":
        full = one.get("full_sum")
        pay = one.get("pay_now")
        if "net" in p:
            whole = full if full is not None else pay
            for v in (net_vat, vat):
                if v is not None and full is None:
                    if not near(one["net"] + v, whole):
                        rules.add(3)
            if not near(lines, one["net"]):
                rules.add(3)
        elif full is not None and net_vat is None and lines is not None and not near(lines, full):
            rules.add(3)
        elif full is None and lines is not None and vat is None and any(not near(lines, v) for v in p["pay_now"]):
            rules.add(3)
        if "paid" in p and not near(full - one["paid"], pay):
            rules.add(3)
        if "percent" in p and not near(round(full * int(one["percent"]) / 100), pay):
            rules.add(3)
    if kind == "act":
        total = one["act_sum"]
        if "paid" in p and not near(total - one["paid"], one["rest"]):
            rules.add(3)
        if "net" in p and (not near(lines, one["net"]) or not near(one["net"] + vat, total)):
            rules.add(3)
        if "net" not in p and vat is None and lines is not None and not near(lines, total):
            rules.add(3)
    if kind == "letter":
        if "full" in p and "paid" in p and any(not near(one["full"] - one["paid"], v) for v in p["amount"]):
            rules.add(3)
        if "part_a" in p and any(not near(one["part_a"] + one["part_b"], v) for v in p["amount"]):
            rules.add(3)
        if "percent" in p and round((one["amount"] - one["old"]) / one["old"] * 100) != int(one["percent"]):
            rules.add(3)
    if kind == "contract":
        if form == "amendment":
            if any(not near(abs(one["new_price"] - one["old_price"]), v) for v in p["diff"]):
                rules.add(3)
        else:
            if "advance" in p and not near(round(one["price"] * int(one["percent"]) / 100), one["advance"]):
                rules.add(3)
            if lines is not None and any(not near(lines + (net_vat or 0), v) for v in p["price"]):
                rules.add(3)
    if kind == "offer":
        qty = int(re.match(r"[0-9]+", one["qty"]).group())
        if any(not near(qty * one["unit_price"], v) for v in p["total"]):
            rules.add(3)

    # 4: a deadline before the paper, a month that does not fit
    date = _day(one.get("date"))
    for name in ("pay_until", "until", "valid_until", "new_until", "from_date", "start"):
        for v in p.get(name, []):
            if date and v and _day(v) < date:
                rules.add(4)
    for name in ("period", "month"):
        if len(set(p.get(name, []))) > 1:
            rules.add(4)
    return rules
