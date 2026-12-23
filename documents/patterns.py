"""Reads values from Ukrainian business papers with patterns only.

No language model, no network, no files: regular expressions, a short list of
business words and simple arithmetic.  One function is public:

    read(kind, text) -> dict     kind: invoice, act, letter, contract, amendment, offer

How it works
  1. The text is cleaned: broken words are joined, columns that were read apart
     are put back together, look-alike letters inside numbers become digits.
  2. Everything with a recognisable shape is collected: dates, sums, sums in
     words, codes, accounts, firms, people, numbers of days, per cent.
  3. Every key picks its value by the words around it.  Where a paper
     contradicts itself, the value confirmed by the rest of the paper wins
     (sum in words, sum of the lines, one sixth for VAT, price times quantity).
"""

import datetime
import re
import unicodedata

# The reader is always the same firm, so the other side is whoever else is named.
OUR_NAME = 'вербовий міст'
OUR_CODE = '39096471'

KEYS = {
    'invoice': ('supplier', 'supplier_code', 'iban', 'pay_now', 'payment_kind', 'full_sum',
                'vat_status', 'vat_sum', 'pay_until', 'number', 'date', 'contract_number',
                'contract_date'),
    'act': ('supplier', 'supplier_code', 'date', 'period', 'act_sum', 'vat_status', 'vat_sum',
            'paid', 'rest', 'number', 'contract_number', 'contract_date', 'invoice_number'),
    'letter': ('wants', 'until', 'amount', 'new_iban', 'sender', 'number', 'date', 'our_number',
               'contract_number', 'signed_by', 'contact'),
    'contract': ('price', 'vat_status', 'advance_percent', 'pay_days', 'pay_days_kind',
                 'delivery_days', 'valid_until', 'prolongs', 'notice_days', 'iban', 'number',
                 'date', 'party', 'party_code'),
    'offer': ('currency', 'unit_price', 'total', 'vat_in_price', 'min_order', 'prepay_percent',
              'delivery_days', 'delivery', 'valid_until', 'supplier', 'date'),
    'amendment': ('clause', 'old_price', 'new_price', 'vat_status', 'new_until', 'from_date',
                  'number', 'date', 'contract_number', 'contract_date', 'party', 'party_code'),
}


def rx(pattern):
    """A plain blank in a pattern means "any blank or none": scans often glue words."""
    return re.compile(pattern.replace(' ', r'\s*'))


# ---------------------------------------------------------------- 1. cleaning

CYR = 'а-яіїєґА-ЯІЇЄҐ'
UP = 'А-ЯІЇЄҐ'
LOW = "а-яіїєґ'"

LATIN = dict(zip('ABCEHIKMOPTXY' + 'aceikmnoprtuxyï', 'АВСЕНІКМОРТХУ' + 'асеікмпоргтихуї'))

# Words the patterns look for.  A word of a scan that differs from one of them by
# look-alike letters, or by one letter if it is long, is read as that word.
WORDS = """
рахунок рахунка рахунку рахунком рахунки рахунків рахунок-фактура фактура договір договору договором
договорі договори договорів угода угоди угоду угодою угоді контракт контракту контрактом контракті акт
акта акту актом акти листа листом листі листи накладна накладної накладну накладною накладні накладних
накладній видаткова видаткової специфікація специфікації специфікацією додаток додатка замовлення
замовленням постачальник постачальника постачальнику постачальником покупець покупця покупцю покупцем
замовник замовника замовнику замовником виконавець виконавця виконавцю виконавцем виконавиця підрядник
підрядника продавець продавця продавцю продавцем орендар орендаря орендарю орендарем орендодавець
орендодавця орендодавцю орендодавцем отримувач отримувача одержувач одержувача платник платника
платником платниця підприємець підприємця підприємцю підприємцем підприємство підприємства фізична
фізичної фізичною особа особи особою товариство товариства товариством обмеженою відповідальністю
приватне приватного приватним директор директора директору директорка бухгалтер бухгалтера керівник
керівника менеджер сума суми суму сумою вартість вартості вартістю ціна ціни ціну ціною цін оплата оплати
оплату оплатою оплаті оплатити оплачено оплачує оплачується оплатіть сплата сплати сплату сплаті
сплатити сплачено сплачує сплачується сплачувати сплатіть платіж платежу платежем платежі платежів
платить платити розрахунок розрахунку розрахунком розрахунки розрахунків розрахуватися розрахунковий
передоплата передоплати передоплату передоплатою попередня попередньої попередню попередній
попереднього попередньо аванс авансу авансом авансовий доплата доплати доплату доплатою доплатити
залишок залишку залишком залишилося залишається лишилося лишається решта решти решту рештою борг боргу
заборгованість заборгованості податок податку податковий податкового додану прописом словами гривень
гривні гривня гривню гривнях копійок копійки копійка разом всього усього загалом підсумок загальна
загальну загальною загальної загальний повна повну повної повністю поставка поставки поставку поставкою
поставити поставляє поставимо доставка доставки доставку доставкою доставимо доставити відвантаження
відвантажуємо відвантажити передавання передачі передати передає передання передано отримання одержання
підписання підписаний підписано виконання виконати виконує виконаних надання наданих надано надає послуг
послуги послуга послугу послугами робіт роботи робота роботу товар товару товари товарів товаром строк
строку строки строком строків термін терміну терміни терміном дійсний дійсна дійсне дійсні чинний чинна
чинне чинності чинним діє дії діятиме днів днями день банківських банківські робочих робочі календарних
календарні протягом впродовж після пізніше включно автоматично автоматичне автоматична продовжується
продовженим продовжено продовжити продовжують подовжується подовжити подовжено подовженим продовження
подовження пролонгація пролонгації пролонгується пролонгованим попередить попередити попереджає
повідомить повідомити повідомляє повідомляємо попередження повідомлення закінчення завершення
заперечення відмовився відмовиться відмову припинення пропозиція пропозиції пропозицію комерційна
мінімальне мінімальна мінімальний мінімальну найменша найменше найменшу партія партії партію кількість
кількості одиницю одиниці роздріб уроздріб самовивіз самовивозом самовивозу безкоштовна безкоштовно
безоплатна безоплатно окремо входить включено включена враховано тарифами перевізника реквізити
реквізитів реквізитами реквізитах новий нового нова нові нових новим новому новою нову старий старого
старому стара колишній закрито претензія претензію претензії вимагаємо вимога вимогу вимоги просимо
прошу надіслати надішліть надсилаємо направити копії копію документи документів перенести перенесення
відтермінувати відтермінування відстрочити відстрочення відстрочку відповідь відповісти ідентифікаційний
реєстраційний єдиного номер номера номером номеру пункт пункту пункті пунктом додаткова додаткову
додаткової додатковою додатковий редакції редакція замінити змінити змінюється змінюють зміна зміни
змін набирає набуває сторони сторін сторонами січень січня січні січнем лютий лютого лютому березень
березня березні квітень квітня квітні травень травня травні червень червня червні липень липня липні
серпень серпня серпні вересень вересня вересні жовтень жовтня жовтні листопад листопада листопаді
грудень грудня грудні нуль один одна одне одну два дві три чотири п'ять шість сім вісім дев'ять десять
одинадцять дванадцять тринадцять чотирнадцять п'ятнадцять шістнадцять сімнадцять вісімнадцять
дев'ятнадцять двадцять тридцять сорок п'ятдесят шістдесят сімдесят вісімдесят дев'яносто сто двісті
триста чотириста п'ятсот шістсот сімсот вісімсот дев'ятсот тисяча тисячі тисяч мільйон мільйони
мільйонів місяць місяця місяці період періоду періоді складено складання складений виставлено
виставлений виписано виписаний дата дати євро долар доларів долари сша немає нараховуємо нараховується
нараховано передбачено платників шановна шановний шановні повагою звертатися телефонувати телефонуйте
контактна питання виконав склала склав вербовий міст отримано перераховано перерахувати перерахунок
зараховано надійшов надійшла кошти коштів неоплачені неоплачених неоплачена прострочена погасити
погашення винні чекати чекаємо силі виходить остаточний остаточного остаточна кінцевий одиниць найпізніше
надані надана поставлені поставлений виконані передані прийняття приймання запит запиту запитали запитували
потрібно потрібні виготовлення виготовимо готовність привеземо привезу привезти наперед гарантія
гарантійний гарантії пеню пеня пені штраф прострочення простроченої застраховано знижка знижку надбавкою
отримані отримувати відвантажимо зберігаємо відповідаємо відповіді звірки примірник примірника примірники
повернути поверніть повернення підписані підписати оригінал оригінали заміну замість попередньо стало
становила кінцевого наступний наступного рахунок-фактури особою діятимуть погоджено подальшого вартостей
перевезення транспорт складу забрати забирає самостійно покупцем курсом валюта поставляється постачається
надаються виконуються підприємця контактний зв'язок зв'язку директором нагадуємо повідомити
встигнути встигнемо встигаємо встигніть вкладаємося
гроші грошей заплатити заплатили заплатіть заплачено перерахував перерахувала перерахували отримали
половина половину половини третина третину тривають триває займе займає зробимо виконаємо коштує коштують
коштуватиме дорожче перешліть переслати передайте переказати бракує відсутні погодити погодьте відпишіть
напишіть входять враховує враховані закладено підписали уклали бухгалтерка виконавиці продовжиться
подовжиться поновлюється переходить щонайменше найменшу штуку штуки
укладеним укладений укладено починаючи застосовується застосовують становить становитиме складає
""".split()

# letters that scanners take for one another
ALIKE = str.maketrans('тгґийнплєсвщьъ', 'гггнннпп' + 'ее' + 'а' + 'шьь')


def _alike(word):
    return word.translate(ALIKE)


def _build_words():
    exact, shapes, holes = set(), {}, {}
    for w in WORDS:
        exact.add(w)
        shapes.setdefault(_alike(w), w)
        if len(w) >= 6:
            for i in range(len(w)):
                holes.setdefault(w[:i] + '?' + w[i + 1:], set()).add(w)
    return exact, shapes, holes


EXACT, SHAPES, HOLES = _build_words()


def repair_word(word):
    """The business word a damaged word stands for, or the word itself."""
    if word in EXACT or len(word) < 4:
        return word
    hit = SHAPES.get(_alike(word))
    if hit:
        return hit
    if len(word) >= 6:
        found = set()
        for i in range(len(word) - 1):        # another last letter is another case, not damage
            found |= HOLES.get(word[:i] + '?' + word[i + 1:], set())
        if len(found) == 1:
            return found.pop()
    return word


def lower(s):
    return ''.join(c.lower() if len(c.lower()) == 1 else c for c in s)


def fix_latin(m):
    w = m.group()
    cyr = any('Ѐ' <= c <= 'ӿ' for c in w)
    lat = any(c in LATIN or c.isascii() for c in w)
    if cyr and lat:
        return ''.join(LATIN.get(c, c) for c in w)
    if lat and all(c in LATIN for c in w) and (w.isupper() and len(w) < 5 or len(w) == 1):
        return ''.join(LATIN[c] for c in w)
    return w


def clean(text):
    s = unicodedata.normalize('NFC', str(text)).replace('\r\n', '\n').replace('\r', '\n')
    s = re.sub(r"(?<=\w)[`’ʼ‘´′](?=\w)", "'", s)
    s = re.sub('[\u00ad\u200b-\u200f\ufeff\u2060]', '', s)
    s = re.sub('(?<=[ \t])[~^`¬¤´]+ ?|[~^`¬¤´]+', '', s)
    s = re.sub('[\u00a0\u2000-\u200a\u202f\u205f]', ' ', s)
    s = re.sub('[—―‒–−]', '–', s)
    s = re.sub('[“”„‟]', '"', s)
    s = re.sub("(?<!\\w)['‘’](?!\\w)", '', s)
    s = re.sub(r'(?m)^[ \t]*[-–=_+*|: \t]{3,}$', '', s)          # rules drawn between rows
    # a word broken at the end of a line
    s = re.sub(r"([%s'])-[ \t]*\n[ \t]*([а-яіїєґ])" % CYR, r'\1\2', s)
    s = re.sub(r'([%s\d/])-[ \t]*\n[ \t]*([%s\d])' % (CYR, UP), r'\1-\2', s)
    # links and addresses of post boxes carry digits that mean nothing here
    s = re.sub(r'\S+@\S+|https?://\S+|www\.\S+', '', s)
    s = re.sub(r'[^\W\d_]+', fix_latin, s)
    # a capital inside a word that began with a small letter: two words run together
    s = re.sub(r"(?<![\w'])([%s]{2,})(?=[%s])" % (LOW, UP), r'\1 ', s)
    # a word run together with a date or with the number of a paper
    s = re.sub(r'(?<=[а-яіїєґ])(?=[\dОЗІ][\dОЗІб]?\.[\dОЗІб]{2}\.[\dОб]{2,4})', ' ', s)
    s = re.sub(r'(?<=[а-яіїєґ]{4})(?=[%s]{0,4}[-/]?\d+[-/]\d)' % UP, ' ', s)
    # «БілаВежа»: an adjective run together with its noun
    s = re.sub(r'(?<![\w])([%s][%s]+(?:ий|ій|на|ва|ла|ка|ня|та))(?=[%s][%s]{2})' % (UP, LOW, UP, LOW), r'\1 ', s)
    return re.sub(r"(?<![\w])([%s][%s]+)([%s][%s]+)(?!\w)" % (UP, LOW, UP, LOW), unglue, s)


def unglue(m):
    """Two names a scan has run together; names of firms like «УкрПром» stay as they are."""
    a, b = m.groups()
    known = any(w.lower() in GIVEN or re.search(r'(?:ович|івна|ївна)$', w) for w in (a, b))
    return a + ' ' + b if known or a.lower() in EXACT else a + b


# ------------------------------------------------- columns that were read apart

ROLE = (r'(?:постачальни\w+|продав\w+|виконав\w+|підрядник\w*|орендодав\w+|отримувач\w*|одержувач\w*|'
        r'покуп\w+|замовник\w*|орендар\w*|платник\w*|отримує|сторон\w+)')

LABEL_LINE = (          # how a line that is only a label begins, and what may stand after it
    (('iban', 'number'), rx(r'(?:за )?рахун(?:ок|ком|ку)(?: на оплату)?(?: ?№)?$')),
    (('iban',), rx(r'(?:рахунок )?iban|[рп]/р|(?:поточний|банківський|розрахунковий) рахунок|рахунок \w+')),
    (('month',), rx(r'(?:звітний |розрахунковий )?(?:місяць|період)|за (?:який )?(?:місяць|період)')),
    (('code',), rx(r'(?:код|єдрпоу|рнокпп|ідентифікаційний|податковий номер|іпн)(?![а-яіїєґ])')),
    (('date',), rx(r'дата|складено|виставлено|виписано|(?:с|о)платити (?:до|не)|строк|термін|кінцевий|останній день|дійсн|'
                   r'діє|чинн|від$')),
    (('sum',), rx(r'разом|всього|усього|загал|сума|пдв|(?:у|в) т(?![а-яіїєґ])|(?:у|в) тому|(?:із|з) них|(?:вже |уже |раніше )?(?:с|о)плачен|'
                  r'борг|залиш|лишил|аванс|передоплат|ціна|вартість|до (?:с|о)плати|решта|податок|доплат|нова ціна|стара ціна|попередня ціна')),
    (('number',), rx(r'номер|№|(?:за )?(?:догов|контракт|угод)|підстава|акт|накладна|замовлення')),
    (('org',), rx(r'(?:%s|кому|від кого|для кого|хто |відправник|надавач|адресат|сторона|банк|назва|фірма|компанія)' % ROLE)),
)
VALUE_LINE = (
    ('iban', re.compile(r'^\s*U[AА]\s?\d')),
    ('org', re.compile(r'^\s*(?:ТОВ|ПП|ФОП|АТ|ПАТ|ПрАТ|ТДВ|КП|ДП|ФГ|Товариство|Приватне|Фізична)(?!\w)')),
    ('date', re.compile(r'^\s*(?:до |від )?(?:\d{1,2}[./]\d{1,2}[./]\d{2,4}|["«]?\d{1,2}["»]?\s+[а-яіїєґ]{5,9}\s+\d{4})'
                        r'(?:\s*(?:р\.?|року))?\s*\.?$')),
    ('month', re.compile(r'^\s*(?:\d{1,2}[./]20\d\d|[А-Яа-яІіЇїЄє]{5,9}\s+20\d\d)(?:\s*(?:р\.?|року))?\s*$')),
    ('sum', re.compile(r'^\s*\d[\d ]*(?:[.,]\d\d)?\s*(?:грн|гривень|₴)|^\s*\d[\d ]*[.,]\d\d\s*$')),
    ('code', re.compile(r'^\s*(?:\d{8}|\d{10}|\d{12})\s*$')),
    ('number', re.compile(r'^\s*(?:№\s*)?(?=\S*\d)[%s\d][\w/.-]{0,18}(?:\s*(?:\(|від)\s*\d.{5,20})?\s*$' % UP)),
)


def label_kind(line):
    """What a line that is only a label waits for; None if it is not a label."""
    text = repair_line(line.strip())
    bare = text.rstrip(' :').strip()
    if (not bare or len(bare) > 48 or len(bare.split()) > 6 or re.search(r'\d{3}|[«"|]|[.;]$|\d,\d', bare)
            or value_kinds(line)):
        return None
    for names, pattern in LABEL_LINE:
        if pattern.match(bare):
            return names
    return ('any',) if text.endswith(':') and len(bare.split()) <= 5 else None


def value_kinds(line):
    s = repair_digits(line)
    return [name for name, pattern in VALUE_LINE if pattern.search(s)]


def repair_line(line):
    return re.sub(r"[а-яіїєґ']+", lambda m: repair_word(m.group()), lower(line))


def join_label_column(lines):
    """Labels read first and their values after them become "label: value" lines again."""
    out, i, n = [], 0, len(lines)
    while i < n:
        j, kinds = i, []
        while j < n and lines[j].strip():
            k = label_kind(lines[j])
            if not k:
                break
            kinds.append(k)
            j += 1
        if len(kinds) < 2:
            out.append(lines[i])
            i += 1
            continue
        k = j
        while k < n and not lines[k].strip():
            k += 1
        v = k
        while v < n and lines[v].strip() and v - k < len(kinds) + 6:
            v += 1
        values = lines[k:v]
        types = [value_kinds(x) for x in values]
        pairs = align(kinds, types)
        good = sum(1 for a, b in enumerate(pairs) if b is not None and ('any' in kinds[a] or set(kinds[a]) & set(types[b])))
        if good < 2 or good * 2 < len(kinds):
            out.extend(lines[i:j])
            i = j
            continue
        used = max(b + 1 for b in pairs if b is not None)
        for a, b in enumerate(pairs):
            out.append(lines[i + a].rstrip(' :') + ':' + (' ' + values[b].strip() if b is not None else ''))
        out.extend(x for b, x in enumerate(values[:used]) if b not in pairs)
        i = k + used
    return out


def align(labels, values):
    """Best in-order pairing of label kinds with value kinds; None where a label got nothing."""
    n, m = len(labels), len(values)

    def fit(a, b):
        if 'any' in labels[a]:
            return 1
        if set(labels[a]) & set(values[b]):
            return 4
        if 'number' in labels[a] and 'code' in values[b]:
            return 1
        return -2 if values[b] else 0

    best = [[0] * (m + 1) for _ in range(n + 1)]
    for a in range(n - 1, -1, -1):
        for b in range(m - 1, -1, -1):
            best[a][b] = max(best[a + 1][b + 1] + fit(a, b), best[a + 1][b] - .5, best[a][b + 1] - .5)
    out, a, b = [None] * n, 0, 0
    while a < n and b < m:
        if best[a][b] == best[a + 1][b + 1] + fit(a, b):
            out[a] = b
            a, b = a + 1, b + 1
        elif best[a][b] == best[a + 1][b] - .5:
            a += 1
        else:
            b += 1
    return out


