"""Clauses that a paper may or may not hold. The same question is asked in both cases, so it gives nothing away.

Each entry: question, builder(rng) -> (text of the clause, right answer), words that stand in no other clause or form.
A right answer is ("int", number), ("time", "16:30"), ("percent", number) or ("any", [word stems], [stems of the opposite answer]).
"""
import re


def _n(rng, *values):
    return rng.choice(values)


def _days(n):
    from .uk import plural
    return plural(n, "день", "дні", "днів")


def _at(clock):
    from .uk import at
    return at(clock)


def _months(n):
    from .uk import plural
    return plural(n, "місяць", "місяці", "місяців")


GOODS = {
    "warranty": ("Скільки місяців діє гарантія на товар?",
                 lambda r: (lambda n: (f"Гарантійний строк на товар, крім витратних матеріалів, – {n} {_months(n)} від дня поставки.", ("int", n)))(
                     _n(r, 6, 9, 15, 18, 36)), ["гарант"]),
    "storage": ("Скільки днів готовий товар зберігають на складі безоплатно?",
                lambda r: (lambda n: (f"Готовий до видачі товар зберігаємо на складі безоплатно {n} календарних днів.", ("int", n)))(
                    _n(r, 5, 8, 11, 25)), ["зберіга"]),
    "unload": ("Хто розвантажує товар на місці?",
               lambda r: _n(r, ("Розвантажують товар на місці вантажники постачальника.", ("any", ["постачальник", "вантажник"], ["покуп"])),
                            ("Розвантажує товар на місці покупець власними силами.", ("any", ["покуп", "власн"], ["вантажник"]))),
               ["розвантаж"]),
    "hours": ("До котрої години склад відпускає товар?",
              lambda r: (lambda t: (f"Склад відпускає товар у будні з 9:00 до {t}.", ("time", t)))(
                  _n(r, "15:30", "16:30", "17:15", "18:30")), ["відпускає"]),
    "discount": ("Яку знижку дають за швидку оплату?",
                 lambda r: (lambda n: (f"За оплату в день виставлення рахунка діє знижка {n} %.", ("percent", n)))(
                     _n(r, 2, 3, 4, 7)), ["знижк"]),
    "insurance": ("На яку частину вартості застраховано вантаж?",
                  lambda r: (lambda n: (f"На час перевезення вантаж застраховано на {n} % його вартості.", ("percent", n)))(
                      _n(r, 80, 90, 110)), ["застрах"]),
    "trial": ("На скільки днів дають пробний зразок?",
              lambda r: (lambda n: (f"Пробний зразок надаємо на {n} {_days(n)}.", ("int", n)))(
                  _n(r, 4, 7, 12)), ["пробн"]),
}

SERVICES = {
    "warranty": ("Скільки місяців триває гарантійний строк?",
                 lambda r: (lambda n: (f"Гарантійний строк – {n} {_months(n)}: недоліки, знайдені за цей час, виконавець виправляє безоплатно.", ("int", n)))(
                     _n(r, 3, 6, 9, 18)), ["гарант"]),
    "pass": ("За скільки робочих днів оформлюють перепустку?",
             lambda r: (lambda n: (f"Перепустку для працівників виконавця замовник оформлює за {n} робочі дні.", ("int", n)))(
                 _n(r, 2, 3, 4)), ["перепустк"]),
    "materials": ("Хто надає витратні матеріали?",
                  lambda r: _n(r, ("Витратні матеріали надає замовник.", ("any", ["замовник"], ["виконав"])),
                               ("Витратні матеріали надає виконавець.", ("any", ["виконав"], ["замовник"]))), ["витратн"]),
    "night": ("Яка надбавка за роботу після 20:00?",
              lambda r: (lambda n: (f"Робота після 20:00 оплачується з надбавкою {n} %.", ("percent", n)))(
                  _n(r, 15, 25, 35)), ["надбавк"]),
    "urgent": ("За скільки годин виконавець приїжджає на термінове звернення?",
               lambda r: (lambda n: (f"На термінове звернення виконавець приїжджає протягом {n} годин.", ("int", n)))(
                   _n(r, 5, 6, 8, 12)), ["термінов"]),
    "discount": ("Яку знижку дають за швидку оплату?",
                 lambda r: (lambda n: (f"За оплату в день виставлення рахунка діє знижка {n} %.", ("percent", n)))(
                     _n(r, 2, 3, 4, 7)), ["знижк"]),
}

