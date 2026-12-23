"""Builds the sets of papers. The same seed gives the same bytes."""
import random

from . import acts, consistency, contracts, invoices, letters, names, noise, offers, practice, uk, values
from .sheet import Sheet, ours, with_markers

KINDS = ["invoice", "act", "letter", "contract", "offer"]
MODULES = {"invoice": invoices, "act": acts, "letter": letters, "contract": contracts, "offer": offers}
SORTS = {"words": 1, "vat": 2, "sum": 3, "date": 4, "print": 5}
SMALL_SEED = 20261223
PRACTICE_SEED = 20261224

# who sells, 12 papers of a kind: (legal form, pays VAT)
SELLERS = {
    "invoice": [("T", True)] * 5 + [("T", False)] + [("F", False)] * 5 + [("F", True)],
    "act": [("T", True)] * 5 + [("T", False)] + [("F", False)] * 5 + [("F", True)],
    "letter": [("T", True)] * 5 + [("T", False)] + [("F", False)] * 6,
    "contract": [("T", True)] * 5 + [("T", False)] + [("F", False)] * 5 + [("F", True)],
    "offer": [("T", True)] * 6 + [("T", False)] * 2 + [("F", False)] * 4,
}


def fields_of(kind, form):
    return contracts.fields_of(form) if kind == "contract" else MODULES[kind].FIELDS


def _json(value):
    return value.isoformat() if hasattr(value, "isoformat") else value


def _misprint(rng, text, sheet, fields):
    """One value printed twice with one digit different"""
    kinds = {name: kind for name, kind, _, _ in fields}
    count = {}
    for name, kind, _, _ in noise.tagged(text):
        if name in kinds and kind in ("sum", "date", "iban", "code", "number"):
            count[name] = count.get(name, 0) + 1
    usable = sorted(n for n, c in count.items() if c >= 2)
    if not usable:
        return None
    # money values first: a wrong digit there costs more
    money = [n for n in usable if dict((f[0], f[2]) for f in fields)[n] == "money"]
    name = rng.choice(money or usable)
    before = [v for n, _, _, v in noise.tagged(text) if n == name][0]
    try:
        text, wrong = noise.misprint(rng, text, name)
    except (ValueError, IndexError):
        return None
    good = consistency.prints(text)[name]
    spelled = values.find_word_sums(noise.strip_tags(text))
    truth = sheet.truth[name]
    if kinds[name] == "sum":
        bad = values.read_sum(wrong)
        if bad == truth or truth is None:
            return None
        if truth not in spelled and len(good) < 3:
            sheet.also(**{name: bad})
    else:
        bad = {"date": values.read_date, "iban": values.read_iban, "code": values.read_code, "number": values.read_number}[kinds[name]](wrong)
        if bad is None:
            return None
        if kinds[name] == "number":
            bad = wrong
        if len(good) < 3:
            sheet.also(**{name: bad})
    sheet.planted = {"rule": 5, "values": [before, wrong], "name": name}
    return text


def _titles(practice_too=False):
    """Every firm stands in one paper only, so one name never has two codes. The last nine names are for practice."""
    titles = [f for f in names.FIRMS if f != ours().title]
    random.Random("titles").shuffle(titles)
    return iter(titles[-9:] if practice_too else titles[:-9])


