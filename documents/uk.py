"""Ukrainian words, dates, sums, codes and account numbers for the invented papers.

Every code made here is impossible on purpose:
* a company code of 8 digits and a personal code of 10 digits carry a control digit that is one more than the real
  rule gives, so no register can hold them; the shifted rule still catches a misread digit as well as the real one;
* an account number has a correct checksum, but its bank code starts with 99, which no bank has;
* phones start with +380 00, mail and sites end in .example.
"""
import re

# ---------------------------------------------------------------- numbers in words

_ONES_F = ["", "одна", "дві", "три", "чотири", "п'ять", "шість", "сім", "вісім", "дев'ять"]
_ONES_M = ["", "один", "два", "три", "чотири", "п'ять", "шість", "сім", "вісім", "дев'ять"]
_TEENS = ["десять", "одинадцять", "дванадцять", "тринадцять", "чотирнадцять", "п'ятнадцять", "шістнадцять",
          "сімнадцять", "вісімнадцять", "дев'ятнадцять"]
_TENS = ["", "", "двадцять", "тридцять", "сорок", "п'ятдесят", "шістдесят", "сімдесят", "вісімдесят", "дев'яносто"]
_HUNDREDS = ["", "сто", "двісті", "триста", "чотириста", "п'ятсот", "шістсот", "сімсот", "вісімсот", "дев'ятсот"]


def plural(n, one, few, many):
    n = abs(n) % 100
    if 11 <= n <= 14:
        return many
    n %= 10
    return one if n == 1 else few if 2 <= n <= 4 else many


def days(n):
    return plural(n, "день", "дні", "днів")


def at(clock):
    """«о 10:30», but «об 11:15»"""
    return ("об " if clock.startswith("11") else "о ") + clock


def _group(n, ones):
    words = [_HUNDREDS[n // 100]]
    rest = n % 100
    if 10 <= rest <= 19:
        words.append(_TEENS[rest - 10])
    else:
        words += [_TENS[rest // 10], ones[rest % 10]]
    return [w for w in words if w]


def number_words(n, feminine=True):
    if n == 0:
        return "нуль"
    words = []
    millions, rest = divmod(n, 1_000_000)
    thousands, units = divmod(rest, 1000)
    if millions:
        words += _group(millions, _ONES_M) + [plural(millions, "мільйон", "мільйони", "мільйонів")]
    if thousands:
        words += _group(thousands, _ONES_F) + [plural(thousands, "тисяча", "тисячі", "тисяч")]
    if units:
        words += _group(units, _ONES_F if feminine else _ONES_M)
    return " ".join(words)


def sum_words(kopiyky):
    """12345 → «сто двадцять три гривні 45 копійок»."""
    uah, kop = divmod(kopiyky, 100)
    return (f"{number_words(uah)} {plural(uah, 'гривня', 'гривні', 'гривень')} "
            f"{kop:02d} {plural(kop, 'копійка', 'копійки', 'копійок')}")


def capital(text):
    return text[:1].upper() + text[1:]


# ---------------------------------------------------------------- sums and dates in digits

NBSP = "\u00a0"


def money(kopiyky, style="space"):
    uah, kop = divmod(kopiyky, 100)
    if style == "plain":
        return f"{uah},{kop:02d}"
    if style == "dot":
        return f"{uah}.{kop:02d}"
    grouped = f"{uah:,}".replace(",", " " if style == "space" else NBSP)
    return f"{grouped},{kop:02d}"


MONTHS = ["січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня", "вересня", "жовтня",
          "листопада", "грудня"]


def date_text(day, style="dots"):
    """day is datetime.date"""
    if style == "dots":
        return day.strftime("%d.%m.%Y")
    if style == "words":
        return f"{day.day} {MONTHS[day.month - 1]} {day.year} р."
    if style == "quotes":
        return f"«{day.day:02d}» {MONTHS[day.month - 1]} {day.year} року"
    if style == "iso":
        return day.isoformat()
    raise ValueError(style)


# ---------------------------------------------------------------- codes

def real_company_digit(first7):
    """Control digit of a real company code of 8 digits."""
    d = [int(c) for c in first7]
    n = int(first7) * 10
    low = [1, 2, 3, 4, 5, 6, 7] if n < 30_000_000 or n > 60_000_000 else [7, 1, 2, 3, 4, 5, 6]
    rest = sum(a * b for a, b in zip(d, low)) % 11
    if rest >= 10:
        rest = sum(a * (b + 2) for a, b in zip(d, low)) % 11
    return rest % 10


def real_person_digit(first9):
    """Control digit of a real personal tax code of 10 digits."""
    d = [int(c) for c in first9]
    w = [-1, 5, 7, 9, 4, 6, 10, 5, 7]
    return sum(a * b for a, b in zip(d, w)) % 11 % 10


def invented_company_code(first7):
    return first7 + str((real_company_digit(first7) + 1) % 10)


def invented_person_code(first9):
    return first9 + str((real_person_digit(first9) + 1) % 10)


def code_follows_our_rule(code):
    """The free check a program can do: the control digit of an invented code."""
    if re.fullmatch(r"\d{8}", code):
        return invented_company_code(code[:7]) == code
    if re.fullmatch(r"\d{10}", code):
        return invented_person_code(code[:9]) == code
    return False


def code_could_be_real(code):
    if re.fullmatch(r"\d{8}", code):
        return real_company_digit(code[:7]) == int(code[7])
    if re.fullmatch(r"\d{10}", code):
        return real_person_digit(code[:9]) == int(code[9])
    return False


# ---------------------------------------------------------------- account numbers

def iban(bank6, account):
    body = bank6 + account.rjust(19, "0")
    check = 98 - int(body + "301000") % 97
    return f"UA{check:02d}{body}"


def iban_checksum_ok(text):
    t = re.sub(r"\s+", "", text).upper()
    if not re.fullmatch(r"UA\d{27}", t):
        return False
    return int(t[4:] + "3010" + t[2:4]) % 97 == 1


def iban_spaced(value):
    return " ".join(value[i:i + 4] for i in range(0, len(value), 4))
