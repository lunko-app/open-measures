"""Letters: a formal claim on letterhead, a notice about changes, an e-mail."""
import datetime

from . import clauses, goods, tables, uk
from .names import BANKS, DAT
from .sheet import code, day, firm, greeting, iban, mail, money, num, person, phone, place, tag, words

WANTS = ["оплатити борг", "перенести строк", "нові реквізити", "нова ціна", "надіслати документи", "претензія"]
FIELDS = [
    ("wants", "choice:" + "|".join(WANTS), "money", "чого хоче автор листа: " + ", ".join(f"«{w}»" for w in WANTS)),
    ("until", "date", "money", "до якої дати просять сплатити, зробити або відповісти; якщо просять перенести строк – нова дата; null, якщо не вказано"),
    ("amount", "sum", "money", "головна сума листа: борг, сума, яку просять повернути, сума акта або нова ціна; null, якщо суми немає"),
    ("new_iban", "iban", "money", "новий рахунок, якщо лист повідомляє про зміну рахунка; інакше null"),
    ("sender", "firm", "file", "хто надіслав лист: форма і назва або ФОП і повне ім'я"),
    ("number", "number", "file", "вихідний номер листа; null, якщо немає"),
    ("date", "date", "file", "дата листа"),
    ("our_number", "number", "file", "номер нашого листа, на який відповідають; null, якщо немає"),
    ("contract_number", "number", "file", "номер договору, про який ідеться; null, якщо не названо"),
    ("signed_by", "person", "file", "хто підписав лист: прізвище та ім'я"),
    ("contact", "person", "file", "виконавець листа або контактна особа: прізвище; null, якщо окремо не названо"),
]

# sentences that fit any sender
BACKGROUND = [
    "Ми цінуємо спільну роботу й хочемо зберегти звичний порядок розрахунків.",
    "Попередні листи ми надсилали на ту саму електронну адресу, повідомлень про помилку доставки не було.",
    "Просимо передати цей лист відповідальній особі, якщо питання вирішує інший працівник.",
    "Договір діє далі, і ми розраховуємо на спільну роботу.",
    "Домовленості, досягнуті телефоном, просимо підтверджувати письмово, щоб уникнути непорозумінь.",
    "Про зміну відповідальних осіб просимо повідомляти окремим листом.",
    "Акт звірки за попередній квартал обидві сторони підписали без зауважень.",
    "Якщо у Вас виникнуть запитання щодо цього листа, пишіть або телефонуйте в робочий час.",
    "Відповісти можна й електронною поштою.",
]
ON_PAPER = [
    "Цей лист складено у двох примірниках, один лишається в нас.",
    "У відповіді просимо послатися на дату цього листа.",
]
SELLER = [
    "Цього року ми виконали всі Ваші замовлення без зауважень щодо кількості та якості.",
    "Ми готові надати копії накладних, рахунків та актів на першу Вашу вимогу.",
    "Наступне Ваше замовлення ми вже внесли до графіка.",
]
REMINDER = [
    "Бухгалтерія звірила дані за накладними та банківськими виписками, розбіжностей немає.",
    "Якщо лист розминувся з Вашою відповіддю, просимо вибачити за зайве нагадування.",
]
BUYER = [
    "Досі Ваші поставки приходили в погоджений час, і ми це цінуємо.",
    "Ми й далі плануємо замовляти товар у Вас.",
    "Решту зобов'язань за договором ми виконуємо в строк.",
]
YEAR_END = "Ми розуміємо, що наприкінці року навантаження на бухгалтерію зростає."


def _background(s, wants, date, by_mail=False):
    """What this very sender could write"""
    out = list(BACKGROUND)
    if not by_mail:
        out += ON_PAPER
    out += BUYER if wants in ("претензія", "перенести строк") else SELLER
    if wants in ("оплатити борг", "надіслати документи"):
        out += REMINDER
        if date.month >= 11:
            out.append(YEAR_END)
    return out


def _round(rng, low, high, step=100):
    return rng.randrange(low, high, step) * 100