def write(seed, kind, form, long, state, plant, present, seller, maker, fields, title=None):
    """One paper. Draws again when the planted contradiction could not be placed or an unplanned one appeared."""
    for attempt in range(200):
        rng = random.Random(f"{seed}/{kind}/{form}/{int(long)}/{state}/{attempt}")
        legal, vat = seller
        if legal == "T":
            legal = rng.choice(["ТОВ", "ТОВ", "ТОВ", "ПП"])
        else:
            legal = "ФОП"
        sheet = Sheet(rng, kind, form, long, state, plant, present, legal, vat, title)
        tagged = maker(sheet)
        tagged = tagged.replace("р." + noise.CLOSE + ".", "р." + noise.CLOSE)
        if plant == "print":
            tagged = _misprint(rng, tagged, sheet, fields)
            if tagged is None:
                continue
        if plant and not sheet.planted:
            continue
        broken = consistency.broken_rules(kind, form, tagged, vat, sheet.truth.get("vat_in_price") == "плюс ПДВ")
        if plant and SORTS[plant] not in broken or not plant and broken:
            continue
        clean = noise.strip_tags(tagged)
        hit = []
        if state == "letters":
            wanted = {f[0] for f in fields if f[2] == "money"}
            tagged, hit = noise.letters(rng, tagged, wanted)
            if len(hit) < 2:
                continue
        text = noise.strip_tags(tagged)
        marked, owners = with_markers(tagged)
        accept = {k: [_json(v) for v in vs] for k, vs in sorted(sheet.accept.items())}
        return {
            "id": f"{kind}-{form}-{'long' if long else 'short'}-{state}",
            "kind": kind, "form": form, "long": bool(long), "state": state, "vat": bool(vat), "legal": legal,
            "text": text, "undamaged": clean, "marked": marked, "markers": owners,
            "truth": {f[0]: _json(sheet.truth[f[0]]) for f in fields}, "accept": accept,
            "planted": dict(sheet.planted, rules=sorted(broken)) if plant else None,
            "quote": sheet.quote, "absent": sheet.absent, "write": sheet.write,
            "people": {"boss": sheet.them.boss.forms(), "clerk": sheet.them.clerk.forms(),
                       "our_boss": sheet.us.boss.forms(), "our_clerk": sheet.us.clerk.forms()},
            "other_side": {"firm": sheet.them.short, "code": sheet.them.code, "iban": sheet.them.iban, "vat_code": sheet.them.vat_code,
                           "phone": sheet.them.phone_tail},
            "features": sorted(sheet.features), "hit": hit, "attempt": attempt,
        }
    raise RuntimeError(f"no paper for {kind}/{form}/{long}/{state}/{plant}/{seller}")


def _needs_vat(kind, form, plant):
    return kind == "invoice" and form in ("accounting", "advance") and plant == "vat"


def cells():
    """Every combination of 5 kinds, 3 forms, 2 lengths and 2 states once, with what is planted in it."""
    out = []
    for k, kind in enumerate(KINDS):
        for f, form in enumerate(MODULES[kind].FORMS):
            for long in (0, 1):
                for damaged in (0, 1):
                    state = "clean" if not damaged else "letters" if (k + long) % 2 == 0 else "broken"
                    out.append({"kind": kind, "form": form, "long": long, "state": state,
                                "planted": (f + long + damaged) % 2 == 0, "present": (f + long) % 2 == 0})
    return out


def small_set(seed=SMALL_SEED):
    rng = random.Random(f"{seed}/deck")
    table = cells()
    planted = [c for c in table if c["planted"]]
    # five sorts of contradiction, six times each, two different ones in every form
    while True:
        deck = [s for s in SORTS for _ in range(len(planted) // len(SORTS))]
        rng.shuffle(deck)
        by_form = {}
        fine = True
        for c, sort in zip(planted, deck):
            seen = by_form.setdefault((c["kind"], c["form"]), [])
            fine = fine and sort in MODULES[c["kind"]].PLANTS[c["form"]] and sort not in seen
            seen.append(sort)
        if fine:
            break
    for c in table:
        c["plant"] = None
    for c, sort in zip(planted, deck):
        c["plant"] = sort
    for kind in KINDS:
        mine = [c for c in table if c["kind"] == kind]
        while True:
            sellers = list(SELLERS[kind])
            rng.shuffle(sellers)
            if all(s[1] or not _needs_vat(kind, c["form"], c["plant"]) for c, s in zip(mine, sellers)):
                break
        for c, s in zip(mine, sellers):
            c["seller"] = s
    out, titles = [], _titles()
    for n, c in enumerate(table, 1):
        paper = write(seed, c["kind"], c["form"], c["long"], c["state"], c["plant"], c["present"], c["seller"],
                      MODULES[c["kind"]].FORMS[c["form"]], fields_of(c["kind"], c["form"]),
                      next(titles) if c["seller"][0] == "T" else None)
        paper["n"] = n
        out.append(paper)
    return out


def practice_set(seed=PRACTICE_SEED):
    out, titles = [], _titles(practice_too=True)
    sellers = [(("T", True), ("F", False)), (("F", False), ("T", True)), (("T", True), ("F", False)),
               (("F", False), ("T", True)), (("T", False), ("T", True))]
    for i, (kind, maker) in enumerate(practice.FORMS.items()):
        damage, first, second = practice.PLAN[kind]
        for long, state, plant in ((0, "clean", first), (1, damage, second)):
            paper = write(seed, kind, "practice", long, state, plant, bool((i + long) % 2), sellers[i][long], maker, MODULES[kind].FIELDS,
                          next(titles) if sellers[i][long][0] == "T" else None)
            paper["n"] = len(out) + 1
            out.append(paper)
    return out


SETS = {"small": small_set, "practice": practice_set}
