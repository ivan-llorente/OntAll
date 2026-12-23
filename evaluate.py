"""Runs the cards' own questions and cases against the real model. It calls the API and costs money.
Usage: python evaluate.py [company] [--only questions|cases|conversations] [--limit N] [--parallel N] [--note "what you are trying"]
       python evaluate.py --model claude-haiku-5-5   with another model, to compare it
       python evaluate.py --release 7                on a release that customers do not have yet (python load.py --draft)
       python evaluate.py --history                  what has been run, without running anything
       python evaluate.py --import FOLDER            brings in the files that earlier versions left in another folder
Everything is saved in the database. See experiments.py."""
import argparse
import concurrent.futures
import pathlib
import re
import threading
import time
import uuid

from strands import Agent

import experiments
from assistant.agents import make_model, provider
from assistant.chat import Conversation, start
from assistant.db import Database
from assistant.knowledge import Company
from assistant.loading import clear, companies, read, seed
from assistant.systems import Systems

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
# These are also the models that the page offers. Any other can be used with --model or MODEL_ID, without its cost.
KINDS = ("inputTokens", "cacheWriteInputTokens", "cacheReadInputTokens", "outputTokens")
PRICES = {model: dict(zip(KINDS, prices)) for model, prices in {
    "claude-fable-5-2": (8, 10, 0.2, 40), "claude-opus-5-6": (4, 5, 0.2, 20), "claude-sonnet-5-6": (2, 2.5, 0.1, 10), "claude-haiku-5-5": (0.1, 0.125, 0.01, 0.5),
    "gpt-6.3-astra": (8, 10, 0.4, 40), "gpt-6.2-sol": (2, 2.5, 0.1, 10), "gpt-6.1-terra": (0.5, 0.625, 0.025, 2.5), "gpt-6-luna": (0.05, 0.0625, 0.005, 0.25)}.items()}


class Counted:
    """Makes the model each time it is called, and adds up what all of them use."""

    def __init__(self, provider):
        self.provider, self.used, self.lock = provider, {"calls": 0}, threading.Lock()

    def __call__(self):
        model = make_model(self.provider["model"])
        stream = model.stream

        async def counting(*given, **named):
            async for event in stream(*given, **named):
                if "metadata" in event:
                    self.add(event["metadata"].get("usage", {}))
                yield event

        model.stream = counting
        return model

    def add(self, usage):
        if self.provider["provider"] == "openai":     # it counts the cached ones inside the input, and Anthropic apart: here, always apart
            usage = {**usage, "inputTokens": usage.get("inputTokens", 0) - usage.get("cacheReadInputTokens", 0) - usage.get("cacheWriteInputTokens", 0)}
        with self.lock:
            self.used["calls"] += 1
            for kind, n in usage.items():
                self.used[kind] = self.used.get(kind, 0) + n

    def total(self):
        with self.lock:
            return dict(self.used)


def language_of(text, known, model):
    judge = Agent(model=model(), callback_handler=None, system_prompt=f"Name the language of the text. Answer with one code only: {', '.join(known)}.")
    return str(judge(text)).strip().lower()


def question(company, systems, q, model):
    customer = next(k for k, c in systems.customers().items() if c["market"] == q["market"])
    key = start(systems, customer)
    with Conversation(systems.db, key, model()) as chat:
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


def case(company, systems, c, model):
    key = start(systems, c["customer"], verification=c["verification"])
    texts, trace = [], []

    def turn(name, given):      # each turn comes from the database, as in the web page
        with Conversation(systems.db, key, model()) as chat:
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


def conversation(company, systems, c, model):
    key, texts, trace = start(systems, c["customer"]), [], []
    for m in c["messages"]:
        with Conversation(systems.db, key, model()) as chat:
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


def about(item):
    return item.get("customer") or item["market"]


def cost(model, used):
    """About how many dollars, or None if there is no price for the model."""
    return sum(used.get(kind, 0) * price for kind, price in PRICES[model].items()) / 1e6 if model in PRICES else None


def choices(runs=()):
    """The models to choose from, first the one that the chat uses. `each` is about what a conversation costs, going by the history:
    by the last run with that model or, if there is none (`guess`), by what another one read and wrote."""
    priced, found = [r for r in runs if r["cost"] and r["done"]], []
    for model in dict.fromkeys([provider()["model"], *PRICES]):
        own = next((r for r in priced if r["model"] == model), None)
        run = own or next(iter(priced), None)
        total = own["cost"] if own else cost(model, run["used"]) if run else None
        found.append({**(provider(model) if model in PRICES else provider()), "each": total / run["done"] if total else None, "guess": not own})
    return found