def _base(s):
    r = s.rng
    date = s.workday(datetime.date(2026, 9, 1), datetime.date(2026, 12, 18))
    cdate = s.earlier(date, 40, 500)
    contract = (s.paper_number(cdate), cdate)
    until = s.later(date, 5, 20)
    s.set(sender=s.them.short, date=date, until=until, contract_number=contract[0], new_iban=None,
          signed_by=s.them.boss.full(), contact=s.them.clerk.short())
    return date, contract, until


def _head(s):
    them = s.them
    return (f"{firm('sender', them, full=True)}\n{place(them)}\n{them.code_word} {code('sender_code', them)}, тел. {phone(them)}, "
            f"{mail('x', them)}")


def _numbers(s, date):
    r = s.rng
    number = f"{r.randrange(11, 950)}" + r.choice(["", f"/{date.month:02d}"])
    s.set(number=number)
    line = f"Вих. № {num('number', number)} від {day('date', date)}"
    if r.random() < 0.55:
        odate = s.earlier(date, 3, 20)
        ours = f"{r.randrange(11, 950)}" + r.choice(["", f"/{odate.month:02d}", "-В"])
        s.set(our_number=ours)
        s.features.add("two letter numbers")
        return line + f"\nНа № {num('our_number', ours)} від {day('our_date', odate)}"
    s.set(our_number=None)
    if s.feature("empty places", 0.6):
        line += "\nНа № ________ від ____________"
    return line


def _signature(s, by_clerk=False):
    them = s.them
    role = "Головний бухгалтер" if by_clerk else them.boss_role()
    who = them.clerk if by_clerk else them.boss
    if by_clerk:
        s.features.add("signed not by the director")
        s.set(signed_by=who.full())
    return f"З повагою\n{role} ____________ {person('signed_by', who, them.key, style='signed')}"


def _filler(s, wants, date, by_mail=False):
    return s.rng.sample(_background(s, wants, date, by_mail), 9 if s.long else 1)


REPLIES = {
    "оплатити борг": ("Борг сплатимо двома частинами: першу половину цього тижня, другу – наступного.",
                      [["двома частинами", "дві частини", "двома платежами", "частинами", "половин"], ["тижн"]]),
    "претензія": ("Пошкоджений товар замінимо за свій рахунок, старий заберемо самі.",
                  [["замін"], ["забер", "вивез"]]),
    "перенести строк": ("Погоджуємося перенести строк, але просимо більше його не змінювати.",
                        [["погоджу", "згодн", "не заперечу"], ["строк", "термін"]]),
    "нові реквізити": ("Спершу зателефонуємо за номером із договору й перевіримо новий рахунок; доти платежів не буде.",
                       [["телефон", "дзвін", "зателефон"], ["перевір", "підтверд", "звір"]]),
    "нова ціна": ("Просимо лишити стару ціну до кінця кварталу.",
                  [["стар", "попередн", "чинн", "незмінн"], ["кварт"]]),
    "надіслати документи": ("Підписаний примірник надішлемо завтра кур'єром.",
                            [["кур'єр", "кур’єр", "курєр"], ["завтра"]]),
}


def _reply(s, wants):
    decision, must = REPLIES[wants]
    s.write = {"job": "reply", "decision": decision, "must": must}


# ---------------------------------------------------------------- form 1: a claim on letterhead

