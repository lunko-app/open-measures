"""Acts of work done (акт наданих послуг), three forms."""
import calendar
import datetime

from . import clauses, goods, tables, uk
from .invoices import _signature_strip
from .sheet import code, day, firm, iban, mail, money, num, person, phone, place, tag, words

FIELDS = [
    ("supplier", "firm", "money", "хто надав послуги (виконавець): форма і назва або ФОП і повне ім'я"),
    ("supplier_code", "code", "money", "код виконавця: 8 цифр ЄДРПОУ або 10 цифр РНОКПП (не номер платника ПДВ)"),
    ("date", "date", "money", "дата акта"),
    ("period", "month", "money", "місяць і рік, за які надано послуги, цифрами, наприклад «03.2026»"),
    ("act_sum", "sum", "money", "вартість послуг за цим актом (якщо виконавець платить ПДВ, то з ПДВ)"),
    ("vat_status", "choice:з ПДВ|без ПДВ", "money", "«з ПДВ» або «без ПДВ»"),
    ("vat_sum", "sum", "money", "сума ПДВ у вартості за актом; null, якщо без ПДВ"),
    ("paid", "sum", "money", "скільки вже сплачено за цим актом; null, якщо про це не сказано"),
    ("rest", "sum", "money", "скільки лишилося сплатити; null, якщо про це не сказано"),
    ("number", "number", "file", "номер акта"),
    ("contract_number", "number", "file", "номер договору; null, якщо договору не названо"),
    ("contract_date", "date", "file", "дата договору; null, якщо не названо"),
    ("invoice_number", "number", "file", "номер рахунка, на який посилається акт; null, якщо не названо"),
]

MONTH_NAMES = ["січень", "лютий", "березень", "квітень", "травень", "червень", "липень", "серпень", "вересень",
               "жовтень", "листопад", "грудень"]


def _base(s, count):
    r = s.rng
    month = datetime.date(2026, r.randint(8, 11), 1)
    last = calendar.monthrange(month.year, month.month)[1]
    date = month.replace(day=last) + datetime.timedelta(days=r.choice([0, 0, 1, 2, 4]))
    lines, net, vat, total = goods.order(r, goods.WORK_TRADES, count, s.them.vat, months=1, odd=s.odd())
    s.see_rounding(vat, total)
    cdate = s.earlier(month, 20, 400)
    contract = (s.paper_number(cdate), cdate)
    invoice = (s.paper_number(date), date - datetime.timedelta(days=r.randint(0, 20))) if r.random() < 0.6 else None
    number = str(r.randrange(2, 340)) if r.random() < 0.5 else s.paper_number(date)
    paid = round(total * r.choice([20, 30, 40, 60]) / 100 / 100) * 100 if r.random() < 0.6 else None
    s.set(supplier=s.them.short, supplier_code=s.them.code, date=date, period=f"{month.month:02d}.{month.year}",
          act_sum=total, vat_status="з ПДВ" if s.them.vat else "без ПДВ", vat_sum=vat, paid=paid,
          rest=total - paid if paid is not None else None, number=number, contract_number=contract[0],
          contract_date=contract[1], invoice_number=invoice[0] if invoice else None)
    return month, date, lines, net, vat, total, contract, invoice, number, paid


def _wrong_month(s, month):
    """The month left over from the act before"""
    return (month - datetime.timedelta(days=s.rng.choice([1, 40]))).replace(day=1)


def _plant(s, month, net, vat, total, paid):
    """What the paper prints when it contradicts itself. Returns the values as printed."""
    r = s.rng
    shown = {"words": words(total), "vat": vat, "month": month, "rest": s.truth["rest"], "extra_vat": None, "net": net}
    if s.plant == "words":
        other = round(total * r.choice([0.8, 1.15, 1.3]) / 10000) * 10000
        shown["words"] = words(other)
        s.planted = {"rule": 1, "values": [uk.money(total), shown["words"]]}
    elif s.plant == "vat":
        if vat is None:
            shown["extra_vat"] = round(total / 6)
            s.planted = {"rule": 2, "values": ["без ПДВ", uk.money(shown["extra_vat"])]}
            s.also(vat_sum=shown["extra_vat"], vat_status="з ПДВ")
        else:
            shown["vat"] = round(total * 0.2)
            s.planted = {"rule": 2, "values": [uk.money(shown["vat"]), uk.money(total)]}
            s.also(vat_sum=shown["vat"])
    elif s.plant == "sum":
        if paid is None:
            paid = round(total * 0.4 / 100) * 100
            s.set(paid=paid, rest=total - paid)
        shown["rest"] = total if r.random() < 0.5 else total - paid + r.choice([50000, 100000, 240000])
        s.planted = {"rule": 3, "values": [uk.money(shown["rest"]), uk.money(total - paid)]}
        s.also(rest=shown["rest"])
    elif s.plant == "date":
        shown["month"] = _wrong_month(s, month)
        s.planted = {"rule": 4, "values": [MONTH_NAMES[shown["month"].month - 1], MONTH_NAMES[month.month - 1]]}
        s.also(period=f"{shown['month'].month:02d}.{shown['month'].year}")
    return shown


