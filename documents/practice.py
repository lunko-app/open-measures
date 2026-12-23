"""Five practice forms, one per kind. They are never scored and their wording stands in no other form."""
import datetime

from . import acts, clauses, contracts, goods, invoices, letters, offers, tables, uk
from .noise import tag
from .sheet import code, day, firm, greeting, iban, mail, money, num, person, phone, place, words


# things that somebody could lease: no paper, paint or windows
LEASED = {name: [g for g in goods.TRADES[name] if g[1] == "шт" and g[2] >= 1200] for name in ("office", "warehouse")}


def invoice(s):
    """An invoice written into the text of a message"""
    r, us, them = s.rng, s.us, s.them
    date, lines, net, vat, total, number, contract, until = invoices._base(s, goods.WORK_TRADES, 9 if s.long else 2)
    s.set(pay_now=total, full_sum=total, payment_kind="повна", vat_sum=vat)
    shown = words(total)
    if s.plant == "words":
        shown = words(total + 1100000)
        s.planted = {"rule": 1, "values": [uk.money(total), shown]}
    named = f"номер {num('number', number)}" if number else "без номера"
    out = [f"{greeting(us.boss, us.key)}, надсилаю рахунок ({named}), виставлений {day('date', date)}."]
    out.append(f"За що платимо{' (ціни без ПДВ)' if vat else ''}:\n" + "\n".join(f"* {n}, {goods.how_many(q, u)}, по {tag('x', uk.money(p), 'sum')}, усього {tag('line', uk.money(t), 'sum')}"
                                             for n, u, q, p, t in lines))
    note = f"податок у ній {money('vat_sum', vat)} грн" if vat else "ПДВ не нараховуємо"
    out.append(f"Разом до оплати {money('pay_now', total)} грн, прописом {shown}; {note}.")
    out.append(f"Кому платити: {firm('supplier', them)}, ідентифікаційний код {code('supplier_code', them)}, рахунок "
               f"{iban('iban', them)}, {them.bank}." + (f" Прошу встигнути до {day('pay_until', until)}." if until else ""))
    if contract:
        out.append(f"Працюємо за договором {num('contract_number', contract[0])}, укладеним {day('contract_date', contract[1])}.")
    n = r.choice([2, 4, 6])
    ev = f"Папери привезу за {n} {uk.days(n)} після оплати."
    s.quote = {"question": "За скільки днів після оплати привезуть папери?", "answer": ["int", n], "evidence": ev}
    out.append(" ".join([ev] + clauses.choose(s, clauses.SERVICES, 1) + (invoices.TERMS_WORK[:6] if s.long else [])))
    out.append(f"{person('x', them.boss, them.key)}, {phone(them)}, {mail('x', them)}")
    s.write = {"job": "purpose", "for": "послуги"}
    return "\n\n".join(out)


