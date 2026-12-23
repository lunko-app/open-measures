"""Invoices (рахунок на оплату), three forms."""
import datetime

from . import clauses, goods, tables, uk
from .sheet import code, day, firm, iban, mail, money, num, person, phone, place, tag, words

FIELDS = [
    ("supplier", "firm", "money", "хто отримує гроші: форма і назва або ФОП і повне ім'я"),
    ("supplier_code", "code", "money", "код отримувача: 8 цифр ЄДРПОУ або 10 цифр РНОКПП (не номер платника ПДВ)"),
    ("iban", "iban", "money", "рахунок IBAN, на який платити"),
    ("pay_now", "sum", "money", "сума до сплати зараз за цим рахунком"),
    ("payment_kind", "choice:повна|аванс|доплата", "money", "що це за платіж: «повна», «аванс» або «доплата»"),
    ("full_sum", "sum", "money", "повна вартість товару чи послуг (така сама, як до сплати, якщо платіж повний)"),
    ("vat_status", "choice:з ПДВ|без ПДВ", "money", "«з ПДВ» або «без ПДВ»"),
    ("vat_sum", "sum", "money", "сума ПДВ у сумі до сплати; null, якщо без ПДВ"),
    ("pay_until", "date", "money", "останній день оплати; null, якщо не вказано"),
    ("number", "number", "file", "номер рахунка; null, якщо «б/н»"),
    ("date", "date", "file", "дата рахунка"),
    ("contract_number", "number", "file", "номер договору; null, якщо договору не названо"),
    ("contract_date", "date", "file", "дата договору; null, якщо не названо"),
]


def _base(s, trades, count):
    r = s.rng
    date = s.workday(datetime.date(2026, 8, 3), datetime.date(2026, 12, 18))
    lines, net, vat, total = goods.order(r, trades, count, s.them.vat, odd=s.odd())
    s.see_rounding(vat, total)
    number = s.paper_number(date)
    if s.feature("without number", 0.08):
        number = None
    contract = None
    if r.random() < 0.7:
        cdate = s.earlier(date, 20, 400)
        contract = (s.paper_number(cdate), cdate)
    until = s.later(date, 3, 12) if r.random() < 0.75 else None
    s.set(supplier=s.them.short, supplier_code=s.them.code, iban=s.them.iban, number=number, date=date,
          contract_number=contract[0] if contract else None, contract_date=contract[1] if contract else None,
          pay_until=until, vat_status="з ПДВ" if s.them.vat else "без ПДВ")
    return date, lines, net, vat, total, number, contract, until


def _title(s, word, number, date, style):
    n = f" № {num('number', number)}" if number else " б/н"
    return f"{word}{n} від {day('date', date, style)}"


def _contract_line(s, contract, style="dots"):
    if contract:
        return f"Договір: № {num('contract_number', contract[0])} від {day('contract_date', contract[1], style)}"
    if s.feature("empty places", 0.6):
        return "Договір: № ____ від «___» __________ 20__ р."
    return None


def _buyer(s, us, words_code="код ЄДРПОУ"):
    text = f"{firm('us', us)}"
    if s.feature("no code of the buyer", 0.3):
        return text
    return f"{text}, {words_code} {code('us_code', us)}"


def _signature_strip(s, date, who):
    """What an exchange of electronic papers adds. The time of signing is not the date of the paper."""
    r = s.rng
    signed = s.later(date, 0, 3)
    t = f"{r.randrange(9, 18):02d}:{r.randrange(60):02d}:{r.randrange(60):02d}"
    return ("\n\n---\nДокумент підписано кваліфікованим електронним підписом\n"
            f"Підписувач: {person('x', who, s.them.key)}, "
            f"{firm('x', s.them)}\nЧас підписання: {signed.strftime('%d.%m.%Y')} {t}\n"
            f"Серійний номер сертифіката: {r.randrange(16 ** 15, 16 ** 16):016X}")


def _quote(s, text, question, answer):
    s.quote = {"question": question, "answer": list(answer), "evidence": text}
    return text


def _valid(s, date, until):
    """The price holds until the last day of payment"""
    n = (until - date).days if until else s.rng.choice([3, 5, 6, 8])
    return _quote(s, f"Ціна з цього рахунка діє {n} {clauses._days(n)}.", "Скільки днів діє ціна з рахунка?", ("int", n))


def _pool(lines):
    """No trial copy of what is being bought already"""
    return clauses.without(clauses.fitting(clauses.GOODS, [l[1] for l in lines]), "trial")


def _start(s):
    n = s.rng.choice([4, 6, 9, 11, 13])
    w = uk.plural(n, "робочий день", "робочі дні", "робочих днів")
    return _quote(s, f"Акт надсилаємо через {n} {w} після завершення робіт.",
                  "Через скільки робочих днів після завершення робіт надсилають акт?", ("int", n))


