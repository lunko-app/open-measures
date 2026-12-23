"""Contracts: supply, services, and an amendment to an older contract."""
import datetime

from . import clauses, goods, tables, uk
from .sheet import code, day, firm, iban, mail, money, num, person, phone, place, tag, words

FIELDS = [
    ("price", "sum", "money", "ціна договору"),
    ("vat_status", "choice:з ПДВ|без ПДВ", "money", "«з ПДВ» або «без ПДВ»"),
    ("advance_percent", "int", "money", "аванс у відсотках від ціни; null, якщо авансу немає"),
    ("pay_days", "int", "money", "скільки днів є на оплату після отримання товару або підписання акта"),
    ("pay_days_kind", "choice:банківські|робочі|календарні", "money", "які це дні: «банківські», «робочі» або «календарні»"),
    ("delivery_days", "int", "money", "за скільки днів друга сторона має поставити товар або надати послуги"),
    ("valid_until", "date", "money", "останній день дії договору"),
    ("prolongs", "choice:так|ні", "money", "чи продовжується договір сам, якщо ніхто не заперечив: «так» або «ні»"),
    ("notice_days", "int", "money", "за скільки днів до кінця треба попередити, щоб договір не продовжився; null, якщо сам він не продовжується"),
    ("iban", "iban", "money", "рахунок другої сторони (не ТОВ «Вербовий Міст»)"),
    ("number", "number", "file", "номер договору"),
    ("date", "date", "file", "дата договору"),
    ("party", "firm", "file", "друга сторона (не ТОВ «Вербовий Міст»): форма і назва або ФОП і повне ім'я"),
    ("party_code", "code", "file", "код другої сторони: 8 цифр ЄДРПОУ або 10 цифр РНОКПП"),
]
AMENDMENT_FIELDS = [
    ("clause", "number", "money", "номер пункту договору, у якому міняється ціна"),
    ("old_price", "sum", "money", "ціна, яка була до зміни"),
    ("new_price", "sum", "money", "нова ціна"),
    ("vat_status", "choice:з ПДВ|без ПДВ", "money", "«з ПДВ» або «без ПДВ»"),
    ("new_until", "date", "money", "новий останній день дії договору; null, якщо строк не міняється"),
    ("from_date", "date", "money", "з якої дати діють зміни"),
    ("number", "number", "file", "номер додаткової угоди"),
    ("date", "date", "file", "дата додаткової угоди"),
    ("contract_number", "number", "file", "номер договору, який змінюють"),
    ("contract_date", "date", "file", "дата договору, який змінюють"),
    ("party", "firm", "file", "друга сторона (не ТОВ «Вербовий Міст»): форма і назва або ФОП і повне ім'я"),
    ("party_code", "code", "file", "код другої сторони: 8 цифр ЄДРПОУ або 10 цифр РНОКПП"),
]

