"""Reads values the way a careful person would: spaces, quotation marks and spelling of a date do not matter,
a letter in place of a digit does."""
import datetime
import functools
import json
import re

from . import uk

# look-alike letters, both alphabets, to one sign
_TO_CYR = str.maketrans("aAbBcCeEhHiIkKmMoOpPtTxXyY", "аАвВсСеЕнНіІкКмМоОрРтТхХуУ")
_DIGIT_OF = {"О": "0", "о": "0", "O": "0", "o": "0", "З": "3", "з": "3", "І": "1", "і": "1", "I": "1", "l": "1",
             "|": "1", "б": "6", "Б": "6"}
_APOSTROPHES = "'’ʼ`´′"
_DASHES = "‐‑‒–—−-"


def fold_letters(text):
    """For words: one alphabet, small letters, no spaces, quotation marks, dashes or full stops."""
    text = text.translate(_TO_CYR).lower().replace("ё", "е")
    return re.sub(r"[^0-9a-zа-яіїєґ]", "", text)


_NUMBERISH = re.compile(r"[0-9ОоOoЗзІіIl|бБ]+")
# a first group of one sign: «З 500,00», «б 081,90», «З,50»
_LONE = re.compile(r"(?<![\w.,])[ОOЗІIб](?=[ \u00a0]\d{3}(?!\d)|,\d{2}(?!\d))")
_MONTH_WORD = "|".join(m[:4] for m in uk.MONTHS)
# a day of one sign inside a sentence: «з І грудня 2026», «З» листопада 2026»
_LONE_DAY = re.compile(rf"(?:(?<=[а-яіїє]\s)|(?<=[«\"“„]))[ЗІIб](?=[»\"”“]?\s+(?:{_MONTH_WORD})[а-яіїє]*\s+\d{{4}})")


def fold_digits(text):
    """Letters that stand among digits become the digits they look like. Other letters stay."""
    text = _LONE.sub(lambda m: _DIGIT_OF[m.group(0)], text)
    text = _LONE_DAY.sub(lambda m: _DIGIT_OF[m.group(0)], text)

    def one(match):
        run = match.group(0)
        if not re.search(r"\d", run):
            return run
        before = text[match.start() - 1] if match.start() else " "
        after = text[match.end()] if match.end() < len(text) else " "
        if before.isalpha() or after.isalpha():
            # a word such as «10-й» or an account number: only touch signs between digits
            return re.sub(r"(?<=\d)[ОоOoЗзІіIl|бБ](?=\d)", lambda m: _DIGIT_OF[m.group(0)], run)
        return "".join(_DIGIT_OF.get(c, c) for c in run)

    return _NUMBERISH.sub(one, text)


def has_letter_among_digits(text):
    return fold_digits(text) != text


# ---------------------------------------------------------------- dates

_MONTH = {m[:4]: i + 1 for i, m in enumerate(uk.MONTHS)}
_DATES = [
    (re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)"), "ymd"),
    (re.compile(r"(?<![\d.])(\d{1,2})\s?[./]\s?(\d{1,2})\s?[./]\s?(\d{4})(?!\d)"), "dmy"),
    (re.compile(rf"(?<!\d)[«\"“„]?\s*(\d{{1,2}})\s*[»\"”“]?\s+({_MONTH_WORD})[а-яіїє]*\s+(\d{{4}})", re.I), "dMy"),
]


def find_dates(text):
    text = fold_digits(text.replace(uk.NBSP, " "))
    out = []
    for pattern, order in _DATES:
        for m in pattern.finditer(text):
            a, b, c = m.groups()
            try:
                if order == "ymd":
                    day = datetime.date(int(a), int(b), int(c))
                elif order == "dmy":
                    day = datetime.date(int(c), int(b), int(a))
                else:
                    day = datetime.date(int(c), _MONTH[b.lower()], int(a))
            except (ValueError, KeyError):
                continue
            out.append((m.start(), day.isoformat()))
    return [d for _, d in sorted(out)]


def read_date(value):
    if not isinstance(value, str):
        return None
    found = find_dates(value.translate(str.maketrans("", "", "")))
    return found[0] if len(set(found)) == 1 else None