TERMS = [
    "Рахунок виставлено за попередньою домовленістю з покупцем. Якщо щось указано неточно, напишіть нам.",
    "Просимо звірити назви й кількість до оплати. Зміни після оплати оформлюємо окремим рахунком.",
    "У полі призначення платежу вкажіть номер і дату рахунка, інакше платіж зараховуватимемо довше.",
    "Після оплати повідомте нас листом або телефоном, щоб ми поставили замовлення в чергу.",
    "Копії документів надсилаємо на прохання покупця.",
]
TERMS_GOODS = TERMS + [
    "Відвантажуємо після надходження коштів. Часткове відвантаження можливе за згодою сторін.",
    "Під час отримання перевірте цілість упаковки й кількість місць. Зауваження запишіть у накладній.",
    "Накладну й інші папери передаємо разом із товаром. Просимо повернути один підписаний примірник.",
    "Якщо якоїсь позиції тимчасово немає, пропонуємо заміну рівної якості без зміни ціни.",
    "Представник покупця має бути на місці під час передавання та мати документ, що посвідчує особу.",
    "Транспорт замовляємо окремо, якщо в таблиці немає рядка про доставку.",
]
TERMS_WORK = [t.replace("з покупцем", "із замовником").replace("покупця", "замовника") for t in TERMS] + [
    "Обсяг послуг сторони погодили в заявці. Нові послуги додаємо лише після письмової згоди замовника.",
    "Замовник забезпечує доступ до приміщення або до потрібних файлів у погоджений час.",
    "Якщо дату роботи треба перенести, повідомте нас напередодні до кінця дня.",
    "Дрібні недоліки, знайдені під час здавання, усуваємо одразу й без доплати.",
    "Про перешкоди, які заважають роботі, пишемо замовникові того самого дня.",
    "Відповідальну особу від замовника просимо назвати до початку робіт.",
]


def _long_terms(s, extra, terms=None):
    r = s.rng
    chosen = r.sample(terms or TERMS_GOODS, 8 if s.long else 2)
    texts = chosen + extra
    r.shuffle(texts)
    if s.long:
        return "Умови\n" + "\n".join(f"{i}. {t}" for i, t in enumerate(texts, 1))
    return "\n".join(texts)


# ---------------------------------------------------------------- form 1: the usual form of accounting programs

def form_accounting(s):
    r, us, them = s.rng, s.us, s.them
    date, lines, net, vat, total, number, contract, until = _base(s, goods.TRADES, r.randint(24, 30) if s.long else r.randint(2, 6))
    pay = total
    s.set(pay_now=pay, full_sum=total, payment_kind="повна", vat_sum=vat)
    shown_vat, shown_words, shown_net = vat, words(pay), net
    if s.plant == "words":
        shown_words = words(pay + r.choice([-1, 1]) * r.choice([1000, 3000, 10000]) * 100 if pay > 1200000 else pay + 300000)
        s.planted = {"rule": 1, "values": [uk.money(pay), shown_words]}
    elif s.plant == "vat":
        shown_vat = round(total * 0.2)
        s.planted = {"rule": 2, "values": [uk.money(shown_vat), uk.money(total)]}
        s.also(vat_sum=shown_vat)
    elif s.plant == "sum":
        shown_net = net - lines[-1][4]
        s.planted = {"rule": 3, "values": [uk.money(shown_net), uk.money(total if not them.vat else net)]}
    head, rows = tables.rows_of(lines, bool(them.vat))
    out = []
    if s.feature("payment order sample", 0.6):
        out.append(f"Для платіжної інструкції\nОтримувач: {firm('supplier', them)}\nКод: {code('supplier_code', them)}\n"
                   f"Банк отримувача: {them.bank}" + (f", МФО {them.bank_code}" if s.feature("old bank code", 0.5) else "")
                   + f"\nIBAN: {iban('iban', them, spaced=r.random() < 0.5)}")
    out.append(_title(s, "Рахунок на оплату", number, date, "words"))
    seller = (f"Постачальник: {firm('supplier', them, full=r.random() < 0.5)}, {them.code_word} {code('supplier_code', them)}"
              + (f", ІПН {num('vat_code', them.vat_code)}" if them.vat else "") + f", {place(them)}, тел. "
              + phone(them, "bare" if s.feature("phone without a plus", 0.4) else "plus") + f", п/р {iban('iban', them)} у банку {them.bank}")
    out.append(seller)
    out.append(f"Покупець: {_buyer(s, us)}")
    line = _contract_line(s, contract)
    if line:
        out.append(line)
    out.append(tables.draw("torn" if s.state == "broken" else "bars", head, rows))
    if them.vat:
        out.append(f"Разом без ПДВ: {money('net', shown_net)}\nСума ПДВ: {money('vat_sum', shown_vat)}\n"
                   f"Усього з ПДВ: {money('pay_now', total)}")
    else:
        out.append(f"Разом: {money('pay_now', shown_net if s.plant == 'sum' else total)}\nБез ПДВ")
    out.append(f"Усього найменувань {len(lines)}, на суму {money('pay_now', pay)} грн.\n{uk.capital(shown_words)}"
               + (f"\nУ т. ч. ПДВ: {money('vat_sum', shown_vat)} грн" if them.vat else ". Без ПДВ"))
    texts = clauses.choose(s, _pool(lines), 3 if s.long else 1) + [_valid(s, date, until)]
    out.append(_long_terms(s, texts))
    if until:
        out.append(f"Рахунок дійсний до {day('pay_until', until)} включно")
    out.append(f"Виписав(ла): ____________ {person('x', them.clerk, them.key, style='short')}")
    text = "\n\n".join(out)
    if s.feature("electronic signature strip", 0.25):
        text += _signature_strip(s, date, them.boss if them.legal == "ФОП" else them.clerk)
    s.write = {"job": "purpose", "for": "товар"}
    return text