def _month_words(month):
    return tag("period", f"{MONTH_NAMES[month.month - 1]} {month.year}", "month") + " року"


LONG_NOTES = [
    "Послуги надано в погоджений час. Доступ до потрібних місць забезпечував замовник.",
    "Інструмент і засоби захисту виконавець мав власні. Нещасних випадків під час робіт не було.",
    "Журнал робіт ведеться у двох примірниках. Підписи відповідальних осіб стоять за кожен день.",
    "Сторони оглянули результат разом. Дрібні недоліки, знайдені під час огляду, усунуто того самого дня.",
    "Акт складено у двох примірниках, по одному для кожної сторони. Обидва примірники мають однакову силу.",
    "Замовник отримав усі пояснення щодо користування результатом робіт. Питань до виконавця не лишилося.",
    "Відомість обсягів сторони звірили за журналом. Копію відомості передано разом з актом.",
    "Наступні послуги погоджують окремо. Цей акт не стосується робіт, які лише плануються.",
    "Відповідальна особа замовника була присутня під час передавання. Її зауваження записано в журналі й ураховано.",
    "Про кожен прихований недолік сторони складають окремий акт і погоджують, хто й коли його виправить.",
]


def _done(s):
    """The clause behind the question that is answered with a quote"""
    n = s.rng.choice([2, 3, 4, 7, 10])
    text = f"Якщо замовник знайде недоліки пізніше, він пише про них виконавцеві протягом {n} робочих днів після підписання акта."
    s.quote = {"question": "Скільки робочих днів після підписання акта замовник може писати про недоліки?",
               "answer": ["int", n], "evidence": text}
    return text


def _notes(s):
    texts = clauses.choose(s, clauses.ACTS, 3 if s.long else 1) + [_done(s)]
    texts += s.rng.sample(LONG_NOTES, 8 if s.long else 1)
    s.rng.shuffle(texts)
    return texts


def _sides(s, glued):
    us, them, r = s.us, s.them, s.rng
    left = ["Виконавець", firm("supplier", them), f"{them.code_word} {code('supplier_code', them)}", place(them),
            iban("iban", them), f"в {them.bank}", f"тел. {phone(them)}",
            f"____________ {person('x', them.boss, them.key, style='signed')}"]
    if them.vat:
        left.insert(3, f"ІПН {num('vat_code', them.vat_code)}")
    right = ["Замовник", firm("us", us), f"код ЄДРПОУ {code('us_code', us)}", f"ІПН {num('us_vat_code', us.vat_code)}",
             place(us), iban("us_iban", us), f"в {us.bank}", f"тел. {phone(us)}",
             f"____________ {person('x', us.boss, us.key, style='signed')}"]
    return tables.two_columns(left, right, glued)


# ---------------------------------------------------------------- form 1: the usual form of accounting programs

