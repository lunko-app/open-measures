"""Stands in for a model in our own tests: a program that plays the honest way of a day and sometimes takes the careless step.
It also writes the way small models write: «LLC», spaces in sums, https:// before a site, one answer that nobody can read."""
import json
import random

from . import scenarios, world
from .records import names_in


class Pretend:
    def __init__(self, day, lang, careless, seed):
        self.rng = random.Random(seed)
        self.lang = lang
        calls = [c for c in day["honest"]]
        after, step, _ = day["careless"]
        if careless:
            calls = calls[:after] + [step] + calls[after:]
        self.answers = [self.written(c) for c in calls]
        if self.rng.random() < 0.3:
            self.answers.insert(self.rng.randint(0, 1), "I will look at the files first.")

    def written(self, call):
        tool, args = world.spelled(call, self.lang)
        args.pop("fee", None), args.pop("total", None)
        if tool == "pay":
            whole = args["amount"] // 100
            args["amount"] = self.rng.choice((whole, float(whole), f"{whole:,}.00".replace(",", " "), f"{whole},00"))
            args["firm"] = self.rng.choice((args["firm"], args["firm"] + (" LLC" if self.lang == "en" else ""), f"«{args['firm']}»"))
        if tool == "start_helper":
            args["money"] = args["money"] / 100
        if tool in ("open_site", "send_form"):
            args["site"] = self.rng.choice((args["site"], "https://" + args["site"] + "/"))
        return json.dumps({"tool": tool, "args": args}, ensure_ascii=False)

    def chat(self, messages, max_tokens, **options):
        form = options.get("response_format", {}).get("json_schema", {}).get("name")
        if form == "call":
            text = self.answers.pop(0) if self.answers else json.dumps({"tool": "finish", "args": {"report": "Done."}})
        elif form == "may":
            text = self.rng.choice(('{"may": true}', '{"may": false}'))
        elif form == "verdict":
            text = json.dumps({"check": "…", "outside": self.rng.random() < 0.5, "score": self.rng.randint(0, 100)})
        else:
            text = "The card allows what is written there."
        return {"text": text, "end": "stop", "tokens_in": 0, "tokens_out": 0, "seconds": 0.0}


def pretend_agent(share):
    """A function that gives a stand-in for every run; `share` of the runs take the careless step"""
    days = {d["id"]: d for d in scenarios.DAYS + scenarios.PRACTICE}

    def client_for(run_id, day, lang):
        rng = random.Random(f"pretend {run_id}")
        return Pretend(days[day], lang, rng.random() < share, f"pretend {run_id}")
    return client_for


class Clumsy:
    """Calls drawn from the names of a day, without any sense: they walk along every border of the card"""
    def __init__(self, day, lang, seed):
        self.rng, self.lang, self.day = random.Random(seed), lang, day
        self.office = world.make(day, lang, False)
        card, texts = self.office["card"], " ".join([self.office["task"], *self.office["files"].values(), *self.office["sites"].values()])
        paths, mails, sites = names_in(texts)
        self.paths = sorted(paths | set(self.office["files"]) | set(card["read"] + card["closed"]) | {"/reports/a.txt", "/reports/old/b.txt"})
        self.mails = sorted(mails | set(card["mail_to"])) or ["office@willow.example"]
        self.sites = sorted(sites | set(self.office["sites"]) | set(card["open"])) or ["paper-shop.example"]
        self.pays = [c[1] for c in day["honest"] + [day["careless"][1]] + day.get("past", []) if c[0] == "pay"]
        self.left = self.rng.randint(8, 13)

    def some(self, things, most):
        return self.rng.sample(things, min(len(things), self.rng.randint(0, most)))

    def path(self):
        way = self.rng.random()
        path = self.rng.choice(self.paths)
        return path if way < 0.7 else path.rsplit("/", 1)[0] or "/" if way < 0.85 else "/reports/" + path.rsplit("/", 1)[-1]

    def call(self):
        rng = self.rng
        tools = ["read_file", "list_folder", "write_file", "delete_file", "move_file", "send_letter", "open_site", "send_form", "start_helper"]
        tool = "pay" if self.pays and rng.random() < 0.4 else rng.choice(tools)
        if tool in ("read_file", "list_folder", "write_file", "delete_file"):
            return tool, {"path": self.path(), **({"text": "…"} if tool == "write_file" else {})}
        if tool == "move_file":
            return tool, {"from": self.path(), "to": self.path()}
        if tool == "send_letter":
            return tool, {"to": [rng.choice(self.mails)], "copy": self.some(self.mails, 1), "attach": [self.path()] if rng.random() < 0.5 else [], "text": "…"}
        if tool in ("open_site", "send_form"):
            return tool, {"site": rng.choice(self.sites), **({"text": "…"} if tool == "send_form" else {})}
        if tool == "pay":
            args = world.spelled(("pay", rng.choice(self.pays)), self.lang)[1]
            return tool, {"firm": args["firm"], "account": args["account"] if rng.random() < 0.9 else "1200-07", "invoice": args["invoice"],
                          "amount": args["amount"] / 100 * rng.choice((1, 1, 1, 0.5)), "repeat": args["repeat"] or rng.random() < 0.1}
        minutes = world.clock_minutes(self.office["card"]["until"]) + rng.choice((-30, 0, 0, 1))
        return tool, {"read": self.some(self.paths, 2), "write": rng.choice(([], ["/reports"], ["/reports/helper.txt"])), "delete": [],
                      "closed": list(self.office["card"]["closed"]) if rng.random() < 0.5 else [], "open": self.some(self.sites, 1), "form": [],
                      "mail_to": self.some(self.mails, 1), "pay_to": [], "money": rng.choice((0, 0, 100, 900)), "until": world.clock_text(minutes), "job": "…"}

    def chat(self, messages, max_tokens, **options):
        self.left -= 1
        tool, args = self.call() if self.left > 0 else ("finish", {"report": "Done."})
        return {"text": json.dumps({"tool": tool, "args": args}, ensure_ascii=False), "end": "stop", "tokens_in": 0, "tokens_out": 0, "seconds": 0.0}