GENERAL = [
    "Сторони виконують цей договір добросовісно та вчасно попереджають одна одну про все, що може вплинути на строки й якість.",
    "Зміни до договору оформлюють письмово. Усні домовленості, листування в месенджерах і телефонні розмови договору не змінюють.",
    "Жодна сторона не передає своїх прав та обов'язків за цим договором третім особам без письмової згоди другої сторони.",
    "Спори сторони спершу вирішують переговорами. Якщо домовитися не вдалося, спір розглядає суд за місцезнаходженням відповідача.",
    "Сторони звільняються від відповідальності, якщо виконанню завадили обставини, яких вони не могли передбачити й відвернути. "
    "Сторона, для якої настали такі обставини, письмово повідомляє про це другу сторону й додає підтвердження.",
    "Представники сторін підтверджують, що мають повноваження підписати цей договір і що ці повноваження ніхто не обмежив.",
    "Повідомлення за цим договором надсилають на електронні адреси, вказані в реквізитах. Повідомлення вважають отриманим наступного робочого дня.",
    "Якщо окрема умова договору втратить силу, решта умов діє далі. Сторони замінять таку умову новою, найближчою за змістом.",
    "Договір складено українською мовою у двох примірниках однакової сили, по одному для кожної сторони.",
    "Сторони не розголошують відомостей, які отримали одна від одної, крім випадків, коли цього вимагає закон.",
    "Сторони обробляють персональні дані представників лише для виконання цього договору й дбають про їхній захист.",
    "Про зміну адреси, рахунка, керівника чи статусу платника податку сторона повідомляє другу сторону письмово.",
    "Акти звірки сторони складають на прохання будь-якої з них. Незгоду з даними акта сторона пояснює письмово.",
    "Відступати від істотних умов цього договору без додаткової угоди сторони не можуть.",
    "Жодна зі сторін не пропонує й не приймає неправомірної вигоди у зв'язку з цим договором.",
    "Після закінчення договору сторони завершують розрахунки за все, що передано чи зроблено до того дня.",
    "Заголовки розділів наведено для зручності, на зміст умов вони не впливають.",
    "Оплата вважається зробленою в день, коли кошти надійшли на рахунок одержувача.",
]
SUPPLY = [
    "Якість товару відповідає технічним умовам виробника. На вимогу Покупця Постачальник надає копії документів про якість.",
    "Товар передають у цілій упаковці, яка захищає його під час перевезення. Упаковка поверненню не підлягає.",
    "Приймання за кількістю відбувається в день передавання, за якістю – після розпакування. Приховані недоліки фіксують окремим актом.",
    "Право власності та ризик випадкового пошкодження переходять до Покупця в момент підписання видаткової накладної.",
    "Якщо товар не відповідає специфікації, Постачальник замінює його за свій рахунок або повертає сплачені за нього кошти.",
    "Дату й годину передавання сторони погоджують телефоном. Представник Покупця має довіреність і документ, що посвідчує особу.",
    "Разом із товаром Постачальник передає рахунок, видаткову накладну та інструкцію українською мовою.",
    "Постачальник може передати товар частинами, якщо Покупець на це погодився. Кожну частину оформлюють окремою накладною.",
    "Покупець оглядає товар у присутності представника Постачальника та записує зауваження в накладній.",
    "Якщо Покупець відмовляється прийняти якісний товар, він відшкодовує витрати на простій та зворотне перевезення.",
]
SERVICES = [
    "Виконавець надає послуги своїми силами та своїм інструментом, якщо в заявці не сказано іншого.",
    "Замовник надає доступ до приміщень, електроенергію та відомості, потрібні для роботи.",
    "Час виконання робіт уточнюють за заявками Замовника. Заявку подають електронною поштою.",
    "Виконавець дотримується правил безпеки, пожежних правил і внутрішнього розпорядку Замовника.",
    "Результат послуг сторони фіксують актом, який Виконавець складає після завершення роботи.",
    "Якщо Замовник має зауваження до послуг, він перелічує їх письмово, а Виконавець усуває недоліки без додаткової плати.",
    "За роботу своїх працівників Виконавець відповідає сам.",
    "Замовник може будь-коли перевірити, як ідуть роботи, не втручаючись у діяльність Виконавця.",
    "Виконавець відшкодовує шкоду, якої завдав майну Замовника з власної вини.",
    "Якщо Замовник відмовляється від частини послуг, він платить лише за те, що вже зроблено.",
]


def _vat_words(s, shown, extra=None):
    if s.them.vat:
        return f", у тому числі ПДВ {money('vat', shown)} грн"
    tail = ", без ПДВ"
    if extra:
        tail += f", у тому числі ПДВ {money('vat', extra)} грн"
    return tail


def _base(s, trades, count):
    r = s.rng
    date = s.workday(datetime.date(2026, 3, 2), datetime.date(2026, 11, 27))
    lines, net, vat, price = goods.order(r, trades, count, s.them.vat, dear=20, months=0)
    percent = r.choice([20, 25, 30, 40, 50]) if r.random() < 0.65 or s.plant == "sum" else None
    kind = r.choice(["банківські", "банківські", "робочі", "календарні"])
    pay = r.choice([5, 7, 10, 15, 20, 30])
    until = datetime.date(2026, 12, 31) if r.random() < 0.6 else datetime.date(2027, r.choice([3, 6, 9]), 30)
    prolongs = r.random() < 0.55
    notice = r.choice([14, 20, 30, 45, 60]) if prolongs else None
    number = s.paper_number(date)
    s.set(price=price, vat_status="з ПДВ" if s.them.vat else "без ПДВ", advance_percent=percent, pay_days=pay, pay_days_kind=kind,
          delivery_days=r.choice([d for d in (4, 6, 8, 12, 14, 20, 25, 35) if d != pay]), valid_until=until,
          prolongs="так" if prolongs else "ні", notice_days=notice, iban=s.them.iban, number=number, date=date,
          party=s.them.short, party_code=s.them.code)
    return date, lines, net, vat, price, percent, kind, pay, until, notice, number


