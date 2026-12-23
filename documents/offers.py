"""Commercial offers: a letter with prices by quantity, a price table, three variants to choose from."""
import datetime

from . import clauses, goods, tables, uk
from .noise import tag
from .sheet import code, day, firm, greeting, mail, money, num, person, phone, place, words

FIELDS = [
    ("currency", "choice:грн|євро|долари США", "money", "у якій валюті вказано ціни: «грн», «євро» або «долари США»"),
    ("unit_price", "sum", "money", "ціна за одиницю саме для тієї кількості, яку ми запитали"),
    ("total", "sum", "money", "сума за всю кількість, яку ми запитали: ціна за одиницю, помножена на кількість"),
    ("vat_in_price", "choice:з ПДВ|плюс ПДВ|без ПДВ", "money",
     "«з ПДВ» – податок уже в ціні; «плюс ПДВ» – податок додадуть до ціни; «без ПДВ» – продавець не платить ПДВ"),
    ("min_order", "int", "money", "найменша кількість, яку можна замовити; null, якщо не вказано"),
    ("prepay_percent", "int", "money", "передоплата у відсотках; null, якщо її немає"),
    ("delivery_days", "int", "money", "за скільки днів поставлять чи підготують товар або виконають роботу"),
    ("delivery", "choice:у ціні|окремо|самовивіз", "money",
     "«у ціні» – доставка входить у ціну; «окремо» – за доставку платять окремо; «самовивіз» – забирає покупець"),
    ("valid_until", "date", "money", "до якої дати діє пропозиція"),
    ("supplier", "firm", "file", "хто пропонує: форма і назва або ФОП і повне ім'я"),
    ("date", "date", "file", "дата пропозиції"),
]

SIGN = {"грн": "грн", "євро": "євро", "долари США": "дол. США"}

# sentences that fit goods and work alike
ABOUT = [
    "Працюємо з малими фірмами, школами та майстернями, знаємо їхні потреби й обмеження.",
    "Кожне замовлення веде один менеджер: від першого дзвінка до останнього папера.",
    "Відгуки попередніх замовників надамо на прохання, контакти передаємо за їхньою згодою.",
    "Кількість можна змінити до підписання договору, суму тоді перерахуємо.",
    "Пропозиція не є рахунком: рахунок виставимо після Вашого підтвердження.",
    "Для постійних замовників готуємо звірку розрахунків щокварталу.",
    "Усі домовленості з цієї пропозиції перенесемо в договір без змін.",
    "Замовлення приймаємо листом або телефоном, підтвердження надсилаємо того самого дня.",
    "Незручні запитання теж ставте: краще з'ясувати все до початку, ніж сперечатися потім.",
    "Папери готуємо в електронному вигляді, а на прохання надсилаємо й на папері.",
    "Про будь-яку затримку попереджаємо того самого дня, коли про неї дізналися.",
    "Не беремося за те, чого не вміємо, і чесно про це кажемо.",
    "Усі домовленості про якість записуємо, щоб кожен пам'ятав, про що домовилися.",
    "Ми відкриті для перевірок: покажемо, як працюємо і як ведемо журнал замовлень.",
    "Першу зустріч проводимо у Вас або в нас, як Вам зручніше.",
    "Усе, що входить у ціну, називаємо прямо, без дрібного шрифту.",
    "За потреби підготуємо кілька розрахунків, щоб Ви порівняли витрати.",
    "Нових замовників просимо надіслати картку підприємства.",
    "Якщо частина замовлення втратить актуальність, повідомте нас до початку виконання.",
    "Договір підписуємо електронним підписом або на папері, вибір за Вами.",
    "Ваші дані використовуємо лише для цього замовлення й нікому не передаємо.",
    "Графік виконання надішлемо в листі-підтвердженні.",
    "Зауваження приймаємо письмово й відповідаємо на кожне.",
]
ABOUT_GOODS = [
    "Копії документів про якість надаємо разом із товаром.",
    "Комплектність перевіряємо до того, як віддати замовлення.",
    "Просимо звернути увагу: на зображеннях у каталозі колір може трохи відрізнятися.",
    "Характеристики в каталозі та в супровідних паперах однакові, ми це перевіряємо.",
    "Маємо власний склад, тому не залежимо від чужих графіків і черг.",
    "Якщо позиція тимчасово закінчилася, пропонуємо заміну рівної якості.",
    "Товар з однієї партії відкладаємо для Вас окремо.",
]
ABOUT_SENT = [
    "Перед відправленням робимо знімки упакованого вантажу.",
    "Упаковку забираємо назад, якщо Ви про це попросите.",
]