class Evaluation:
    """One run."""

    def __init__(self, db, company, only=None, limit=None, again=None, parallel=4, note="", release=None, model=None):
        """again: the id of an earlier experiment, to repeat only what failed in it. release: the cards to test, published or not.
        model: the one to test. Without it, the one that the chat uses."""
        self.db, self.company, self.provider, self.parallel = db, Company(db, company, release_of(db, company, release)), provider(model), parallel
        if not self.provider["ready"]:
            raise ValueError(f"{self.provider['key']} is not set")
        # The language of the replies is always judged by the model of the chat, so that all the tested ones are measured alike
        self.model, self.judge = Counted(self.provider), Counted(provider() if provider()["ready"] else self.provider)
        failed = {(r["kind"], r["language"], r["asked"], r["about"]) for r in experiments.report(db, again)["results"] if r["problems"]} if again else None
        self.todo = [t for t in everything(company) if only in (None, t[0]) and (failed is None or not failed.isdisjoint((t[0], t[1]["language"], asked(t[1]), who) for who in (about(t[1]), None)))]
        if limit and limit < len(self.todo):
            self.todo = [self.todo[int((n + 0.5) * len(self.todo) / limit)] for n in range(limit)]
        self.stopped, self.finished = False, False
        chosen = {k: v for k, v in (("only", only), ("limit", limit), ("again", again)) if v}
        self.id = experiments.begin(db, company, self.provider["provider"], self.provider["model"], self.company.release, len(self.todo), chosen, note)

    def one(self, job):
        if self.stopped:
            return None
        kind, item, check = job
        trace, text, space, seconds = [], "", f"evaluation-{uuid.uuid4().hex}", None
        try:
            seed(self.db, self.company.folder, space)     # every conversation starts from clean data of its own
            systems, began = Systems(self.db, self.company, space), time.monotonic()
            trace, text, problems = check(self.company, systems, item, self.model)
            seconds = time.monotonic() - began
            if text and (spoken := language_of(text, self.company.languages["languages"], self.judge)) != item["language"]:
                problems.append(f"answers in {spoken}")
        except Exception as error:
            problems = [f"{type(error).__name__}: {error}"]
        finally:
            clear(self.db, space)
        return {"kind": kind, "language": item["language"], "about": about(item), "asked": asked(item), "reply": text, "problems": problems, "trace": trace, "seconds": seconds}

    def used(self):
        """What the tested model used and, apart, what judging the languages did, so that it does not blur the comparison."""
        judge = self.judge.total()
        return {**self.model.total(), "judge": {"model": self.judge.provider["model"], **judge, "cost": cost(self.judge.provider["model"], judge)}}

    def run(self, tell=lambda result: None):
        try:
            with concurrent.futures.ThreadPoolExecutor(self.parallel) as pool:
                for n, r in enumerate(filter(None, pool.map(self.one, self.todo))):
                    used = self.used()
                    tested = cost(self.provider["model"], used)
                    experiments.add(self.db, self.id, n, r, used, None if tested is None else tested + (used["judge"]["cost"] or 0))
                    tell(r)
            experiments.finish(self.db, self.id)
        finally:
            self.finished = True


def release_of(db, company, release):
    """The release that was asked for, if it is this company's. Without one, None: the published one."""
    if release is not None and not db.one("select 1 from release where company = %s and id = %s", company, release):
        raise ValueError(f"{company} has no release {release}")
    return release


def bring_in(db, folder=None):
    entered, unreadable = experiments.bring_in(db, cost, folder)
    if entered:
        print(f"{entered} earlier run{'s' if entered > 1 else ''} copied from {folder or experiments.OLD} to the database. The files are still there.")
    for problem in unreadable:
        print(f"Not copied, {problem}")


def show_history(db, company):
    for e in reversed(experiments.history(db, company)):
        print(f"{e['id']:4} {e['started'].astimezone():%Y-%m-%d %H:%M} {e['good']:3} of {e['done']:3}  {e['model']}, cards {e['release'] or '?'}{' (not published)' if e['unpublished'] else ''}, program {e['code'] or '?'}"
              + (f", about {e['cost']:.3f} $" if e["cost"] is not None else "") + (f", {e['seconds']:.0f} s each" if e["seconds"] is not None else "") + (f"  {e['note']}" if e["note"] else ""))


def main():
    options = argparse.ArgumentParser()
    options.add_argument("company", nargs="?", default="banco-alisio", choices=companies())
    options.add_argument("--only", choices=["questions", "cases", "conversations"])
    options.add_argument("--limit", type=int, help="only this many, spread over all of them")
    options.add_argument("--parallel", type=int, default=4, help="conversations at once; lower it if the provider complains")
    options.add_argument("--note", default="", help="what you are trying, to recognise it later")
    options.add_argument("--release", type=int, help="the cards to test. Without it, the published ones")
    options.add_argument("--model", help="the model to test, such as claude-haiku-5-5 or gpt-6.2-sol. Without it, the one that the chat uses")
    options.add_argument("--history", action="store_true")
    options.add_argument("--import", dest="folder", type=pathlib.Path)
    options = options.parse_args()
    if options.folder and not options.folder.is_dir():
        raise SystemExit(f"There is no folder {options.folder}")
    db = Database()
    db.prepare()
    bring_in(db, options.folder)
    if options.history or options.folder:
        show_history(db, options.company)
        return db.close()
    try:
        run = Evaluation(db, options.company, options.only, options.limit, parallel=options.parallel, note=options.note, release=options.release, model=options.model)
    except ValueError as error:
        raise SystemExit(str(error))
    print(f"{run.provider['provider']} {run.provider['model']}: {len(run.todo)} conversations with release {run.company.release}")
    run.run(lambda r: print(f"  {'WRONG' if r['problems'] else 'ok   '} {r['language']} {r['asked']}" + (f"\n        {'; '.join(r['problems'])}\n        It said: {r['reply']}" if r["problems"] else ""), flush=True))
    report = experiments.report(db, run.id)
    db.close()
    print(f"Used: {report['used']}" + (f", about {report['cost']:.3f} $" if report["cost"] is not None else ""))
    print(f"{report['good']} of {report['done']} as expected. Saved as experiment {run.id}: read the replies in the Experiments page")


if __name__ == "__main__":
    main()