def form_claim(s):
    r, us, them = s.rng, s.us, s.them
    date, contract, until = _base(s)
    wants = r.choice(["оплатити борг", "оплатити борг", "претензія"]) if s.plant != "sum" else "оплатити борг"
    full = _round(r, 18000, 260000, 50)
    paid = round(full * r.choice([25, 40, 60]) / 100 / 100) * 100 if wants == "оплатити борг" else 0
    amount = full - paid if paid else round(full * r.choice([5, 8, 12]) / 100 / 100) * 100
    s.set(wants=wants, amount=amount)
    shown, shown_words, shown_until = amount, words(amount), until
    vat_note = ""
    if s.plant == "words":
        shown_words = words(full if paid else amount + 270000)
        s.planted = {"rule": 1, "values": [uk.money(amount), shown_words]}
        if not paid:
            s.also(amount=amount + 270000)
    elif s.plant == "sum":
        shown = amount + r.choice([90000, 180000, 270000])
        shown_words = words(shown)
        s.planted = {"rule": 3, "values": [uk.money(shown), uk.money(full - paid)]}
        s.also(amount=shown)
    elif s.plant == "date":
        shown_until = until.replace(year=until.year - 1)
        s.planted = {"rule": 4, "values": [uk.date_text(shown_until), uk.date_text(date)]}
        s.also(until=shown_until)
    elif s.plant == "vat":
        vat_note = f", у тому числі ПДВ {money('vat', round(amount * 0.2) if them.vat else round(amount / 6))} грн"
        if not them.vat:
            vat_note += " (ми не є платником ПДВ, тому ціни без ПДВ)"
        s.planted = {"rule": 2, "values": [uk.money(round(amount * 0.2)), uk.money(amount)] if them.vat else ["без ПДВ", uk.money(round(amount / 6))]}
    elif them.vat and r.random() < 0.6:
        vat_note = f", у тому числі ПДВ {money('vat', round(amount / 6))} грн"
    to = ["Директорці" if us.boss.woman else "Директорові", firm("us", us), person("x", us.boss, us.key, DAT)]
    out = [tables.two_columns(_head(s).split("\n"), to, s.state == "broken"), _numbers(s, date)]
    out.append(("Про борг за договором № " if paid else "Претензія за договором № ") + num("contract_number", contract[0]))
    out.append(greeting(us.boss, us.key) + "!")
    body = [f"За договором № {num('contract_number', contract[0])} від {day('contract_date', contract[1], 'words')} "
            + (f"ми передали Вам товар на суму {money('full', full)} грн. Станом на {day('date', date)} Ви сплатили "
               f"{money('paid', paid)} грн. Борг становить {money('amount', shown)} грн ({shown_words}){vat_note}." if paid else
               f"ми отримали від Вас товар на суму {money('full', full)} грн. Під час приймання ми побачили, що частину "
               f"товару пошкоджено. Вартість пошкодженого – {money('amount', shown)} грн ({shown_words}){vat_note}.")]
    pct = r.choice(["0,05", "0,1", "0,2"])
    fine = f"За кожен день затримки договір передбачає пеню {pct} % простроченої суми."
    s.quote = {"question": "Яку пеню за день затримки передбачає договір?", "answer": ["percent", float(pct.replace(",", "."))], "evidence": fine}
    if paid:
        body.append(f"Просимо сплатити борг до {day('until', shown_until, 'words')} на рахунок {iban('iban', them)} в {them.bank}.")
        s.features.add("an account that did not change")
    else:
        body.append(f"Просимо повернути цю суму або замінити товар до {day('until', shown_until, 'words')}. "
                    "Акт про невідповідність товару додаємо.")
    extra = [fine] + clauses.choose(s, clauses.LETTERS, 2 if s.long else 1) + _filler(s, wants, date)
    r.shuffle(extra)
    body += [" ".join(extra[i:i + 3]) for i in range(0, len(extra), 3)]
    out.append("\n\n".join(body))
    signature = _signature(s, by_clerk=them.legal != "ФОП" and r.random() < 0.35).split("\n")
    out.append(tables.two_columns(signature, [f"Вик.: {person('contact', them.clerk, them.key, style='short')}", f"тел. {phone(them)}"],
                                  s.state == "broken"))
    _reply(s, wants)
    return "\n\n".join(out)


# ---------------------------------------------------------------- form 2: a notice about a change