def split_columns(lines):
    """Two parties printed side by side: the left column first, then the right one."""
    out, i, n = [], 0, len(lines)
    while i < n:
        rows, j = [], i
        while j < n and lines[j].strip():
            cells = [c.strip() for c in lines[j].split('|')]
            if len(cells) != 2 or not cells[1]:
                if len(rows) >= 1 and len(cells) == 1 and j + 1 < n and lines[j + 1].count('|') == 1:
                    rows.append([cells[0], ''])
                    j += 1
                    continue
                break
            rows.append(cells)
            j += 1
        if len(rows) >= 2 and any(two_sided(a, b) for a, b in rows):
            out.extend([a for a, _ in rows if a] + [''] + [b for _, b in rows if b])
            i = j
        else:
            out.append(lines[i])
            i += 1
    return out


SIDE = (re.compile(r'(?:ТОВ|ПП|ФОП|АТ|ПАТ|ПрАТ|Товариство|Фізична особа|Приватне підприємство)(?!\w)'),
        re.compile(r'(?<!\d)(?:\d{8}|\d{10})(?!\d)'), re.compile(r'U[AА]\s?\d\d'),
        re.compile(r'(?i)' + ROLE))


def two_sided(a, b):
    return any(p.search(repair_digits(a)) and p.search(repair_digits(b)) for p in SIDE)


def layout(s):
    s = re.sub(r"(?<=[а-яіїєґ']) {2}(?=[а-яіїєґ])", ' ', s)
    s = re.sub(r'\t+| {2,}(?=\S)', lambda m: ' | ' if m.start() and s[m.start() - 1] not in '\n|' else ' ', s)
    s = re.sub(r'(?: *\| *)+', ' | ', s)
    lines = [x.strip(' |') if x.count('|') < 2 else x.strip() for x in s.split('\n')]
    lines = join_label_column(split_columns(lines))
    # a sentence that runs over the end of a long line
    out = []
    for x in lines:
        if (out and len(out[-1]) >= 50 and x and '|' not in out[-1] + x
                and (re.match(r"[а-яіїєґ(]", x) or re.search(r'(?<![\d,.])\d{1,3}$', out[-1])
                     and re.match(r'\d{3}(?:[ ,.]|$)', x))
                and not re.search(r'[.:;!?]$', out[-1])):
            out[-1] += ' ' + x
        else:
            out.append(x)
    return '\n'.join(out)


# ------------------------------------------------------------ digits in disguise

DIGIT = {'О': '0', 'о': '0', 'O': '0', 'o': '0', 'З': '3', 'з': '3', 'І': '1', 'і': '1', 'I': '1',
         'i': '1', 'l': '1', 'б': '6', 'Б': '6'}
MORE = dict(DIGIT, **{'В': '8', 'B': '8', 'S': '5', 's': '5', 'Ч': '4', 'ч': '4', 'Т': '7', 'T': '7',
                      'g': '9', 'q': '9', 'Z': '2', 'z': '2', '|': '1', 'Э': '3', 'D': '0', 'Q': '0'})
_D = '0-9' + ''.join(DIGIT)
NUMBERISH = re.compile(r'(?<![\w])(?![зіоoil])(?=[%s.,]*\d)[%s]+(?:[.,:][%s]+)*(?=грн|євро|коп|шт|[^\w]|$)' % (_D, _D, _D))


def _digits(s):
    return ''.join(DIGIT.get(c, c) for c in s)


def repair_digits(s):
    """Look-alike letters inside numbers become digits; the length does not change."""
    s = NUMBERISH.sub(lambda m: _digits(m.group()), s)
    # a group of a sum made of letters only: "ЗО 140,00", "7 ООО,00", "9,ОО"
    s = re.sub(r'(?<!\w)[ОЗІOIбl]{2,3}(?= \d{3}(?:[ ,.]|$))', lambda m: _digits(m.group()), s)
    s = re.sub(r'(?<=\d )[ОЗІOIбl]{3}(?=[ ,.]\d|,[ОO]{2}| грн|$)', lambda m: _digits(m.group()), s)
    s = re.sub(r'(?<=\d[,.])[ОOо]{2}(?!\w)', '00', s)
    s = re.sub(r'(?<=№ )[ОЗІб]{1,3}(?=/\d|[ ,;)]|\.?\s|\.?$)', lambda m: _digits(m.group()), s)
    s = re.sub(r'(?<=№ )([%s]{1,4}[-/])([ОЗІб]{1,4})(?!\w)' % UP, lambda m: m.group(1) + _digits(m.group(2)), s)
    # "до б листопада", "«З» грудня"; "З листопада" at the start of a sentence is a word
    s = re.sub(r'(?:(?<=[а-яіїєґ«"] )|(?<=[«"])|(?<=\n))(?:б|[ОЗІ](?<![.!?\n].)|[ОЗІб]{2})(?=[»"]? (?:січ|лют|бер|квіт|трав|черв|лип|серп|вер|жовт|лист|груд)[а-яіїєґ]{2,6} )',
               lambda m: _digits(m.group()), s)
    # one letter in front of a group: "б 047,20"; "З", "І" also begin sentences and join words
    def lone(m):
        before = s[:m.start()].rstrip(' ')
        after = s[m.end() + 1:m.end() + 4]
        if m.group() == 'б' or after[:1] == '0':
            return DIGIT[m.group()]
        if before and before[-1] not in '.!?\n;«"':
            return DIGIT[m.group()]
        return m.group()
    return re.sub(r'(?<!\w)[ЗІIбO](?= \d{3}(?:[ ,.]\d| грн| ?євро))', lone, s)


# ------------------------------------------------------------------ 2. people

MALE = """Андрій Антон Арсен Артем Архип Богдан Борис Вадим Валентин Валерій Василь Віктор Віталій Влас Володимир
Всеволод Вячеслав В'ячеслав Гаврило Геннадій Георгій Гліб Гнат Гордій Григорій Данило Демид Денис Дмитро
Едуард Євген Євстахій Єгор Єфрем Захар Зеновій Зіновій Іван Ігнат Ігор Ілля Йосип Карпо Кирило Клим Костянтин
Корній Кузьма Лев Леонід Лука Лук'ян Любомир Макар Максим Марко Мар'ян Матвій Микита Микола Мирон Мирослав
Михайло Назар Назарій Нестор Олег Олекса Олександр Олексій Омелян Онисим Орест Остап Павло Панас Петро Пилип
Платон Прокіп Радим Ратибор Роман Ростислав Руслан Святослав Северин Семен Сергій Соломон Степан Тарас
Тиміш Тимофій Тимур Федір Філіп Хома Юліан Юрій Юхим Яким Яків Ярема Ярослав""".split()
FEMALE = """Аліна Алла Анастасія Ангеліна Анна Антоніна Богдана Валентина Валерія Варвара Василина Віра Вікторія
Віолетта Галина Ганна Дана Дарина Дарія Діана Єва Євгенія Жанна Зінаїда Злата Зоя Зоряна Іванна Інна Ірина
Катерина Квітка Кіра Лариса Леся Лідія Лілія Любов Людмила Маргарита Марина Марія Мар'яна Марта Меланія Мирослава
Надія Наталія Наталка Неля Ніна Оксана Олександра Олена Олеся Ольга Орина Орися Параска Поліна Раїса Роксолана
Руслана Світлана Софія Соломія Стефанія Таїсія Тамара Тетяна Уляна Христина Юлія Яна Ярина Ярослава""".split()


def _patronymics(name):
    """Father's name -> the two patronymics."""
    odd = {'Ілля': ('Ілліч', 'Іллівна'), 'Лука': ('Лукич', 'Луківна'), 'Кузьма': ('Кузьмич', 'Кузьмівна'),
           'Хома': ('Хомич', 'Хомівна'), 'Лев': ('Львович', 'Львівна'), 'Яків': ('Якович', 'Яківна'),
           'Микола': ('Миколайович', 'Миколаївна'), 'Микита': ('Микитович', 'Микитівна'),
           'Ярема': ('Яремович', 'Яремівна'), 'Олекса': ('Олексійович', 'Олексіївна'),
           'Федір': ('Федорович', 'Федорівна'), 'Прокіп': ('Прокопович', 'Прокопівна'),
           'Тиміш': ('Тимошович', 'Тимошівна'), 'Григорій': ('Григорович', 'Григорівна')}
    if name in odd:
        return odd[name]
    if name.endswith('й'):
        return name + 'ович', name[:-1] + 'ївна'
    if name.endswith('ь'):
        return name + 'ович', name[:-1] + 'івна'
    stem = name[:-1] if name[-1] in 'ао' else name
    return stem + 'ович', stem + 'івна'


PATRONYMICS = {x for n in MALE for x in _patronymics(n)}
GIVEN = {n.lower(): n for n in MALE + FEMALE + sorted(PATRONYMICS)}
GIVEN_SHAPES = {}
for _n in GIVEN.values():
    GIVEN_SHAPES.setdefault(_alike(_n.lower()), _n)
FIRST = {n.lower() for n in MALE + FEMALE}

_W = r"[А-ЯІЇЄҐ][а-яіїєґ']+(?:-[А-ЯІЇЄҐ][а-яіїєґ']+)?"
_C = r"[А-ЯІЇЄҐ][А-ЯІЇЄҐ']{2,}(?:-[А-ЯІЇЄҐ']{3,})?"
_P = r"(?:[А-ЯІЇЄҐ][а-яіїєґ']+(?:[ое]вич(?:а|у|ем|еві)?|(?:лл|к|м)іч(?:а|у|ем)?|[ії]вн(?:а|и|і|у|ою))|" \
     r"[А-ЯІЇЄҐ']+(?:[ОЕ]ВИЧ|[ІЇ]ВНА))"
_G = r'(?:[ \t]+|\s*\n\s*)'
PERSON = (
    ('snp', re.compile(r"(?<![\w])(%s|%s)%s(%s|%s)%s(%s)(?![\w'])" % (_W, _C, _G, _W, _C, _G, _P))),
    ('nps', re.compile(r"(?<![\w])(%s|%s)[ ]+(%s)[ ]+(%s|%s)(?![\w'])" % (_W, _C, _P, _W, _C))),
    ('sii', re.compile(r"(?<![\w])(%s|%s)[ ]+([%s])\.[ ]?([%s])(?:\.|(?=[\s,;)]|$))" % (_W, _C, UP, UP))),
    ('iis', re.compile(r"(?<![\w.])([%s])\.[ ]?([%s])\.[ ]?(%s|%s)(?![\w'])" % (UP, UP, _W, _C))),
    ('ns', re.compile(r"(?<![\w])(%s)[ ]+(%s)(?![\w'])" % (_W, _C))),
    ('sn', re.compile(r"(?<![\w])(%s)[ ]+(%s)(?![\w'])" % (_C, _W))),
    ('two', re.compile(r"(?<![\w])(%s)[ ]+(%s)(?![\w'])" % (_W, _W))),
    ('si', re.compile(r"(?<![\w])(%s)[ ]+([%s])\.(?![ ]?[%s]\.)" % (_W, UP, UP))),
)
NOT_A_SURNAME = re.compile(r"(?i)шановн|директор|бухгалтер|підприєм|менеджер|керівник|голов|заступник|начальник|"
                           r"вербов|міст$|україн|підпис|договор|договір|рахунок|товариств|фізичн|особ|виконав|замовник|"
                           r"покупець|постачальник|фоп$|тов$|єдрпоу|рнокпп|іпн$|iban|печатк|повагою|додаток|акт$|м\.|"
                           r"(?:[ое]вич|[ії]вна)$")


def title(w):
    return '-'.join(x[:1].upper() + x[1:].lower() for x in w.split('-'))


def given(w):
    """A first name or a patronymic, repaired when a scan has damaged it."""
    low = w.lower()
    if low in GIVEN:
        return GIVEN[low]
    return GIVEN_SHAPES.get(_alike(low), title(w))


def first_name(w, female):
    """The nominative of a first name that may stand in another case."""
    low = w.lower()
    if low in FIRST:
        return GIVEN[low]
    best = None
    for n in (FEMALE if female else MALE):
        stem = n.lower().rstrip('аяйьо') if n[-1] in 'аяйьо' else n.lower()
        if low.startswith(stem) and len(low) - len(stem) <= 3 and (not best or len(stem) > len(best[0])):
            best = (stem, n)
    return best[1] if best else given(w)


def is_first(w):
    """The nominative first name behind a word, or None."""
    low = w.lower()
    if given(w).lower() in FIRST:
        return given(w)
    for female in (True, False):
        n = first_name(w, female)
        if n.lower() in FIRST and re.fullmatch(r'(?:[аяуюіїеєй]|ою|ею|єю|ом|ем|єм|ові|еві|єві)?', low[len(n.rstrip('аяйьо')):]):
            return n
    return None


def plain_surname(s, name):
    """A surname beside a first name that stood in another case: back to the nominative."""
    female = name in FEMALE
    return nominative(s, name, '')[0] if not female else re.sub(r'(ськ|цьк|зьк)(?:ою|ої|ій|у)$', r'\1а', s)


def nominative(surname, name, patr):
    low = patr.lower()
    female = bool(re.search(r'[ії]вн', low))
    if low.endswith('вна') or low.endswith('ич') or low.endswith('іч'):
        return surname, given(name), given(patr)
    s = surname
    if female:
        s = re.sub(r'(ськ|цьк|зьк)(?:ою|ої|ій|у)$', r'\1а', s)
        s = re.sub(r'([оіеи][вн]|н)(?:ою|ої|ій|у)$', r'\1а', s) if len(s) > 5 else s
    else:
        s = re.sub(r'(ськ|цьк|зьк)(?:им|ого|ому)$', r'\1ий', s)
        s = re.sub(r'(енк|ешк|ечк|очк)(?:ом|а|у|ові)$', r'\1о', s)
        s = re.sub(r'([уюаяиі]к|[иа]ч|ин|ів|ан|ар|ець)(?:ом|ем|а|у|ові|еві)$', r'\1', s)
    p = re.sub(r'([ії]вн)\w+$', r'\1а', patr) if female else re.sub(r'(вич|іч)\w+$', r'\1', patr)
    return s, first_name(name, female), given(p)


def find_people(s):
    """[(start, end, "Surname Name Patronymic" or "Surname I. B.", rank)], 3 for a full name."""
    found, taken = [], [False] * (len(s) + 1)

    def add(m, text, rank):
        if not any(taken[m.start():m.end()]):
            for i in range(m.start(), m.end()):
                taken[i] = True
            found.append((m.start(), m.end(), text, rank))

    for kind, pattern in PERSON:
        for m in pattern.finditer(s):
            g = [x for x in m.groups()]
            if kind == 'snp':
                if NOT_A_SURNAME.search(g[0]):
                    continue
                a, b, c = nominative(title(g[0]), title(g[1]), title(g[2]))
                add(m, '%s %s %s' % (a, b, c), 3)
            elif kind == 'nps':
                if NOT_A_SURNAME.search(g[0]) or NOT_A_SURNAME.search(g[2]):
                    continue
                a, b, c = nominative(title(g[2]), title(g[0]), title(g[1]))
                add(m, '%s %s %s' % (a, b, c), 3)
            elif kind == 'sii' and not NOT_A_SURNAME.search(g[0]):
                add(m, '%s %s. %s.' % (title(g[0]), g[1], g[2]), 1)
            elif kind == 'iis' and not NOT_A_SURNAME.search(g[2]):
                add(m, '%s %s. %s.' % (title(g[2]), g[0], g[1]), 1)
            elif kind == 'ns' and given(g[0]).lower() in FIRST and not NOT_A_SURNAME.search(g[1]):
                add(m, '%s %s' % (title(g[1]), given(g[0])), 2)
            elif kind == 'sn' and given(g[1]).lower() in FIRST and not NOT_A_SURNAME.search(g[0]):
                add(m, '%s %s' % (title(g[0]), given(g[1])), 2)
            elif kind == 'two':
                a, b = is_first(g[0]), is_first(g[1])
                if a and not b and not NOT_A_SURNAME.search(g[1]):
                    add(m, '%s %s' % (g[1] if a.lower() == g[0].lower() else plain_surname(g[1], a), a), 2)
                elif b and not a and not NOT_A_SURNAME.search(g[0]):
                    add(m, '%s %s' % (g[0] if b.lower() == g[1].lower() else plain_surname(g[0], b), b), 2)
            elif kind == 'si' and not NOT_A_SURNAME.search(g[0]):
                add(m, '%s %s.' % (title(g[0]), g[1]), 1)
    return sorted(found)


# ------------------------------------------------------------------- 3. firms

FORMS = (
    ('ТОВ', r'(?i:товариств\w+\s+з\s+обмеженою\s+відповідальністю)|ТОВ|ТзОВ'),
    ('ФОП', r'(?i:фізичн\w+\s+особ\w+\s*[-–]?\s*підприєм\w+)|ФОП|СПД|[Пп]ідприємець|[Пп]ідприємця|[Пп]ідприємцем'),
    ('ПрАТ', r'(?i:приватн\w+\s+акціонерн\w+\s+товариств\w+)|ПрАТ|ПРАТ'),
    ('ПАТ', r'(?i:публічн\w+\s+акціонерн\w+\s+товариств\w+)|ПАТ'),
    ('ПП', r'(?i:приватн\w+\s+підприємств\w+)|ПП'),
    ('АТ', r'(?i:акціонерн\w+\s+товариств\w+)|АТ(?:\s+КБ)?|АБ'),
    ('ТДВ', r'(?i:товариств\w+\s+з\s+додатковою\s+відповідальністю)|ТДВ'),
    ('КП', r'(?i:комунальн\w+\s+підприємств\w+)|КП'),
    ('КНП', r'(?i:комунальн\w+\s+некомерційн\w+\s+підприємств\w+)|КНП'),
    ('ДП', r'(?i:державн\w+\s+підприємств\w+|дочірн\w+\s+підприємств\w+)|ДП'),
    ('СФГ', r'(?i:селянськ\w+\s+\(?фермерськ\w+\)?\s+господарств\w+)|СФГ'),
    ('ФГ', r'(?i:фермерськ\w+\s+господарств\w+)|ФГ'),
    ('НВП', r'(?i:науково-виробнич\w+\s+підприємств\w+)|НВП'),
    ('ГО', r'(?i:громадськ\w+\s+організаці\w+)|ГО'),
    ('СК', r'(?i:сільськогосподарськ\w+\s+кооператив\w*)|СК'),
)
FIRM = re.compile(r'(?<![\w])(?:' + '|'.join('(?P<f%d>%s)' % (i, p) for i, (_, p) in enumerate(FORMS)) +
                  r')(?![\w])\s*[:,]?\s*(?=["«%s])' % UP)
QUOTED = re.compile(r'[«"]\s*([^»"«]{2,70}?)\s*[»"]')
OPEN = re.compile(r"[«\"]?\s*([%s\d][\w'’.-]*(?:[ ][%s\d][\w'’-]*){0,3})" % (UP, UP))
BANKISH = re.compile(r'(?i)банк|кредит\b|мфо|\bбанку\b')