# an act looks back: what was done, what was added to it
ACTS = {
    "warranty": SERVICES["warranty"],
    "materials": ("Хто надав витратні матеріали?",
                  lambda r: _n(r, ("Витратні матеріали надав замовник.", ("any", ["замовник"], ["виконав"])),
                               ("Витратні матеріали надав виконавець.", ("any", ["виконав"], ["замовник"]))), ["витратн"]),
    "night": ("Яка надбавка за роботу після 20:00?",
              lambda r: (lambda n: (f"Надбавка за роботу після 20:00 – {n} %, але за звітний місяць такої роботи не було.", ("percent", n)))(
                  _n(r, 15, 25, 35)), ["надбавк"]),
    "photos": ("Скільки знімків додано до акта?",
               lambda r: (lambda n: (f"До акта додано знімки, усього {n} шт.", ("int", n)))(_n(r, 6, 9, 13, 24)), ["знімк"]),
    "keys": ("Скільки ключів замовник отримав назад?",
             lambda r: (lambda n: (f"Ключі від приміщення повернуто замовникові, усього {n} шт.", ("int", n)))(_n(r, 2, 3, 5, 8)), ["ключ"]),
    "people": ("Скільки працівників виконавця мали перепустки?",
               lambda r: (lambda n: (f"Перепустки оформлено на {n} працівників виконавця.", ("int", n)))(_n(r, 5, 6, 7, 11)), ["перепустк"]),
}

LETTERS = {
    "accountant": ("До котрої години на зв'язку бухгалтер?",
                   lambda r: (lambda t: (f"Наш бухгалтер на зв'язку в будні до {t}.", ("time", t)))(
                       _n(r, "15:45", "16:20", "17:40")), ["на зв'язку"]),
    "sheets": ("На скількох аркушах копія договору, яку додали до листа?",
               lambda r: (lambda n: (f"До листа додаємо копію договору на {n} арк.", ("int", n)))(_n(r, 2, 3, 5, 7)), ["арк."]),
    "meeting": ("О котрій годині пропонують зустрітися?",
                lambda r: (lambda t: (f"Якщо зручніше поговорити особисто, пропонуємо зустрітися найближчого вівторка {_at(t)}.", ("time", t)))(
                    _n(r, "10:30", "11:15", "14:45")), ["зустрі"]),
    "post": ("Чим надіслали паперовий оригінал листа?",
             lambda r: _n(r, ("Паперовий оригінал листа надіслали кур'єром.", ("any", ["кур"], ["пошт"])),
                          ("Паперовий оригінал листа надіслали поштою.", ("any", ["пошт"], ["кур"]))), ["оригінал"]),
}

CONTRACTS_GOODS = {k: GOODS[k] for k in ("warranty", "unload", "insurance")}
CONTRACTS_GOODS["storage"] = (
    GOODS["storage"][0],
    lambda r: (lambda n: (f"Готовий до видачі товар постачальник зберігає на складі безоплатно {n} календарних днів.", ("int", n)))(_n(r, 5, 8, 11, 25)),
    ["зберіга"])
CONTRACTS_GOODS["secret"] = (
    "Скільки років після закінчення договору діє конфіденційність?",
    lambda r: (lambda n: (f"Умови цього договору конфіденційні ще {n} роки після його закінчення.", ("int", n)))(_n(r, 2, 3, 4)),
    ["конфіденц"])
CONTRACTS_SERVICES = {k: SERVICES[k] for k in ("warranty", "pass", "materials", "night", "urgent")}
CONTRACTS_SERVICES["secret"] = CONTRACTS_GOODS["secret"]


def sides_named(text):
    """The sides of a contract are written with a capital letter once they were named so at its beginning"""
    for low, high in (("замовник", "Замовник"), ("виконав", "Виконав"), ("покуп", "Покуп"), ("постачальник", "Постачальник")):
        text = re.sub(rf"\b{low}(?=(?:ець|ц[яюі]|цеві|цем|а|у|ові|ом)?\b)", high, text)
    return text


def without(pool, *keys):
    return {k: v for k, v in pool.items() if k not in keys}


def fitting(pool, units, delivery=None):
    """Clauses that make sense for these goods: no guarantee on things that are used up, no insurance of a cargo that the
    buyer takes from the store."""
    out = pool
    if all(u in _used_up() for u in units):
        out = without(out, "warranty", "trial")
    if delivery == "самовивіз":
        out = without(out, "insurance", "unload")
    return out


def _used_up():
    from .goods import CONSUMED
    return CONSUMED


def choose(sheet, pool, extra):
    """Puts the asked clause in or leaves it out, adds `extra` other clauses. Returns the texts."""
    rng = sheet.rng
    keys = sorted(pool)
    asked = rng.choice(keys)
    others = [k for k in keys if k != asked]
    rng.shuffle(others)
    texts = []
    question, build, stems = pool[asked]
    text, answer = build(rng)
    if sheet.ask_present:
        texts.append(text)
    sheet.absent = {"question": question, "present": sheet.ask_present, "answer": list(answer) if sheet.ask_present else None,
                    "clause": text if sheet.ask_present else None, "stems": stems, "topic": asked}
    for k in others[:extra]:
        texts.append(pool[k][1](rng)[0])
    rng.shuffle(texts)
    return texts