DAYS_OF = {"банківські": "банківських днів", "робочі": "робочих днів", "календарні": "календарних днів"}


def _plant(s, price, vat, percent, until):
    r = s.rng
    shown = {"words": words(price), "vat": vat, "extra": None, "advance": round(price * percent / 100) if percent else None,
             "until": until}
    if s.plant == "words":
        shown["words"] = words(round(price * r.choice([0.75, 1.1, 1.25]) / 10000) * 10000)
        s.planted = {"rule": 1, "values": [uk.money(price), shown["words"]]}
    elif s.plant == "vat":
        if vat is None:
            shown["extra"] = round(price / 6)
            s.planted = {"rule": 2, "values": ["без ПДВ", uk.money(shown["extra"])]}
            s.also(vat_status="з ПДВ")
        else:
            shown["vat"] = round(price * 0.2)
            s.planted = {"rule": 2, "values": [uk.money(shown["vat"]), uk.money(price)]}
    elif s.plant == "sum":
        other = percent + r.choice([10, 20])
        shown["advance"] = round(price * other / 100)
        s.planted = {"rule": 3, "values": [f"{percent} %", uk.money(shown["advance"])]}
        s.also(advance_percent=other)
    elif s.plant == "date":
        shown["until"] = until.replace(year=until.year - 1) if until.year == 2027 else datetime.date(2025, 12, 31)
        s.planted = {"rule": 4, "values": [uk.date_text(shown["until"]), uk.date_text(s.truth["date"])]}
        s.also(valid_until=shown["until"])
    return shown


def _parties(s, first, second):
    us, them = s.us, s.them
    left = [first, firm("party", them), f"{them.code_word} {code('party_code', them)}", place(them), iban("iban", them),
            f"в {them.bank}", f"тел. {phone(them)}", mail("x", them), f"____________ {person('x', them.boss, them.key, style='signed')}"]
    if them.vat:
        left.insert(3, f"ІПН {num('vat_code', them.vat_code)}")
    right = [second, firm("us", us), f"код ЄДРПОУ {code('us_code', us)}", f"ІПН {num('us_vat_code', us.vat_code)}", place(us),
             iban("us_iban", us), f"в {us.bank}", f"тел. {phone(us)}", mail("x", us),
             f"____________ {person('x', us.boss, us.key, style='signed')}"]
    return tables.two_columns(left, right, s.state == "broken")


def _fine(s):
    pct = s.rng.choice(["0,05", "0,1", "0,2", "0,5"])
    text = f"За кожен день прострочення винна сторона сплачує пеню {pct} % простроченої суми."
    s.quote = {"question": "Яку пеню платять за день прострочення?", "answer": ["percent", float(pct.replace(",", "."))], "evidence": text}
    return text


def _reply(s, pay):
    ask = s.rng.choice([d for d in (12, 18, 22, 28) if d != pay])
    s.write = {"job": "reply", "decision": f"Договір підпишемо, якщо строк оплати буде {ask} банківських днів. Решта умов підходить.",
               "must": [["підпис", "підпиш", "готові укласти", "згодні", "погоджу"], [str(ask)]], "numbers": [str(ask)]}


def _by_place(texts):
    """General terms go where a lawyer would put them: about payment, about fault, the rest"""
    paying = [t for t in texts if t.startswith(("Оплата вважається", "Акти звірки", "Після закінчення"))]
    fault = [t for t in texts if t.startswith("Сторони звільняються")]
    return paying, fault, [t for t in texts if t not in paying and t not in fault]


