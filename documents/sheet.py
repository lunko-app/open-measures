"""Firms, people and the helpers with which every paper is written. The truth is kept while the paper is written."""
import datetime

from . import names, uk
from .names import GEN, NOM, Person
from .noise import TAG, split_tag, tag


OUR_SURNAMES = ("Криничнюк", "Росопасенко")


class Party:
    """A firm or a sole trader (ФОП). `key` tells the sides of a paper apart."""

    def __init__(self, rng, key, legal, vat, taken=(), title=None):
        self.key = key
        self.legal = legal
        self.vat = vat
        self.boss = Person(rng)
        while key != "MI" and self.boss.surname[0] in OUR_SURNAMES:
            self.boss = Person(rng)
        self.clerk = Person(rng)
        while self.clerk.surname == self.boss.surname or key != "MI" and self.clerk.surname[0] in OUR_SURNAMES:
            self.clerk = Person(rng)
        if legal == "ФОП":
            # the ninth digit of a personal code is odd for men and even for women
            nine = rng.randrange(25000000, 38000000) * 10 + rng.randrange(0, 10, 2) + (0 if self.boss.woman else 1)
            self.code = uk.invented_person_code(str(nine))
            self.title = self.boss.full()
            # a sole trader who pays VAT: the personal code and two more digits
            self.vat_code = self.code + f"{rng.randrange(10, 99)}" if vat else None
        else:
            self.title = title or rng.choice([f for f in names.FIRMS if f not in taken])
            self.code = uk.invented_company_code(f"{rng.randrange(3000000, 4500000)}")
            # the VAT number of a firm begins with the first 7 digits of its code; no region has the number 99
            self.vat_code = f"{self.code[:7]}99{rng.randrange(100, 999)}" if vat else None
        self.bank, self.bank_code = rng.choice(names.BANKS)
        self.iban = uk.iban(self.bank_code, f"2600{rng.randrange(10 ** 9, 10 ** 10)}")
        self.town, index = rng.choice(names.TOWNS)
        self.address = f"{index}, м. {self.town}, вул. {rng.choice(names.STREETS)}, {rng.randrange(2, 140)}"
        self.phone_tail = f"{rng.randrange(1000000, 10000000)}"
        self.mail = f"{rng.choice(['office', 'info', 'buh', 'docs'])}{rng.randrange(10, 99)}@firma{self.code[2:6]}.example"

    @property
    def short(self):
        return f"ФОП {self.title}" if self.legal == "ФОП" else f"{self.legal} «{self.title}»"

    @property
    def long(self):
        return f"{names.FORMS[self.legal]} " + (self.title if self.legal == "ФОП" else f"«{self.title}»")

    @property
    def code_word(self):
        return "РНОКПП" if self.legal == "ФОП" else "код ЄДРПОУ"

    def phone(self, style="plus"):
        t = self.phone_tail
        if style == "plus":
            return f"+380 00 {t[:3]} {t[3:5]} {t[5:]}"
        return f"38000{t}"

    def boss_role(self, case=NOM):
        """How the person who signs is called"""
        if self.legal == "ФОП":
            return {NOM: "Підприємець", GEN: "підприємця"}[case]
        return {NOM: "Директор", GEN: "директора"}[case]

    def acting(self, side):
        """The opening of a contract or an act for this side"""
        if self.legal == "ФОП":
            made = "зареєстрована" if self.boss.woman else "зареєстрований"
            return (f"{firm('x', self, full=True)}, {made} у встановленому порядку (далі – {side})")
        return (f"{firm('x', self, full=True)} (далі – {side}) в особі директора "
                f"{person('x', self.boss, self.key, GEN)}, що діє на підставі Статуту")


# ---------------------------------------------------------------- one way to write each kind of value

def firm(name, party, full=False):
    return tag(name, party.long if full else party.short, "firm", party.key)


def code(name, party):
    return tag(name, party.code, "code", party.key)


def iban(name, party, spaced=False):
    return tag(name, uk.iban_spaced(party.iban) if spaced else party.iban, "iban", party.key)


def person(name, who, owner, case=NOM, style="full"):
    text = {"full": lambda: who.full(case), "short": lambda: who.short(case), "signed": who.signed}[style]()
    return tag(name, text, "person", owner)


def money(name, kop, style="space"):
    return tag(name, uk.money(kop, style), "sum")


def day(name, value, style="dots"):
    return tag(name, uk.date_text(value, style), "date")


def num(name, text):
    return tag(name, text, "number")


def phone(party, style="plus"):
    return tag("x", party.phone(style), "phone", party.key)


def mail(name, party):
    return tag(name, party.mail, "mail", party.key)


def place(party):
    return tag("x", party.address, "place", party.key)


def greeting(who, owner):
    return tag("x", ("Шановна " if who.woman else "Шановний ") + who.address(), "greeting", owner)