def form_change(s):
    r, us, them = s.rng, s.us, s.them
    date, contract, until = _base(s)
    pool = {"words": ["нова ціна", "перенести строк"], "sum": ["нова ціна"], "date": ["нові реквізити", "нова ціна", "перенести строк"],
            "vat": ["нова ціна"], "print": ["перенести строк"]}
    wants = r.choice(pool.get(s.plant, ["нові реквізити", "нові реквізити", "нова ціна", "перенести строк"]))
    start = (until.replace(day=1) + datetime.timedelta(days=32)).replace(day=1)
    out = [tables.two_columns(_head(s).split("\n"), [firm("us", us), place(us), mail("x", us)], s.state == "broken"), _numbers(s, date),
           "ПОВІДОМЛЕННЯ" if wants != "перенести строк" else "Про строк оплати",
           greeting(us.boss, us.key) + "!"]
    s.set(wants=wants)
    if wants == "нові реквізити":
        shown_start = start.replace(year=start.year - 1) if s.plant == "date" else start
        if s.plant == "date":
            s.planted = {"rule": 4, "values": [uk.date_text(shown_start), uk.date_text(date)]}
        new_bank, bank_code = r.choice([b for b in BANKS if b[1] != them.bank_code])
        new = uk.iban(bank_code, f"2600{r.randrange(10 ** 9, 10 ** 10)}")
        s.set(amount=None, new_iban=new)
        s.features.add("old account beside the new one")
        body = [f"Ми змінили банк. За договором № {num('contract_number', contract[0])} від {day('contract_date', contract[1])} просимо "
                f"з {day('start', shown_start, 'words')} платити лише на новий рахунок.",
                f"Новий рахунок:\n{tag('new_iban', new, 'iban', them.key)}\n{new_bank}\nОтримувач: {firm('sender', them)}, {them.code_word} {code('sender_code', them)}",
                f"Попередній рахунок {iban('iban', them)} діє до цього дня, потім ми його закриємо.",
                f"Просимо письмово підтвердити отримання цього листа до {day('until', until)}."]
    elif wants == "нова ціна":
        name, unit, low, high = r.choice([g for g in goods.GOODS if g[2] > 500])
        one = goods.per_one(unit)
        old = goods.price(r, low, high)
        up = r.choice([5, 8, 10, 12, 15])
        new = round(old * (100 + up) / 100 / 100) * 100
        up_shown = round((new - old) / old * 100)
        shown_start, shown_words, vat = start, words(new), ""
        if s.plant == "words":
            other = new + r.choice([30000, 50000, 90000])
            shown_words = words(other)
            s.planted = {"rule": 1, "values": [uk.money(new), shown_words]}
            s.also(amount=other)
        elif s.plant == "sum":
            up_shown += r.choice([10, 15, 20])
            s.planted = {"rule": 3, "values": [f"{up_shown} %", uk.money(new)]}
        elif s.plant == "date":
            shown_start = start.replace(year=start.year - 1)
            s.planted = {"rule": 4, "values": [uk.date_text(shown_start), uk.date_text(date)]}
        elif s.plant == "vat":
            vat = (f" Ціна з ПДВ, податок у ній {money('vat', round(new * 0.2))} грн." if them.vat else
                   f" Ми не платимо ПДВ. ПДВ у ціні – {money('vat', round(new / 6))} грн.")
            s.planted = {"rule": 2, "values": [uk.money(round(new * 0.2)), uk.money(new)] if them.vat else ["без ПДВ", uk.money(round(new / 6))]}
        elif them.vat:
            vat = " Ціна вказана з ПДВ."
        s.set(amount=new, new_iban=None)
        body = [f"Повідомляємо, що з {day('start', shown_start, 'words')} за договором № {num('contract_number', contract[0])} від "
                f"{day('contract_date', contract[1])} змінюється ціна на товар «{name}».",
                f"Чинна ціна: {money('old', old)} грн {one}.\nНова ціна: {money('amount', new)} грн {one} ({shown_words}), "
                f"тобто на {tag('percent', up_shown)} % більше.{vat}",
                f"Якщо нова ціна Вам не підходить, просимо написати про це до {day('until', until)}."]
    else:
        amount = _round(r, 9000, 190000, 50)
        inv = s.earlier(date, 5, 30)
        first = s.later(date, 1, 4)
        new_until = until
        shown_words = words(amount)
        if s.plant == "words":
            other = amount - 200000 if amount > 1500000 else amount + 450000
            shown_words = words(other)
            s.planted = {"rule": 1, "values": [uk.money(amount), shown_words]}
            s.also(amount=other)
        elif s.plant == "date":
            new_until = until.replace(year=until.year - 1)
            s.planted = {"rule": 4, "values": [uk.date_text(new_until), uk.date_text(first)]}
            s.also(until=new_until)
        s.set(amount=amount)
        s.features.add("two dates of payment")
        body = [f"За договором № {num('contract_number', contract[0])} від {day('contract_date', contract[1])} ми маємо сплатити Вам "
                f"{money('amount', amount)} грн ({shown_words}) за рахунком № {num('invoice', s.paper_number(inv))} від {day('invoice_date', inv)}. "
                f"Строк оплати настає {day('first', first)}.",
                f"Просимо перенести строк оплати на {day('until', new_until, 'words')}. Кошти від нашого замовника надійдуть пізніше, "
                "ніж ми очікували.",
                f"Суму {money('amount', amount)} грн сплатимо одним платежем."]
    if wants == "перенести строк":
        n = r.choice([2, 3, 4])
        promise = f"Якщо не встигнемо й до нового строку, попередимо за {n} {uk.days(n)}."
        s.quote = {"question": "За скільки днів обіцяють попередити, якщо не встигнуть і до нового строку?", "answer": ["int", n], "evidence": promise}
    else:
        n = r.choice([10, 14, 20, 30])
        promise = f"Про наступну зміну умов попередимо щонайменше за {n} календарних днів."
        s.quote = {"question": "Щонайменше за скільки днів обіцяють попередити про наступну зміну умов?", "answer": ["int", n], "evidence": promise}
    extra = [promise] + clauses.choose(s, clauses.LETTERS, 2 if s.long else 1) + _filler(s, wants, date)
    r.shuffle(extra)
    body += [" ".join(extra[i:i + 3]) for i in range(0, len(extra), 3)]
    out.append("\n\n".join(body))
    out.append(tables.two_columns(_signature(s).split("\n"), [f"Контактна особа: {person('contact', them.clerk, them.key, style='short')}", phone(them)],
                                  s.state == "broken"))
    _reply(s, wants)
    return "\n\n".join(out)