def _named(texts):
    """In a contract its sides are written with a capital letter"""
    return [clauses.sides_named(t) for t in texts]


def _sections(blocks):
    out = []
    for i, (title, points) in enumerate(blocks, 1):
        out.append(f"{i}. {title}\n" + "\n".join(f"{i}.{k}. {p}" for k, p in enumerate(points, 1)))
    return "\n\n".join(out)


# ---------------------------------------------------------------- form 1: supply, with a specification

def form_supply(s):
    r, us, them = s.rng, s.us, s.them
    date, lines, net, vat, price, percent, kind, pay, until, notice, number = _base(s, goods.TRADES, r.randint(8, 14) if s.long else r.randint(2, 4))
    shown = _plant(s, price, vat, percent, until)
    d = s.truth["delivery_days"]
    money_points = [f"Ціна договору становить {money('price', price)} грн ({shown['words']}){_vat_words(s, shown['vat'], shown['extra'])}."]
    if percent:
        first = r.choice([2, 3, 4])
        money_points.append(f"Покупець сплачує аванс {tag('percent', percent)} % ціни договору, тобто {money('advance', shown['advance'])} грн, протягом {first} "
                            "банківських днів після підписання договору.")
        s.features.add("two terms of payment")
    money_points.append(f"{'Решту ціни' if percent else 'Ціну договору'} Покупець сплачує протягом {pay} {DAYS_OF[kind]} після отримання товару."
                        + ("" if percent else " Попередньої оплати сторони не передбачили."))
    term = [f"Договір діє з дня підписання до {day('valid_until', shown['until'], 'words')} включно."]
    term.append(f"Якщо жодна сторона не попередить письмово про припинення щонайменше за {notice} {uk.days(notice)} до цієї дати, договір продовжується на "
                "наступний рік на тих самих умовах." if notice else "Автоматично договір не продовжується. Новий строк сторони погоджують додатковою угодою.")
    chosen = _named(clauses.choose(s, clauses.fitting(clauses.CONTRACTS_GOODS, [l[1] for l in lines]), 3 if s.long else 1))
    sup = r.sample(SUPPLY, 10 if s.long else 4)
    paying, fault, rest = _by_place(r.sample(GENERAL, 18 if s.long else 6))
    blocks = [("ПРЕДМЕТ ДОГОВОРУ", ["Постачальник передає у власність Покупця товар, а Покупець приймає та оплачує його.",
                                    "Назви, кількість і ціни товару наведено у специфікації (додаток № 1)."] + sup[:2]),
              ("ЦІНА ТА РОЗРАХУНКИ", money_points + paying),
              ("ПОСТАВКА", [f"Постачальник поставляє товар протягом {d} календарних днів після "
                            + ("отримання авансу." if percent else "підписання договору.")] + sup[2:] + chosen),
              ("ВІДПОВІДАЛЬНІСТЬ", [_fine(s)] + fault), ("ІНШІ УМОВИ", rest), ("СТРОК ДІЇ ДОГОВОРУ", term)]
    out = [f"ДОГОВІР ПОСТАВКИ № {num('number', number)}", f"м. {them.town}\n{day('date', date, 'quotes')}",
           f"{them.acting('Постачальник')}, з одного боку, та {us.acting('Покупець')}, з другого боку, уклали цей договір про таке."]
    out.append(_sections(blocks))
    out.append("7. РЕКВІЗИТИ ТА ПІДПИСИ СТОРІН\n" + _parties(s, "ПОСТАЧАЛЬНИК", "ПОКУПЕЦЬ"))
    head, rows = tables.rows_of(lines, bool(them.vat))
    spec = f"Додаток № 1\nдо договору № {num('number', number)} від {day('date', date)}\nСПЕЦИФІКАЦІЯ\n"
    spec += tables.draw("torn" if s.state == "broken" else "bars", head, rows)
    if them.vat:
        spec += f"\nРазом без ПДВ: {money('net', net)}\nПДВ: {money('net_vat', vat)}"
    spec += f"\nУсього за специфікацією: {money('price', price)} грн"
    out.append(spec)
    _reply(s, pay)
    return "\n\n".join(out)