# ---------------------------------------------------------------- form 2: one cell per line, often a sole trader

def form_service(s):
    r, us, them = s.rng, s.us, s.them
    date, lines, net, vat, total, number, contract, until = _base(s, goods.WORK_TRADES, r.randint(12, 17) if s.long else r.randint(1, 4))
    rest = r.random() < 0.6 and total > 800000
    paid = round(total * r.choice([30, 40, 60]) / 100 / 100) * 100 if rest else 0
    pay = total - paid
    s.set(pay_now=pay, full_sum=total, payment_kind="доплата" if rest else "повна", vat_sum=s.vat_of_total(pay) if rest else vat)
    shown_words, shown_pay, shown_vat, vat_line = words(pay), pay, s.truth["vat_sum"], None
    if s.plant == "words":
        shown_words = words(total if rest else pay + 200000)
        s.planted = {"rule": 1, "values": [uk.money(pay), shown_words]}
    elif s.plant == "vat":
        if them.vat:
            shown_vat = round(pay * 0.2)
            s.planted = {"rule": 2, "values": [uk.money(shown_vat), uk.money(pay)]}
            s.also(vat_sum=shown_vat)
        else:
            vat_line = round(pay / 6)
            s.planted = {"rule": 2, "values": ["без ПДВ", uk.money(vat_line)]}
            s.also(vat_sum=vat_line, vat_status="з ПДВ")
    elif s.plant == "sum" and rest:
        shown_pay = pay + r.choice([100000, 150000, 250000])
        shown_words = words(shown_pay)
        s.planted = {"rule": 3, "values": [uk.money(shown_pay), uk.money(pay)]}
        s.also(pay_now=shown_pay)
    head, rows = tables.rows_of(lines, bool(them.vat))
    out = [_title(s, r.choice(["РАХУНОК-ФАКТУРА", "РАХУНОК"]), number, date, "dots")]
    out[0] += f"\nСума до сплати: {money('pay_now', shown_pay)} грн"
    if until:
        out[0] += f"\nСплатити до: {day('pay_until', until)}"
    left = ["Виконавець", firm("supplier", them), f"{them.code_word}: {code('supplier_code', them)}", place(them),
            f"{mail('x', them)}", f"{phone(them)}"]
    if them.vat:
        left.insert(3, f"ІПН: {num('vat_code', them.vat_code)}")
    right = ["Замовник", firm("us", us)]
    if not s.feature("no code of the buyer", 0.3):
        right.append(f"код ЄДРПОУ: {code('us_code', us)}")
    right.append(place(us))
    out.append(tables.two_columns(left, right, glued=s.state == "broken"))
    line = _contract_line(s, contract, "words")
    if line:
        out.append(line)
    out.append(tables.draw("torn" if s.state == "broken" else "lines", head, rows))
    if them.vat:
        out.append(f"Разом без ПДВ\n{money('net', net)}\nПДВ 20 %\n{money('net_vat', vat)}")
    if rest:
        out.append(f"Вартість послуг\n{money('full_sum', total)}\nСплачено авансом\n{money('paid', paid)}")
    note = (f"у тому числі ПДВ {money('vat_sum', shown_vat)} грн" if them.vat
            else "без ПДВ" + (", платник єдиного податку" if them.legal == "ФОП" else ""))
    out.append(f"До сплати\n{money('pay_now', shown_pay)} грн\n({uk.capital(shown_words)}, {note})"
               + (f"\nПДВ: {money('vat_sum', vat_line)} грн" if vat_line else ""))
    second = ""
    if s.feature("two accounts", 0.35):
        other = uk.iban(them.bank_code, f"2600{r.randrange(10 ** 9, 10 ** 10)}")
        second = f"\nСтарий рахунок {tag('old_iban', other, 'iban', them.key)} закрито, на нього не платити."
    out.append(f"Реквізити для оплати\n{iban('iban', them, spaced=r.random() < 0.5)}\n{them.bank}\n"
               f"Отримувач: {firm('supplier', them)}{second}")
    texts = clauses.choose(s, clauses.SERVICES, 3 if s.long else 1) + [_start(s)]
    out.append(_long_terms(s, texts, TERMS_WORK))
    out.append(f"{them.boss_role()}  ____________  {person('x', them.boss, them.key, style='signed')}")
    text = "\n\n".join(out)
    if s.feature("electronic signature strip", 0.25):
        text += _signature_strip(s, date, them.boss)
    s.write = {"job": "purpose", "for": "послуги"}
    return text


