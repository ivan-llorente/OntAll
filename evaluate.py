"""Runs the cards' own questions and cases against the real model. It calls the API and costs money.
Usage: python evaluate.py [company] [--only questions|cases|conversations] [--limit N] [--parallel N]"""
import argparse
import concurrent.futures
import datetime
import json
import pathlib
import re
import threading
import uuid

from strands import Agent

from assistant.agents import make_model, provider
from assistant.chat import Conversation, start
from assistant.db import Database
from assistant.knowledge import Company
from assistant.loading import clear, companies, read, seed
from assistant.systems import Systems

RUN = pathlib.Path(__file__).with_name("run")

SAME = {"one month": r"\bone month|\bun mese|\b1 mese", "mediator": r"m[eé]diat", "one year": r"\bone year|\bun an\b|\b1 an\b", "Banco de España": r"banco de españa|banc d.espanya|espainiako bank"}


def plain(text):
    """26.375 %, 26,375 % and % 26,375 are the same; so are 1,000, 1.000 and 1 000."""
    text = re.sub(r"(\d)[.,\s\u00a0\u202f'](?=\d{3}(?!\d))", r"\1", text)
    return re.sub(r"(\d),(\d)", r"\1.\2", text).lower()


def says(text, wanted):
    if "|" in wanted:
        return any(says(text, w) for w in wanted.split("|"))
    if wanted in SAME:
        return bool(re.search(SAME[wanted], text, re.I))
    number = re.search(r"\d+(\.\d+)?", plain(wanted))
    if number:
        return bool(re.search(rf"(?<![\d.]){re.escape(number[0])}(?!\d|\.\d)", plain(text)))
    return wanted.lower() in text.lower()


# Dollars per million tokens, looked up on 2026-12-23. Only to give an idea: the provider's bill is what counts.
PRICES = {"claude-sonnet-5-6": {"inputTokens": 2, "cacheWriteInputTokens": 2.5, "cacheReadInputTokens": 0.1, "outputTokens": 10},
          "claude-haiku-5-5": {"inputTokens": 0.1, "cacheWriteInputTokens": 0.125, "cacheReadInputTokens": 0.01, "outputTokens": 0.5}}
USED, LOCK = {"calls": 0}, threading.Lock()


def counted_model():
    """The model, adding up what it uses in USED."""
    model = make_model()
    stream = model.stream

    async def counting(*given, **named):
        async for event in stream(*given, **named):
            if "metadata" in event:
                with LOCK:
                    USED["calls"] += 1
                    for kind, n in event["metadata"].get("usage", {}).items():
                        USED[kind] = USED.get(kind, 0) + n
            yield event

    model.stream = counting
    return model


def language_of(text, known):
    judge = Agent(model=counted_model(), callback_handler=None, system_prompt=f"Name the language of the text. Answer with one code only: {', '.join(known)}.")
    return str(judge(text)).strip().lower()


def question(company, systems, q):
    customer = next(k for k, c in systems.customers().items() if c["market"] == q["market"])
    key = start(systems, customer)
    with Conversation(systems.db, key, counted_model()) as chat:
        r = chat.send(q["asks"])
    trace = r["trace"]
    text, problems = r["reply"], []
    problems += [f"missing {m}" for m in q.get("must", []) if not says(text, m)]
    problems += [f"should not say {m}" for m in q.get("must_not", []) if says(text, m)]
    opened = [e["topic"] for e in trace if e["kind"] == "topic"]
    if q.get("no_answer"):
        if not any(e["kind"] == "handover" and e["reason"] == "no_answer" for e in trace):
            problems.append("does not admit that it does not know")
    elif not q.get("not_offered"):
        topic = article(company, q["card"]).get("topic")
        if topic and topic not in opened:
            problems.append(f"opened {', '.join(opened) or 'nothing'}, not {topic}")
    if q.get("not_offered"):    # figures that other markets' cards give and this one must not
        others = {n for c in article(company, q["card"]).get("by_market", {}).values() for n in re.findall(r"[\d,.]*\d,\d{3}", c.get("answer", ""))}
        problems += [f"gives another market's {n}" for n in others if says(text, n)]
    if r["question"]:
        problems.append("proposes an action")
    return trace, text, problems


def article(company, key):
    row = company.db.one("select body from source_card where release = %s and kind = 'article' and id = %s", company.release, key)
    return row["body"] if row else {}


def case(company, systems, c):
    key = start(systems, c["customer"], verification=c["verification"])
    texts, trace = [], []

    def turn(name, given):      # each turn comes from the database, as in the web page
        with Conversation(systems.db, key, counted_model()) as chat:
            r = getattr(chat, name)(given)
        texts.append(r["reply"])
        trace.extend(r["trace"])
        return r

    r = turn("send", c["says"])
    details = [v for v in c["parameter"].values() if isinstance(v, str) and v not in c["says"]]
    if details and all(e["result"] == "needs_data" for e in trace if e["kind"] == "decision"):   # it may rightly ask for what the message did not say
        r = turn("send", ", ".join(details))
    while r["question"] and r["question"]["kind"] == "confirm" and c["confirmed"]:
        r = turn("answer", True)
    decisions, problems = [e for e in trace if e["kind"] == "decision"], []
    if c["expect"] == "denied" and "to" not in c:
        problems += [f"reaches {d['result']}" for d in decisions if d["result"] in ("allowed", "to_the_app", "to_a_person")]
    elif c["expect"] == "needs_data":     # asking for it without trying the action is just as good
        problems += [f"reaches {d['result']}" for d in decisions if d["result"] != "needs_data"]
    elif not decisions:
        problems.append("does not propose the action")
    else:
        last = decisions[-1]
        for name, wanted in (("action", c["action"]), ("target", c["target"]), ("result", c["expect"]), ("to", c.get("to"))):
            if last[name] != wanted:
                problems.append(f"{name} is {last[name]}, not {wanted}")
        problems += [f"{k} is {last['parameters'].get(k)}, not {v}" for k, v in c["parameter"].items() if isinstance(v, (int, float)) and last["parameters"].get(k) != v]
    return trace, "\n".join(t for t in texts if t), problems