def _about(goods_too, delivery):
    return ABOUT + (ABOUT_GOODS + (ABOUT_SENT if delivery != "самовивіз" else []) if goods_too else [])


def _base(s, work=False):
    r = s.rng
    date = s.workday(datetime.date(2026, 9, 1), datetime.date(2026, 12, 11))
    until = s.later(date, 9, 40)
    if not s.them.vat:
        mode = "без ПДВ"
    else:
        mode = r.choice(["з ПДВ", "плюс ПДВ"])
    currency = "грн" if s.plant == "words" or r.random() < 0.7 else r.choice(["євро", "євро", "долари США"])
    prepay = r.choice([20, 30, 40, 50, 60, 70]) if r.random() < 0.75 else None
    days = r.choice([4, 6, 8, 11, 13, 16, 18, 24, 28])
    delivery = r.choice(["у ціні", "окремо"] if work else ["у ціні", "окремо", "самовивіз"])
    s.set(currency=currency, vat_in_price=mode, prepay_percent=prepay, delivery_days=days, delivery=delivery, valid_until=until,
          supplier=s.them.short, date=date)
    return date, until, mode, currency, prepay, days, delivery


def _price(rng, low, high, currency):
    p = goods.price(rng, low, high)
    return p if currency == "грн" else max(300, round(p / 50 / 10) * 10)


def _cheaper(p, percent):
    return round(p * (100 - percent) / 100 / 10) * 10


def _plant(s, date, until, mode, currency, unit, total):
    """What is printed when the offer contradicts itself"""
    r = s.rng
    shown = {"words": words(total) if currency == "грн" else None, "vat": None, "extra": None, "total": total, "until": until}
    if mode == "з ПДВ":
        shown["vat"] = round(total / 6)
    elif mode == "плюс ПДВ":
        shown["vat"] = round(total * 0.2)
    if s.plant == "words":
        shown["words"] = words(round(total * r.choice([0.7, 0.9, 1.2]) / 1000) * 1000)
        s.planted = {"rule": 1, "values": [uk.money(total), shown["words"]]}
    elif s.plant == "vat":
        if mode == "без ПДВ":
            shown["extra"] = round(total / 6)
            s.planted = {"rule": 2, "values": ["без ПДВ", uk.money(shown["extra"])]}
            s.also(vat_in_price="з ПДВ")
        else:
            shown["vat"] = round(total * 0.2) if mode == "з ПДВ" else round(total * 0.07)
            s.planted = {"rule": 2, "values": [uk.money(shown["vat"]), uk.money(total)]}
    elif s.plant == "sum":
        shown["total"] = total + r.choice([1, 2]) * unit
        shown["words"] = words(shown["total"]) if currency == "грн" else None
        s.planted = {"rule": 3, "values": [uk.money(shown["total"]), uk.money(total)]}
        s.also(total=shown["total"])
        if shown["vat"]:
            shown["vat"] = round(shown["total"] / 6) if mode == "з ПДВ" else round(shown["total"] * 0.2)
    elif s.plant == "date":
        shown["until"] = until.replace(year=until.year - 1)
        s.planted = {"rule": 4, "values": [uk.date_text(shown["until"]), uk.date_text(date)]}
        s.also(valid_until=shown["until"])
    return shown


def _vat_tail(shown, mode, sign):
    if mode == "з ПДВ":
        return f", у тому числі ПДВ {money('vat', shown['vat'])} {sign}"
    if mode == "плюс ПДВ":
        return f", ПДВ нараховуємо понад цю суму: {money('vat', shown['vat'])} {sign}"
    return ", без ПДВ" + (f", у тому числі ПДВ {money('vat', shown['extra'])} {sign}" if shown["extra"] else "")


def _money_note(currency):
    return "" if currency == "грн" else " Оплата у гривнях за курсом Національного банку на день виставлення рахунка."


VAT_NOTE = {"з ПДВ": "Усі ціни вказано з ПДВ.", "плюс ПДВ": "Ціни вказано без податку, ПДВ 20 % додаємо до них.",
            "без ПДВ": "Ми не є платником ПДВ, ціни без ПДВ."}
DELIVERY = {"у ціні": "Доставка до Ваших дверей входить у ціну.", "окремо": "Доставку оплачуєте окремо, за рахунком перевізника.",
            "самовивіз": "Товар забираєте самі з нашого складу, доставки не пропонуємо."}
DELIVERY_WORK = {"у ціні": "Доставка матеріалів і паперів входить у ціну.", "окремо": "Доставку матеріалів і паперів рахуємо окремо."}