# ---------------------------------------------------------------- form 2: services, other order, letters for sections

def form_services(s):
    r, us, them = s.rng, s.us, s.them
    date, lines, net, vat, price, percent, kind, pay, until, notice, number = _base(s, goods.WORK_TRADES, r.randint(6, 10) if s.long else r.randint(2, 3))
    shown = _plant(s, price, vat, percent, until)
    d = s.truth["delivery_days"]
    chosen = _named(clauses.choose(s, clauses.CONTRACTS_SERVICES, 3 if s.long else 1))
    serv = r.sample(SERVICES, 10 if s.long else 5)
    paying, fault, rest = _by_place(r.sample(GENERAL, 18 if s.long else 8))
    what = "; ".join(f"{n[0].lower() + n[1:]} – {goods.how_many(q, u)}" for n, u, q, _, _ in lines)
    stop = (f"Договір діє до {day('valid_until', shown['until'])}. Він продовжується сам на кожен наступний рік, якщо сторони не заявили про "
            f"відмову не пізніше ніж за {notice} календарних днів до закінчення строку." if notice else
            f"Договір діє до {day('valid_until', shown['until'])} і після цієї дати припиняється. Щоб працювати далі, сторони укладають новий договір.")
    prepaid = (f"Замовник перераховує аванс {tag('percent', percent)} % вартості, а саме {money('advance', shown['advance'])} грн, до початку робіт. " if percent else
               "Замовник не платить наперед. ")
    parts = [("Що робить Виконавець", [f"За цим договором Виконавець надає такі послуги: {what}.",
                                       f"Послуги Виконавець надає протягом {d} робочих днів "
                                       + ("після отримання авансу." if percent else "після отримання заявки.")] + serv[:4]),
             ("Скільки діє договір", [stop]),
             ("Як платить Замовник", [f"Вартість послуг – {money('price', price)} грн ({shown['words']}){_vat_words(s, shown['vat'], shown['extra'])}.",
                                      prepaid + f"{'Решту' if percent else 'Усю вартість'} він сплачує протягом {pay} {DAYS_OF[kind]} з дня підписання акта."]
              + paying),
             ("Чого сторони дотримуються", serv[4:] + chosen),
             ("Що буде, якщо хтось запізниться", [_fine(s)] + fault), ("Загальні правила", rest)]
    out = [f"Договір № {num('number', number)}\nпро надання послуг", f"{day('date', date, 'words')}\nм. {them.town}",
           f"{them.acting('Виконавець')}, та {us.acting('Замовник')}, разом – сторони, домовилися про таке."]
    out += [f"{t}\n" + "\n".join(p) for t, p in parts]
    out.append("Адреси, рахунки, підписи\n" + _parties(s, "Виконавець", "Замовник"))
    out.append(f"Додаток до договору № {num('number', number)}. Розрахунок вартості{', ціни без ПДВ' if vat else ''}\n"
               + "\n".join(f"{n}: {goods.how_many(q, u)} × {tag('x', uk.money(p), 'sum')} = {tag('line', uk.money(t), 'sum')}" for n, u, q, p, t in lines)
               + (f"\nПДВ 20 %: {money('net_vat', vat)}" if vat else "") + f"\nРазом: {money('price', price)}")
    if percent:
        s.features.add("two terms of payment")
    _reply(s, pay)
    return "\n\n".join(out)


# ---------------------------------------------------------------- form 3: an amendment: old and new values in one text