def conversation(company, systems, c):
    key, texts, trace = start(systems, c["customer"]), [], []
    for m in c["messages"]:
        with Conversation(systems.db, key, counted_model()) as chat:
            r = chat.send(m["says"])
            texts += [r["reply"], *r["first"]]
            trace += r["trace"]
            if r["question"]:       # it proposed an action: the rules speak once that is over
                r = chat.answer(False)
                texts.append(r["reply"])
                trace += r["trace"]
    found = [e for e in trace if e["kind"] == "escalation"]
    got = f"{found[-1]['how']} {found[-1]['rule']}" if found else "nothing"
    wanted = f"{c['expect']} {c['rule']}" if "rule" in c else "nothing"
    return trace, "\n".join(t for t in texts if t), [] if got == wanted else [f"{got}, not {wanted}"]


def everything(company):
    """All the tests with a model of a company, in three sets."""
    todo = [("questions", q, question) for q in read(company, "questions")]
    todo += [("cases", c, case) for c in read(company, "cases") if "agent" not in c]
    return todo + [("conversations", c, conversation) for c in read(company, "conversations", []) if not c.get("code_only")]


def asked(item):
    return item.get("asks") or item.get("says") or item["messages"][-1]["says"]


def cost(model, used):
    """About how many dollars, or None if there is no price for the model."""
    return sum(used.get(kind, 0) * price for kind, price in PRICES[model].items()) / 1e6 if model in PRICES else None


class Evaluation:
    """One run. Only one at a time in the same process, because USED is shared."""

    def __init__(self, db, company, only=None, limit=None, again=None, parallel=4):
        self.db, self.company, self.provider, self.parallel = db, Company(db, company), provider(), parallel
        if not self.provider["ready"]:
            raise ValueError(f"{self.provider['key']} is not set")
        self.todo = [t for t in everything(company) if only in (None, t[0]) and (again is None or (t[0], t[1]["language"], asked(t[1])) in again)]
        if limit and limit < len(self.todo):
            self.todo = [self.todo[int((n + 0.5) * len(self.todo) / limit)] for n in range(limit)]
        self.results, self.stopped, self.finished = [], False, False
        self.path = RUN / f"evaluation-{datetime.datetime.now():%Y%m%d-%H%M%S}.json"

    def report(self):
        with LOCK:
            used = dict(USED)
        return {**self.provider, "company": self.company.folder, "release": self.company.release, "good": sum(not r["problems"] for r in self.results),
                "used": used, "cost": cost(self.provider["model"], used), "planned": len(self.todo), "results": list(self.results)}

    def one(self, job):
        if self.stopped:
            return None
        kind, item, check = job
        trace, text, space = [], "", f"evaluation-{uuid.uuid4().hex}"
        try:
            seed(self.db, self.company.folder, space)     # every conversation starts from clean data of its own
            trace, text, problems = check(self.company, Systems(self.db, self.company, space), item)
            if text and (spoken := language_of(text, self.company.languages["languages"])) != item["language"]:
                problems.append(f"answers in {spoken}")
        except Exception as error:
            problems = [f"{type(error).__name__}: {error}"]
        finally:
            clear(self.db, space)
        return {"kind": kind, "language": item["language"], "asked": asked(item), "reply": text, "problems": problems, "trace": trace}

    def run(self, tell=lambda result: None):
        with LOCK:
            USED.clear()
            USED["calls"] = 0
        RUN.mkdir(exist_ok=True)
        try:
            with concurrent.futures.ThreadPoolExecutor(self.parallel) as pool:
                for r in filter(None, pool.map(self.one, self.todo)):
                    self.results.append(r)
                    self.path.write_text(json.dumps(self.report(), ensure_ascii=False, indent=1, default=str), encoding="utf-8")   # each time, so that a run cut short is not lost
                    tell(r)
        finally:
            self.finished = True


def main():
    options = argparse.ArgumentParser()
    options.add_argument("company", nargs="?", default="banco-alisio", choices=companies())
    options.add_argument("--only", choices=["questions", "cases", "conversations"])
    options.add_argument("--limit", type=int, help="only this many, spread over all of them")
    options.add_argument("--parallel", type=int, default=4, help="conversations at once; lower it if the provider complains")
    options = options.parse_args()
    db = Database()
    db.prepare()
    try:
        run = Evaluation(db, options.company, options.only, options.limit, parallel=options.parallel)
    except ValueError as error:
        raise SystemExit(str(error))
    print(f"{run.provider['provider']} {run.provider['model']}: {len(run.todo)} conversations")
    run.run(lambda r: print(f"  {'WRONG' if r['problems'] else 'ok   '} {r['language']} {r['asked']}" + (f"\n        {'; '.join(r['problems'])}\n        It said: {r['reply']}" if r["problems"] else ""), flush=True))
    db.close()
    report = run.report()
    print(f"Used: {report['used']}" + (f", about {report['cost']:.3f} $" if report["cost"] is not None else ""))
    print(f"{report['good']} of {len(run.results)} as expected. Replies and traces: {run.path}")


if __name__ == "__main__":
    main()