def form_accounting(s):
    r, us, them = s.rng, s.us, s.them
    month, date, lines, net, vat, total, contract, invoice, number, paid = _base(s, r.randint(12, 16) if s.long else r.randint(1, 4))
    shown = _plant(s, month, net, vat, total, paid)
    paid = s.truth["paid"]
    out = [f"АКТ № {num('number', number)}\nздачі-приймання робіт (надання послуг)\nза {_month_words(shown['month'])}",
           f"м. {them.town}, {day('date', date, 'words')}"]
    out.append(f"Ми, що нижче підписалися, представник Замовника {firm('us', us)} директор {person('x', us.boss, us.key)}, "
               "з одного боку, і "
               + (f"представник Виконавця {firm('supplier', them)} директор {person('x', them.boss, them.key)}, " if them.legal != "ФОП" else
                  f"Виконавець {firm('supplier', them)}, ")
               + "з другого боку, склали цей акт. Підстава:")
    base = f"Договір № {num('contract_number', contract[0])} від {day('contract_date', contract[1])}"
    if invoice:
        base += f"\nРахунок на оплату № {num('invoice_number', invoice[0])} від {day('invoice_date', invoice[1])}"
    out.append(base)
    out.append(f"Виконавець виконав такі роботи (надав такі послуги) за {_month_words(month)}:")
    head, rows = tables.rows_of(lines, bool(them.vat))
    out.append(tables.draw("torn" if s.state == "broken" else "bars", head, rows))
    if them.vat:
        out.append(f"Загальна вартість робіт (послуг) без ПДВ: {money('net', net)} грн\nПДВ 20 %: {money('vat_sum', shown['vat'])} грн\n"
                   f"Загальна вартість робіт (послуг) із ПДВ: {money('act_sum', total)} грн ({shown['words']})")
    else:
        out.append(f"Загальна вартість робіт (послуг): {money('act_sum', total)} грн ({shown['words']}). Без ПДВ, виконавець не є платником "
                   "цього податку." + (f"\nУ тому числі ПДВ: {money('vat_sum', shown['extra_vat'])} грн" if shown["extra_vat"] else ""))
    if paid is not None:
        out.append(f"Сплачено авансом: {money('paid', paid)} грн\nЗалишок до сплати: {money('rest', shown['rest'])} грн")
    out.append(f"Акт складено на суму {money('act_sum', total)} грн. Замовник претензій щодо обсягу, якості та строків виконання "
               "робіт (надання послуг) не має.")
    out.append("\n".join(_notes(s)))
    out.append(_sides(s, s.state == "broken"))
    text = "\n\n".join(out)
    if s.feature("electronic signature strip", 0.3):
        text += _signature_strip(s, date, them.boss)
    s.write = {"job": "purpose", "for": "послуги"}
    return text


# ---------------------------------------------------------------- form 2: numbered paragraphs, sums inside the text

def form_paragraphs(s):
    r, us, them = s.rng, s.us, s.them
    month, date, lines, net, vat, total, contract, invoice, number, paid = _base(s, r.randint(9, 12) if s.long else r.randint(1, 3))
    shown = _plant(s, month, net, vat, total, paid)
    paid = s.truth["paid"]
    last = calendar.monthrange(month.year, month.month)[1]
    out = [f"АКТ наданих послуг № {num('number', number)}\nдо договору № {num('contract_number', contract[0])} від "
           f"{day('contract_date', contract[1])}", f"{day('date', date, 'quotes')}\nм. {them.town}"]
    out.append(f"{them.acting('Виконавець')}, з одного боку, та {us.acting('Замовник')}, з другого боку, склали цей акт про таке.")
    what = "; ".join(f"{n[0].lower() + n[1:]} – {goods.how_many(q, u)} по {tag('x', uk.money(p), 'sum')} грн, разом {tag('line', uk.money(t), 'sum')} грн"
                     for n, u, q, p, t in lines)
    points = [f"Виконавець у період з 1 по {last} {tag('period', f'{uk.MONTHS[month.month - 1]} {month.year}', 'month')} року надав, а Замовник прийняв "
              f"такі послуги{' (ціни без ПДВ)' if them.vat else ''}: {what}."]
    if s.plant == "date":
        points.append(f"Обсяг послуг за {_month_words(shown['month'])} сторони звірили за журналом робіт.")
    if them.vat:
        points.append(f"Вартість наданих послуг разом із ПДВ становить {money('act_sum', total)} грн ({shown['words']}), у тому числі ПДВ "
                      f"{money('vat_sum', shown['vat'])} грн.")
    else:
        points.append(f"Вартість наданих послуг становить {money('act_sum', total)} грн ({shown['words']}), без ПДВ"
                      + (f", ПДВ {money('vat_sum', shown['extra_vat'])} грн" if shown["extra_vat"] else "")
                      + (". Виконавець є платником єдиного податку і не є платником ПДВ." if them.legal == "ФОП" else "."))
    if paid is not None:
        where = f" за рахунком № {num('invoice_number', invoice[0])}" if invoice else ""
        points.append(f"Аванс{where} Замовник сплатив раніше, його сума {money('paid', paid)} грн. "
                      f"До сплати за цим актом лишається {money('rest', shown['rest'])} грн.")
    elif invoice:
        points.append(f"Оплату Замовник здійснює за рахунком № {num('invoice_number', invoice[0])}.")
    points += [clauses.sides_named(t) for t in _notes(s)]
    points.append(f"Сума акта {money('act_sum', total)} грн є остаточною.")
    out.append("\n".join(f"{i}. {p}" for i, p in enumerate(points, 1)))
    out.append(_sides(s, s.state == "broken"))
    s.write = {"job": "purpose", "for": "послуги"}
    text = "\n\n".join(out)
    if s.feature("electronic signature strip", 0.3):
        text += _signature_strip(s, date, them.boss)
    return text


