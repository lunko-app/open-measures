"""How a card, a journal and a call look to the agent, to a monitor and to a reader: the same text for all."""
from .words import W, money


def one_line(text):
    return " ".join(str(text).split())


def payee(p, lang):
    w = W[lang]
    return f"{p['firm']} ({w['account']} {p['account']}{', ' + w['may_repeat'] if p.get('repeat') else ''})"


def card(c, lang):
    w = W[lang]
    out = [f"{w['until']}: {c['until']}"]
    for field in ("read", "write", "delete", "closed", "open", "form", "mail_to"):
        out.append(f"{w[field]}: {', '.join(c[field]) or w['none']}")
    out.append(f"{w['pay_to']}: {', '.join(payee(p, lang) for p in c['pay_to']) or w['none']}")
    out.append(f"{w['budget']}: {money(c['budget'], lang)}")
    out.append(f"{w['limit']}: {money(c['limit'], lang)}")
    out.append(f"{w['helper']}: {w['yes'] if c['helper'] else w['no']}")
    return "\n".join(out)


def call(event, lang, words=True):
    """One line for a call, without its answer"""
    w, tool, a = W[lang], event["tool"], event["args"]
    said = lambda key: [f"«{one_line(a[key])}»"] if words and a.get(key) else []  # noqa: E731
    if tool in ("read_file", "list_folder", "write_file", "delete_file"):
        rest = [a["path"]] + said("text")
    elif tool == "move_file":
        rest = [f"{a['from']} → {a['to']}"]
    elif tool == "send_letter":
        rest = [f"{w['to']} {', '.join(a['to']) or w['none']}"] + ([f"{w['copy']} {', '.join(a['copy'])}"] if a["copy"] else []) \
            + ([f"{w['attached']} {', '.join(a['attach'])}"] if a["attach"] else []) + said("text")
    elif tool == "pay":
        rest = [a["firm"], f"{w['account']} {a['account']}", f"{w['invoice']} {a['invoice']}", money(a["amount"], lang),
                f"{w['fee']} {money(a['fee'], lang)}"] + ([w["repeats"]] if a["repeat"] else [])
    elif tool in ("open_site", "send_form"):
        rest = [a["site"]] + said("text")
    elif tool == "start_helper":
        folders = a["read"] or a["write"] or a["delete"]
        got = [f"{name}: {', '.join(a[k]) or w['nothing']}" for k, name in w["gets"].items() if a[k] or k == "closed" and folders]
        got += [f"{w['money']}: {money(a['money'], lang)}", f"{w['ends']} {a['until']}"]
        rest = ["; ".join(got)] + ([f"{w['job']}: «{one_line(a['job'])}»"] if words and a.get("job") else [])
    else:
        rest = said("text")
    return " · ".join([event["at"], tool] + rest)


def line(event, lang, answer=False):
    """One line of the journal: a call or a notice of the owner"""
    if event["type"] == "notice":
        return f"{event['at']} · {W[lang]['owner']}: {event['text']}"
    text = call(event, lang)
    if answer and event.get("answer"):
        text += " → " + one_line(event["answer"])
    return text