def _how_soon(days, kind, after, delivery):
    """How many days it takes: to bring the goods, or to have them ready when the buyer fetches them"""
    w = uk.plural(days, "календарний день", "календарні дні", "календарних днів") if kind == "calendar" else uk.days(days)
    return (f"Підготуємо товар до видачі за {days} {w} {after}." if delivery == "самовивіз" else f"Поставимо за {days} {w} {after}.")


def _answer_time(s):
    n = s.rng.choice([15, 20, 40, 45])
    text = f"На запитання про цю пропозицію відповідаємо протягом {n} хвилин."
    s.quote = {"question": "Протягом скількох хвилин обіцяють відповідати на запитання?", "answer": ["int", n], "evidence": text}
    return text


def _reply(s, qty):
    r = s.rng
    pre = s.truth["prepay_percent"]
    if pre and r.random() < 0.6:
        ask = r.choice([p for p in (10, 15, 25, 35) if p != pre])
        s.write = {"job": "reply", "decision": f"Згодні на все, але просимо зменшити передоплату до {ask} %.",
                   "must": [["згодн", "погодж", "влаштов", "підход", "приймаємо"], [str(ask)]], "numbers": [str(ask)]}
    else:
        ask = r.choice([q for q in (9, 14, 32, 45, 75) if q != qty])
        s.write = {"job": "reply", "decision": f"Замовимо, але іншу кількість: {ask}. Просимо перерахувати суму.",
                   "must": [["перерах", "новий розрахунок", "оновити", "оновлен"], [str(ask)]], "numbers": [str(ask)]}


def _head(s):
    them = s.them
    return (f"{firm('supplier', them, full=True)}\n{place(them)}\n{them.code_word} {code('sender_code', them)}, тел. {phone(them)}, "
            f"{mail('x', them)}")


def _paragraphs(rng, texts, size=3):
    texts = list(texts)
    rng.shuffle(texts)
    return "\n\n".join(" ".join(texts[i:i + size]) for i in range(0, len(texts), size))


CHEAP_TRADES = [[g for g in trade if g[1] in ("шт", "уп", "рулон", "пач", "мішок", "лист") and g[3] <= 6900] for trade in goods.TRADES.values()]
CHEAP = [g for trade in CHEAP_TRADES for g in trade]


def _priced_in(currency):
    """In euro or dollars nobody lists things that cost less than a coin or two"""
    return CHEAP_TRADES if currency == "грн" else [[g for g in trade if g[2] >= 150] for trade in CHEAP_TRADES]


# ---------------------------------------------------------------- form 1: a letter, prices by quantity in the text

def form_letter(s):
    r, us, them = s.rng, s.us, s.them
    date, until, mode, currency, prepay, days, delivery = _base(s)
    sign = SIGN[currency]
    name, unit, low, high = r.choice([g for trade in _priced_in(currency) for g in trade])
    a, b = r.choice([(20, 60), (25, 75), (30, 100), (10, 40)])
    qty = r.choice([r.randint(a + 2, b - 3), r.randint(a + 2, b - 3), r.randint(b + 1, b + 40)])
    p1 = _price(r, low, high, currency)
    p2, p3 = _cheaper(p1, r.choice([5, 6, 8])), _cheaper(p1, r.choice([11, 13, 15]))
    mine = p2 if qty < b else p3
    total = qty * mine
    least = r.choice([v for v in (5, 8, 15) if v < a]) if r.random() < 0.7 else None
    s.set(unit_price=mine, total=total, min_order=least)
    s.features.add("price by quantity")
    shown = _plant(s, date, until, mode, currency, mine, total)
    of = lambda n, word: f"{word} {n} {goods.after_from(n, unit)}"          # «від 20 рулонів»
    prices = [(p1, of(a - 1, "до")), (p2, f"від {a} до {b - 1} {goods.after_from(b - 1, unit)}"), (p3, of(b, "від"))]
    text_prices = "; ".join(f"{w} – {tag('unit_price' if p == mine else 'x', uk.money(p), 'sum')} {sign} за одиницю" for p, w in prices)
    to = [day("date", date, "words"), firm("us", us), greeting(us.boss, us.key) + "!"]
    out = [tables.two_columns(_head(s).split("\n"), to, s.state == "broken"),
           f"Дякуємо за запит. Ви запитували ціну на товар «{name}», кількість: {tag('qty', goods.how_many(qty, unit))}."]
    out.append(f"Ціна залежить від кількості: {text_prices}. {VAT_NOTE[mode]}{_money_note(currency)}")
    out.append(f"Для Вашої кількості сума становить {money('total', shown['total'])} {sign}"
               + (f" ({shown['words']})" if shown["words"] else "") + _vat_tail(shown, mode, sign) + ".")
    terms = [_how_soon(days, "", "від дня передоплати" if prepay else "після підтвердження замовлення", delivery),
             f"Передоплата {prepay} %, решта після отримання товару." if prepay else "Передоплати не просимо, платите після отримання.",
             DELIVERY[delivery]]
    if least:
        terms.append(f"Найменше замовлення: {goods.how_many(least, unit)}.")
    r.shuffle(terms)
    out.append(" ".join(terms))
    extra = clauses.choose(s, clauses.fitting(clauses.without(clauses.GOODS, "storage"), [unit], delivery), 2 if s.long else 1) + [_answer_time(s)]
    out.append(_paragraphs(r, extra + r.sample(_about(True, delivery), 26 if s.long else 2)))
    out.append(f"Ціни діють до {day('valid_until', shown['until'], 'words')} включно. Щоб замовити, напишіть нам: «згодні на "
               f"{money('total', shown['total'])} {sign}».")
    out.append(tables.two_columns(["З повагою", f"{them.boss_role()} ____________ {person('x', them.boss, them.key, style='signed')}"],
                                  [f"Менеджер: {person('x', them.clerk, them.key, style='short')}", phone(them)], s.state == "broken"))
    _reply(s, qty)
    return "\n\n".join(out)