class Firm:
    __slots__ = ('s', 'e', 'form', 'name', 'ours', 'bank')

    def __init__(self, s, e, form, name):
        name = re.sub(r'\s+', ' ', name).strip(' .,')
        if name.isupper() and max(map(len, name.split())) > 5:
            name = ' '.join(title(w) if len(w) > 3 else w for w in name.split())
        self.s, self.e, self.form, self.name = s, e, form, name
        self.ours = near(self.name.lower(), OUR_NAME)
        self.bank = False

    def __str__(self):
        return '%s %s' % (self.form, self.name) if self.form == 'ФОП' else '%s «%s»' % (self.form, self.name)


def near(a, b):
    """The same name up to scanner damage."""
    if a == b:
        return True
    a, b = _alike(a.replace(' ', '')), _alike(b.replace(' ', ''))
    if a == b:
        return True
    if abs(len(a) - len(b)) > 2 or min(len(a), len(b)) < 5:
        return False
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1] <= max(1, len(b) // 6)


def find_firms(s, repaired, people, ibans):
    out = []
    for m in FIRM.finditer(repaired):
        form = next(FORMS[i][0] for i in range(len(FORMS)) if m.group('f%d' % i))
        if form == 'ФОП':
            who = next((x for x in people if m.end() - 1 <= x[0] <= m.end() + 3), None)
            if who:
                out.append(Firm(m.start(), who[1], form, who[2]))
            continue
        q = QUOTED.match(s, m.end()) or OPEN.match(s, m.end())
        if q:
            out.append(Firm(m.start(), q.end(), form, q.group(1)))
    # a firm called without its form: «Назва» after a role word is rare, our own name is not
    for m in QUOTED.finditer(s):
        if near(m.group(1).lower(), OUR_NAME) and not any(f.s <= m.start() < f.e for f in out):
            out.append(Firm(m.start(), m.end(), 'ТОВ', m.group(1)))
    for f in out:
        before = s[max(0, f.s - 30):f.s].lower()
        after_account = any(0 <= f.s - e <= 45 and '\n' not in s[e:f.s] for _, e, _ in ibans)
        f.bank = bool(not f.ours and f.form != 'ФОП' and (
            BANKISH.search(f.name) or re.search(r'банк\w*\s*(?:отримувача|одержувача)?\s*[:,–-]?\s*$', before) or
            f.form in ('АТ', 'ПАТ', 'ПрАТ') and (after_account or re.search(r'(?<!\w)[ву]\s*$', before))))
    return sorted(out, key=lambda f: f.s)


# ------------------------------------------- 4. dates, accounts, codes and sums

MONTHS = {'січ': 1, 'лют': 2, 'бер': 3, 'кві': 4, 'тра': 5, 'чер': 6, 'лип': 7, 'сер': 8, 'вер': 9,
          'жов': 10, 'лис': 11, 'гру': 12}
MONTH = (r'((?:січ|берез|квіт|трав|черв|лип|серп|верес|жовт|груд)(?:ень|нем|ня|ні)|лют(?:ий|ого|ому|им)|'
         r'листопад(?:а|і|у|ом)?)')

DATE_NUM = re.compile(r'(?<![\d.,/-])(\d{1,2}) ?([./-]) ?(\d{1,2}) ?\2 ?(20\d\d|\d\d)(?![\d/]|[.,-]\d)')
DATE_ISO = re.compile(r'(?<![\d/-])(20\d\d)-(\d\d)-(\d\d)(?![\d/-])')
DATE_WORD = re.compile(r'(?<![\d.,])["«]?\s*(\d{1,2})(?:-?го|-?е)?\s*["»]?\s*' + MONTH + r'\s*,?\s*(20 ?\d\d)?(?!\d)')
MONTH_NUM = re.compile(r'(?<![\d.,/-])(0?[1-9]|1[0-2]) ?[./] ?(20\d\d)(?![\d/-]|\.\d)')
MONTH_WORD = re.compile(r'(?<![а-яіїєґ])' + MONTH + r'\s*(?:місяць|місяця)?\s*(20 ?\d\d)?(?!\d)')
PHONE = (re.compile(r'\+\s?\d{2}(?:[\s()-]*\d){9,10}'),
         re.compile(r'\(0\d{2}\)(?:[\s-]?\d){7}'),
         re.compile(r'(?<!\d)0\d{2}[\s-]\d{3}[\s-]?\d{2}[\s-]?\d{2}(?!\d)'),
         re.compile(r'тел(?:ефон\w*|\.)?[ .:№]*(?:\d[\s()-]*){6,12}'))
IBAN = re.compile(r'(?<![^\W\d_])[UuИ][AАaа][ ]?((?:[%s][ \n]?){27})(?!\d)' % ('0-9' + ''.join(MORE).replace('|', '')))
CODE = re.compile(r'(?<![\w.,/+-])(\d{12}|\d{10}|\d{8})(?!\w|/|[.,-]\d)')
CODE_LOOSE = re.compile(r'(?:код\w*|єдрпоу|рнокпп|дрфо|іпн|номер|картки)[^\d\n]{0,40}((?:\d ?){7,11}\d)(?! ?\d)')
VAT_NUMBER = re.compile(r'(?:іпн|інн|індивідуальн\w+ податков\w+ номер|платник\w* пдв|свідоцтв\w+)[^\d]{0,30}$')

NUMBER = re.compile(r"(?<![\d.,/№\x00])(?<!№ )(\d{1,3}(?:[ ']\d{3})+|\d{1,3}(?:\.\d{3})+(?=,\d\d)|\d+)"
                    r"(?:[.,](\d{1,3})(?!\d))?(?!\d)")
CURRENCY = re.compile(r"(?: ?\([^()\n]{6,200}\))?[ \n]?(?:(тис|млн)\.? ?)?"
                      r"(грн|гривен\w*|гривн\w|₴|uah|євро|eur|€|дол\w*\.?(?: сша)?|usd|\$)")
CURRENCY_BEFORE = re.compile(r'(₴|uah|eur|€|usd|\$) ?$')
CURRENCY_LABEL = re.compile(r'[а-яіїєґ][^\d\n\x00]{1,30}(грн|гривнях|євро|дол\w*)\.? ?\)? ?[:|–] ?$')
KOPECKS = re.compile(r'\.? ?(?:та |і )?(\d\d) ?коп')

UNITS = {'нуль': 0, 'один': 1, 'одна': 1, 'одне': 1, 'одну': 1, 'два': 2, 'дві': 2, 'три': 3, 'чотири': 4,
         'пять': 5, 'шість': 6, 'сім': 7, 'вісім': 8, 'девять': 9, 'десять': 10, 'одинадцять': 11,
         'дванадцять': 12, 'тринадцять': 13, 'чотирнадцять': 14, 'пятнадцять': 15, 'шістнадцять': 16,
         'сімнадцять': 17, 'вісімнадцять': 18, 'девятнадцять': 19, 'двадцять': 20, 'тридцять': 30,
         'сорок': 40, 'пятдесят': 50, 'шістдесят': 60, 'сімдесят': 70, 'вісімдесят': 80, 'девяносто': 90,
         'сто': 100, 'двісті': 200, 'триста': 300, 'чотириста': 400, 'пятсот': 500, 'шістсот': 600,
         'шістьсот': 600, 'сімсот': 700, 'вісімсот': 800, 'девятсот': 900}
THOUSANDS = {'тисяча': 1000, 'тисячі': 1000, 'тисяч': 1000, 'тисячу': 1000, 'мільйон': 10 ** 6,
             'мільйони': 10 ** 6, 'мільйонів': 10 ** 6}
MONEY_WORDS = ('гривень', 'гривні', 'гривня', 'гривню', 'грн', 'євро', 'доларів', 'долари', 'долар')
SPELLED = {w: (v, False) for w, v in UNITS.items()}
SPELLED.update({w: (v, True) for w, v in THOUSANDS.items()})
NUMERALS = {_alike(w): hit for w, hit in SPELLED.items()}
NUMERAL_SIZES = sorted({len(w) for w in NUMERALS}, reverse=True)
MONEY_SHAPES = tuple(_alike(w) for w in MONEY_WORDS)
KOP_SHAPE = _alike('коп')

DAY_WORDS = {'одного': 1, 'двох': 2, 'трьох': 3, 'чотирьох': 4, "п'яти": 5, 'шести': 6, 'семи': 7, 'восьми': 8,
             "дев'яти": 9, 'десяти': 10, 'одинадцяти': 11, 'дванадцяти': 12, 'тринадцяти': 13,
             'чотирнадцяти': 14, "п'ятнадцяти": 15, 'двадцяти': 20, 'тридцяти': 30, 'сорока': 40,
             "п'ятдесяти": 50, 'шістдесяти': 60, "дев'яноста": 90}
DAY_WORDS.update({w: UNITS[w.replace("'", '')] for w in (
    'один', 'два', 'три', 'чотири', "п'ять", 'шість', 'сім', 'вісім', "дев'ять", 'десять', 'дванадцять',
    'чотирнадцять', "п'ятнадцять", 'двадцять', 'тридцять', 'сорок', "п'ятдесят", 'шістдесят')})
_KIND = r'(банківськ\w*|робоч\w*|календарн\w*)?'
_DAY = r'(дн(?:ів|і|я|ями|ях)(?!\w)|днів|день(?!\w)|доб[иіу]?(?!\w)|тиж\w+)'
DAYS = (re.compile(r"(?<![\d.,])(\d{1,3})(?:-?(?:ти|х|и|ма|го|й|ий|му))?\s*(?:\([^()\n]{2,40}\))?\s*" + _KIND + r'\s*' + _DAY),
        re.compile(r"(?<![\d.,])(\d{1,3})\s*-?\s*(?:ти|х|и)?\s*-?\s*()(денн\w+)"),
        re.compile(r"(?<![а-яіїєґ'])((?:двадцят[иь] |тридцят[иь] |сорока? )?(?:%s))\s*(?:\(\d+\)\s*)?%s\s*%s"
                   % ('|'.join(sorted(DAY_WORDS, key=len, reverse=True)), _KIND, _DAY)))
HALF = re.compile(r'(?<![а-яіїєґ])половин[ауи](?!\w)(?!\s*(?:дня|місяц|рок|годин|\d))')
PERCENT = re.compile(r'(?<![\d.,])(\d{1,3})(?:[.,](\d+))?\s*(?:\([^()\n]{3,40}\)\s*)?(?:%|відсот|процент)')


def make_date(y, m, d):
    try:
        y = int(str(y).replace(' ', ''))
        return datetime.date(y + 2000 if y < 100 else y, int(m), int(d))
    except ValueError:
        return None


def iban_ok(digits):
    return int(digits[2:] + '3010' + digits[:2]) % 97 == 1


def currency_name(word):
    w = word.strip().lower()
    if w[:3] in ('євр', 'eur') or w == '€':
        return 'євро'
    if w[:3] in ('дол', 'usd') or w == '$':
        return 'долари США'
    return 'грн'


class Sum:
    """A number of the paper: value, currency (if named), whether it has kopecks."""
    __slots__ = ('s', 'e', 'v', 'cur', 'dec')

    def __init__(self, s, e, v, cur=None, dec=False):
        self.s, self.e, self.v, self.cur, self.dec = s, e, round(v, 3), cur, dec

    @property
    def money(self):
        return bool(self.cur or self.dec)


def same(a, b, gap=0.011):
    return a is not None and b is not None and abs(a - b) <= gap


class Paper:
    """One paper: its repaired text and everything in it that has a recognisable shape.

    r  cleaned text;  n  the same with digits repaired;  x  lower case with digits and business
    words repaired;  m  x without what is already recognised.  All have the same length."""

    def __init__(self, text):
        self.r = layout(clean(text))
        self.n = repair_digits(self.r)
        self.x = re.sub(r"[а-яіїєґ']+", lambda m: repair_word(m.group()), lower(self.n))
        if len(self.x) != len(self.n):
            self.x = lower(self.n)
        self._mask = list(self.x)
        self.ibans = self._ibans()
        self.phones = []
        for pattern in PHONE:
            for m in pattern.finditer(self.masked()):
                self.phones.append((m.start(), m.end()))
                self.hide(m.start(), m.end())
        self.dates = self._dates()
        self.months = self._months()
        self.codes = self._codes()
        self.people = find_people(self.n)
        cased = ''.join(b.upper() if a.isupper() else b for a, b in zip(self.n, self.x))
        self.firms = find_firms(self.n, cased, self.people, self.ibans)
        self.m = self.masked()
        self.percents = [(m.start(), m.end(), float(m.group(1) + '.' + (m.group(2) or '0')))
                         for m in PERCENT.finditer(self.m)]
        self.percents += [(m.start(), m.end(), 50.0) for m in HALF.finditer(self.m)]
        self.percents.sort()
        self.days = self._days()
        self.rows = []
        self.numbers = self._numbers()
        self.sums = [a for a in self.numbers if a.money]
        self.worded = self._worded()
        self.all_lines = None
        self.line_sums = self._line_sums()

    def masked(self):
        return ''.join(self._mask)

    def hide(self, s, e):
        self._mask[s:e] = '\x00' * (e - s)

    def _ibans(self):
        out = []
        for m in IBAN.finditer(self.r):
            raw = re.sub(r'\s', '', m.group(1))
            digits = ''.join(c if c.isdigit() else MORE[c] for c in raw)
            if not iban_ok(digits):
                # a letter may stand for another digit than usual: the check number tells
                for i, c in enumerate(raw):
                    if not c.isdigit():
                        good = [d for d in '0123456789' if iban_ok(digits[:i] + d + digits[i + 1:])]
                        if len(good) == 1:
                            digits = digits[:i] + good[0] + digits[i + 1:]
                            break
            out.append((m.start(), m.end(), 'UA' + digits))
            self.hide(m.start(), m.end())
        return out

    def _dates(self):
        out, s = [], self.masked()
        for pattern, order in ((DATE_NUM, (4, 3, 1)), (DATE_ISO, (1, 2, 3)), (DATE_WORD, (3, 2, 1))):
            for m in pattern.finditer(s):
                y, mo, d = (m.group(i) for i in order)
                mo = MONTHS.get(mo[:3], mo) if mo else mo
                value = make_date(y or 2000, mo, d)
                if value and 1990 <= value.year <= 2100:
                    lead = len(m.group()) - len(m.group().lstrip())
                    out.append([m.start() + lead, m.end(), value, bool(y)])
        known = [d[2].year for d in out if d[3]]
        for d in out:
            if not d[3] and known:
                d[2] = d[2].replace(year=known[0])
        for d in out:
            self.hide(d[0], d[1])
        return sorted((s, e, v) for s, e, v, given_year in out if given_year or known)

    def _months(self):
        out, s = [], self.masked()
        for m in MONTH_NUM.finditer(s):
            out.append((m.start(), m.end(), int(m.group(1)), int(m.group(2))))
            self.hide(m.start(), m.end())
        for m in MONTH_WORD.finditer(s):
            year = int(m.group(2).replace(' ', '')) if m.group(2) else None
            out.append((m.start(), m.end(), MONTHS[m.group(1)[:3]], year))
            if year:
                self.hide(m.start(2), m.end(2))
        return sorted(out)

    def _codes(self):
        """[(start, end, digits)] of company and personal codes; VAT numbers are left out."""
        out, s = [], self.masked()
        for pattern in (CODE, CODE_LOOSE):
            for m in pattern.finditer(s):
                digits = m.group(1).replace(' ', '')
                if any(a < m.end(1) and m.start(1) < b for a, b, _ in out) or len(digits) not in (8, 10, 12):
                    continue
                out.append((m.start(1), m.end(1), digits))
                self.hide(m.start(1), m.end(1))
        self.vat_numbers = [c for c in out if len(c[2]) == 12 or
                            len(c[2]) == 10 and re.search(r'пдв[^\d]{0,20}$', s[max(0, c[0] - 40):c[0]])]
        return sorted(c for c in out if c not in self.vat_numbers)

    def _days(self):
        out = []
        for pattern in DAYS:
            for m in pattern.finditer(self.m):
                if any(a < m.end() and m.start() < b for a, b, _, _ in out):
                    continue
                w = m.group(1).strip()
                n = int(w) if w.isdigit() else sum(DAY_WORDS.get(z, 0) for z in w.split())
                kind = {'б': 'банківські', 'р': 'робочі', 'к': 'календарні'}.get((m.group(2) or '')[:1])
                if m.group(3).startswith('тиж'):
                    n *= 7
                if n:
                    out.append((m.start(), m.end(), n, kind))
        return sorted(out)

    # ---- numbers

    def _numbers(self):
        out = []
        pos = 0
        for line in self.m.split('\n'):
            solved = self._solve_row(line, pos)
            out.extend(solved if solved else self._plain_numbers(line, pos))
            pos += len(line) + 1
        return out

    def _finish(self, s, e, v, dec):
        """Adds the currency and separate kopecks; None if the number is not a quantity or a sum."""
        t, end = self.m, e
        tail = t[e:e + 240]
        before = t[max(0, s - 5):s]
        cur = None
        m = CURRENCY.match(tail)
        if m:
            cur, end = currency_name(m.group(2)), e + m.end()
            if m.group(1):
                v *= 1000 if m.group(1) == 'тис' else 10 ** 6
            k = KOPECKS.match(t[end:end + 14])
            if k and not dec:
                v, dec, end = v + int(k.group(1)) / 100, True, end + k.end()
        else:
            m = CURRENCY_BEFORE.search(before) or CURRENCY_LABEL.search(t[max(0, s - 45):s])
            if m:
                cur = currency_name(m.group(1))
        if not cur:
            if re.match(r'\s?(?:%|відсот|процент)|[/:-]\d|[xх×]\d|\.\d', tail):
                return None
            if re.search(r'[\w][-/]$|[×xх:]$', before) or re.search(r'[a-z]$', before):
                return None
        return Sum(s, end, v, cur, dec)

    def _plain_numbers(self, line, pos):
        out = []
        for m in NUMBER.finditer(line):
            whole = re.sub(r"[ '.]", '', m.group(1))
            frac = m.group(2)
            if len(whole) > 11:
                continue
            a = self._finish(pos + m.start(), pos + m.end(), float(whole + '.' + (frac or '0')), len(frac or '') == 2)
            if a:
                out.append(a)
        return out

    def _solve_row(self, line, pos):
        """A table row read without borders: "12 105,50 1 266,00" is 12 x 105,50 = 1 266,00."""
        groups = [(m.start(), m.end(), m.group()) for m in re.finditer(r'(?<![\w.,/-])\d+(?:[.,]\d{1,3})?(?![\w/]|[.,]\d)', line)]
        if not 3 <= len(groups) <= 14:
            return None
        readings = []

        def go(i, acc):
            if len(readings) > 600:
                return
            if i == len(groups):
                readings.append(acc)
                return
            text, j = groups[i][2], i
            while True:
                v = float(text.replace(',', '.'))
                go(j + 1, acc + [(groups[i][0], groups[j][1], v, bool(re.search(r'[.,]\d\d$', text)))])
                if (not text.isdigit() or j + 1 == len(groups) or len(groups[i][2]) > 3 or
                        groups[j + 1][0] - groups[j][1] != 1 or line[groups[j][1]] != ' ' or
                        not re.match(r'\d{3}(?:\D|$)', groups[j + 1][2])):
                    return
                j += 1
                text += groups[j][2]

        go(0, [])
        best, top = None, 0
        for r in readings:
            hits = [(a, b, c) for i, a in enumerate(r) for j, b in enumerate(r[i + 1:i + 4], i + 1)
                    for c in r[j + 1:j + 4]
                    if a[2] > 0 and b[2] > 0 and c[2] >= b[2] and c[3] and a[2] * b[2] > 1
                    and abs(a[2] * b[2] - c[2]) < 0.0051]
            hits = [h for h in hits if not (h[0][2] == 1 and h[1][2] == h[2][2]) or len(r) <= 5]
            if len(hits) > top or len(hits) == top and best and len(r) < len(best[0]):
                if hits:
                    best, top = (r, hits), len(hits)
        if not best:
            return None
        for a, b, c in best[1]:
            self.rows.append((a[2], b[2], c[2], pos + a[0], pos + c[1]))
        done = [self._finish(pos + s, pos + e, v, dec) for s, e, v, dec in best[0]]
        return [a for a in done if a]

    def _worded(self):
        """[(start, end, value)] of sums written in words."""
        where = [i for i, c in enumerate(self.x) if c not in " '\n-"]
        o = ''.join(self.x[i] if self.x[i].isalnum() else '.' for i in where)      # as read
        c = _alike(o)                                                              # look-alikes merged
        out, i, n = [], 0, len(c)

        def word(at, started):
            if o.startswith(MONEY_WORDS, at):
                return None
            exact = next((z for z in NUMERAL_SIZES if o[at:at + z] in SPELLED), 0)
            loose = next((z for z in NUMERAL_SIZES if c[at:at + z] in NUMERALS), 0)
            if exact and loose < exact + 3:
                return exact, SPELLED[o[at:at + exact]]
            if loose:
                return loose, NUMERALS[c[at:at + loose]]
            if started:
                for w, hit in NUMERALS.items():
                    if len(w) >= 5 and len(c) >= at + len(w) and sum(a != b for a, b in zip(w, c[at:])) <= 1:
                        return len(w), hit
            return None

        def number(at):
            total = part = 0
            limit, count = 1000, 0
            while at < n:
                hit = word(at, count > 0)
                if not hit:
                    break
                size, (v, big) = hit
                if big:
                    total += max(part, 1) * v
                    part, limit = 0, 1000
                else:
                    if v >= limit:
                        break
                    part += v
                    limit = 100 if v >= 100 else 10 if v >= 20 else 1
                at += size
                count += 1
            return at, total + part, count

        while i < n:
            starts = c[i].isalpha() and (where[i] == 0 or not self.x[where[i] - 1].isalpha())
            if not starts:
                i += 1
                continue
            end, value, count = number(i)
            if not count:
                i += 1
                continue
            money = next((w for w in MONEY_SHAPES if c.startswith(w, end)), None)
            if not money and count >= 2:
                money = next((w for w in MONEY_SHAPES if len(w) > 4 and len(c) >= end + len(w)
                              and sum(a != b for a, b in zip(w, c[end:])) <= 1), None)
            if money:
                end += len(money)
                k = re.match(r'\.?(\d\d)' + KOP_SHAPE, c[end:end + 7])
                if k:
                    value += int(k.group(1)) / 100
                    end += k.end()
                else:
                    stop, kop, cnt = number(end)
                    if cnt and c.startswith(KOP_SHAPE, stop) and kop < 100:
                        value += kop / 100
                        end = stop
                out.append((where[i], where[min(end, n) - 1] + 1, round(value, 2)))
            elif count >= 3 and value >= 1000:
                out.append((where[i], where[end - 1] + 1, round(value, 2)))
            i = max(end, i + 1)
        return out

    def _line_sums(self):
        """Every total that neighbouring lines (or parts divided by ";") give when added up."""
        cells, start = [], 0
        for m in re.finditer(r'[\n;]|$', self.x):
            inside = [a for a in self.sums if start <= a.s < m.start()]
            label = self.x[start:m.start()]
            start = m.end()
            if inside and not TOTAL_LINE.search(label):
                cells.append(inside[-1].v)
            elif label.strip():
                cells.append(None)
        out, longest = set(), 0
        for i in range(len(cells)):
            total = 0
            for j in range(i, min(len(cells), i + 40)):
                if cells[j] is None:
                    break
                total += cells[j]
                if j > i:
                    out.add(round(total, 2))
                    if j - i + 1 > longest:
                        longest, self.all_lines = j - i + 1, round(total, 2)
        return out

    # ---- places

    def line(self, pos):
        s = self.x.rfind('\n', 0, pos) + 1
        e = self.x.find('\n', pos)
        return s, len(self.x) if e < 0 else e

    def sentence(self, pos):
        """Start and end of the sentence around a position."""
        s = 0
        for m in SENTENCE.finditer(self.x):
            if m.start() >= pos:
                return s, m.start() + 1
            s = m.end()
        return s, len(self.x)


TOTAL_LINE = re.compile(r'^\W*(?:разом|всього|усього|загал|підсумок|сума|пдв|(?:у|в) т\w*\.? ?ч\w*\.? пдв|(?:із|з) них)|'
                        r'податок|сплачен|оплачен|до ?сплати|до ?оплати|борг|залиш|лишил|аванс|передоплат|прописом')
SENTENCE = re.compile(r'(?<![\s(.][а-яіїєґ])(?<!грн)(?<!коп)(?<!вул)(?<!тел)(?<!\bшт)(?<!\bуп)(?<!\bст)(?<!\d)[.!?;]\s+(?=\S)|'
                      r'(?<=\d)[.;]\s+(?=[а-яіїєґ«"])|\n\s*(?=\d{1,2}(?:\.\d{1,2})*[.)]\s|[-–•*]\s|\n)|\n')


# ------------------------------------------------ 5. choosing among candidates

def majority(values):
    """The most frequent value; the earliest one if several are equally frequent."""
    values = [v for v in values if v is not None]
    return max(values, key=lambda v: (values.count(v), -values.index(v))) if values else None


TAIL = r'[\s:;,|–(«"]*(?:№ ?\d ?)?$'
SELLER = rx(r'(?:постачальни\w+|продав\w+|виконав\w+|підрядник\w*|орендодав\w+|наймодав\w+|отримувач\w*|одержувач\w*|'
            r'хто (?:виконав|надав|продає|постачає)|кому платити|платити|від кого|відправник\w*|надавач\w*|'
            r'(?<!\w)від|пропонує|пропозиція)' + TAIL)
BUYER = rx(r'(?:покуп\w+|замовник\w*|орендар\w*|платник\w*|для кого|кому|наймач\w*)' + TAIL)
STRANGER = rx(r'(?:перевізник\w*|експедитор\w*|субпідрядник\w*|страхов\w+|виробник\w*|гарант\w*|аудитор\w*|третя особа|'
              r'колишн\w+|попередн\w+|служб\w+ доставки)' + TAIL)


def same_firm(a, b):
    if a.form == 'ФОП' or b.form == 'ФОП':
        return a.form == b.form and near(a.name.split()[0].lower(), b.name.split()[0].lower())
    return near(a.name.lower(), b.name.lower())


def other_firms(p):
    """Mentions of the other side: the firm that is neither the reader nor a bank."""
    groups = []
    for bank_too in (False, True):
        for f in p.firms:
            if f.ours or f.bank and not bank_too:
                continue
            g = next((g for g in groups if same_firm(g[0], f)), None)
            if g is None:
                groups.append([f])
            else:
                g.append(f)
        if groups:
            break
    if not groups:
        return []

    def weight(g):
        w = min(len(g), 3) + (1 if g is groups[0] else 0)
        for f in g:
            before = p.x[max(0, f.s - 45):f.s]
            w += 4 * bool(SELLER.search(before)) - 3 * bool(BUYER.search(before)) - 6 * bool(STRANGER.search(before))
            w += 2 * any(0 <= c[0] - f.e <= 130 and c[2] != OUR_CODE for c in p.codes)
        return w

    return max(groups, key=weight)


def other_name(p):
    group = other_firms(p)
    if group:
        full = [f for f in group if f.form != 'ФОП' or '.' not in f.name] or group
        form = majority([f.form for f in full])
        name = majority([f.name for f in full])
        best = next(f for f in full if f.name == name)
        best.form = form
        return str(best)
    # an entrepreneur named without "ФОП": the person beside a ten-digit code
    for c in p.codes:
        if len(c[2]) == 10:
            who = [q for q in p.people if q[3] == 3 and -200 <= q[0] - c[0] <= 120]
            if who:
                return 'ФОП ' + min(who, key=lambda q: abs(q[0] - c[0]))[2]
    return None


def last_party(p, pos):
    """True if the last side named before a position is the reader, False if the other one."""
    marks = [(f.e, f.ours) for f in p.firms if f.e <= pos and not f.bank]
    marks += [(c[1], c[2] == OUR_CODE) for c in p.codes if c[1] <= pos]
    return max(marks)[1] if marks else None


def owner_by_order(p, pos, positions):
    """Two values on one line under two firms on one line: the order tells whose is which."""
    s, e = p.line(pos)
    here = [q for q in positions if s <= q < e]
    if len(here) != 2:
        return None
    for i in range(len(p.firms) - 1):
        a, b = p.firms[i], p.firms[i + 1]
        if p.line(a.s) == p.line(b.s) and a.ours != b.ours and a.s < pos:
            return a.ours if here.index(pos) == 0 else b.ours
    return None


CODE_LABEL = rx(r'(?:код\w*|єдрпоу|рнокпп|дрфо|податков\w+ номер|ідентифікаційн\w+(?: номер| код)?|картки[^\d\n]{0,30})[^\d\n]{0,25}$')


def other_code(p):
    group = other_firms(p)
    want = 10 if group and group[0].form == 'ФОП' else 8 if group else 0
    scores = {}
    for s, e, digits in p.codes:
        if digits == OUR_CODE:
            continue
        w = 1.0
        w += 3 * bool(CODE_LABEL.search(p.x[max(0, s - 60):s]))
        w += 3 * (len(digits) == want)
        w += 2 * any(0 <= s - f.e <= 160 or 0 <= f.s - e <= 60 for f in group)
        order = owner_by_order(p, s, [c[0] for c in p.codes])
        w -= 2 * bool(last_party(p, s) and order is not False)
        w -= 4 * bool(re.search(r'(?:мфо|свідоц|ліценз|реєстр|дкпп|уктзед|замовлен|накладн)[^\d\n]{0,25}$', p.x[max(0, s - 40):s]))
        scores[digits] = scores.get(digits, 0) + w
    return max(scores, key=scores.get) if scores else None


OLD = re.compile(r'(?:стар\w+|закри\w+|недійсн\w+|не ?діє|попередн\w+|колишн\w+|припин\w+|замість|раніше)')
NEW = re.compile(r'(?:(?<![а-яіїєґ])нов\w{1,3}(?!\w)|відтепер|віднині|надалі|змінен\w+|актуальн\w+)')


def other_iban(p, fresh=False):
    """The account of the other side; with fresh=True the one a letter calls new."""
    scores = {}
    for s, e, iban in p.ibans:
        a, b = p.sentence(s)
        before, after = p.x[max(a - 60, s - 110, 0):s], p.x[e:min(e + 60, b)]
        w = 1 + 3 * iban_ok(iban[2:])
        order = owner_by_order(p, s, [i[0] for i in p.ibans])
        if order is None:
            order = last_party(p, s)
        w -= 4 * bool(order) if not fresh else 0
        old = [m.end() for m in OLD.finditer(before)]
        new = [m.end() for m in NEW.finditer(before)]
        if new and (not old or new[-1] > old[-1]):
            w += 3
        elif old:
            w -= 4
        w -= 4 * bool(re.match(r'[^а-яіїєґ]*(?:закри|не ?діє|недійсн|більше не|використовувати не)', after))
        # "не на рахунок А, а на рахунок Б", "з рахунка А на рахунок Б"
        since = before[max([0] + [e2 - (s - len(before)) for _, e2, _ in p.ibans if e2 <= s]):]
        w -= 5 * bool(re.search(r'(?<![а-яіїєґ])не\s*(?:на|за|використ\w+|плат\w+)(?![а-яіїєґ])[^.\n]{0,30}$', since))
        w += 1.5 * bool(re.search(r'(?<![а-яіїєґ])(?:а|на)(?![а-яіїєґ])[^.\n,]{0,30}$', since)) if fresh else 0
        scores[iban] = max(scores.get(iban, -99), w) + (1 if iban in scores else 0)
    if not scores:
        return None
    best = max(scores, key=scores.get)
    return best if scores[best] > -1 else None


# ---- numbers and dates of papers

NOUNS = {
    'invoice': rx(r'(?<!роз)(?<!пере)(?<!під)(?<!об)(?<!/)рахун(?:ок|ка|ку|ком)(?:-фактур\w+| - фактур\w+)?'),
    'act': rx(r'(?<![а-яіїєґ])акт(?:а|у|ом|і)?(?![а-яіїєґ])'),
    'contract': rx(r'договір|договор(?:ом|ами|ах|ів|у|а|і|и)?|(?<![а-яіїєґ])(?:контракт(?:ом|ів|у|а|і|и)?(?![а-яіїєґ])|угод(?:ою|и|у|а|і)(?![а-яіїєґ])|дог\.)'),
    'amendment': rx(r'(?<![а-яіїєґ])(?:додатков\w+ угод\w+|дод\.? угод\w+|угод\w+ про (?:внесення )?змін\w*|зміни? (?=№))'),
}
ANY_NOUN = rx(r'(?<![а-яіїєґ/])(?:рахун(?:ок|ка|ку|ком)|акт(?:а|у|ом)?(?![а-яіїєґ])|догов(?:ір|ор)\w*|контракт\w*|угод\w+|'
              r'лист(?:а|у|ом)?(?![а-яіїєґ])|накладн\w+|специфікаці\w+|замовлен\w+|додат(?:ок|ка|ку)|пропозиці\w+|'
              r'пункт\w*|свідоцтв\w*|довірен\w+|претензі\w+|запит\w*(?![а-яіїєґ]))')
MARK = re.compile(r'(?:№+|(?<![а-яіїєґ])номер\w*|(?<!\w)ном\.|#|(?<!\w)n[oо°º]?\.?(?=\s?\d))[\s:№]*["«]?\s*')
TOKEN = re.compile(r'(?:[%sA-Z]{1,6}[ ]?(?=[-/]?\d))?[%s\w]+(?:[-/\\._]+[%s\w]+)*' % (UP, CYR, CYR))
NO_NUMBER = re.compile(r'(?:б/н|б\.? ?н\.|без ?номера|б / н)')
FILL = re.compile(r"[\s:(«\"|–,]*(?:[а-яіїєґ'()/-]+\s+){0,5}?[\s:(«\"|–]*(?=[%s]{0,5}[-/]?\d)" % 'а-яіїєґa-z')
PREP = re.compile(r'(?<![а-яіїєґ])(?:за|до|на|протягом|не|після|через|у|в|по|і|та|або|для|буде|повинен|на суму|від)(?![а-яіїєґ])')
AFTER_COUNT = re.compile(r'\s*(?:дн|день|днів|банків|робоч|календ|шт|год|міс|рок|рік|%|грн|гривен|євро|коп|арк|прим|стор|\w{0,4}\.? ?пдв)')
DATE_GAP = re.compile(r"[\s,;|()–:«\"-]*(?:(?:від|датован\w*|уклад\w+|виставлен\w*|складен\w*|підписан\w*|виписан\w*|"
                      r"дата\w*|дат\w+|із|з|року|р\.|яки[йм]|як[аоу]ю?|що|ми|ви|вони|сторони|був|була|було|уклали|підписали|ще)\s*:?\s*){0,5}[(«\"]?")


def is_masked(p, s, e):
    return '\x00' in p.m[s:e]


def references(p, noun):
    """[(position, number, date, unnumbered)] for each place where a paper of this kind is named."""
    out = []
    changes = [m.span() for m in NOUNS['amendment'].finditer(p.x)] if noun == 'contract' else []
    for hit in NOUNS[noun].finditer(p.x):
        e = hit.end()
        if any(a <= hit.start() < b for a, b in changes):
            continue
        stop = min(len(p.x), e + 130)
        other = ANY_NOUN.search(p.x, e, stop)
        if other:
            stop = other.start()
        end = re.compile(r'[а-яіїєґ0-9)»][.;]\s+(?=[а-яіїєґ]{3,}|\d{1,2}\.\s)|\n\s*\n').search(p.x, e + 1, stop)
        if end and not re.search(r'(?<!\w)(?:дог|вих|рах|р|м)\.\s*$', p.x[e:end.end()]):
            stop = max(e, end.start() + 1)
        seg = p.x[e:stop]
        number, at, unnumbered = None, e, False
        m = MARK.search(seg)
        if NO_NUMBER.search(seg[:(m.end() + 8) if m else 40]):
            unnumbered = True
        elif m:
            t = TOKEN.match(p.n, e + m.end())
            if t and re.search(r'\d', t.group()) and not re.match(r'(?i)UA\d', t.group()):
                number, at = tidy_number(t.group()), t.end()
        else:
            f = FILL.match(seg)
            if f and not PREP.search(seg[:f.end()]):
                t = TOKEN.match(p.n, e + f.end())
                if (t and re.search(r'\d', t.group()) and not is_masked(p, t.start(), t.end())
                        and not AFTER_COUNT.match(p.x, t.end()) and not re.match(r',\d\d', p.x[t.end():])
                        and not any(a.s <= t.start() < a.e and a.money for a in p.numbers)
                        and not re.match(r'(?i)UA\d', t.group())):
                    number, at = tidy_number(t.group()), t.end()
        date = None
        for s, d_end, value in p.dates:
            if (at <= s <= at + 45 and s <= stop + 2 and DATE_GAP.fullmatch(p.x, at, s)
                    and ('\n' not in p.x[at:s].strip(' ') or re.search(r'[а-я(]', p.x[at:s]))):
                date = value
                break
            if e <= s < at and re.search(r'(?:від|\()\s*$', p.x[e:s]):
                date = value
        out.append((hit.start(), number, date, unnumbered))
    return out


def tidy_number(token):
    """"АБ-О7О2" is "АБ-0702": digits are already repaired, Latin twins of Cyrillic letters are not."""
    t = token.strip(' ._-/\\')
    t = re.sub(r'\s+', '', t)
    letters = [c for c in t if c.isalpha()]
    if letters and all(c in LATIN or not c.isascii() for c in letters):
        t = ''.join(LATIN.get(c, c) for c in t)
    return t


def pick_number(refs, title_first=True):
    """The number most places agree on; the first place (the title) weighs a little more."""
    named = [(r[1], i) for i, r in enumerate(refs) if r[1]]
    if not named:
        return None
    if title_first and refs[0][3]:
        return None
    count = {}
    for number, i in named:
        count[number] = count.get(number, 0) + (1.5 if number == named[0][0] and title_first else 1)
    return max(count, key=count.get)


OWN = {'invoice': 'invoice', 'act': 'act', 'contract': 'contract', 'amendment': 'amendment'}
LIMIT = re.compile(r'(?:(?:(?<!\w)(?:до|по)|(?<=[а-яіїєґ]{3})до|пізніше|пізніш|кінцев\w+\s*(?:дата|термін|строк)\w*)\s*'
                   r'(?:кінця дня|дня|числа|\d\d:\d\d)?[\s:|–]*|'
                   r'(?:останн\w+\s*день|закінчу\w+|закінчення|втрача\w+\s*чинність|завершу\w+ся|сплива\w+|'
                   r'граничн\w+\s*(?:строк|термін|дата))[^\d\n.]{0,40})$')


def before(p, s, size=90):
    a, _ = p.line(s)
    return p.x[max(a, s - size):s]


def paper_date(p, kind):
    """The date of the paper itself."""
    own = references(p, OWN[kind]) if kind in OWN else []
    titled = [r[2] for r in own if r[2]]
    foreign = set()
    for noun in ('contract', 'invoice', 'act'):
        if noun != OWN.get(kind):
            foreign |= {r[2] for r in references(p, noun) if r[2]}
    best, top = None, -99
    for i, (s, e, value) in enumerate(p.dates):
        a, b = p.line(s)
        lead, rest = p.x[a:s], p.x[a:s] + ' ' + p.x[e:b]
        w = 1.5 * (1 - s / max(1, len(p.x))) + (1 if i == 0 else 0)
        w += 6 if titled and value == titled[0] else 0
        if re.search(r'(?:дата|складен\w*|складання|виставлен\w*|виписан\w*|оформлен\w*|уклад\w+)[^\n\d]{0,28}$', lead):
            w += 4 if not re.search(r'(?:оплат|поставк|платеж|закінч|догов\w+|рахунк\w+|дії|народж)[^\n\d]{0,12}$', lead) else -2
        if re.fullmatch(r"[\s|,.:–«»\"]*(?:(?:м|с|смт|місто|село)\.? *)?[а-яіїєґ' -]{0,24}[\s|,.]*(?:року|р)?[\s|,.]*", rest) and len(rest) < 40:
            w += 4
        elif not re.search(r'[а-яіїєґ]', lead) and p.x[:s].count('\n') < 4:
            w += 3
        if re.search(r'(?:вих\w*|наш\w*)\.?[^\n]{0,40}$', lead) and kind == 'letter':
            w += 4
        if LIMIT.search(lead):
            w -= 7
        if re.search(r'(?:на ?№|ваш\w*|вх\w*\.?|на лист|відповідь)[^\n]{0,45}$', lead[-60:]) and not re.search(r'наш\w*[^\n]{0,30}$', lead):
            w -= 5
        if re.search(r'(?<!\w)(?:з|із|станом на|за період)\s*$', lead):
            w -= 4
        if value in foreign and not (titled and value == titled[0]):
            w -= 5
        if w > top:
            best, top = value, w
    return best if top > -3 else None


def shift_year(value, start, far=330):
    """A deadline before the date of the paper, or years after it, has a damaged year."""
    if not value or not start:
        return value
    if start <= value and (value - start).days <= far:
        return value
    for y in (start.year, start.year + 1):
        try:
            fixed = value.replace(year=y)
        except ValueError:
            continue
        if fixed >= start:
            return fixed if value < start or (fixed - start).days < 200 else value
    return value


def deadline(p, words, bad=None, skip=(), floor=4, near_words=70, latest=False):
    """The date after "до", "по", "не пізніше" in a sentence with the given words."""
    best, top = None, floor - .01
    for s, e, value in p.dates:
        if value in skip:
            continue
        a, b = p.sentence(s)
        lead, tail = p.x[a:s], p.x[e:b]
        if not re.search(r'[а-яіїєґ]{3}', lead) and a:
            pa, _ = p.line(max(0, a - 2))
            lead = p.x[pa:s]
        w = 3 * bool(LIMIT.search(lead)) + 1 * bool(re.match(r'\W{0,3}(?:року|р\.)?\W{0,3}включно', tail))
        hit = words.search(lead[-near_words:])
        w += 3 if hit else 1.5 if words.search(lead) or words.search(tail) else 0
        if bad and bad.search(lead[-near_words:]):
            w -= 4
        if re.search(r'(?<!\w)(?:від|з|із|починаючи з|станом на)\s*$', lead):
            w -= 4
        if w > top or latest and w == top and value > best:
            best, top = value, w
    return best


def iso(d):
    return d.isoformat() if d else None


# ---- sums: what the words in front of a sum call it, and what confirms it

FLAGS = {
    'due': rx(r'до (?:с|о)плати|до перерахування|до платежу|(?<![а-яіїєґ])(?:с|о|за)?плат(?:ити|іть|ить|имо)|(?:с|о)плачує\w*|'
              r'перерах(?:увати|уйте|овує)|перека(?:зати|жіть|зуйте)|підляга\w+|цим рахунком'),
    'paid': rx(r'(?<!не)(?<!не\s)(?:с|о|за)плачен\w*|(?:с|о|за)плати(?:в|ла|ли)(?!\w)|перерахован\w*|перерахува(?:в|ла|ли)(?!\w)|'
               r'(?:отрим|одерж)а(?:но|в|ла|ли)(?!\w)|надійш\w+|зарахован\w*|внесен\w*|внес(?:ла|ли)(?!\w)|надходжен\w*'),
    'advance': rx(r'аванс\w*|передоплат\w*|попередн\w+ (?:оплат|плат)\w*|завдат\w+|перш\w+ (?:частин|плат|внес|транш)\w*'),
    'rest': rx(r'доплат\w*|доплач\w*|залиш\w*|лишил\w*|лишаєт\w*|решт\w*|остаточн\w+|кінцев\w+ (?:розрах|плат)\w+|борг\w*|'
               r'заборгован\w*|друг\w+ (?:частин|плат|транш|половин)\w*|недоплач\w*|(?<![а-яіїєґ])(?:винн[іа]|винен)|не (?:с|о)плачен\w*|недоїмк\w*'),
    'total': rx(r'разом|всього|усього|загал\w+|підсум\w+|вартіст\w+|вартост\w+|ціна|ціни|ціну|ціною|сум(?:а|у|и|ою|і)(?![а-яіїєґ])|'
                r'становит\w*|складає|складатиме|коштує|коштують|коштуватим\w+|дорівнює|виходить|(?<![а-яіїєґ])повн\w+'),
    'unit': rx(r'(?:ціна|вартість) (?:за|одиниц\w*)(?! (?:договор|цим|весь|все|усе))|за (?:одиницю|один|одну|штуку|шт\.?|1)(?!\w)[^\d]*|'
               r'(?<![а-яіїєґ])по(?=[\s:]*$)|(?<![а-яіїєґa-z])[х×x*](?=\s*$)|тариф\w*'),
    'fine': rx(r'пен[яюіи](?!\w)|штраф\w*|неустойк\w*|збитк\w*|ліміт\w*|статутн\w+|мінімальн\w+ заробітн\w+|знижк\w*'),
    'base': rx(r'\d ?(?:%|відсотк\w+)[^.\n\d]{0,14}(?<!\w)(?:від|з) [^.\n\d]{0,60}(?=$)'),
}
PDV = rx(r'пдв|подат(?:ок|к\w*) на додану вартість|податок (?=(?:у|в) (?:ній|ньому|тому числі|т\. ?ч|сумі|ціні))|сум\w податку')
VAT_WITHOUT = re.compile(r'без\s*(?:урахування\s*|врахування\s*|нарахування\s*)?$')
VAT_INSIDE = re.compile(r'(?:(?<![а-яіїєґ])(?:з|із|зі)|урахуванням|врахуванням|враховуючи|включаючи|включно)\s*$')


def lead(p, a):
    """The words in front of a sum that can name it: back to the previous sum or the start of the line."""
    s, _ = p.line(a.s)
    previous = [b.e for b in p.sums if b.e <= a.s]
    start = max(s, a.s - 160, previous[-1] if previous else 0)
    t = p.x[start:a.s]
    if start == s and s > 0 and not re.search('[а-яіїєґ]{2}', t):
        up, _ = p.line(s - 1)
        t = p.x[max(up, previous[-1] if previous else 0):s] + t
    cut = [m.end() for m in SENTENCE.finditer(t)]
    for c in reversed(cut):
        if re.search('[а-яіїєґ]{2}', t[c:]):
            return t[c:]
    return t


def flags(p, a):
    """{role: distance to the sum} for the roles named in front of it."""
    t, out = lead(p, a), {}
    for name, pattern in FLAGS.items():
        for m in pattern.finditer(t):
            out[name] = len(t) - m.end()
    if 'base' in out:
        out = {'base': 0, 'total': 0}
    hits = [(m.start(), m.end()) for m in PDV.finditer(t)]
    if hits:
        s, e = hits[-1]
        far = len(t) - e
        if VAT_WITHOUT.search(t[:s]):
            out['net'] = far
        elif VAT_INSIDE.search(t[:s]):
            out['gross'] = far
        elif not any(out.get(k, 999) < far for k in ('due', 'total', 'paid', 'rest', 'advance')):
            out['vat'] = far
    return out


class Money:
    """All sums of one currency with their roles, and how well the paper confirms each value."""

    def __init__(self, p, currency='грн'):
        self.p = p
        self.marks = [(a, flags(p, a)) for a in p.sums if a.cur in (None, currency) and a.v >= 1]
        values = {a.v for a, _ in self.marks}
        self.settle_vat(values)
        self.vat = {a.v for a, f in self.marks if 'vat' in f}
        self.count = {}
        for a, _ in self.marks:
            self.count[a.v] = self.count.get(a.v, 0) + 1
        self.words = {v for _, _, v in p.worded}
        self.row_totals = {(t, e) for _, _, t, _, e in p.rows}

    def settle_vat(self, values):
        """A whole sum called "(у т. ч. ПДВ)" is not the tax if one sixth of it is also printed."""
        for a, f in self.marks:
            if 'vat' in f and any(same(a.v / 6, v, 0.02) for v in values if v < a.v):
                del f['vat']
                f['gross'] = 0

    def support(self, v, but_words=False):
        w = 0
        if v in self.words and not but_words:
            w += 3
        if any(same(v / 6, x, 0.015) for x in self.vat):
            w += 3
        if any(same(v / 1.2, a.v, 0.015) for a, f in self.marks if 'net' in f or 'total' in f):
            w += 1
        if v in self.p.line_sums or any(same(v, round(t * 1.2, 2), 0.02) for t in self.p.line_sums):
            w += 3
        if any(same(v, t) for _, _, t, _, _ in self.p.rows):
            w += 1
        return w + min(self.count.get(v, 1) - 1, 2)

    def scores(self, weigh):
        """{value: best label weight}, with the sums in words taking the label of the sum beside them."""
        out = {}
        for a, f in self.marks:
            w = weigh(f) - (2 if any(same(a.v, t) and a.s <= e <= a.e + 1 for t, e in self.row_totals) else 0)
            if not a.cur and not a.dec:
                w -= 1
            out[a.v] = max(out.get(a.v, -99), w)
        for s, e, v in self.p.worded:
            host = [a.v for a, _ in self.marks if 0 <= s - a.e <= 70 or 0 <= a.s - e <= 40]
            w = max((out.get(h, -99) for h in host), default=2) - 1
            out[v] = max(out.get(v, -99), w)
        return out

    def confirmed(self, scores):
        """{value: label weight + confirmation}."""
        digits = {a.v for a, _ in self.marks}
        return {v: w + self.support(v, but_words=v not in digits) for v, w in scores.items()}


def due_weight(f):
    if 'vat' in f or 'fine' in f:
        return -6
    if 'base' in f:
        return 2
    if 'due' in f:
        w = 6
    elif 'paid' in f:
        return -6
    elif 'rest' in f or 'advance' in f:
        w = 3.5
    else:
        w = 3 if 'total' in f else 0
    if 'unit' in f and f['unit'] <= min(f.get('total', 99), f.get('due', 99)):
        w -= 6
    return w + ('gross' in f) - 3 * ('net' in f)


def total_weight(f):
    if 'vat' in f or 'fine' in f:
        return -6
    if 'base' in f:
        return 5
    if 'paid' in f or 'rest' in f or 'advance' in f:
        return -3
    w = 3.0 if 'total' in f else 1.5 if 'due' in f else 0
    if 'unit' in f and f['unit'] <= f.get('total', 99):
        w -= 6
    return w + ('gross' in f) - 3 * ('net' in f)


def one_sixth(p, total, money):
    """The tax inside a sum, as printed if it is printed."""
    tax = round(total / 6 + 1e-9, 2)
    printed = [a.v for a, _ in money.marks if same(a.v, tax, 0.021)]
    return printed[0] if printed else tax


def vat_status(p, money=None, strict=True):
    """«з ПДВ» or «без ПДВ», weighed over every place that speaks of the tax."""
    yes = no = 0.0
    first = None
    group = other_firms(p)
    table = bool(money and money.vat)
    for m in PDV.finditer(p.x):
        a, tail = p.x[max(0, m.start() - 60):m.start()], p.x[m.end():m.end() + 60]
        a = a[a.rfind('\n') + 1:] if '\n' in a.rstrip() else a
        if re.search(r'(?:не ?є|не|неє|без статусу)\W{0,3}(?:зареєстрован\w*\s*)?(?:як\s*)?платни\w+\s*(?:податку\s*)?$', a) or \
                re.search(r'(?:неплатни\w+|звільнен\w+[^.]{0,30}|не ?оподатков\w+[^.]{0,20}|не ?обклада\w+[^.]{0,12}|не ?нарах\w+|не ?платимо|не ?сплачу\w+)\s*$', a):
            side, w = 'no', 4
        elif re.match(r'[\s(]*(?:20 ?%)?[\s):|–-]*(?:немає|нема(?!\w)|відсутн|не ?(?:нарах|передб|облад|облаг|оподат|стяг|включ|врах|сплач|виділ|заст|вход|дода)|0[,.]00|0 ?грн|–\s*(?:\n|$)|ні(?!\w))', tail):
            side, w = 'no', 4
        elif VAT_WITHOUT.search(a):
            head = re.search(r'(?:ціна|сума|вартість|разом|всього|усього|підсумок|загалом)[^\n\d]{0,14}$', VAT_WITHOUT.sub('', a))
            if table and head:
                continue
            side, w = 'no', 3
        elif re.search(r'платни\w+\s*(?:податку\s*)?$', a):
            if any(f.ours and 0 <= m.start() - f.e <= 120 for f in p.firms) and not strict:
                continue
            side, w = 'yes', 2
        elif re.search(r'(?<![а-яіїєґ])не\s*(?:включ\w+|міст\w+|врахов\w+|вход\w+|передбач\w+)\s*(?:у\s*себе\s*)?$', a):
            side, w = 'no', 3
        elif re.search(r'(?:вход[ия]т\w+|включ\w+|врахов\w+|закладен\w+|містить)\s*(?:(?:вже|уже|і|й|також)\s*){0,2}(?:20\s*%\s*)?$', a):
            side, w = 'yes', 2.5
        elif VAT_INSIDE.search(a) or re.match(r'[\s:–|]*(?:(?:вже|уже|також)\s*)?(?:включен|врахован|закладен|у ?цін|в ?цін|вход)', tail):
            side, w = 'yes', 2
        elif re.match(r'[^\d\n]{0,25}(?:20 ?%?[^\d\n]{0,12})?\n?\s*\d[\d ]*[,.]\d\d', tail) or \
                re.match(r'[\s(]*20 ?%', tail) or re.search(r'(?:у|в) т\w*\.? ?ч\w*\.?\s*$', a):
            side, w = 'yes', 2.5
        else:
            continue
        first = first or side
        if side == 'yes':
            yes += w
        else:
            no += w
    if re.search(r'єдин\w+\s*подат', p.x):
        no += 2
    if [c for c in p.vat_numbers if not last_party(p, c[0])]:
        yes += 2
    if group and group[0].form == 'ФОП':
        no += 1
    if first == 'yes':
        yes += .6
    elif first == 'no':
        no += .6
    if yes == no:
        return None
    return 'з ПДВ' if yes > no else 'без ПДВ'


# ------------------------------------------------------------- 6. the papers

PARTIAL = rx(r'аванс|передоплат|попередн\w+ (?:оплат|плат)|доплат|остаточн|залиш\w+|лишил|решт\w|(?:перш|друг)\w+ (?:частин|плат|внес|транш|половин)|'
             r'частков\w+ оплат|частин[ауи] (?:оплат|сум|варт)|половин[ауи]|завдат|наперед|(?:раніше|вже|уже) (?:с|о|за)пла[тч]')
SECOND = rx(r'доплат|залишок|залишку|решт\w|остаточн|кінцев\w+ (?:розрах|плат)|друг\w+ (?:частин|плат|транш)|(?:раніше|вже|уже) (?:с|о|за)пла[тч]|'
            r'за вирахуванням|мінус')
FIRST_PART = rx(r'аванс|передоплат|попередн\w+ (?:оплат|плат)|завдат|наперед|перш\w+ (?:частин|плат|внес|транш|половин)')
LATER_PART = rx(r'(?:решт\w|залишок|залишку|(?:друг|інш)\w+ (?:частин|половин)\w+|остаточн\w+ (?:розрах|плат)\w+)[^.\n]{0,70}'
                r'(?:після|коли|потім|згодом|пізніше|за фактом|по факту|(?:с|за)платите|доплатите)')


def part_of(p, money, small, big):
    """How surely one sum is a part of another: a printed per cent, or a printed remainder."""
    r = 0
    for s, _, q in p.percents:
        if 4 < q < 96 and same(small, big * q / 100, .51):
            r = max(r, 5 if PARTIAL.search(p.x[max(0, s - 60):s + 60]) else 3.5)
        elif 4 < q < 96 and same(small, big * (100 - q) / 100, .51):
            r = max(r, 3.5)
    for a, f in money.marks:
        if same(big - small, a.v) and (a.v != small or money.count[small] > 1) and \
                ('paid' in f or 'advance' in f or 'rest' in f):
            r = max(r, 5)
    return r


def invoice_sums(p, money):
    """(pay now, whole sum, kind of payment)."""
    due = money.scores(due_weight)
    total = money.scores(total_weight)
    lines = p.all_lines
    if lines and lines not in due:
        printed = max(due, key=due.get, default=0)
        alike = ('%.2f' % lines).endswith('%.2f' % printed) or near('%.2f' % lines, '%.2f' % printed)
        due[lines] = 5 if alike else 2.5
    whole = money.confirmed(due)
    if not whole:
        return None, None, None
    full = max(whole, key=lambda v: (whole[v], v))
    best, part = whole[full], None
    if PARTIAL.search(p.x):
        for v1, w1 in due.items():
            if w1 < 3:
                continue
            for v2, w2 in total.items():
                if v2 <= v1 or w2 < -2:
                    continue
                r = part_of(p, money, v1, v2)
                if r:
                    w = w1 + r + (money.support(v1) + money.support(v2) + w2) / 2
                    if w > best:
                        best, part = w, (v1, v2)
    if not part:
        # only the part and its per cent are printed
        a = next((a for a, f in money.marks if a.v == full and ('advance' in f or 'rest' in f)), None)
        if a:
            q = [q for s, _, q in p.percents if 4 < q < 96 and p.line(s)[0] <= a.s and abs(s - a.s) < 90]
            if q and same(full * 100 / q[0], round(full * 100 / q[0], 0), .011):
                part = (full, round(full * 100 / q[0], 2))
    if not part:
        return full, full, 'повна'
    pay, rest = part[0], round(part[1] - part[0], 2)
    second = first = 0.0
    for a, f in money.marks:
        if a.v == pay:
            second += 2 * ('rest' in f and 'paid' not in f)
            first += 2 * ('advance' in f and 'paid' not in f)
        if same(a.v, rest):
            second += 3 * ('paid' in f)
            first += 1.5 * ('rest' in f and 'paid' not in f)
    for s, e, q in p.percents:
        if 4 < q < 96 and FIRST_PART.search(p.x[max(0, s - 40):e + 30]):
            first += 2 * same(pay, part[1] * q / 100, .51)
            second += 2 * (same(pay, part[1] * (100 - q) / 100, .51) and q != 50)
    head = p.x[:max(260, len(p.x) // 4)]
    later = bool(LATER_PART.search(p.x))
    second += 1.5 * bool(SECOND.search(head) and not later) + 1.5 * bool(PAID_BEFORE.search(p.x))
    first += 1.0 * bool(FIRST_PART.search(head)) + 1.5 * later
    return pay, part[1], 'доплата' if second > first else 'аванс'


_PAID = r'(?:(?:с|о|за)плачен\w*|(?:с|о|за)плати(?:в|ла|ли)|отрима(?:но|ли)|зараховано|надійш\w+|внес(?:ено|ли)|перерах(?:овано|ува(?:ли|ла|в)))'
PAID_BEFORE = re.compile(r'(?:аванс|передоплат|перш\w+\s*(?:частин|половин|платіж|внес))\w*[^.\n]{0,40}' + _PAID + '|' +
                         _PAID + r'[^.\n]{0,40}(?:аванс|передоплат|перш\w+\s*(?:частин|половин|платіж|внес))')


def read_invoice(p, out):
    out('supplier', lambda: other_name(p))
    out('supplier_code', lambda: other_code(p))
    out('iban', lambda: other_iban(p))
    money = Money(p)
    pay, full, kind = invoice_sums(p, money)
    out('pay_now', lambda: pay)
    out('full_sum', lambda: full)
    out('payment_kind', lambda: kind)
    status = vat_status(p, money) or 'без ПДВ'
    out('vat_status', lambda: status)
    out('vat_sum', lambda: one_sixth(p, pay, money) if status == 'з ПДВ' and pay else None)
    date = paper_date(p, 'invoice')
    out('date', lambda: iso(date))
    contract = references(p, 'contract')
    out('contract_number', lambda: pick_number(contract, False))
    agreed = majority([r[2] for r in contract])
    out('contract_date', lambda: iso(agreed))
    out('number', lambda: pick_number(references(p, 'invoice')))
    out('pay_until', lambda: iso(shift_year(deadline(p, PAY_WORDS, NOT_PAY, (date, agreed), floor=3), date)))


PAY_WORDS = rx(r'(?:с|о|за)плат|(?:с|о)плач|платіж|платеж|розрах|перерах|переказ|кошт|грош|надійти|встигн|дійсн|чинн|гаси|погас|рахунок діє|очіку|чека|строк|термін')
NOT_PAY = rx(r'постав|відвантаж|достав|договір (?:діє|чинн|дійсн)|договору|привез|папер|резерв|зберіга|гаранті|ціна діє|знижк|викон|надан')


def read_act(p, out):
    out('supplier', lambda: other_name(p))
    out('supplier_code', lambda: other_code(p))
    date = paper_date(p, 'act')
    out('date', lambda: iso(date))
    out('period', lambda: act_period(p, date))
    money = Money(p)
    total, paid, rest = act_sums(p, money)
    out('act_sum', lambda: total)
    status = vat_status(p, money) or 'без ПДВ'
    out('vat_status', lambda: status)
    out('vat_sum', lambda: one_sixth(p, total, money) if status == 'з ПДВ' and total else None)
    out('paid', lambda: paid)
    out('rest', lambda: rest)
    out('number', lambda: pick_number(references(p, 'act')))
    contract = references(p, 'contract')
    out('contract_number', lambda: pick_number(contract, False))
    out('contract_date', lambda: iso(majority([r[2] for r in contract])))
    out('invoice_number', lambda: pick_number(references(p, 'invoice'), False))


def act_period(p, date):
    """The month of the services: named as a month, or as a span of days inside one month."""
    best, top = None, 0
    for s, e, month, year in p.months:
        a, _ = p.line(s)
        t = p.x[max(a, s - 60):s]
        w = 1 + 1.5 * bool(year) + 3 * bool(re.search(r'(?:період|місяц|звітн|послуг|робот|надан|викон)', t))
        w += 1.5 * bool(re.search(r'(?<!\w)(?:за|у|в|протягом|впродовж)\s*$', t))
        w -= 3 * bool(re.search(r'(?:оплат|сплат|наступн)', t))
        if w > top:
            if not year and date:
                year = date.year - (month > date.month)
            if year:
                best, top = '%02d.%d' % (month, year), w
    for (s1, e1, d1), (s2, e2, d2) in zip(p.dates, p.dates[1:]):
        if re.fullmatch(r'\s*(?:р\.?|року)?\s*(?:по|до|–|-|включно)+\s*', p.x[e1:s2]) and d1.month == d2.month and d1.year == d2.year:
            w = 3 + 2 * bool(re.search(r'(?:період|послуг|робот|надан|викон)', p.x[max(0, s1 - 60):s1]))
            if w > top:
                best, top = '%02d.%d' % (d1.month, d1.year), w
    return best


def act_weight(f):
    if 'vat' in f or 'fine' in f:
        return -6
    if 'paid' in f or 'rest' in f or 'advance' in f:
        return -4
    w = 3.0 if 'total' in f or 'due' in f else 0
    if 'unit' in f and f['unit'] <= min(f.get('total', 99), f.get('due', 99)):
        w -= 6
    return w + ('gross' in f) - 3 * ('net' in f)


def act_sums(p, money):
    """(value of the act, already paid, left to pay)."""
    score = money.confirmed(money.scores(act_weight))
    if not score:
        return None, None, None
    paid = [(a, f) for a, f in money.marks if ('paid' in f or 'advance' in f) and 'vat' not in f]
    left = [(a, f) for a, f in money.marks if ('rest' in f or 'due' in f) and 'vat' not in f and not ('paid' in f and 'due' not in f)]
    for v in score:
        if any(same(a.v + b.v, v) for a, _ in paid for b, _ in left if a.v < v and b.v < v):
            score[v] += 3
    total = max(score, key=lambda v: (score[v], v))

    def pick(group, others):
        best, top = None, -99
        for a, f in group:
            if a.v >= total or a.v <= 0:
                continue
            w = money.count[a.v] + 3 * any(same(a.v + b.v, total) for b, _ in others) - 2 * ('base' in f)
            if w > top:
                best, top = a.v, w
        return best

    got, rest = pick(paid, left), pick(left, paid)
    if got is None and rest is None:
        if re.search(r'(?:с|о)плачен\w*\s*(?:повністю|у повному|в повному)', p.x):
            return total, total, 0.0
        for a, f in paid:
            if a.v == total and 'paid' in f and money.count[total] > 1:
                return total, total, 0.0 if re.search(r'(?:залишок|борг|заборгован)\w*[^\d\n]{0,20}(?:0,00|0 ?грн|немає|відсутн)', p.x) else None
    return total, got, rest


# ---- letters

DOCS = r'(?:акт|документ|накладн|копі|примірник|довідк|сертифік|паспорт|оригінал|рахунок|рахунк|специфікац|звірк)'
WANTS = (
    ('претензія', (
        (4, r'претензі'), (2, r'вимага\w+'), (1.5, r'замін\w+ (?:товар|його|їх|партію|на якісн)'),
        (2.5, r'неякісн|бракован|дефект|пошкоджен|недостач|нестач|невідповідн|не відповіда\w+ (?:якост|умов|вимог|зразк)|зіпсован|розбит|(?<!\w)брак(?!у)'),
        (2.5, r'поверн\w+ [^.\n]{0,40}(?:кошт|грош|сплачен|суму|аванс|передоплат|вартіст)'),
        (.8, r'пен[яюі](?!\w)|штраф|неустойк|компенс'), (1, r'поруш'), (1, r'(?:до|в|через) суд|позов'))),
    ('оплатити борг', (
        (3, r'заборгован|борг'), (2, r'(?<![а-яіїєґ])(?:винні|винен|винна)|не ?сплачен|не ?оплачен|простроч'),
        (2.5, r'(?:просимо|прошу|чекаємо|нагадуємо|маєте)[^.\n]{0,80}(?:(?:с|о)плат|розрахуват|погас|перерах|переказ)'),
        (1, r'нагаду'), (1, r'(?:с|о)плат|розрахун'))),
    ('перенести строк', (
        (3.5, r'перенес|перенос|відтермін|відстроч|відклас'), (2, r'не (?:встига|вкладає|зможемо|можемо|устига|вклада)'),
        (3, r'(?:продовж|подовж|змін|зсун|посун|збільш)\w* (?:\w+ ){0,2}(?:строк|термін|дат)'),
        (2, r'(?<![а-яіїєґ])нов\w+ (?:строк|термін|дат)'), (1, r'затрим|пізніше,? ніж'))),
    ('нові реквізити', (
        (4, r'(?<![а-яіїєґ])нов\w+ (?:\w+ ){0,2}(?:реквізит|рахун|iban)'), (2.5, r'(?:інш\w+|іншого) (?:рахунок|рахунку|банк)'),
        (4, r'(?:змін|замін)\w* (?:\w+ ){0,3}(?:реквізит|рахунк|банк)'), (3, r'реквізит\w* (?:\w+ ){0,2}змін|рахунок змін'),
        (2.5, r'стар\w+ рахун|рахун\w+[^.\n]{0,60}(?:закри|не діє|недійсн|більше не)'),
        (2, r'перейшли на обслуговування|інший банк|відкрили (?:\w+ )?рахунок'))),
    ('нова ціна', (
        (4, r'(?<![а-яіїєґ])нов\w+ (?:\w+ )?(?:цін|тариф|вартіст|вартост|прайс|розцін)'),
        (3, r'(?:підвищ|зрост|зрос|збільш|перегля|змін|підніма|підняти)\w* (?:\w+ ){0,3}(?:цін|вартост|вартіст|тариф|розцін)'),
        (3, r'(?:ціна|ціни|вартість|тариф)\w* (?:\w+ ){0,4}(?:становитиме|буде|стане|зрост|зміню|зміни|підвищ|збільш|складатиме|коштуватим)'), (2, r'подорожч|дорожч'))),
    ('надіслати документи', (
        (4, r'(?:просимо|прошу|просять|чекаємо|потрібн\w+|треба|необхідн\w+)[^.\n]{0,90}(?:надісл|надсил|надішл|направ|нада(?:ти|йте)|поверн|перешл|передати|підпис|отримат)[^.\n]{0,90}' + DOCS),
        (4, r'(?:надішліть|направте|поверніть|перешліть|надайте|передайте|принесіть|привезіть|підпишіть)[^.\n]{0,90}' + DOCS),
        (2, r'не (?:отримали|надійшл\w|маємо|вистача\w+|повернул\w+)[^.\n]{0,60}' + DOCS), (2, r'(?:бракує|немає|відсутн\w+|загубил\w+|не вистача\w+)[^.\n]{0,50}' + DOCS),
        (3, r'(?:потрібн\w+|необхідн\w+|чекаємо(?: на)?) (?:\w+ ){0,3}' + DOCS),
        (1, r'(?:підписан\w+|другий|наш) (?:примірник|акт|накладн)'))),
)
WANTS = tuple((name, tuple((w, rx(r)) for w, r in rules)) for name, rules in WANTS)
ASKS = rx(r'просимо|прошу|вимага|повідомля|пропону|надішліть|чека(?:ємо|ю)|потрібн')
SUBJECT = re.compile(r'^\W*(?:про|щодо|тема|стосовно|претензія|нагадування|повідомлення|лист-|вимога)')


def letter_wants(p):
    best, top = None, 0
    asks = []
    for m in ASKS.finditer(p.x):
        asks.append(p.sentence(m.start()))
    for name, rules in WANTS:
        w = 0
        for value, pattern in rules:
            hits = [m.start() for m in pattern.finditer(p.x)]
            if hits:
                strong = any(a <= h < b for h in hits for a, b in asks)
                subject = any(SUBJECT.match(p.x[slice(*p.line(h))]) for h in hits)
                w += value * (1 + .3 * strong + .5 * subject)
        if w > top:
            best, top = name, w
    return best


UNTIL_WORDS = rx(r'прос(?:имо|ять)|прошу|чека|відпов|(?:с|о)плат|розрах|надісл|надішл|поверн|погас|підтверд|повідом|погод|вимага|'
                 r'усун|замін|переказ|перерах|розгля|направ|надати|надайте|перенес|встиг|зроби|перешл|переда(?:ти|йте)|принес|привез|віддай|'
                 r'віддати|закри(?:ти|йте)|заплат|напиш|відпиш|зателефон|подзвон|потрібн|треба|маєте|вирішіть|сповіст|скажіть|дайте')
ANSWER = rx(r'відпов|підтверд|повідом|погод|розгля|рішення|згод|напиш|відпиш|скажіть|дайте знати|сповіст')
PLAIN_TERM = rx(r'строк\w* дії|(?<![а-яіїєґ])діє|діятиме|чинн|дійсн|гарант|резерв|заплан|планува|обіцял|мали|домов')


def letter_until(p, date, wants, skip):
    best, top = None, 3.4
    for s, e, value in p.dates:
        if value == date or value in skip:
            continue
        a, b = p.sentence(s)
        head, tail = p.x[a:s], p.x[e:b]
        if not re.search(r'[а-яіїєґ]{3}', head) and a:
            head = p.x[p.line(max(0, a - 2))[0]:s]
        limit = bool(LIMIT.search(head))
        w = 3 * limit + 2.5 * bool(UNTIL_WORDS.search(head)) + 1 * bool(UNTIL_WORDS.search(tail))
        if wants == 'перенести строк':
            # the new term may stand in the same sentence as the day of the answer
            start = max([d[1] for d in p.dates if a <= d[1] <= s], default=a)
            stop = min([d[0] for d in p.dates if e <= d[0] < b], default=b)
            w += 3 * bool(limit and ANSWER.search(p.x[start:s])) or 1.5 * bool(ANSWER.search(p.x[start:s] + p.x[e:stop]))
        w += 1 * bool(re.match(r'\W{0,3}включно', tail))
        if wants == 'перенести строк' and re.search(r'(?<!\w)на\s*$', head):
            w += 2
        if re.search(r'(?<!\w)(?:від|з|із|станом на|за)\s*$', head):
            w -= 5
        if limit and w < 4 and date and value > date and not PLAIN_TERM.search(head):
            w += 1
        if re.search(r'(?:діє|дійсн\w+|чинн\w+)\s*(?:до|по)\s*$', head):
            w -= 2
        if w > top:
            best, top = value, w
    return best


def letter_amount(p, wants):
    """The sum the letter is about: the whole debt, the sum to return, or the new price."""
    if wants not in ('оплатити борг', 'претензія', 'нова ціна', 'перенести строк'):
        return None
    sums = [a for a in p.sums if a.v > 0]
    if not sums:
        return None
    money = Money(p, sums[0].cur or 'грн')
    values = [a.v for a, _ in money.marks]
    scores = {}
    for a, f in money.marks:
        s0, e0 = p.sentence(a.s)
        t, tail = lead(p, a), p.x[a.e:min(e0, a.e + 60)]
        w = 0
        if 'vat' in f:
            w -= 6
        if wants == 'нова ціна':
            w += 1 + 4 * bool(re.search(r'(?:нов\w+\s*(?:\w+\s*)?(?:цін|варт|тариф)\w*|становитиме|складатиме|коштуватим\w+|буде|стане|тепер|віднині|дорожч)', t))
            w += 2 * bool(re.search(r'(?<!\w)(?:до|на|по|–)\s*$', t)) - 2 * (a.v < max(values))
            w -= 5 * bool(re.search(r'(?:замість|стар\w+|попередн\w+|раніше|було|була|досі|дотепер|нинішн\w+|теперішн\w+|діюч\w+|чинн\w+)[^\d]{0,40}$', t)
                          or re.search(r'(?<!\w)(?:з|із)\s*$', t))
        elif wants == 'перенести строк':
            if not re.search(r'(?:с|о)плат|платеж|платіж|розрах|борг', p.x[s0:e0]):
                continue
            w += 1
        else:
            w += 3 * ('rest' in f) + 2 * ('due' in f) + 2 * ('total' in f)
            w += 2 * bool(re.search(r'(?:повернути|поверніть|повернення|сплатити|погасити|вимага\w+|компенс\w+|перерахувати)[^\d]{0,60}$', t))
            w -= 5 * ('fine' in f) + 3 * ('paid' in f and 'rest' not in f)
            others = [v for v in values if v < a.v]
            if len(set(others)) >= 2 and any(same(sum(c), a.v) for c in subsets(sorted(set(others), reverse=True)[:7])):
                w += 4
            if same(a.v, max(values)) and wants == 'оплатити борг':
                w += .5
        w += 2 * (a.v in money.words) + min(money.count[a.v] - 1, 2)
        scores[a.v] = max(scores.get(a.v, -99), w)
    for s, e, v in p.worded:
        host = [a.v for a, _ in money.marks if 0 <= s - a.e <= 70]
        if host and v not in scores:
            scores[v] = scores.get(host[-1], 0) - 1
    best = max(scores, key=lambda v: (scores[v], v)) if scores else None
    if best is not None and scores[best] <= 0 and wants == 'претензія' and BACK.search(p.x):
        # "ми заплатили 8 000 грн, поверніть ці гроші"
        paid = [a.v for a, f in money.marks if 'paid' in f and not {'vat', 'fine', 'unit'} & set(f)]
        return max(paid) if paid else None
    return best if best is not None and scores[best] > 0 else None


BACK = rx(r'поверн(?:іть|ути|ення)|відшкод|компенс|зарах')


def subsets(items):
    """All combinations of two or more sums."""
    out = [()]
    for x in items:
        out += [c + (x,) for c in out]
    return [c for c in out if len(c) > 1]


SIGN = rx(r'(?:директор(?!у|ові|ом)\w*|керівник(?!у|ові)|підприєм\w+|президент|начальник|бухгалтер|засновни\w+|власни\w+|повагою|'
          r'підпис\w*|голова|менеджер|фоп)[^\n]{0,60}$')
CONTACT = rx(r'(?:питан\w+(?: до| звертат\w+)?|контакт\w*(?: особ\w+)?|(?<!\w)вик\.?|викон(?:ав|ав?ець|ав?иця|ала|авла)?|склав|склала|склад\w+|підготув\w+|'
             r'довідк\w+|звертат\w+(?: до)?|звертайтеся(?: до)?|телефон\w*|дзвон\w+|зв\'язок|відповідальн\w+(?: особ\w+| за \w+)?|для зв\'язку|'
             r'(?<!головний\s)(?<!головна\s)(?<!головного\s)бухгалтер\w*(?: з розрахунків)?|менеджер\w*|уточн\w+|деталі\w*|подробиц\w+|набер\w+|'
             r'зателефон\w+|пишіть)[^\n%s]{0,40}$' % 'a-z')
TO_US = rx(r'(?:директору|директорові|директорці|керівнику|шановн\w+|(?<!\w)кому|особі|пан[іу]|для(?! (?:зв|питан|довід|контакт|уточн)))[^\n]{0,60}$')


def letter_people(p, sender):
    """(who signed, whom to call)."""
    signer = contact = None
    top_s = top_c = 0
    size = max(1, len(p.x))
    for s, e, name, rank in p.people:
        head = before(p, s, 90)
        up = p.x[max(0, s - 60):s] if not re.search(r'[а-яіїєґ]{3}', head) else head
        tail = p.x[e:e + 45]
        if TO_US.search(head):
            continue
        sign = 2.5 * bool(SIGN.search(up)) + 2 * (s > size * .45) + .5 * rank
        phone = re.match(r'[^а-яіїєґ]{0,6}(?:тел|моб|\+|\(?0\d\d)', tail) or any(0 <= s - b <= 6 for _, b in p.phones)
        call = 4 * bool(CONTACT.search(up)) + 2 * bool(phone) + (s > size * .45)
        if sender and sender.startswith('ФОП') and name.split()[0] == sender.split()[1]:
            sign += 2
            call -= 4
        if CONTACT.search(up):
            sign -= 5
        if SIGN.search(up) and not CONTACT.search(up):
            call -= 4
        elif phone and rank < 3 and not CONTACT.search(up):
            sign -= 1
        if sign >= top_s and sign > 2.4:
            signer, top_s = name, sign
        if call > top_c and call > 2.4:
            contact, top_c = name, call
    if not contact:
        m = re.search(r'(?:[Вв]ик(?:\.|онавець|онавиця|онав|онала)|[Кк]онтакт\w*(?: особа)?|[Пп]итання до|[Сс]клав|[Сс]клала|[Дд]овідки|[Тт]елефонуйте|[Зз]вертатися до)'
                      r'\s*[:–.]?\s*(?:до\s*)?(%s)(?=\s*(?:[,;.(|]|тел|\+|\n|$))' % _W, p.n)
        for a, b in p.phones if not m else ():
            m = m or re.compile(r'\s*[,;(–-]*\s*(%s)(?=\s*(?:[,;.)|\n]|$))' % _W).match(p.n, b)
        if m and not NOT_A_SURNAME.search(m.group(1)):
            contact = m.group(1)
    if contact and signer and contact.split()[0] == signer.split()[0] and top_c < 4:
        contact = None
    if not signer and sender and sender.startswith('ФОП'):
        signer = sender[4:]
    if signer and '.' in signer and sender and sender.startswith('ФОП') and signer.split()[0] == sender.split()[1]:
        signer = sender[4:]
    return signer, contact


OUR_LETTER = (
    re.compile(r'(?<![а-яіїєґ])на\s*(?:ваш\w*\s*)?(?:вих\w*\.?\s*)?(?:№|номер)\s*'),
    re.compile(r'(?:відповід\w+|відповіда\w+|посилання|у\s*зв\'язку)[^\n\d]{0,30}(?:лист[а-яіїєґ]*|запит[а-яіїєґ]*|звернен[а-яіїєґ]+|претензі[а-яіїєґ]+|вимог[а-яіїєґ]+)\s*(?:від\s*)?(?:№|номер)?\s*'),
    re.compile(r'ваш\w{0,3}\s*(?:лист[а-яіїєґ]*|запит[а-яіїєґ]*|звернен[а-яіїєґ]+|претензі[а-яіїєґ]+|вимог[а-яіїєґ]+|вих[а-яіїєґ]*\.?|номер|№)\s*(?:від\s*)?(?:№|номер)?[\s:]*'),
    re.compile(r'(?:лист[ауі]\w*|запит\w*)\s*(?:№|номер)\s*'),
)
OUT_MARK = re.compile(r'(?:вих\w*\.?|наш\w*|реєстраційн\w+|(?:^|(?<=\n))\W*лист)\s*(?:(?:лист\w*|№|номер\w*)[\s.:]*){0,2}')


def token_at(p, at):
    """A paper number that starts at (or right after a date at) a position."""
    for s, e, _ in p.dates:
        if 0 <= s - at <= 4 and not p.x[at:s].strip():
            m = re.compile(r'\s*(?:року|р\.?)?\s*(?:за\s*)?(?:№|номер)\s*').match(p.x, e)
            return token_at(p, m.end()) if m else (None, at)
    t = TOKEN.match(p.n, at)
    if t and re.search(r'\d', t.group()) and not re.match(r'(?i)UA\d', t.group()) and not AFTER_COUNT.match(p.x, t.end()):
        return tidy_number(t.group()), t.end()
    return None, at


def letter_numbers(p):
    """(number of this letter, number of our letter it answers)."""
    ours, taken = None, set()
    for pattern in OUR_LETTER:
        for m in pattern.finditer(p.x):
            if re.search(r'(?:наш\w*|цей|цьому|цього|вих\w*\.?)\s*$', p.x[max(0, m.start() - 10):m.start()]):
                continue
            number, end = token_at(p, m.end())
            if number:
                taken.add(end)
                ours = ours or number
    for noun in ('contract', 'invoice', 'act'):
        for pos, number, _, _ in references(p, noun):
            if number:
                at = p.n.find(number, pos)
                taken.add(at + len(number) if at >= 0 else -1)
    for m in re.compile(r'(?:накладн\w+|специфікаці\w+|замовлен\w+|претензі\w+ за|додат\w+|довірен\w+)[^\n№]{0,25}№\s*').finditer(p.x):
        taken.add(token_at(p, m.end())[1])
    for m in OUT_MARK.finditer(p.x):
        number, end = token_at(p, m.end())
        if number and end not in taken:
            return number, ours
    for m in MARK.finditer(p.x):
        number, end = token_at(p, m.end())
        if number and end not in taken and m.start() < len(p.x) * .6:
            return number, ours
    return None, ours


def read_letter(p, out):
    sender = other_name(p)
    out('sender', lambda: sender)
    wants = letter_wants(p)
    out('wants', lambda: wants)
    date = paper_date(p, 'letter')
    out('date', lambda: iso(date))
    number, ours = letter_numbers(p)
    out('number', lambda: number)
    out('our_number', lambda: ours)
    contract = references(p, 'contract')
    out('contract_number', lambda: pick_number(contract, False))
    skip = [r[2] for r in contract if r[2]]
    out('until', lambda: iso(shift_year(letter_until(p, date, wants, skip), date)))
    out('amount', lambda: letter_amount(p, wants))
    out('new_iban', lambda: other_iban(p, fresh=True) if wants == 'нові реквізити' else None)
    signer, contact = letter_people(p, sender)
    out('signed_by', lambda: signer)
    out('contact', lambda: contact)


# ---- contracts

PAYS = rx(r'(?:с|о|за)плат(?!н)|відстрочк|(?:с|о)плачу|розрах|платіж|платеж|перерах|переказ|платит|платимо|кошти|гроші|решт\w|борг')
SHIPS = rx(r'поставля|постави|поставк|постача(?:є|ти|ння)|доставля|достави|доставк|відвантаж|привоз|привез|переда(?:є|ти|ча|вання|ння|ють)|'
           r'нада(?:є|ти|ння|ють)|бути (?:надан|поставлен|виконан|передан)|(?:нада|викону|постача|поставля|переда)\w+ся|викон(?:ує|ати|ання|ують)|збира|монтаж|вигот|чека(?:ти|ємо)|готов|почина|розпочин|трива|займ|впора|зроб|приїд|прибуд|надійде|довез|зда(?:ти|є|сть)(?!\w)|строк (?:викон|постав|надан|вигот)|'
           r'термін (?:викон|постав|надан|вигот)|змонт|встанов|відремонт|ремонту|доведеться|пошит')
NOTICE = rx(r'закінчен|кінця|завершен|сплив|попередж|попередит|попередив|попередя|повідом|запереч|відмов|продовж|подовж|пролонг|припин')
ASIDE = rx(r'претензі|гаранті|недолік|усун|форс|обставин|пен[яюі](?!\w)|простроч|зберіга|розірв|достроков|односторон|рекламац|збитк|'
           r'поверн\w+ підпис|підпису\w+ акт|акт\w* поверта|розгля|резерв|заявк\w+ пода|конфіденц|перевір|огля(?:да|ну)|зауваж|перепуст|'
           r'виклик|аварій|термінове|повідомля\w+ про|скасув|обмін|(?:оригінал|документ|папер|звіт)\w* (?:нада|переда|привез|надсил)')
AFTER_GOODS = rx(r'(?:після|(?<!\w)з (?:дня|дати|моменту)|(?<!\w)від (?:дня|дати|моменту)?|за фактом|з часу)[^.\n]{0,60}(?:отриман|одержан|поставк|'
                 r'поставлен|переда|прийман|приймання|прийнят|акт|накладн|надан|викон|доставк|відвантаж)')
AFTER_START = rx(r'(?:після|(?<!\w)з (?:дня|дати|моменту)|(?<!\w)від (?:дня|дати|моменту)?)[^.\n]{0,60}(?:аванс|(?:с|о)плат|передоплат|підписан\w* (?:\w+ )?(?:догов|угод|контракт)|'
                 r'укладен|заявк|замовлен|надходжен|кошт|рахунк)')


MONEY_CAME = rx(r'(?:отриман|одержан|надходжен|зарахуван|сплат)\w* (?:\w+ )?(?:аванс|передоплат|оплат|кошт|грош|попередн|платеж)\w*')


def day_roles(p):
    """{'pay': (days, kind), 'ship': (days, kind), 'notice': (days, kind)}"""
    best = {}
    for s, e, n, kind in p.days:
        a, b = p.sentence(s)
        head, tail = p.x[a:s], p.x[e:b]
        if not re.search(r'[а-яіїєґ]{4}', head) and a:
            head = p.x[p.line(max(0, a - 2))[0]:s]
        whole = head + ' ' + tail
        core = re.sub(r'після\s+\w+(?:\s+\w+){0,2}', ' ', head)
        pays = max([m.start() for m in PAYS.finditer(core)], default=-1)
        ships = max([m.start() for m in SHIPS.finditer(core)], default=-1)
        aside = 4 * bool(ASIDE.search(whole))
        goods = MONEY_CAME.sub(' ', head) + ' ' + MONEY_CAME.sub(' ', tail)
        asked = bool(PAYS.search(MONEY_CAME.sub(' ', tail)[:45]))
        notice = bool(re.search(r'(?:до|якщо|раніше|заздалегідь|попередж|відмов)', whole) and NOTICE.search(whole)
                      or re.search(r'(?:ніхто|жодн\w+|сторон\w+)[^.\n]{0,60}(?<!\w)за\s*$', head) and re.search(r'(?<!\w)не(?!\w)', tail))
        advance = bool(re.search(r'(?:аванс|передоплат|попередн\w+\s*(?:оплат|плат))', core)) and not re.search(r'(?:решт|залиш|остаточн|останн)', core)
        w = {
            'pay': 3 * (pays >= 0) + 1 * (pays > ships) + 3 * bool(AFTER_GOODS.search(goods)) - 4 * (pays < 0 <= ships and not asked)
                   + 1.5 * bool(re.search(r'(?:решт|залиш|остаточн|останн|післяплат|відстрочк)', whole))
                   - 5 * advance - aside - 4 * (notice and pays < 0),
            'ship': 3 * (ships >= 0) + 1 * (ships > pays) + 2 * bool(AFTER_START.search(tail)) - aside
                    - 4 * (pays > ships) - 4 * (notice and ships < 0),
            'notice': 3 * notice + 2 * bool(re.search(r'(?:продовж|подовж|пролонг)', p.x[max(0, a - 160):b + 160]))
                      + 1.5 * bool(re.search(r'(?<!\w)за\s*$', head) and re.search(r'^[^.]{0,30}(?:до|ніхто|жодн|не)', tail))
                      - 4 * bool(re.search(r'(?:розірв|достроков|односторон|форс|обставин|простроч)', whole)) - 3 * (pays > 0),
        }
        for role, value in w.items():
            if value >= 3 and value > best.get(role, (0,))[0]:
                best[role] = (value, n, kind)
    return {role: hit[1:] for role, hit in best.items()}


NOT_PROLONGED = (
    r'(?<!\w)не (?:буде |підляга\w+ |може бути |вважа\w+ |передбач\w+ |автоматично |сам\w* )*(?:автоматичн\w+ )?(?:продовж|подовж|пролонг)',
    r'без (?:права |автоматичн\w+ |подальш\w+ )*(?:продовж|подовж|пролонг)',
    r'(?:продовженн|подовженн|пролонгаці)\w+ (?:догов\w+ |угод\w+ |строк\w+ (?:дії )?)*(?:не |відсутн|виключ|неможлив)',
    r'(?:продовж|подовж|пролонг)\w+[^.\n]{0,60}(?:лише|тільки|виключно)', r'(?:лише|тільки|виключно)[^.\n]{0,70}(?:продовж|подовж|пролонг)',
    r'(?:для|щоб) (?:продовж|подовж)\w+[^.\n]{0,80}(?:додатков|нов\w+ догов|нов\w+ угод|письмов)',
    r'(?:продовж|подовж)\w+[^.\n]{0,50}(?:за (?:письмовою |взаємною |окремою )?(?:згод|домовл)|додатков\w+ угод)',
    r'(?:уклада\w+|укладе?мо|укладуть|підпис\w+|підпиш\w+|потрібн\w+|треба|домовля\w+|склада\w+) (?:\w+ )?нов(?:ий|у|ого) (?:догов|угод)',
    r'(?<!\w)не (?:переход|поновл)\w+', r'(?:після|з) (?:цієї дати|цього дня|цього)[^.\n]{0,30}(?:припиня|закінчу|втрача)',
)
PROLONGED = (
    r'автоматичн\w+[^.\n]{0,40}(?:продовж|подовж|пролонг)', r'(?:продовж|подовж|пролонг)\w*[^.\n]{0,40}автоматичн',
    r'вважа\w+[^.\n]{0,40}(?:продовж|подовж|пролонг)', r'сам\w{0,3} (?:продовж|подовж)|(?:продовж|подовж)\w+ сам',
    r'(?:продовж|подовж|пролонг)\w+[^.\n]{0,60}(?<!\w)на (?:той|такий|так|наступн|кожн|один|ще|нов|1|рік|12|строк|стільки)',
    r'(?:якщо|поки|доки)[^.\n]{0,160}(?:не |ніхто|жодн)[^.\n]{0,160}(?:продовж|подовж|пролонг|поновл|діє далі|ще на|ще (?:один |1 )?(?:рік|місяц|строк|раз|стільки))',
    r'(?:продовж|подовж|пролонг|поновл|діє далі|ще на)[^.\n]{0,160}(?:якщо|поки|доки)[^.\n]{0,160}(?:не |ніхто|жодн)',
    r'(?:продовжу|подовжу|поновлю|пролонгу)\w+[^.\n]{0,40}(?:щороку|щорічно|щоразу|кожн\w+ (?:рік|року))',
    r'(?:авто(?:матичн\w+)? ?(?:продовження|подовження|пролонгація)) ?[:|–-] ?(?:так|є|передбачен)',
    r'(?:діє|діятиме|чинн\w+|переходить|поновлю\w+|іде|триває) (?:далі|ще (?:на )?(?:один |1 |12 )?(?:рік|місяц|строк|раз|стільки)|на (?:наступн|новий|той))',
)
NOT_PROLONGED = tuple(rx(r) for r in NOT_PROLONGED)
PROLONGED = tuple(rx(r) for r in PROLONGED)


def prolongs(p, notice):
    no = sum(bool(r.search(p.x)) for r in NOT_PROLONGED)
    yes = sum(bool(r.search(p.x)) for r in PROLONGED)
    if NOT_PROLONGED[0].search(p.x):
        no += 1
    if not no and not yes:
        return 'так' if notice else 'ні'
    return 'так' if yes > no else 'ні'


AHEAD = rx(r'аванс\w*|передоплат\w*|попередн\w+ (?:оплат|плат)\w*|завдат\w+|перш\w+ (?:частин|плат|внес|транш)\w*|наперед|при замовлен\w+|'
           r'до початку|перед (?:поставк|відвантаж|початк)\w+|одразу|під час (?:замовлен|підписан)\w+|при підписан\w+|(?:у|в) день підписання|'
           r'спочатку|спершу|авансов\w+')
LATER = rx(r'решт\w*|залиш\w*|остаточн\w*|післяплат\w*|після|останн\w+|друг\w+ (?:частин|плат)\w*|по факту|за фактом')
NO_ADVANCE = rx(r'(?:без (?:авансу|передоплат\w*|попередньої)|(?:аванс\w*|передоплат\w*|попередн\w+ (?:оплат|плат)\w*) (?:не |немає|відсутн)|'
                r'не (?:бер|проси|потребу|вимага|передбача)\w+ (?:аванс|передоплат))')
OTHER_PERCENT = rx(r'пен[яюі](?!\w)|штраф|неустой|простроч|застрах|гарант|знижк|надбавк|пдв|річн|податк|похибк|відхилен|втрат|дорожч')


def advance_percent(p, money=None, price=None):
    best, top = None, 2.9
    for s, e, q in p.percents:
        if q != int(q) or not 0 < q <= 100:
            continue
        a, b = p.sentence(s)
        head, tail = p.x[max(a, s - 80):s], p.x[e:min(b, e + 60)]
        w = 0
        # "40 % при замовленні, 60 % перед відвантаженням": words after a per cent belong to it
        past = max([z[1] for z in p.percents if a <= z[1] <= s], default=None)
        cut = past is not None and re.search(r'[,;]|\sа\s|\sі\s', p.x[past:s])
        if cut and (AHEAD.search(p.x[past:past + cut.start()]) or LATER.search(p.x[past:past + cut.start()])):
            head = p.x[past + cut.end():s]
        ahead = [m.end() for m in AHEAD.finditer(head)]
        later = [m.end() for m in LATER.finditer(head)]
        soon = AHEAD.search(tail)
        late = LATER.search(tail)
        if ahead and (not later or ahead[-1] > later[-1]):
            w += 4
        elif soon and soon.start() < 40 and (not late or late.start() > soon.start()):
            w += 3.5
        elif later:
            w -= 2
        if OTHER_PERCENT.search(head[-45:]) or OTHER_PERCENT.search(tail[:25]):
            w -= 5
        if money and price and any(same(price * q / 100, x.v, .51) for x, f in money.marks if 'advance' in f):
            w += 1
        if w > top:
            best, top = int(q), w
    if best:
        return best
    if NO_ADVANCE.search(p.x):
        return None
    if re.search(r'(?:повн|стовідсотков)\w+\s*(?:передоплат|попередн)|100\s*%?\s*(?:передоплат|попередн)', p.x):
        return 100
    if re.search(r'(?:аванс|передоплат|наперед)[^.\n]{0,40}половин|половин[^.\n]{0,40}(?:аванс|передоплат|наперед)', p.x):
        return 50
    if money and price:
        for a, f in money.marks:
            if 'advance' in f and 0 < a.v < price and abs(a.v * 100 / price - round(a.v * 100 / price)) < .02:
                return int(round(a.v * 100 / price))
    return None


WHOLE = rx(r'(?:ціна|вартість|сума|ціну|вартості|ціною) (?:цього |всього |усього |даного |за (?:цим )?)?(?:догов\w+|угод\w+|контракт\w*|весь строк|послуг|робіт|товару|оренди)|'
           r'загальн\w+ (?:вартіст\w+|вартост\w+|ціна|сума|ціну|суму|сумою)|договірна ціна|(?:повна|уся|вся) (?:ціна|вартість|сума)')


def contract_price(p, money):
    score = money.scores(act_weight)
    for a, f in money.marks:
        if WHOLE.search(lead(p, a)) and not {'vat', 'advance', 'rest', 'paid', 'fine'} & set(f):
            score[a.v] = max(score[a.v], act_weight(f) + 2)
    score = money.confirmed(score)
    for v in score:
        for _, _, q in p.percents:
            if 4 < q < 96 and any(same(v * q / 100, a.v, .51) for a, f in money.marks if 'advance' in f or 'rest' in f):
                score[v] += 2
                break
    return max(score, key=lambda v: (score[v], v)) if score else None


TERM_WORDS = rx(r'(?<![а-яіїєґ])ді[яєї]|чинн|дійсн|діятиме|строк(?:ом)?|термін|укладен\w+ (?:на|до)')
NOT_TERM = rx(r'(?:с|о)плат|постав|гарант|достав|привез|надан|пропозиц|виконан|розрах|запереч|повідом')


def read_contract(p, out):
    out('party', lambda: other_name(p))
    out('party_code', lambda: other_code(p))
    out('iban', lambda: other_iban(p))
    own = references(p, 'contract')
    out('number', lambda: pick_number(own))
    date = paper_date(p, 'contract')
    out('date', lambda: iso(date))
    money = Money(p)
    price = contract_price(p, money)
    out('price', lambda: price)
    out('vat_status', lambda: vat_status(p, money, strict=False) or 'без ПДВ')
    out('advance_percent', lambda: advance_percent(p, money, price))
    days = day_roles(p)
    pay = days.get('pay')
    out('pay_days', lambda: pay and pay[0])
    out('pay_days_kind', lambda: pay and (pay[1] or 'календарні'))
    out('delivery_days', lambda: days['ship'][0] if 'ship' in days else None)
    out('valid_until', lambda: iso(deadline(p, TERM_WORDS, NOT_TERM, (date,), floor=3)))
    notice = days.get('notice')
    again = prolongs(p, notice)
    out('prolongs', lambda: again)
    out('notice_days', lambda: notice[0] if again == 'так' and notice else None)


# ---- offers

def offer_currency(p):
    count = {}
    for a in p.sums:
        if a.cur:
            count[a.cur] = count.get(a.cur, 0) + 1
    m = re.search(r'(?:валюта|ціни|ціна|розрахунки?)[^.\n\d]{0,30}(?:в|у|–|:)\s*(євро|eur|дол\w*|usd|гривн\w+|грн|uah)', p.x)
    if m:
        name = currency_name(m.group(1))
        count[name] = count.get(name, 0) + 1.5
    if len(count) > 1 and 'грн' in count and re.search(r'(?:за|по)\s*(?:\w+\s*){0,2}курс|еквівалент|курс\w*\s*(?:нбу|національн)', p.x):
        count['грн'] = 0
    return max(count, key=count.get) if count else 'грн'


ASKED = rx(r'(?:запит\w*|просил\w*|потрібн\w*|цікав\w*|замовля\w*|рахую|рахуємо|порахува\w*|прорахува\w*|ваш\w* (?:замовлення|потреба|обсяг|кількість)|'
           r'кількість|кіл-ть|к-сть|обсяг|за всі|за весь|разом за)[^.\n\d]{0,60}$')
LEAST = (
    rx(r'(?:мінімальн|мінімум|найменш|(?<!\w)мін\.)\w*[^\d\n.]{0,45}?(\d[\d ]*)(?![\d,]| ?(?:грн|євро|дол|%|дн|день|робоч|календ|банк|год|тиж|міс))'),
    rx(r'менш\w* (?:як|ніж|за|від)? ?(\d[\d ]*)(?!\d)[^.\n]{0,40}не (?:прода|відван|прийма|відпуск|достав|постав|замов|викон|бер|друк|вигот|шле|відда|працю)'),
    rx(r'не (?:прода|відван|прийма|відпуск|постав|викон|бер|вигот)\w*[^.\n\d]{0,40}менш\w* (?:як|ніж|за|від)? ?(\d[\d ]*)(?!\d)'),
    rx(r'(?:замовл|парті|кількіст|прода|відван|прийма|відпуск)\w*[^.\n\d]{0,40}не менш\w* (?:як|ніж|за|від)? ?(\d[\d ]*)(?!\d)'),
    rx(r'(?:замовлення|партія|продаємо|відпускаємо|приймаємо|працюємо|відвантажуємо|продаж) (?:\w+ ){0,3}(?<!\w)(?:від|з) (\d[\d ]*)(?![\d,.]| ?грн| ?%)'),
    rx(r'(?<!\w)від (\d[\d ]*) \w+[^.\n]{0,20}(?:приймаємо|мінімальн|найменш)'),
)


def offer_sums(p, currency):
    """(price for one, whole sum) for the quantity that was asked for."""
    money = Money(p, currency)
    if not money.marks:
        return None, None
    counts = {}
    for a in p.numbers:
        if a.cur or a.v <= 0 or a.dec and a.v != int(a.v):
            continue
        w = 1 + 2 * bool(ASKED.search(p.x[max(0, a.s - 90):a.s]))
        w -= 1.5 * bool(re.search(r'(?<!\w)(?:від|до|понад|менш\w*|більш\w*|як|ніж|–|-)\s*$', p.x[max(0, a.s - 12):a.s]))
        counts[a.v] = max(counts.get(a.v, 0), w)
    unit = money.scores(lambda f: -4 if 'vat' in f or 'fine' in f else 1.5 * ('unit' in f) - 1 * ('due' in f))
    total = money.confirmed(money.scores(lambda f: -5 if 'vat' in f or 'fine' in f or 'advance' in f else 2 * ('total' in f or 'due' in f) - 1.5 * ('unit' in f)))
    best, top = None, 0
    for u in unit:
        for t in total:
            if t < u or u <= 0:
                continue
            q = t / u
            near_q = next((c for c in counts if same(c * u, t, max(.006, c * .0001))), None)
            if near_q is None or near_q == 1 and u == t and len(unit) > 1:
                continue
            w = 5 + counts[near_q] + unit[u] + total[t]
            if w > top:
                best, top = (u, t), w
    if best:
        return best
    # no printed pair agrees: choose the quantity, then the price of its step
    asked = max(counts, key=lambda c: (counts[c], c)) if counts else None
    steps = []
    for a, f in money.marks:
        if 'vat' in f or 'fine' in f or 'advance' in f:
            continue
        s0, _ = p.line(a.s)
        t = p.x[max(s0, a.s - 60):a.s]
        m = list(re.finditer(r'(?:(від|понад|більше)\s*(\d+)|(\d+)\s*[–-]\s*(\d+)|(до|менше)\s*(\d+)|(уроздріб|роздріб))', t))
        if m:
            g = m[-1]
            low = int(g.group(2) or g.group(3) or 1)
            high = int(g.group(4) or g.group(6) or 10 ** 9)
            steps.append((low, high, a.v))
    if asked and steps:
        fit = [x for x in steps if x[0] <= asked <= x[1]]
        if fit:
            u = max(fit)[2]
            return u, round(u * asked, 2)
    whole = max(total, key=lambda v: (total[v], v))
    one = [v for v in unit if v < whole]
    u = max(one, key=lambda v: unit[v]) if one else None
    if u is None and asked and whole:
        return whole, round(whole * asked, 2)
    return u, whole


def offer_vat(p):
    if re.search(r'(?:плюс|\+|додатково|понад\s*це|окремо)\s*(?:20\s*%\s*)?(?:ще\s*)?пдв|пдв[^.\n]{0,40}(?:додатково|додається|додаємо|додамо|додасть|окремо|зверху|понад)|'
                 r'(?:без|не)\s*(?:урахування|врахування|враховуючи|включаючи|включає|містить|врахован\w+|враховує)\s*пдв|пдв\s*(?:у|в|до)?\s*(?:ціну|ціни|ціні)?\s*не\s*(?:входить|включ|врах)|'
                 r'(?:додається|додаємо|додамо|нараху\w+)\s*(?:ще\s*)?(?:20\s*%\s*)?пдв(?!\s*не)', p.x) and \
            not re.search(r'(?:не\s*(?:є\s*)?|не)платни\w+\s*(?:податку\s*)?пдв|пдв[^.\n]{0,12}не\s*(?:нарах|додає|додаємо)', p.x):
        return 'плюс ПДВ'
    return vat_status(p, None, strict=False) or 'без ПДВ'


SEPARATE = rx(r'(?:достав|перевез|транспорт)\w*[^.\n]{0,70}(?:окремо|не входить|не включ|не врахов|за рахунок (?:покуп|замов|одерж|отрим)|'
              r'за тариф|тарифами|додатково|оплачу\w+ (?:покуп|замов|отрим|ви(?!\w))|платн|\d ?(?:грн|євро|дол))|'
              r'(?:без|не враховуючи) (?:урахування |врахування )?(?:вартості )?доставк|(?:плюс|\+) доставк|(?:сплачу|оплачу|плат)\w+ (?:за )?(?:доставк|перевез)')
WITHIN = rx(r'(?:достав|перевез|привез|веземо|довез|довоз)\w*[^.\n]{0,70}(?:у ціні|в ціні|входить|включен|безкоштовн|безоплатн|за наш рахунок|за свій|'
            r'за рахунок (?:постач|продав|викон)|врахован|нічого не кошт|не доплачу|без доплат)|(?:безкоштовн|безоплатн)\w*[^.\n]{0,25}(?:достав|привез)|'
            r'(?:ціна|ціни|ціну|вартість|вартості)[^.\n]{0,60}(?:(?<![а-яіїєґ])(?:з|із)|включ\w+|врахов\w+|урахуванням) (?:\w+ )?доставк|'
            r'(?:вход[ия]т\w*|включен\w*|включає|врахован\w*|закладен\w*)[^.\n]{0,40}(?:достав|перевез|привез)|'
            r'(?:достав|перевез|привез)\w*[^.\n]{0,40}(?:нашим коштом|за нами|на нас|даром|0 ?грн)')
PICKUP = rx(r'самовив|(?:забира|забрати|вивоз|вивез)\w*[^.\n]{0,60}(?:самі|самост|власн|покуп|замовник|зі складу|з нашого|складу)|'
            r'достав\w+ (?:не (?:здійс|нада|роби|вози|передб)|немає|відсутн)|зі складу (?:продавц|постач)')


def offer_delivery(p):
    apart, inside, pickup = SEPARATE.search(p.x), WITHIN.search(p.x), PICKUP.search(p.x)
    if apart and re.search(r'не\s*(?:входить|включ|врахов)', apart.group()):
        inside = None
    if inside and re.search(r'(?:входить|включен|врахован|безкоштовн|безоплатн)', inside.group()) and inside:
        return 'у ціні'
    if pickup and re.search(r'самовив\w*\s*(?:не|також|можлив|за бажанням)', p.x) and (apart or inside):
        pickup = None
    if pickup:
        return 'самовивіз'
    if apart:
        return 'окремо'
    return 'у ціні' if inside else None


VALID_WORDS = rx(r'дійсн|чинн|діє|діють|силі|актуальн|тримає|тримаємо|пропозиц|ціна|ціни|фіксу|зберіга')
NOT_VALID = rx(r'постав|(?:с|о)плат|відвантаж|достав|привез|вигот')
READY = rx(r'чека\w*|строк\w*|термін\w*|вигот\w*|готов\w*|достав\w*|постав\w*|відвантаж\w*|привез\w*|викон\w*|буде у вас|протягом|зроб\w*|впора\w*|відправ\w*|надішл\w*|приїд\w*|прибуд\w*|довез\w*|займ\w+|трива\w+|знадоб\w+')
NOT_READY = rx(r'зберіга|гарант|відповід\w*|(?:с|о)плат|дійсн|діє|чинн|силі|резерв|поверн|обмін|розгля|претенз|хвилин|рахунок виставл')


def offer_days(p):
    best, top = None, 1.9
    for s, e, n, kind in p.days:
        a, b = p.sentence(s)
        head, tail = p.x[a:s], p.x[e:b]
        if not re.search(r'[а-яіїєґ]{4}', head) and a:
            head = p.x[p.line(max(0, a - 2))[0]:s]
        w = 2 * bool(READY.search(head)) + 1 * bool(READY.search(tail)) + 1.5 * bool(SHIPS.search(head)) + 1 * bool(AFTER_START.search(tail))
        w -= 4 * bool(NOT_READY.search(AFTER_START.sub('', re.sub(r'після\s+\w+(?:\s+\w+)?', '', head)))) + 2 * bool(re.search(r'(?:зберіга|гарант|дійсн|чинн)', tail))
        if w > top:
            best, top = n, w
    return best


def offer_least(p):
    for pattern in LEAST:
        for m in pattern.finditer(p.m):
            digits = re.sub(r'\D', '', re.split(r'\s(?!\d{3}(?!\d))', m.group(1).strip())[0])
            if digits and int(digits) > 0:
                return int(digits)
    return None


def read_offer(p, out):
    out('supplier', lambda: other_name(p))
    date = paper_date(p, 'offer')
    out('date', lambda: iso(date))
    currency = offer_currency(p)
    out('currency', lambda: currency)
    one, whole = offer_sums(p, currency)
    out('unit_price', lambda: one)
    out('total', lambda: whole)
    out('vat_in_price', lambda: offer_vat(p))
    out('min_order', lambda: offer_least(p))
    out('prepay_percent', lambda: advance_percent(p))
    out('delivery_days', lambda: offer_days(p))
    out('delivery', lambda: offer_delivery(p))
    out('valid_until', lambda: iso(offer_until(p, date)))


def offer_until(p, date):
    end = deadline(p, VALID_WORDS, NOT_VALID, (date,), floor=3)
    if end:
        return shift_year(end, date)
    for s, e, n, kind in p.days:
        a, b = p.sentence(s)
        if date and re.search(r'(?:дійсн|чинн|діє|силі|актуальн|тримаємо)', p.x[a:s]) and not NOT_VALID.search(p.x[a:s]):
            return date + datetime.timedelta(days=n)
    return None


# ---- amendments

CLAUSE = re.compile(r"(?:(?:під)?пункт\w*|(?<!\w)п\.? ?п\.|(?<!\w)п\.)\s*№?\s*(\d{1,2}(?:\.\d{1,2}){0,3})(?![\d])")
QUOTED_CLAUSE = re.compile(r'[«"]\s*(?:п\.?\s*)?(\d{1,2}\.\d{1,2}(?:\.\d{1,2})?)\.?\s')
PRICE = rx(r'цін|вартіст|вартост|сум(?:а|у|и|ою|і)(?!\w)|тариф|плат[аиу]')
OLD_SUM = re.compile(r'(?:замість|раніше|попередн\w+|стар\w+|було|була|до змін\w*|колишн\w+|первісн\w+|початков\w+|діюч\w+|чинн\w+|дотепер\w*|досі)')
NEW_SUM = re.compile(r'(?:(?<![а-яіїєґ])нов\w{1,3}(?!\w)|становит\w*|складає|складатиме|стало|стає|стане|встанов\w+|викла\w+|редакції|після змін\w*|тепер|віднині|надалі|дорівнює|буде)')


def amendment_prices(p, money):
    old, new = {}, {}
    values = sorted({a.v for a, f in money.marks if 'vat' not in f and 'fine' not in f})
    gaps = {round(b - a, 2) for a in values for b in values if b > a}
    for a, f in money.marks:
        if 'vat' in f or 'fine' in f or 'advance' in f:
            continue
        s0, e0 = p.sentence(a.s)
        t = lead(p, a)
        tail = p.x[a.e:min(e0, a.e + 60)]
        o = [m.end() for m in OLD_SUM.finditer(t)]
        n = [m.end() for m in NEW_SUM.finditer(t)]
        w = 0
        if o or n:
            w += 4 if (n[-1] if n else -1) > (o[-1] if o else -1) else -4
        if re.search(r'(?<!\w)(?:на|до)\s*[«"]?\s*$', t):
            w += 3
        if re.search(r'(?<!\w)(?:з|із|від)\s*[«"]?\s*$', t):
            w -= 3
        if re.match(r'[^а-яіїєґ]*(?:\([^)]*\)|прописом[^,;.]*)?[^а-яіїєґ]*(?:замінити|змінити|зміню\w+)?\s*на(?!\w)', tail) and not o + n:
            w -= 2
        if re.match(r'[^.\n]{0,40}замість', tail):
            w += 2
        if any(same(a.v, g) for g in gaps) and len(values) > 2 and re.search(r'(?:збільш|зменш|підвищ|зрост|зниж|різниц)', t):
            continue
        w += .4 * money.support(a.v) if w >= 0 else 0
        new[a.v] = max(new.get(a.v, -99), w)
        old[a.v] = max(old.get(a.v, -99), -w)
    best, top = (None, None), -99
    order = {}
    for a, _ in money.marks:
        order.setdefault(a.v, a.s)
    for o in old:
        for n in new:
            if o == n:
                continue
            w = old[o] + new[n] + .5 * (order[o] < order[n])
            if w > top:
                best, top = (o, n), w
    if best == (None, None) and new:
        only = next(iter(new))
        return (None, only) if new[only] >= 0 else (only, None)
    return best


def amendment_clause(p, prices):
    best, top = None, -99
    spots = [a.s for a in p.sums if a.v in prices]
    for i, m in enumerate(CLAUSE.finditer(p.x)):
        a, b = p.sentence(m.start())
        t = p.x[a:b] + ' ' + p.x[b:b + 60]
        away = min((abs(x - m.start()) for x in spots), default=999)
        w = 3 * bool(PRICE.search(t)) + 3 * (away < 160) + (away < 400) - .1 * i + .5 * ('.' in m.group(1))
        w -= 4 * bool(re.search(r'(?:строк|термін)\w*\s*(?:дії|чинн)|діє\s*до|(?:продовж|подовж)', p.x[a:b]) and not PRICE.search(p.x[a:b]))
        if w > top:
            best, top = m.group(1), w
    if best is None:
        m = QUOTED_CLAUSE.search(p.x)
        best = m.group(1) if m else None
    return best


FROM_WORDS = rx(r'набира|набува|чинност|застосов|діють|діє|вступа|почина|поширю|запрова|змін|нов\w+ цін')


def amendment_from(p, date, skip):
    best, top = None, 2.9
    for s, e, value in p.dates:
        if value in skip:
            continue
        a, b = p.sentence(s)
        head, tail = p.x[a:s], p.x[e:b]
        w = 3 * bool(re.search(r'(?<!\w)(?:з|із|починаючи з|від)\s*(?:дня|дати)?\s*$', head))
        w += 2.5 * bool(FROM_WORDS.search(head)) + 1 * bool(FROM_WORDS.search(tail))
        w += 1 * bool(re.search(r'(?:чинності|чинність|в силу|діють|застосову\w+)\s*[:–|]?\s*$', head))
        w -= 5 * bool(LIMIT.search(head)) + 3 * bool(ANY_NOUN.search(head[-40:]) and re.search(r'від\s*$', head))
        if w > top:
            best, top = value, w
    return best or date


def read_amendment(p, out):
    out('party', lambda: other_name(p))
    out('party_code', lambda: other_code(p))
    out('number', lambda: pick_number(references(p, 'amendment')))
    contract = references(p, 'contract')
    out('contract_number', lambda: pick_number(contract, False))
    agreed = majority([r[2] for r in contract])
    out('contract_date', lambda: iso(agreed))
    date = paper_date(p, 'amendment')
    out('date', lambda: iso(date))
    money = Money(p)
    prices = amendment_prices(p, money)
    out('old_price', lambda: prices[0])
    out('new_price', lambda: prices[1])
    out('clause', lambda: amendment_clause(p, prices))
    out('vat_status', lambda: vat_status(p, money, strict=False) or 'без ПДВ')
    since = amendment_from(p, date, (agreed,))
    out('from_date', lambda: iso(since))
    out('new_until', lambda: iso(deadline(p, TERM_WORDS, rx(r'(?:с|о)плат|постав|гарант|замість|раніше|було|без змін|не зміню|та сама|той самий|незмінн'), (agreed, date), floor=4, latest=True)))


# ------------------------------------------------------------------ the entry

READERS = {'invoice': read_invoice, 'act': read_act, 'letter': read_letter, 'contract': read_contract,
           'offer': read_offer, 'amendment': read_amendment}


def read(kind, text):
    """Values of one paper: every key of its kind, None where the paper has no such value."""
    result = dict.fromkeys(KEYS.get(kind, ()))

    def out(key, get):
        try:
            result[key] = get()
        except Exception:
            result[key] = None

    try:
        READERS[kind](Paper(text), out)
    except Exception:
        pass
    return result