def words(kop):
    return uk.sum_words(kop)


# ---------------------------------------------------------------- our own firm: the same in every paper

class _Fixed:
    """A tiny source of the same «random» choices, so our firm never changes."""

    def __init__(self):
        import random
        self.rng = random.Random("our firm")


def our_firm():
    p = Party(_Fixed().rng, "MI", "ТОВ", True)
    p.title = "Вербовий Міст"
    p.boss = Person.of("Криничнюк", "Дарина", "Остапівна", woman=True)
    p.clerk = Person.of("Росопасенко", "Тарас", "Захарович", woman=False)
    p.mail = "office@verbovyi-mist.example"
    p.town = "Верболозів"
    p.address = "79990, м. Верболозів, вул. Млинова, 14"
    return p


OURS = None


def ours():
    global OURS
    if OURS is None:
        OURS = our_firm()
    return OURS


# ---------------------------------------------------------------- a sheet of paper while it is written

class Sheet:
    def __init__(self, rng, kind, form, long, state, plant, ask_present, legal, vat, title=None):
        self.rng = rng
        self.kind = kind
        self.form = form
        self.long = long
        self.state = state
        self.plant = plant            # kind of contradiction or None
        self.ask_present = ask_present
        self.us = ours()
        self.them = Party(rng, "TY", legal, vat, taken={self.us.title}, title=title)
        self.truth = {}
        self.accept = {}              # name -> other values that also count as right, because a planted contradiction
                                      # makes this one doubtful and nothing else in the paper settles it
        self.planted = None           # what was planted, for the report and the grader
        self.features = set()
        self.quote = None
        self.absent = None
        self.write = None

    def set(self, **values):
        self.truth.update(values)

    def also(self, **values):
        for name, value in values.items():
            self.accept.setdefault(name, []).append(value)

    # money with and without VAT; all sums in kopiyky
    def odd(self):
        """In some papers prices have odd kopiyky. VAT counted line by line is then a kopiyka or two away from VAT counted
        from the total, as programs really print it. That is no contradiction."""
        return self.them.vat and not self.plant and self.rng.random() < 0.6

    def see_rounding(self, vat, total):
        if vat is not None and vat != round(total / 6):
            self.features.add("rounding")

    def vat_of_total(self, total):
        """VAT inside a sum that already holds it"""
        return round(total / 6) if self.them.vat else None

    def workday(self, start, end):
        while True:
            d = start + datetime.timedelta(days=self.rng.randrange((end - start).days + 1))
            if d.weekday() < 5:
                return d

    def later(self, d, low, high):
        out = d + datetime.timedelta(days=self.rng.randint(low, high))
        while out.weekday() > 4:
            out += datetime.timedelta(days=1)
        return out

    def earlier(self, d, low, high):
        out = d - datetime.timedelta(days=self.rng.randint(low, high))
        while out.weekday() > 4:
            out -= datetime.timedelta(days=1)
        return out

    def paper_number(self, d):
        r = self.rng
        n = r.randrange(3, 980)
        return r.choice([f"{n}", f"{n}/{d.month:02d}-{d.year % 100}", f"{r.choice(['ВМ', 'СФ', 'РО', 'КТ'])}-{n:04d}",
                         f"{d.year}/{d.month:02d}-{n:03d}"])

    def feature(self, name, chance):
        """Clutter that real papers have; remembered so that the report can show its effect."""
        if self.rng.random() < chance:
            self.features.add(name)
            return True
        return False


# ---------------------------------------------------------------- a copy with markers instead of names

GROUPS = {"person": "ПІБ", "firm": "КОМПАНІЯ", "code": "КОД", "iban": "РАХУНОК", "phone": "ТЕЛЕФОН", "mail": "ПОШТА",
          "place": "АДРЕСА", "greeting": "ЗВЕРТАННЯ"}


def with_markers(text):
    """Names, codes, accounts, phones, mail and addresses become markers. The same one behind it, the same marker."""
    given = {}
    count = {}

    def one(match):
        _, kind, owner, value = split_tag(match)
        if kind not in GROUPS:
            return value
        word = GROUPS[kind]
        # a person is known by the owner and the surname: a firm may have a director and a clerk
        behind = (word, owner)
        if kind == "person":
            last = value.split()[-1]
            behind += ((last if last.isupper() and len(last) > 2 else value.split()[0]).lower()[:6],)
        if behind not in given:
            count[word] = count.get(word, 0) + 1
            given[behind] = f"[{word}-{count[word]}]"
        return given[behind]

    return TAG.sub(one, text), {"|".join(k): v for k, v in given.items()}


__all__ = ["Party", "Sheet", "firm", "code", "iban", "person", "money", "day", "num", "phone", "mail", "place",
           "greeting", "words", "ours", "with_markers"]
