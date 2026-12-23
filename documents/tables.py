"""Tables as they come out of files: with bars, with one cell per line, or with cells torn from their rows."""
from . import uk
from .noise import tag


def rows_of(lines, with_vat_word, start=1):
    out = []
    for i, (name, unit, q, price, total) in enumerate(lines, start):
        out.append([str(i), name, str(q), unit, tag("x", uk.money(price), "sum"), tag("line", uk.money(total), "sum")])
    head = ["№", "Товари (роботи, послуги)", "Кіл-сть", "Од.",
            "Ціна без ПДВ" if with_vat_word else "Ціна", "Сума без ПДВ" if with_vat_word else "Сума"]
    return head, out


def bars(head, rows):
    return "\n".join(" | ".join(r) for r in [head] + rows)


def one_per_line(head, rows):
    return "\n".join("\n".join(r) for r in [head] + rows)


def torn(head, rows):
    """All names first, then all quantities, then all prices, then all sums: columns read one after another."""
    out = []
    for c in range(len(head)):
        if head[c] == "№":
            continue
        out.append(head[c])
        out += [r[c] for r in rows]
    return "\n".join(out)


def draw(style, head, rows):
    return {"bars": bars, "lines": one_per_line, "torn": torn}[style](head, rows)


def two_columns(left, right, glued):
    """Requisites of two sides: one under the other, or glued line by line as when two columns are read as one."""
    if not glued:
        return "\n".join(left) + "\n\n" + "\n".join(right)
    out = []
    for i in range(max(len(left), len(right))):
        out.append("  ".join(x for x in (left[i] if i < len(left) else "", right[i] if i < len(right) else "") if x))
    return "\n".join(out)