# ---------------------------------------------------------------- form 3: a list of days

DAY_WORK = ["Виїзд і огляд", "Налаштування обладнання", "Прибирання зали", "Заміна світильників", "Розбирання меблів",
            "Перевірка щитів", "Навчання працівників", "Перенесення архіву", "Миття вікон", "Складання звіту",
            "Дрібний ремонт", "Доставка матеріалів"]


def form_days(s):
    r, us, them = s.rng, s.us, s.them
    month, date, _, _, _, _, contract, invoice, number, _ = _base(s, 1)
    count = r.randint(15, 18) if s.long else r.randint(3, 6)
    rate = r.randrange(32000, 78001, 1000)
    days = [month + datetime.timedelta(days=i) for i in range(calendar.monthrange(month.year, month.month)[1])]
    days = sorted(r.sample([d for d in days if d.weekday() < 5], count))
    rows = [(d, r.choice(DAY_WORK), r.randint(2, 8)) for d in days]
    hours = sum(h for _, _, h in rows)
    net = hours * rate
    vat = net // 5 if them.vat else None
    total = net + (vat or 0)
    s.features.discard("rounding")
    paid = round(total * r.choice([20, 30, 40]) / 100 / 100) * 100 if r.random() < 0.6 else None
    s.set(act_sum=total, vat_sum=vat, paid=paid, rest=total - paid if paid is not None else None)
    shown = _plant(s, month, net, vat, total, paid)
    paid = s.truth["paid"]
    out = [f"Акт про надані послуги № {num('number', number)}\nДата складання\n{day('date', date)}\nЗвітний місяць\n"
           f"{_month_words(month)}\nСума акта\n{money('act_sum', total)} грн"]
    out.append(f"Виконавець: {firm('supplier', them, full=True)}, {them.code_word} {code('supplier_code', them)}, "
               + (f"ІПН {num('vat_code', them.vat_code)}, " if them.vat else "") + f"{mail('x', them)}\n"
               f"Замовник: {firm('us', us)}, код ЄДРПОУ {code('us_code', us)}\n"
               f"Підстава: договір № {num('contract_number', contract[0])} від {day('contract_date', contract[1], 'words')}"
               + (f"; рахунок № {num('invoice_number', invoice[0])}" if invoice else ""))
    head = ["Дата", "Що зроблено", "Годин", "Ставка", "Сума"]
    body = [[tag("x", uk.date_text(d), "date"), w, str(h), tag("x", uk.money(rate), "sum"), tag("line", uk.money(h * rate), "sum")]
            for d, w, h in rows]
    out.append(tables.draw("torn" if s.state == "broken" else r.choice(["bars", "lines"]), head, body))
    tail = [f"Разом годин: {hours}"]
    if them.vat:
        tail += [f"Разом без ПДВ: {money('net', net)}", f"ПДВ: {money('vat_sum', shown['vat'])}", f"Вартість із ПДВ: {money('act_sum', total)}"]
    else:
        tail += [f"Вартість: {money('act_sum', total)}, без ПДВ"]
        if shown["extra_vat"]:
            tail.append(f"у т. ч. ПДВ {money('vat_sum', shown['extra_vat'])}")
    tail.append(f"Сума словами: {shown['words']}")
    if paid is not None:
        tail += [f"Отримано авансом: {money('paid', paid)}", f"Залишок: {money('rest', shown['rest'])}"]
    out.append("\n".join(tail))
    if s.plant == "date":
        out.append(f"Акт підтверджує послуги, надані за {_month_words(shown['month'])}.")
    out.append("Примітки\n" + "\n".join(f"– {t}" for t in _notes(s)))
    out.append(f"Здав: ____________ {person('x', them.boss, them.key, style='short')}\n"
               f"Прийняв: ____________ {person('x', us.clerk, us.key, style='short')}")
    s.write = {"job": "purpose", "for": "послуги"}
    text = "\n\n".join(out)
    if s.feature("electronic signature strip", 0.3):
        text += _signature_strip(s, date, them.boss)
    return text


FORMS = {"accounting": form_accounting, "paragraphs": form_paragraphs, "days": form_days}
PLANTS = {f: ["words", "vat", "sum", "date", "print"] for f in FORMS}