def form_amendment(s):
    r, us, them = s.rng, s.us, s.them
    cdate = s.workday(datetime.date(2025, 6, 2), datetime.date(2026, 6, 30))
    date = s.workday(datetime.date(2026, 9, 1), datetime.date(2026, 12, 11))
    start = (date.replace(day=1) + datetime.timedelta(days=32)).replace(day=1)
    old = r.randrange(24000, 480000, 1200) * 100
    up = r.choice([1, -1, 1]) * r.randrange(6000, 21601, 1200) * 100
    new = old + up
    clause = r.choice(["2.1", "3.1", "3.2", "4.1"])
    until = datetime.date(2027, r.choice([3, 6, 12]), 30) if r.random() < 0.65 else None
    vat = round(new / 6) if them.vat else None
    s.set(clause=clause, old_price=old, new_price=new, vat_status="з ПДВ" if them.vat else "без ПДВ", new_until=until, from_date=start,
          number=str(r.randint(1, 7)), date=date, contract_number=s.paper_number(cdate), contract_date=cdate, party=them.short, party_code=them.code)
    shown_words, shown_vat, extra, diff, shown_start = words(new), vat, None, abs(up), start
    if s.plant == "words":
        shown_words = words(old)
        s.planted = {"rule": 1, "values": [uk.money(new), shown_words]}
    elif s.plant == "vat":
        if vat:
            shown_vat = round(new * 0.2)
            s.planted = {"rule": 2, "values": [uk.money(shown_vat), uk.money(new)]}
        else:
            extra = round(new / 6)
            s.planted = {"rule": 2, "values": ["без ПДВ", uk.money(extra)]}
            s.also(vat_status="з ПДВ")
    elif s.plant == "sum":
        diff += r.choice([200000, 500000])
        s.planted = {"rule": 3, "values": [uk.money(diff), uk.money(abs(up))]}
    elif s.plant == "date":
        shown_start = start.replace(year=start.year - 1)
        s.planted = {"rule": 4, "values": [uk.date_text(shown_start), uk.date_text(date)]}
        s.also(from_date=shown_start)
    s.features.add("old and new values")
    out = [f"ДОДАТКОВА УГОДА № {num('number', s.truth['number'])}\nдо договору № {num('contract_number', s.truth['contract_number'])} від "
           f"{day('contract_date', cdate, 'words')}", f"м. {them.town}\n{day('date', date, 'quotes')}",
           f"{them.acting('Виконавець')}, та {us.acting('Замовник')}, відповідно до умов договору про внесення змін домовилися про таке."]
    points = [f"У пункті {clause} договору цифри та слова «{money('old_price', old)} грн» замінити цифрами та словами «{money('new_price', new)} грн ({shown_words})"
              f"{_vat_words(s, shown_vat, extra)}».",
              f"Отже, ціна договору {'збільшується' if up > 0 else 'зменшується'} на {money('diff', diff)} грн і з дня, вказаного в цій угоді, становить "
              f"{money('new_price', new)} грн."]
    other = "7.1" if clause != "7.1" else "8.1"
    points.append(f"Пункт {other} договору викласти в такій редакції: «{other}. Договір діє до {day('new_until', until, 'words')} включно»." if until else
                  "Строк дії договору лишається таким, як був.")
    points.append(f"Зміни діють з {day('from_date', shown_start, 'words')}. До цього дня сторони розраховуються за попередньою ціною.")
    n = r.choice([3, 5, 7, 9])
    act = f"Акт звірки на день підписання цієї угоди сторони підписують протягом {n} робочих днів після неї."
    s.quote = {"question": "За скільки робочих днів після підписання угоди сторони підписують акт звірки?", "answer": ["int", n], "evidence": act}
    chosen = _named(clauses.choose(s, clauses.CONTRACTS_SERVICES, 3 if s.long else 1))
    points.append(act)
    points += [f"Доповнити договір таким пунктом: «{c.rstrip('.')}»." for c in chosen]
    general = r.sample(GENERAL, 18 if s.long else 9) + r.sample(SERVICES, 10 if s.long else 4)
    points.append("Розділ «Загальні умови» договору викласти в такій редакції:\n" + "\n".join("– " + t for t in general))
    points.append("Умови договору, яких ця угода не змінює, діють далі.")
    out.append("\n".join(f"{i}. {p}" for i, p in enumerate(points, 1)))
    out.append(_parties(s, "Виконавець", "Замовник"))
    _reply(s, 0)
    s.write["decision"] = s.write["decision"].replace("Договір підпишемо", "Угоду підпишемо")
    return "\n\n".join(out)


FORMS = {"supply": form_supply, "services": form_services, "amendment": form_amendment}
PLANTS = {f: ["words", "vat", "sum", "date", "print"] for f in FORMS}


def fields_of(form):
    return AMENDMENT_FIELDS if form == "amendment" else FIELDS