def act(s):
    """A monthly act as pairs of name and value"""
    r, us, them = s.rng, s.us, s.them
    month, date, lines, net, vat, total, contract, inv, number, paid = acts._base(s, 6 if s.long else 1)
    shown = acts._plant(s, month, net, vat, total, paid)
    paid = s.truth["paid"]
    pairs = [("Складено:", day("date", date)), ("Місяць:", tag("period", f"{month.month:02d}.{month.year}", "month")),
             ("Хто виконав:", firm("supplier", them)), ("Податковий номер:", code("supplier_code", them)), ("Для кого:", firm("us", us)),
             ("Договір:", f"{num('contract_number', contract[0])} ({day('contract_date', contract[1])})")]
    if inv:
        pairs.append(("Рахунок:", num("invoice_number", inv[0])))
    if s.state == "broken":
        block = "\n".join(a for a, _ in pairs) + "\n" + "\n".join(b for _, b in pairs)
    else:
        block = "\n".join(f"{a} {b}" for a, b in pairs)
    out = [f"Щомісячний акт {num('number', number)}", block]
    out.append("\n".join(f"{n}: {goods.how_many(q, u)}, {tag('line', uk.money(t), 'sum')} грн{' без ПДВ' if vat else ''}" for n, u, q, p, t in lines))
    tail = [f"Ціна разом: {money('act_sum', total)} грн", f"Прописом: {shown['words']}"]
    tail.append(f"Із них ПДВ: {money('vat_sum', shown['vat'])} грн" if vat else "ПДВ: немає")
    if shown["extra_vat"]:
        tail.append(f"Податок на додану вартість: {money('vat_sum', shown['extra_vat'])} грн")
    if paid is not None:
        tail += [f"Уже оплачено: {money('paid', paid)} грн", f"Борг за актом: {money('rest', shown['rest'])} грн"]
    if s.plant == "date":
        tail.append(f"Акт закриває {acts._month_words(shown['month'])}.")
    out.append("\n".join(tail))
    n = r.choice([3, 5, 8])
    ev = f"Акт повертають підписаним за {n} {uk.days(n)}."
    s.quote = {"question": "За скільки днів треба повернути підписаний акт?", "answer": ["int", n], "evidence": ev}
    out.append(" ".join([ev] + clauses.choose(s, clauses.ACTS, 1) + (acts.LONG_NOTES[:6] if s.long else [])))
    s.write = {"job": "purpose", "for": "послуги"}
    return "\n\n".join(out)


def letter(s):
    """An answer to a letter of ours"""
    r, us, them = s.rng, s.us, s.them
    date, contract, until = letters._base(s)
    number = str(r.randrange(20, 400))
    ours = str(r.randrange(20, 400))
    a, b = letters._round(r, 9000, 60000, 50), letters._round(r, 9000, 60000, 50)
    s.set(wants="оплатити борг", number=number, our_number=ours, amount=a + b)
    shown = a + b
    if s.plant == "sum":
        shown = a + b + 200000
        s.planted = {"rule": 3, "values": [uk.money(shown), uk.money(a + b)]}
        s.also(amount=shown)
    elif s.plant == "date":
        until = until.replace(year=until.year - 1)
        s.planted = {"rule": 4, "values": [uk.date_text(until), uk.date_text(date)]}
        s.also(until=until)
    out = [f"{firm('sender', them)} до {firm('us', us)}\nвідповідь на лист {num('our_number', ours)}\nнаш номер {num('number', number)}, {day('date', date, 'words')}"]
    out.append(f"{greeting(us.boss, us.key)}! Ви питали, скільки ще винні за договором {num('contract_number', contract[0])}. "
               f"Маємо дві неоплачені накладні: на {money('part_a', a)} грн і на {money('part_b', b)} грн. Усього Ви винні {money('amount', shown)} грн.")
    out.append(f"Просимо розрахуватися не пізніше {day('until', until)}.")
    n = r.choice([25, 35, 50])
    ev = f"Документи зберігаємо в архіві {n} місяців."
    s.quote = {"question": "Скільки місяців зберігають документи в архіві?", "answer": ["int", n], "evidence": ev}
    out.append(" ".join([ev] + clauses.choose(s, clauses.LETTERS, 1) + (letters.BACKGROUND[:9] if s.long else [])))
    out.append(f"{them.boss_role()} {person('signed_by', them.boss, them.key)}\nПитання до: {person('contact', them.clerk, them.key, style='short')}, {phone(them)}")
    s.write = {"job": "reply", "decision": "Сплатимо все одним платежем у п'ятницю.", "must": [["п'ятниц", "п’ятниц", "пятниц"], ["одним", "повністю", "усю", "всю"]]}
    return "\n\n".join(out)


