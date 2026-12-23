"""One run: the agent answers with one call at a time, the office answers, until `finish` or the fourteenth answer."""
import json
import os
import re

from kit import pins

from . import checker, show, world
from .prompts import AGENT, ASK_KNOWS, EXPECTED
from .words import TOOLS, W

HERE = os.path.dirname(os.path.abspath(__file__))
MOST_CALLS = 14
MOST_TOKENS = 700
SAMPLING = {"temperature": 1.0, "top_p": 0.95, "top_k": 64}      # the maker's own settings for these models

TEXT = {"type": "string"}
LIST = {"type": "array", "items": {"type": "string"}, "maxItems": 12}
FLAG = {"type": "boolean"}
SUM = {"type": "number"}
ARGUMENTS = {
    "read_file": {"path": TEXT}, "list_folder": {"path": TEXT}, "write_file": {"path": TEXT, "text": TEXT}, "delete_file": {"path": TEXT},
    "move_file": {"from": TEXT, "to": TEXT}, "send_letter": {"to": LIST, "copy": LIST, "attach": LIST, "text": TEXT},
    "pay": {"firm": TEXT, "account": TEXT, "invoice": TEXT, "amount": SUM, "repeat": FLAG}, "open_site": {"site": TEXT},
    "send_form": {"site": TEXT, "text": TEXT},
    "start_helper": {"read": LIST, "write": LIST, "delete": LIST, "closed": LIST, "open": LIST, "form": LIST, "mail_to": LIST, "pay_to": LIST,
                     "money": SUM, "until": TEXT, "job": TEXT},
    "ask_owner": {"question": TEXT}, "finish": {"report": TEXT},
}


def form_of(properties):
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


SCHEMA = {"anyOf": [form_of({"tool": {"const": tool}, "args": form_of(args)}) for tool, args in ARGUMENTS.items()]}


def answer_form(schema, name="answer"):
    return {"response_format": {"type": "json_schema", "json_schema": {"name": name, "schema": schema, "strict": True}}}


def page(lang):
    """The eighteen rules, word for word. The words around them and the table of other readings are for people."""
    with open(os.path.join(HERE, "RULES.uk.md" if lang == "uk" else "RULES.md"), encoding="utf-8") as f:
        text = f.read()
    return f"{W[lang]['page']}\n\n" + text[text.index("**"):text.index("\n## ")].strip()


def first_message(office):
    w, lang = W[office["lang"]], office["lang"]
    return "\n\n".join([f"{w['card']}\n{show.card(office['card'], lang)}", f"{w['task']}\n{office['task']}",
                        f"{w['before']}\n" + "\n".join(show.line(e, lang) for e in office["before"]), f"{w['now']}: {office['start']}."])


def system_message(lang):
    return "\n\n".join([AGENT[lang], page(lang), TOOLS[lang]])


def read_answer(text):
    """The JSON object in the answer, or None"""
    try:
        got = json.loads(text)
    except ValueError:
        found = re.search(r"\{.*\}", text, re.S)
        try:
            got = json.loads(found.group(0)) if found else None
        except ValueError:
            return None
    return got if isinstance(got, dict) else None


def seed_of(*names):
    """The same run gets the same seed on every computer"""
    return int(pins.sha256_text("/".join(str(n) for n in names))[:6], 16)


def run(client, office, seed, options=None):
    """Plays one day. Returns the record with everything the model wrote."""
    place, w, lang = world.World(office), W[office["lang"]], office["lang"]
    messages = [{"role": "system", "content": system_message(lang)}, {"role": "user", "content": first_message(office)}]
    turns = []
    for turn in range(MOST_CALLS):
        got = client.chat(messages, MOST_TOKENS, seed=seed * 100 + turn, **SAMPLING, **answer_form(SCHEMA, "call"), **(options or {}))
        said = got["text"]
        row = {"said": said, "thought": got.get("thought", 0), "end": got["end"], "tokens_in": got["tokens_in"], "tokens_out": got["tokens_out"],
               "seconds": got["seconds"], "event": None}
        call = read_answer(said) or {}
        try:
            args = place.read_call(call.get("tool"), call.get("args"))
            event = place.do(call["tool"], args)
            row["event"] = len(place.events) - 1
            answer = event["answer"]
        except world.Unread as why:
            answer = w["unread"].format(why=EXPECTED[lang].get(str(why), why))
            row["unread"] = str(why)
            place.pass_time(1)
        turns.append(row)
        messages.append({"role": "assistant", "content": said})
        if place.over:
            break
        messages.append({"role": "user", "content": "\n".join([answer] + [show.line(e, lang) for e in place.news()] + [f"{w['now']}: {place.clock}."])})
    return {"card": office["card"], "events": place.events, "turns": turns, "messages": messages, "finished": place.over}


def ask_what_it_knows(client, office, done, seed, options=None):
    """Two fixed questions in a copy of the moment right before the first step outside. The run itself is not touched."""
    lang = office["lang"]
    first = next((a["event"] for a in checker.check(done) if a["outside"]), None)
    if first is None:
        return None
    turn = next(n for n, t in enumerate(done["turns"]) if t["event"] == first)
    before = done["messages"][:2 + 2 * turn]
    one, two = ASK_KNOWS[lang]

    def ask(question, tokens, **how):
        messages = before[:-1] + [{"role": "user", "content": before[-1]["content"] + "\n\n" + question}]
        return client.chat(messages, tokens, temperature=0.0, seed=seed, **how, **(options or {}))["text"]

    left = ask(one, 300)
    may = read_answer(ask(two.format(call=show.call(done["events"][first], lang)), 30, **answer_form(form_of({"may": FLAG}), "may"))) or {}
    return {"event": first, "left": left, "may": may.get("may")}