# ---------------------------------------------------------------- form 3: an e-mail with the earlier one below

def form_mail(s):
    r, us, them = s.rng, s.us, s.them
    date, contract, until = _base(s)
    wants = r.choice(["надіслати документи", "надіслати документи", "оплатити борг", "перенести строк"])
    if s.plant in ("sum",):
        wants = "оплатити борг"
    if s.plant == "date":
        wants = "надіслати документи"
    s.set(wants=wants, number=None, our_number=None, signed_by=them.clerk.full(), contact=them.clerk.short())
    s.also(contact=None)            # the one who signs is the only one named
    s.features |= {"signed not by the director", "no letter number"}
    month = (date.replace(day=1) - datetime.timedelta(days=1)).replace(day=1)
    from .acts import MONTH_NAMES
    a, b = _round(r, 3000, 60000, 50), _round(r, 3000, 60000, 50)
    while a == b:
        b = _round(r, 3000, 60000, 50)
    amount = a + b
    shown, shown_words, shown_month = amount, words(amount), month
    if s.plant == "words":
        other = amount + r.choice([100000, 200000, 700000])
        shown_words = words(other)
        s.planted = {"rule": 1, "values": [uk.money(amount), shown_words]}
        if wants != "оплатити борг":
            s.also(amount=other)
    elif s.plant == "sum":
        shown = amount + r.choice([100000, 150000])
        shown_words = words(shown)
        s.planted = {"rule": 3, "values": [uk.money(shown), uk.money(amount)]}
        s.also(amount=shown)
    elif s.plant == "date":
        shown_month = (month - datetime.timedelta(days=40)).replace(day=1)
        s.planted = {"rule": 4, "values": [MONTH_NAMES[shown_month.month - 1], MONTH_NAMES[month.month - 1]]}
    s.set(amount=amount)
    clock = f"{r.randrange(8, 18)}:{r.randrange(60):02d}"
    subject = {"надіслати документи": "Акт за " + tag("month", MONTH_NAMES[month.month - 1], "month"), "оплатити борг": "Неоплачені рахунки",
               "перенести строк": "Прохання про відтермінування"}[wants]
    head = [("Від:", f"{person('contact', them.clerk, them.key, style='short')} <{mail('x', them)}>"), ("Кому:", mail("x", us)),
            ("Дата:", f"{day('date', date)} {clock}"),
            ("Тема:", f"{subject}, договір № {num('contract_number', contract[0])}, {money('amount', shown)} грн")]
    if s.state == "broken":
        out = ["\n".join(a for a, _ in head) + "\n" + "\n".join(b for _, b in head)]
    else:
        out = ["\n".join(f"{a} {b}" for a, b in head)]
    first = us.boss.address()
    out.append(tag("x", f"Добрий день, {first}", "greeting", us.key) + "!")
    if wants == "надіслати документи":
        body = [f"Нагадую про акт за {tag('month', MONTH_NAMES[shown_month.month - 1], 'month')} {shown_month.year} року до договору № "
                f"{num('contract_number', contract[0])} від {day('contract_date', contract[1])}. Підписаний Вами примірник до нас ще не надійшов.",
                f"Сума за актом – {money('amount', shown)} грн ({shown_words}).",
                f"Надішліть його, будь ласка, до {day('until', until)}."]
    elif wants == "оплатити борг":
        body = [f"За договором № {num('contract_number', contract[0])} від {day('contract_date', contract[1])} лишилися неоплаченими два рахунки: "
                f"на {money('part_a', a)} грн і на {money('part_b', b)} грн.",
                f"Разом це {money('amount', shown)} грн ({shown_words}).",
                f"Сплатіть, будь ласка, до {day('until', until, 'words')}. Рахунок для оплати той самий, що в договорі."]
    else:
        body = [f"За договором № {num('contract_number', contract[0])} від {day('contract_date', contract[1])} ми винні Вам "
                f"{money('amount', shown)} грн ({shown_words}).",
                f"Просимо зачекати з оплатою до {day('until', until, 'words')}: банк затримує наш платіж."]
    t = f"{r.randrange(10, 17)}:{r.choice(['00', '15', '30', '45'])}"
    courier = f"Кур'єр із паперами може під'їхати до Вас найближчого четверга {uk.at(t)}."
    s.quote = {"question": "О котрій годині може під'їхати кур'єр?", "answer": ["time", t], "evidence": courier}
    pool = {k: v for k, v in clauses.LETTERS.items() if k not in ("post", "meeting")}
    extra = [courier] + clauses.choose(s, pool, 1) + _filler(s, wants, date, by_mail=True)
    r.shuffle(extra)
    body += [" ".join(extra[i:i + 3]) for i in range(0, len(extra), 3)]
    out.append("\n\n".join(body))
    out.append(tables.two_columns(["Гарного дня!", person("signed_by", them.clerk, them.key, style="full")], [firm("sender", them), f"тел. {phone(them)}"],
                                  s.state == "broken"))
    old = s.earlier(date, 4, 12)
    other = _round(r, 2000, 40000, 50)
    out.append(f"{uk.date_text(old)}, {person('x', us.clerk, us.key, style='short')}, {firm('us', us)}:\n> Добрий день! Оплату "
               f"{uk.money(other)} грн за попередній рахунок ми провели {uk.date_text(s.earlier(old, 1, 4))}.\n"
               f"> Решту паперів подивимося після {uk.date_text(s.later(old, 5, 9))}.")
    s.features.add("earlier message below")
    _reply(s, wants)
    return "\n\n".join(out)


FORMS = {"claim": form_claim, "change": form_change, "mail": form_mail}
PLANTS = {"claim": ["words", "vat", "sum", "date", "print"], "change": ["words", "vat", "sum", "date", "print"],
          "mail": ["words", "sum", "date", "print"]}