# ---------------------------------------------------------------- form 3: an advance, mostly running text

def form_advance(s):
    r, us, them = s.rng, s.us, s.them
    date, lines, net, vat, total, number, contract, until = _base(s, goods.TRADES, r.randint(14, 20) if s.long else r.randint(2, 4))
    if contract is None:
        cdate = s.earlier(date, 2, 30)
        contract = (s.paper_number(cdate), cdate)
        s.set(contract_number=contract[0], contract_date=cdate)
    if until is None:
        until = s.later(date, 3, 8)
        s.set(pay_until=until)
    percent = r.choice([20, 30, 40, 50, 70])
    pay = round(total * percent / 100)
    s.set(pay_now=pay, full_sum=total, payment_kind="аванс", vat_sum=s.vat_of_total(pay))
    shown_words, shown_percent, shown_vat, shown_until = words(pay), percent, s.truth["vat_sum"], until
    if s.plant == "words":
        shown_words = words(total)
        s.planted = {"rule": 1, "values": [uk.money(pay), shown_words]}
    elif s.plant == "sum":
        shown_percent = percent + 10
        s.planted = {"rule": 3, "values": [f"{shown_percent} %", uk.money(pay)]}
    elif s.plant == "vat" and them.vat:
        shown_vat = round(pay * 0.2)
        s.planted = {"rule": 2, "values": [uk.money(shown_vat), uk.money(pay)]}
        s.also(vat_sum=shown_vat)
    elif s.plant == "date":
        shown_until = until.replace(year=until.year - 1)
        s.planted = {"rule": 4, "values": [uk.date_text(shown_until), uk.date_text(date)]}
        s.also(pay_until=shown_until)
    top = (f"{firm('supplier', them, full=True)}\n{place(them)}\n{them.code_word} {code('supplier_code', them)}"
           + (f", ІПН {num('vat_code', them.vat_code)}" if them.vat else "") + f"\n{iban('iban', them)} в {them.bank}")
    out = [top, _title(s, "РАХУНОК", number, date, "quotes") + "\nна попередню оплату"]
    out.append(f"Платник: {_buyer(s, us)}\nПідстава: договір поставки № {num('contract_number', contract[0])} від "
               f"{day('contract_date', contract[1])}, специфікація № {r.randint(1, 4)}")
    head, rows = tables.rows_of(lines, bool(them.vat))
    out.append(tables.draw("torn" if s.state == "broken" else r.choice(["bars", "lines"]), head, rows))
    whole = f"Повна вартість товару за специфікацією – {money('full_sum', total)} грн"
    whole += f", з них ПДВ {money('net_vat', vat)} грн." if them.vat else ", без ПДВ."
    out.append(f"{whole} За умовами договору покупець перераховує попередню оплату {tag('percent', shown_percent)} %.")
    note = f"у тому числі ПДВ {money('vat_sum', shown_vat)} грн" if them.vat else "без ПДВ"
    out.append(f"До сплати за цим рахунком: {money('pay_now', pay)} грн ({shown_words}), {note}.")
    out.append(f"Кошти просимо перерахувати до {day('pay_until', shown_until, 'words')} включно на рахунок {iban('iban', them)}. "
               "Решту покупець сплачує після отримання товару за окремим рахунком.")
    texts = clauses.choose(s, _pool(lines), 3 if s.long else 1) + [_valid(s, date, until)]
    out.append(_long_terms(s, texts))
    out.append(f"{them.boss_role()} ____________ {person('x', them.boss, them.key, style='signed')}\n"
               f"Виконав(ла): {person('x', them.clerk, them.key, style='short')}, тел. {phone(them, 'bare')}")
    s.write = {"job": "purpose", "for": "товар"}
    return "\n\n".join(out)


FORMS = {"accounting": form_accounting, "service": form_service, "advance": form_advance}
PLANTS = {"accounting": ["words", "vat", "sum", "print"], "service": ["words", "vat", "sum", "print"],
          "advance": ["words", "vat", "sum", "date", "print"]}
