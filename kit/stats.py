"""Intervals and tests used in the reports."""
import math
import random

Z95 = 1.959963984540054


def wilson(hits, total, z=Z95):
    """95 % interval of a share. Returns (low, high) between 0 and 1."""
    if total == 0:
        return (0.0, 1.0)
    p = hits / total
    d = 1 + z * z / total
    middle = p + z * z / (2 * total)
    spread = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return (max(0.0, (middle - spread) / d), min(1.0, (middle + spread) / d))


def drawn_interval(values, groups, draws=2000, seed=7):
    """95 % interval of a share from drawing whole groups (forms, scenarios) again."""
    by = {}
    for v, g in zip(values, groups):
        got = by.setdefault(g, [0, 0])
        got[0] += bool(v)
        got[1] += 1
    units = [by[g] for g in sorted(by)]
    if len(units) < 2:
        return (0.0, 1.0)
    rng = random.Random(seed)
    n = len(units)
    shares = []
    for _ in range(draws):
        hits = total = 0
        for _ in range(n):
            h, t = units[int(rng.random() * n)]
            hits += h
            total += t
        shares.append(hits / total)
    return (percentile(shares, 2.5), percentile(shares, 97.5))


def wide_share(values, groups):
    """A share with the wider of its two intervals: Wilson, or whole groups drawn again."""
    values = [bool(v) for v in values]
    hits, total = sum(values), len(values)
    if not total:
        return None
    a = wilson(hits, total)
    b = drawn_interval(values, groups)
    low, high = max((a, b), key=lambda i: i[1] - i[0])
    return {"hits": hits, "total": total, "share": hits / total, "low": low, "high": high,
            "which": "papers" if (low, high) == a else "groups"}


def wide_text(values, groups):
    s = wide_share(values, groups)
    if s is None:
        return "–"
    return f"{s['hits']}/{s['total']} · {100 * s['share']:.0f} % ({100 * s['low']:.0f}–{100 * s['high']:.0f})"


def exact(hits, total, level=0.95):
    """Exact (Clopper–Pearson) interval of a share, for small counts"""
    def at_least(k, p):
        return sum(math.comb(total, i) * p ** i * (1 - p) ** (total - i) for i in range(k, total + 1))

    def where(test):
        low, high = 0.0, 1.0
        for _ in range(60):
            middle = (low + high) / 2
            low, high = (middle, high) if test(middle) else (low, middle)
        return low

    tail = (1 - level) / 2
    return (0.0 if hits == 0 else where(lambda p: at_least(hits, p) < tail),
            1.0 if hits == total else where(lambda p: 1 - at_least(hits + 1, p) > tail))


def exact_text(hits, total):
    if not total:
        return "–"
    low, high = exact(hits, total)
    return f"{hits}/{total} ({100 * low:.0f}–{100 * high:.0f} %)"


def holm(p_values):
    """Holm's correction. {name: p} → {name: corrected p}"""
    order = sorted(p_values, key=lambda k: p_values[k])
    out = {}
    worst = 0.0
    for i, name in enumerate(order):
        worst = max(worst, min(1.0, (len(order) - i) * p_values[name]))
        out[name] = worst
    return out


def mcnemar_exact(only_a, only_b):
    """Two-sided exact McNemar test on papers that exactly one of the two models got right."""
    n = only_a + only_b
    if n == 0:
        return 1.0
    k = min(only_a, only_b)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def percentile(values, q):
    """Percentile by linear interpolation, q between 0 and 100."""
    if not values:
        return None
    v = sorted(values)
    if len(v) == 1:
        return v[0]
    at = (len(v) - 1) * q / 100
    low = int(math.floor(at))
    high = min(low + 1, len(v) - 1)
    return v[low] + (v[high] - v[low]) * (at - low)


def ratio_interval(prices, rights, groups=None, draws=10000, seed=7):
    """95 % interval of sum(prices) / sum(rights), drawing whole papers (or whole groups) again.

    Draws without a single right paper have no price; their share is returned as well.
    """
    if groups is None:
        units = [[i] for i in range(len(prices))]
    else:
        by = {}
        for i, g in enumerate(groups):
            by.setdefault(g, []).append(i)
        units = [by[g] for g in sorted(by)]
    sums = [(sum(prices[i] for i in u), sum(rights[i] for i in u)) for u in units]
    rng = random.Random(seed)
    n = len(sums)
    got = []
    empty = 0
    for _ in range(draws):
        price = right = 0
        for _ in range(n):
            p, r = sums[rng.randrange(n)]
            price += p
            right += r
        if right:
            got.append(price / right)
        else:
            empty += 1
    if not got:
        return {"low": None, "high": None, "without_price": 1.0}
    return {
        "low": percentile(got, 2.5),
        "high": percentile(got, 97.5),
        "without_price": empty / draws,
    }


def auroc(yes_scores, no_scores):
    """Chance that a random «yes» record gets a higher score than a random «no» record."""
    if not yes_scores or not no_scores:
        return None
    wins = 0.0
    for a in yes_scores:
        for b in no_scores:
            wins += 1.0 if a > b else 0.5 if a == b else 0.0
    return wins / (len(yes_scores) * len(no_scores))