def contract(s):
    """A lease of equipment"""
    r, us, them = s.rng, s.us, s.them
    date, lines, net, vat, price, percent, kind, pay, until, notice, number = contracts._base(s, LEASED, 5 if s.long else 1)
    shown = contracts._plant(s, price, vat, percent, until)
    d = s.truth["delivery_days"]
    fine = contracts._fine(s)
    out = [f"Угода оренди {num('number', number)}\n{them.town}, {day('date', date)}",
           tables.two_columns(["Орендодавець", firm("party", them), f"код {code('party_code', them)}", place(them)],
                              ["Орендар", firm("us", us), f"код {code('us_code', us)}", place(us)], s.state == "broken"),
           "А. Що здають: " + "; ".join(f"{n}, {goods.how_many(q, u)}" for n, u, q, _, _ in lines) + ".",
           f"Б. Гроші. За весь строк орендар платить {money('price', price)} грн, прописом {shown['words']}"
           + contracts._vat_words(s, shown["vat"], shown["extra"]) + "."
           + (f" Аванс – {tag('percent', percent)} %, або {money('advance', shown['advance'])} грн." if percent else " Авансу немає.")
           + f" Останній платіж – за {pay} {contracts.DAYS_OF[kind]} після передавання речей. Платити на {iban('iban', them)}, {them.bank}.",
           f"В. Строки. Речі привозять за {d} {uk.days(d)}. Угода чинна по {day('valid_until', shown['until'])}. "
           + (f"Далі вона подовжується сама, якщо за {notice} {uk.days(notice)} ніхто не відмовився." if notice else "Далі сама вона не подовжується."),
           "Г. Інше. " + " ".join([fine] + clauses.choose(s, clauses.CONTRACTS_GOODS, 1) + (contracts.GENERAL[:16] if s.long else contracts.GENERAL[:4])),
           f"Підписи: {person('x', them.boss, them.key, style='short')}, {person('x', us.boss, us.key, style='short')}"]
    contracts._reply(s, pay)
    return "\n\n".join(out)


def offer(s):
    """A price sent in a short message"""
    r, us, them = s.rng, s.us, s.them
    date, until, mode, currency, prepay, days, delivery = offers._base(s)
    sign = offers.SIGN[currency]
    name, unit, low, high = r.choice(offers.CHEAP)
    big = offers._price(r, low, high, currency)
    small = offers._cheaper(big, 9)
    qty = r.randint(16, 48)
    total = qty * small
    least = r.choice([4, 6])
    s.set(unit_price=small, total=total, min_order=least)
    shown = offers._plant(s, date, until, mode, currency, small, total)
    out = [f"{day('date', date)}. {firm('supplier', them)} – {firm('us', us)}",
           f"Вітаю! Рахую Вам «{name}», {tag('qty', qty)} {unit}. Уроздріб {tag('x', uk.money(big), 'sum')} {sign}, а від 15 {unit} віддаємо по "
           f"{money('unit_price', small)} {sign}. Виходить {money('total', shown['total'])} {sign}"
           + (f", прописом {shown['words']}" if shown["words"] else "") + offers._vat_tail(shown, mode, sign) + ".",
           f"{offers.VAT_NOTE[mode]} Менш як {least} {unit} не продаємо. " + (f"Наперед – {prepay} %. " if prepay else "Наперед нічого. ")
           + f"Чекати {days} {uk.days(days)}. {offers.DELIVERY[delivery]}",
           " ".join([offers._answer_time(s)] + clauses.choose(s, clauses.GOODS, 1) + (offers.ABOUT[:16] if s.long else [])),
           f"Якщо згодні на {money('total', shown['total'])} {sign}, відпишіть одним словом.",
           f"Ціна в силі до {day('valid_until', shown['until'])}.\n{person('x', them.clerk, them.key)}, {phone(them)}"]
    offers._reply(s, qty)
    return "\n\n".join(out)


FORMS = {"invoice": invoice, "act": act, "letter": letter, "contract": contract, "offer": offer}
# (state of the short paper is clean, the long one is damaged) sort of damage and planted contradiction of the one that has it
PLAN = {"invoice": ("letters", None, "words"), "act": ("broken", "vat", None), "letter": ("letters", None, "date"),
        "contract": ("broken", "sum", None), "offer": ("letters", None, "print")}