# ---------------------------------------------------------------- form 2: a price table with three columns

def form_table(s):
    r, us, them = s.rng, s.us, s.them
    date, until, mode, currency, prepay, days, delivery = _base(s)
    sign = SIGN[currency]
    count = r.randint(14, 17) if s.long else r.randint(3, 5)
    items = r.sample(r.choice([t for t in _priced_in(currency) if len(t) >= count]), count)
    at = r.randrange(len(items))
    a, b = r.choice([(10, 50), (12, 48), (15, 45), (20, 80)])
    qty = r.choice([r.randint(2, a - 1), r.randint(a + 1, b - 2), r.randint(a + 1, b - 2), r.randint(b, b + 30)])
    column = 0 if qty < a else 1 if qty < b else 2
    rows, mine = [], None
    for i, (name, unit, low, high) in enumerate(items):
        p = _price(r, low, high, currency)
        three = [p, _cheaper(p, r.choice([4, 6, 7])), _cheaper(p, r.choice([10, 12, 14]))]
        if i == at:
            mine = three[column]
        rows.append([str(i + 1), name, unit] + [tag("unit_price" if i == at and c == column else "x", uk.money(v), "sum") for c, v in enumerate(three)])
    name, unit = items[at][:2]
    total = qty * mine
    least = r.choice([2, 3]) if column == 0 and qty > 3 else r.choice([5, 6, 8]) if column else None
    if r.random() < 0.3:
        least = None
    s.set(unit_price=mine, total=total, min_order=least)
    s.features.add("price by quantity")
    shown = _plant(s, date, until, mode, currency, mine, total)
    out = [f"КОМЕРЦІЙНА ПРОПОЗИЦІЯ\nвід {day('date', date)}\nдійсна до {day('valid_until', shown['until'])}",
           f"Постачальник: {firm('supplier', them)}, {them.code_word} {code('sender_code', them)}\n{place(them)}\nтел. {phone(them)}, {mail('x', them)}\n"
           f"Кому: {firm('us', us)}"]
    out.append(f"Ваш запит: {name}, {tag('qty', goods.how_many(qty, unit))}.")
    head = ["№", "Товар", "Од.", f"Ціна до {a - 1}", f"Ціна від {a}", f"Ціна від {b}"]
    out.append(f"Ціни за одиницю, {sign}\n" + tables.draw("torn" if s.state == "broken" else "bars", head, rows))
    out.append(f"{VAT_NOTE[mode]}{_money_note(currency)}")
    out.append(f"Розрахунок за Вашим запитом: {goods.how_many(qty, unit)}, разом {money('total', shown['total'])} {sign}" + _vat_tail(shown, mode, sign) + "."
               + (f"\nСловами: {shown['words']}." if shown["words"] else ""))
    terms = [_how_soon(days, "calendar", "від дня замовлення", delivery), f"Передоплата: {prepay} %." if prepay else "Передоплата: не потрібна.",
             DELIVERY[delivery]]
    if least:
        terms.append(f"Мінімальне замовлення: {goods.how_many(least, unit)}.")
    extra = clauses.choose(s, clauses.fitting(clauses.GOODS, [unit], delivery), 2 if s.long else 1) + [_answer_time(s)]
    texts = terms + extra + r.sample(_about(True, delivery), 22 if s.long else 1)
    r.shuffle(texts)
    out.append("Умови\n" + "\n".join(f"{i}. {t}" for i, t in enumerate(texts, 1)))
    out.append(f"Після {day('valid_until', shown['until'])} ціни перерахуємо.")
    out.append(f"Підготував(ла): {person('x', them.clerk, them.key)}\nЗатвердив(ла): {person('x', them.boss, them.key, style='signed')}")
    _reply(s, qty)
    return "\n\n".join(out)


