"""Damage that text picks up on the way from paper to a file. Two kinds, reported apart.

letters: a digit becomes a letter that looks like it, an ordinary word gets a swapped letter, a Latin look-alike, a line
         break or loses a space, a long number gets a stray space. A careful reader can undo all of it.
broken:  two columns are glued line by line, table cells are torn from their rows, and one number that the paper prints
         several times has one wrong digit in one place, so the other places show the truth.

What is not imitated: whole lost lines, stamps over a sum, handwriting, a wrong digit that nothing else in the paper
contradicts.

Papers are written with invisible tags around the values that matter: name, kind and the person or firm behind it.
"""
import re

OPEN, MID, CLOSE = "\ue000", "\ue001", "\ue002"
TAG = re.compile(f"{OPEN}([^{MID}]*){MID}([^{CLOSE}]*){CLOSE}")

LOOKS_LIKE_DIGIT = {"0": "О", "3": "З", "1": "І", "6": "б"}
WRONG_DIGIT = {"0": "8", "1": "7", "3": "8", "5": "6", "6": "8", "7": "1", "8": "6", "9": "0", "2": "7", "4": "1"}
SWAPS = {"и": "н", "н": "и", "п": "л", "л": "п", "ш": "щ", "щ": "ш", "е": "с", "ц": "ч", "г": "т", "в": "а"}
LATIN = {"і": "i", "о": "o", "а": "a", "е": "e", "р": "p", "с": "c", "х": "x", "у": "y"}
STRAY = ["·", "|", "~", "'", "_"]

NUMERIC = ("number", "sum", "date", "code", "iban")
LONG = ("code", "iban")
WHOLE = ("firm", "person", "place")


def tag(name, value, kind="text", owner=""):
    return f"{OPEN}{name}:{kind}:{owner}{MID}{value}{CLOSE}"


def split_tag(match):
    name, kind, owner = match.group(1).split(":")
    return name, kind, owner, match.group(2)


def strip_tags(text):
    return TAG.sub(lambda m: m.group(2), text)


def tagged(text):
    """[(name, kind, owner, value)] in the order of the paper"""
    return [split_tag(m) for m in TAG.finditer(text)]


def _damage_digits(rng, value, hits):
    places = [i for i, c in enumerate(value) if c in LOOKS_LIKE_DIGIT]
    if not places:
        return value, 0
    chosen = rng.sample(places, min(hits, len(places)))
    out = list(value)
    for i in chosen:
        out[i] = LOOKS_LIKE_DIGIT[out[i]]
    return "".join(out), len(chosen)


def _stray_space(rng, value):
    places = [i for i in range(2, len(value) - 1) if value[i - 1].isalnum() and value[i].isalnum()]
    if not places:
        return value
    i = rng.choice(places)
    return value[:i] + " " + value[i:]


WORD = re.compile(r"[А-Яа-яІіЇїЄєҐґ']{5,}")
# words that carry a rule or an answer keep their letters
KEPT = ("без", "аванс", "доплат", "самовив", "банківськ", "календарн", "робоч", "автоматичн", "продовж", "грив", "копій",
        "тисяч", "сот", "десят", "надцят")


def _damage_plain(rng, text, rate):
    def one(match):
        word = match.group(0)
        low = word.lower()
        roll = rng.random()
        if roll < 0.45 * rate:
            places = [i for i in range(1, len(word)) if word[i] in SWAPS]
            if places and not any(k in low for k in KEPT):
                i = rng.choice(places)
                return word[:i] + SWAPS[word[i]] + word[i + 1:]
        elif roll < 0.75 * rate:
            places = [i for i in range(len(word)) if word[i] in LATIN]
            if places:
                i = rng.choice(places)
                return word[:i] + LATIN[word[i]] + word[i + 1:]
        elif roll < rate and len(word) >= 8:
            i = rng.randrange(3, len(word) - 3)
            return word[:i] + "-\n" + word[i:]
        return word

    text = WORD.sub(one, text)
    text = re.sub(r"(?<=[а-яіїєґ]) (?=[а-яіїєґ])", lambda m: "" if rng.random() < 0.12 * rate else m.group(0), text)
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if line.strip() and rng.random() < 0.02:
            lines[i] = rng.choice(STRAY) + " " + line
    return "\n".join(lines)


def letters(rng, text, wanted, rate=0.10):
    """Damage of the first kind. At least two different key values that hold digits are always hit."""
    spots = {}
    for m in TAG.finditer(text):
        name, kind, _, value = split_tag(m)
        if kind in NUMERIC and name in wanted and re.search("[0136]", value):
            spots.setdefault(name, []).append(m.start())
    names = sorted(spots)
    rng.shuffle(names)
    # every print of the two chosen values is hit, so the clean value stands nowhere
    sure = {at for name in names[:2] for at in spots[name]}
    hit = set()
    out = []
    last = 0
    for m in TAG.finditer(text):
        out.append(_damage_plain(rng, text[last:m.start()], rate))
        name, kind, _, value = split_tag(m)
        if kind in NUMERIC:
            changed = 0
            if m.start() in sure or rng.random() < 0.2:
                value, changed = _damage_digits(rng, value, rng.choice([1, 2]) if kind in LONG else 1)
            if kind in LONG and rng.random() < 0.3:
                value = _stray_space(rng, value)
            if changed:
                hit.add(name)
        elif kind in WHOLE and " " in value and rng.random() < 0.15:
            i = rng.choice([i for i, c in enumerate(value) if c == " "])
            value = value[:i] + "\n" + value[i + 1:]
        out.append(f"{OPEN}{m.group(1)}{MID}{value}{CLOSE}")
        last = m.end()
    out.append(_damage_plain(rng, text[last:], rate))
    return "".join(out), sorted(hit & set(wanted))


def misprint(rng, text, name):
    """One wrong digit in one of several prints of the same value. Returns the text and the wrong print."""
    spots = [m for m in TAG.finditer(text) if split_tag(m)[0] == name and split_tag(m)[1] in NUMERIC]
    if len(spots) < 2:
        raise ValueError(f"{name} is printed {len(spots)} times")
    m = spots[-1] if len(spots) == 2 else rng.choice(spots[1:])
    value = m.group(2)
    first = 4 if value.startswith("UA") else 0
    places = [i for i, c in enumerate(value) if i >= first and c in WRONG_DIGIT]
    # never the first digit of a sum or the kopiyky: those would be seen at once
    if "," in value:
        places = [i for i in places if 0 < i < value.index(",")] or places
    i = rng.choice(places)
    wrong = value[:i] + WRONG_DIGIT[value[i]] + value[i + 1:]
    return text[:m.start()] + f"{OPEN}{m.group(1)}{MID}{wrong}{CLOSE}" + text[m.end():], wrong