# ---------------------------------------------------------------- sums

_SUM = re.compile(r"(?<![\d.,])(\d{1,3}(?:[ \u00a0'’]\d{3})+|\d+)(?:[.,](\d{1,2}))?(?![\d])")


_TOO_BIG = 10 ** 12        # an account number is no sum


def _kopiyky(whole, part):
    part = (part or "0").ljust(2, "0")
    return int(re.sub(r"\D", "", whole)) * 100 + int(part)


def find_sums(text):
    text = fold_digits(text.replace(uk.NBSP, " "))
    out = [_kopiyky(m.group(1), m.group(2)) for m in _SUM.finditer(text)]
    # «12 345 грн 60 коп.»
    for m in re.finditer(r"(\d{1,3}(?: \d{3})+|\d+)\s*(?:грн|гривень|гривні|гривня)\.?\s*(\d{2})\s*коп", text):
        out.append(_kopiyky(m.group(1), m.group(2)))
    return [v for v in out if v < _TOO_BIG]


def read_sum(value):
    """A sum in kopiyky or None."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return round(float(value) * 100)
    text = fold_digits(str(value).replace(uk.NBSP, " ").strip())
    text = re.sub(r"(?i)\s*(uah|грн\.?|гривень|гривні|гривня|₴)\s*$", "", text).strip()
    m = re.fullmatch(r"(\d{1,3}(?:[ '’]\d{3})+|\d+)(?:[.,](\d{1,2}))?", text)
    if m:
        return _kopiyky(m.group(1), m.group(2))
    m = re.fullmatch(r"(\d{1,3}(?:,\d{3})+)(?:\.(\d{1,2}))?", text)
    if m:
        return _kopiyky(m.group(1), m.group(2))
    m = re.fullmatch(r"(\d{1,3}(?:\.\d{3})+)(?:,(\d{1,2}))?", text)
    if m:
        return _kopiyky(m.group(1), m.group(2))
    m = re.fullmatch(r"(\d{1,3}(?: \d{3})*|\d+)\s*(?:грн|гривень|гривні|гривня)\.?\s*(\d{2})\s*коп\w*\.?", text)
    if m:
        return _kopiyky(m.group(1), m.group(2))
    return None


# ---------------------------------------------------------------- codes, accounts, numbers of papers

def bare(value):
    """Codes and accounts: no spaces, no dashes; letters stay as they were written."""
    return re.sub(rf"[\s\u00a0{_DASHES}]", "", str(value)).upper()


def read_code(value):
    if value is None or isinstance(value, bool):
        return None
    return bare(re.sub(r"(?i)^(код|єдрпоу|рнокпп|іпн|код єдрпоу)[\s:]*", "", str(value).strip()))


def read_iban(value):
    if value is None:
        return None
    text = bare(value)
    if text[:2] in ("UА", "UA"):
        text = "UA" + text[2:]
    return text


def code_folded(value):
    """The same with look-alike letters turned into digits: tells «damaged» from «wrong»."""
    text = bare(value)
    head = ""
    if text[:2] in ("UA", "UА"):
        head, text = "UA", text[2:]
    return head + "".join(_DIGIT_OF.get(c, _DIGIT_OF.get(c.lower(), c)) for c in text)


def find_codes(text):
    """Every run of digits (with look-alike letters and stray spaces) as one string of the whole paper."""
    return "".join(_DIGIT_OF.get(c, c) for c in re.sub(r"\s", "", text))


def read_number(value):
    """Number of a paper: «№ 47/11-26» and «47/11–26» are the same."""
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    text = re.sub(r"^(№|N|No\.?|#)\s*", "", text)
    text = re.sub(rf"[{_DASHES}]", "-", text)
    return re.sub(r"[\s.,;]", "", text).translate(_TO_CYR).upper()


def read_int(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = fold_digits(str(value))
    found = re.findall(r"\d+(?:[.,]\d+)?", text)
    return float(found[0].replace(",", ".")) if len(found) == 1 else None


# ---------------------------------------------------------------- firms and people

_LEGAL = [
    ("тов", ["товариство з обмеженою відповідальністю", "тов"]),
    ("пп", ["приватне підприємство", "пп"]),
    ("фоп", ["фізична особа-підприємець", "фізична особа - підприємець", "фізична особа – підприємець", "фоп"]),
    ("ат", ["акціонерне товариство", "ат"]),
]


def split_firm(value):
    """(legal form or None, folded core of the name)"""
    text = str(value).translate(_TO_CYR).lower()
    text = re.sub(r"\s+", " ", text).strip()
    for short, forms in _LEGAL:
        for form in forms:
            f = form.translate(_TO_CYR).lower()
            m = re.match(rf"{re.escape(f)}(?=[\s«\"“„'])", text)
            if m:
                return short, fold_letters(text[m.end():])
    return None, fold_letters(text)


def same_firm(answer, truth):
    a_form, a_core = split_firm(answer)
    t_form, t_core = split_firm(truth)
    return bool(a_core) and a_core == t_core and (a_form is None or a_form == t_form)


def same_person(answer, person, surname_alone=False):
    """person: forms of the surname, first name and father's name. Surname and the first letter of the name must fit;
    surname_alone: the paper was asked only for the surname."""
    words = re.findall(r"[^\W\d_]+(?:['’ʼ`][^\W\d_]+)?", str(answer).translate(_TO_CYR))
    folded = [fold_letters(w) for w in words]
    surnames = {fold_letters(s) for s in person["surname"]}
    firsts = {fold_letters(s) for s in person["first"]}
    fathers = {fold_letters(s) for s in person["father"]}
    if not surnames & set(folded):
        return False
    rest = [w for w in folded if w not in surnames]
    if not rest:
        return surname_alone
    if not any(w in firsts or (len(w) == 1 and w in {f[0] for f in firsts}) for w in rest[:2]):
        return False
    known = firsts | fathers | {f[0] for f in firsts} | {f[0] for f in fathers}
    return all(w in known or len(w) > 1 and w in {"директор", "директора", "директору", "фоп", "голова"} for w in rest)


EMPTY = {"", "null", "none", "немає", "нема", "відсутнє", "відсутня", "відсутній", "не вказано", "-", "–", "—", "n/a",
         "цього в документі немає"}


def is_empty(value):
    if value is None:
        return True
    return isinstance(value, str) and value.strip().strip(".").lower() in EMPTY


# ---------------------------------------------------------------- the answer itself

def read_json(text):
    """The first JSON object in an answer, or None. Fences and words around it do not matter."""
    start = text.find("{")
    while start != -1:
        depth = 0
        quoted = escaped = False
        for i in range(start, len(text)):
            c = text[i]
            if quoted:
                if escaped:
                    escaped = False
                elif c == "\\":
                    escaped = True
                elif c == '"':
                    quoted = False
            elif c == '"':
                quoted = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    piece = text[start:i + 1]
                    for candidate in (piece, re.sub(r",\s*([}\]])", r"\1", piece)):
                        try:
                            value = json.loads(candidate, strict=False)
                            if isinstance(value, dict):
                                return value
                        except ValueError:
                            pass
                    break
        start = text.find("{", start + 1)
    return None


# ---------------------------------------------------------------- sums written in words

def _vocabulary():
    out = {}
    for i, w in enumerate(uk._ONES_F):
        if w:
            out[w] = ("one", i)
    for i, w in enumerate(uk._ONES_M):
        if w:
            out[w] = ("one", i)
    for i, w in enumerate(uk._TEENS):
        out[w] = ("one", i + 10)
    for i, w in enumerate(uk._TENS):
        if w:
            out[w] = ("one", i * 10)
    for i, w in enumerate(uk._HUNDREDS):
        if w:
            out[w] = ("one", i * 100)
    for w in ("тисяча", "тисячі", "тисяч"):
        out[w] = ("times", 1000)
    for w in ("мільйон", "мільйони", "мільйонів"):
        out[w] = ("times", 1_000_000)
    for w in ("гривня", "гривні", "гривень"):
        out[w] = ("end", 0)
    return {fold_letters(k): v for k, v in out.items()}


_WORDS = None


def _near(a, b):
    """The same word with at most one letter changed, lost or added"""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    if len(a) > len(b):
        a, b = b, a
    return any(b[:i] + b[i + 1:] == a for i in range(len(b)))


@functools.lru_cache(maxsize=None)
def _known(word):
    global _WORDS
    if _WORDS is None:
        _WORDS = _vocabulary()
    if word in _WORDS:
        return _WORDS[word]
    if len(word) >= 5:
        near = {v for k, v in _WORDS.items() if len(k) >= 5 and _near(word, k)}
        if len(near) == 1:
            return near.pop()
    return None


@functools.lru_cache(maxsize=None)
def _parts(word):
    """[known word] or two known words that lost the space between them, or None"""
    whole = _known(word)
    if whole:
        return [whole]
    for i in range(3, len(word) - 2):
        a, b = _known(word[:i]), _known(word[i:])
        if a and b:
            return [a, b]
    return None


@functools.lru_cache(maxsize=None)
def _looks_like_number(word):
    _known(word)
    return any(len(k) >= 4 and k[:4] in word or len(k) >= 5 and _near(word, k) for k in _WORDS)


def find_word_sums(text):
    """Sums written in words: «дванадцять тисяч триста гривень 40 копійок» → 1230040.
    A sum with a word that cannot be read is left out: a reader who is not sure says nothing."""
    text = re.sub(r"(?<=[\w'’])-\s*\n\s*(?=['’\w])", "", text)
    pieces = re.findall(r"[^\W\d_]+(?:['’ʼ`][^\W\d_]+)*|\d+", text)
    out = []
    total = part = 0
    seen = dirty = False
    for i, piece in enumerate(pieces):
        folded = fold_letters(piece)
        known = None if piece.isdigit() else _parts(folded)
        if known is None:
            total = part = 0
            seen = False
            dirty = not piece.isdigit() and _looks_like_number(folded)
            continue
        for sort, n in known:
            if sort == "one":
                if part and part % 10 ** (len(str(n)) if n >= 10 else 1) and not (n < 10 and part % 10 == 0):
                    dirty = True
                part += n
                seen = True
            elif sort == "times":
                total += (part or 1) * n
                part = 0
                seen = True
            else:
                if seen and not dirty:
                    kop = pieces[i + 1] if i + 1 < len(pieces) and re.fullmatch(r"\d{2}", pieces[i + 1]) else "0"
                    out.append((total + part) * 100 + int(kop))
                total = part = 0
                seen = dirty = False
    return out


# ---------------------------------------------------------------- months

_MONTH_STEMS = ["січ", "лют", "берез", "квіт", "трав", "черв", "лип", "серп", "верес", "жовт", "листоп", "груд"]


def find_months(text):
    """«жовтень 2026», «жовтня 2026 року», «10.2026» → «10.2026»"""
    text = fold_digits(text.replace(uk.NBSP, " ")).translate(_TO_CYR).lower()
    text = re.sub(r"(?<=\w)-\s*\n\s*(?=\w)", "", text)
    out = []
    for m in re.finditer(r"([а-яіїєґ]+)\s+(\d{4})", text):
        for i, stem in enumerate(_MONTH_STEMS):
            if m.group(1).startswith(stem):
                out.append(f"{i + 1:02d}.{m.group(2)}")
    for m in re.finditer(r"(?<![\d.])(\d{1,2})\s?[./-]\s?(\d{4})(?![\d.])", text):
        if 1 <= int(m.group(1)) <= 12:
            out.append(f"{int(m.group(1)):02d}.{m.group(2)}")
    for m in re.finditer(r"(?<!\d)(\d{4})-(\d{2})(?![\d-])", text):
        if 1 <= int(m.group(2)) <= 12:
            out.append(f"{m.group(2)}.{m.group(1)}")
    return out


def read_month(value):
    if not isinstance(value, str):
        return None
    found = find_months(value)
    if not found:
        days = find_dates(value)
        found = [f"{d[5:7]}.{d[:4]}" for d in days]
    return found[0] if len(set(found)) == 1 else None


def month_name(value):
    """Number of the month named in a text, or None"""
    text = str(value).translate(_TO_CYR).lower()
    for i, stem in enumerate(_MONTH_STEMS):
        if re.search(rf"(?<![а-яіїєґ]){stem}", text):
            return i + 1
    return None