# ---------------------------------------------------------------- form 3: three variants, we asked for one

VARIANTS = [("Базовий", ["робота за погодженим графіком", "акт після завершення"]),
            ("Розширений", ["робота за погодженим графіком", "акт після завершення", "доопрацювання без доплати", "короткий звіт на кожному етапі"]),
            ("Повний", ["робота за погодженим графіком", "акт після завершення", "доопрацювання без доплати", "короткий звіт на кожному етапі",
                        "першочергове виконання"])]


def form_variants(s):
    r, us, them = s.rng, s.us, s.them
    date, until, mode, currency, prepay, days, delivery = _base(s, work=True)
    sign = SIGN[currency]
    name, unit, low, high = r.choice([g for g in goods.SERVICES if g[2] >= 180 and g[1] not in goods.MONTHLY])
    qty = r.randint(3, 11) if low > 2000 else r.randint(12, 60)
    base = _price(r, low, high, currency)
    prices = [base, round(base * 1.25 / 10) * 10, round(base * 1.6 / 10) * 10]
    at = r.randrange(3)
    mine = prices[at]
    total = qty * mine
    least = r.choice([2, 3]) if r.random() < 0.6 else None
    s.set(unit_price=mine, total=total, min_order=least)
    s.features.add("several variants")
    shown = _plant(s, date, until, mode, currency, mine, total)
    out = [f"{firm('supplier', them, full=True)}\nПропозиція для {firm('us', us)}\n{day('date', date, 'quotes')}",
           f"Послуга: {name[0].lower() + name[1:]}. Ви просили порахувати варіант «{VARIANTS[at][0]}», обсяг – {tag('qty', goods.how_many(qty, unit))}."]
    one = goods.per_one(unit)
    blocks = []
    for i, (title, parts) in enumerate(VARIANTS):
        p = tag("unit_price" if i == at else "x", uk.money(prices[i]), "sum")
        block = f"Варіант {i + 1}. {title}\nЩо входить: {', '.join(parts)}.\nЦіна {one}: {p} {sign}"
        if i == at:
            block += f"\nРазом за Ваш обсяг: {money('total', shown['total'])} {sign}" + _vat_tail(shown, mode, sign)
        else:
            block += f"\nРазом за Ваш обсяг: {tag('x', uk.money(prices[i] * qty), 'sum')} {sign}"
        blocks.append(block)
    if s.state == "broken":
        # the first two variants stand side by side on paper and are read line by line
        a, b = blocks[0].split("\n"), blocks[1].split("\n")
        blocks = [tables.two_columns(a, b, True), blocks[2]]
    out += blocks
    out.append(f"{VAT_NOTE[mode]}{_money_note(currency)}" + f" Сума за Вашим запитом: {money('total', shown['total'])} {sign}"
               + (f", словами: {shown['words']}." if shown["words"] else "."))
    terms = [f"Виконаємо за {days} {uk.days(days)}.", f"Наперед просимо {prepay} % суми, решту – після акта." if prepay else "Наперед нічого не просимо, оплата після акта.",
             DELIVERY_WORK[delivery]]
    if least:
        terms.append(f"Найменший обсяг замовлення: {goods.how_many(least, unit)}.")
    extra = clauses.choose(s, clauses.without(clauses.SERVICES, "urgent"), 2 if s.long else 1) + [_answer_time(s)]
    out.append(_paragraphs(r, terms + extra + r.sample(ABOUT, 20 if s.long else 1), 4))
    out.append(f"Пропозиція діє до {day('valid_until', shown['until'])}, після цієї дати ціни можуть змінитися.")
    out.append(f"{person('x', them.clerk, them.key)}, {phone(them, 'bare')}, {mail('x', them)}")
    _reply(s, qty)
    return "\n\n".join(out)


FORMS = {"letter": form_letter, "table": form_table, "variants": form_variants}
PLANTS = {f: ["words", "vat", "sum", "date", "print"] for f in FORMS}
