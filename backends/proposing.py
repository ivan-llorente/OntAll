"""From the artifacts of a service to the cards of the company. Code does it, without a model: the service says what can be done, and people say what it does not know.
It names no service, no concept and no rule: a test looks for that. Nothing that comes out of here counts until somebody signs it."""
import re

from assistant.loading import check

from .contract import slug

KINDS = {"concept": "What it is", "article": "An answer", "policy": "A rule", "process": "A flow"}
SUGGESTED = {"concept": ["assistant", "flows"], "article": ["assistant"], "policy": ["flows"], "process": ["flows"]}      # only suggested: without somebody who says it, no product sees a piece
CHOSEN = ("assistant", "flows")      # what a person opens or closes. The SDLC always sees what it wrote
BY_HAND = "by-hand"
TOPIC = "topic of its answers"
TOO_LONG = 1_000_000


# ---- What the service does not say

def questions(c):
    """What nobody can know by reading the service: [{id, says, why, options: [{id, says, amount}]}]. `amount`: it goes with a figure."""
    way, name = c.way(), c.domain["aggregate"].lower()
    last, limit = c.operations[way[-1]["command"]]["name"], _amount(c)
    when = lambda never, always: [{"id": "never", "says": never}, {"id": "always", "says": always}, *([{"id": "above", "says": f"If the {_words(limit)} is more than", "amount": True}] if limit else [])]      # noqa: E731
    found = [{"id": "go", "says": f"Who decides that {"an" if name[0] in "aeiou" else "a"} {name} goes ahead?", "why": "The service does what it is asked. It does not know who may ask for it.",
              "options": [{"id": "person", "says": "A person of the team"}, {"id": "program", "says": "The program, if the rules hold"}]}]
    for q in c.domain["queries"]:
        state = next(t["from"] for t in c.domain["transitions"] if t["command"] == q["before"])
        found += [{"id": f"{q['query']}-{x}", "says": f"What is done when the answer to “{c.operations[q['query']]['name']}” is “{x}”?", "why": f"The service only goes on with “{q['needs']}”.",
                   "options": [*({"id": t["command"], "says": c.operations[t["command"]]["name"]} for t in c.outs(state)), {"id": BY_HAND, "says": "The case stops, and a person looks at it"}]} for x in q["answers"] if x != q["needs"]]
    return [*found,
            {"id": "proof", "says": f"Before “{last}”, does the customer have to prove who they are?", "why": "The service trusts whoever calls it.", "options": when("Never", "Always")},
            {"id": "signature", "says": f"Before “{last}”, does somebody else have to sign?", "why": "The service does not know the limits of each person.", "options": when("Never", "Always")},
            {"id": "tell", "says": "Is the customer told how it ended?", "why": "The service sends an event to other systems, and nothing to people.", "options": [{"id": "yes", "says": "Yes, by email"}, {"id": "no", "says": "No"}]}]


def _amount(c):
    """The figure of the thing that the rules of the service read, if there is one."""
    return next((i["when"][0] for i in c.domain["invariants"] if "when" in i and isinstance(i["when"][2], (int, float)) and not isinstance(i["when"][2], bool)), None)


def _words(datum):
    kind, _, field = datum.partition(".")
    return f"{field.replace('_', ' ')} of the {kind.replace('-', ' ')}"


def answered(c, given):
    """Only the answers that are among the options: {question: option, or {above: figure}}."""
    found = {}
    for q in questions(c):
        x, options = (given or {}).get(q["id"]), {o["id"]: o for o in q["options"]}
        if isinstance(x, dict) and "above" in options and x.keys() == {"above"} and type(x["above"]) in (int, float) and 0 < x["above"] < TOO_LONG:
            found[q["id"]] = x
        elif isinstance(x, str) and x in options and not options[x].get("amount"):
            found[q["id"]] = x
    return found


# ---- The pieces

def pieces(c, given, today=None):
    """[{id, kind, name, says, cards: [(kind, card)], sources: [{where, says}]}]. A piece is what is opened to a product as a whole."""
    term, noun = next(t for t in c.terms if t["term"] == c.domain["aggregate"]), c.concept
    found = [{"id": noun, "kind": "concept", "name": term["term"], "says": term["means"], "sources": [_from("glossary.yaml", term["means"])],
              "cards": [("concept", {"id": noun, "name": term["term"], "definition": term["means"], "data": ["owner", *c.domain["about"]], "relations": [{"verb": "is for", "to": x} for x in c.domain["about"]]})]}]
    for question, answer in c.told:
        found.append({"id": slug(question), "kind": "article", "name": question, "says": answer, "sources": [_from("prd.md", answer)],
                      "cards": [("article", {"id": slug(question), "questions": [question], "answer": answer, "concepts": [noun], "reviewed": today})]})
    for i in (i for i in c.domain["invariants"] if "when" in i):
        found.append({"id": f"{noun}-{i['id']}", "kind": "policy", "name": i["says"], "says": c.errors[i["error"]], "sources": [_from("domain.yaml", i["says"]), _from("errors.yaml", c.errors[i["error"]]), *_decided(c, i["id"])],
                      "cards": [("policy", {"id": f"{noun}-{i['id']}", "only": "agent", "rule": i["says"], "checks": [i["when"]], "if_fails": c.errors[i["error"]]})]})
    return [*found, _process(c, given)]


def _from(file, says):
    return {"where": file, "sentence": says}


def _decided(c, *about):
    return [_from(d["file"], d["title"]) for d in c.decisions if set(about) & set(d["about"])]


def _when(answer, datum):
    return {"never": False, "always": True}.get(answer) if isinstance(answer, str) else [datum, ">", answer["above"]] if answer else None


def _process(c, given):
    """The flow: a goal and its steps. Nobody writes their order here either. Without an answer, the step that depends on it is not there."""
    noun, id, begins, way = c.concept, f"{c.concept}-case", c.domain["begins"], c.way()
    here = lambda field: f"{id}.{field}"                                                       # noqa: E731
    at = lambda state: [here("stage"), "=", None if state == begins else state]                 # noqa: E731
    go = [[here("verdict"), "=", "accepted"]] if given.get("go") == "person" else []
    data = ["owner", "registered_by", *c.asks, *(x for x in c.domain["about"] if x not in c.asks), "verdict", *(q["gives"] for q in c.domain["queries"]), "stage", "told"]

    def step(key, name, conditions, effect, uses, sets, **more):
        return {"id": f"{noun}-{key}", "name": name, "target": id, "parameters": {}, "conditions": conditions, "policies": [], "say_if_not": "It is not its turn yet.", "level": "internal", "only": "agent", "effect": effect, "uses": uses, "sets": sets, **more}

    def asks(key):
        o = c.operations[key]
        return {"uses": f"{c.id}.{o['id']}", "with": {x: here(x) for x in o["takes"] if x in data}}

    def out(t, reason, says):
        """One of the ways out, for a reason. The service can do it at any moment: it is people who say when."""
        name = c.operations[t["command"]]["name"]
        return step(f"{t['command']}-{slug(says)}", f"{name}: {says}", [at(t["from"]), reason], c.events[t["command"]]["says"] if t["command"] in c.events else name, sets={"stage": t["to"]}, **asks(t["command"]))

    steps, ends, used = [], {way[-1]["to"]}, [t["command"] for t in way]
    if given.get("go") == "person":
        steps.append(step("review", "Decide if it goes ahead", [at(begins), [here("verdict"), "=", None]], "It goes ahead, or it ends here", "person.decide", {"verdict": "$choice"}, choices=["accepted", "rejected"]))
        if outs := c.outs(begins):
            steps.append(out(outs[0], [here("verdict"), "=", "rejected"], "it was rejected"))
            ends.add(outs[0]["to"])
        else:
            steps.append(step("reject", "Reject it", [at(begins), [here("verdict"), "=", "rejected"]], "It ends here", "none", {"stage": "rejected"}))
            ends.add("rejected")
    for q in c.domain["queries"]:
        state = next(t["from"] for t in c.domain["transitions"] if t["command"] == q["before"])
        steps.append(step(q["query"], c.operations[q["query"]]["name"], [at(state), *(go if state == begins else []), [here(q["gives"]), "=", None]], f"It is known if it is {' or '.join(q['answers'])}", sets={q["gives"]: f"${q['gives']}"}, expects={q["gives"]: q["needs"]}, **asks(q["query"])))
        for x in q["answers"]:
            if t := next((t for t in c.outs(state) if t["command"] == given.get(f"{q['query']}-{x}")), None):
                steps.append(out(t, [here(q["gives"]), "=", x], f"{q['gives']} {x}"))
                ends.add(t["to"])
    for t in way:
        last, needs = t is way[-1], [[here(q["gives"]), "=", q["needs"]] for q in c.domain["queries"] if q["before"] == t["command"]]
        care = {k: v for k, v in (("proof", _when(given.get("proof"), _amount(c))), ("second_signature", _when(given.get("signature"), _amount(c)))) if v is not None} if last else {}
        steps.append({**step(t["command"], c.operations[t["command"]]["name"], [at(t["from"]), *(go if t["from"] == begins else []), *needs], c.events[t["command"]]["says"] if t["command"] in c.events else c.operations[t["command"]]["name"], sets={"stage": t["to"]}, **asks(t["command"])),
                      "policies": [f"{noun}-{i['id']}" for i in c.domain["invariants"] if "when" in i and i["command"] == t["command"]], **care})
    goal = [[here("stage"), "in", sorted(ends)]]
    if given.get("tell") == "yes":
        steps.append(step("tell", "Tell the customer", [[here("stage"), "in", sorted(ends)], [here("told"), "=", None]], "The customer knows how it ended", "mail.send", {"told": True}, **{"with": {"to": "customer.name", "says": here("stage")}}, proof=False))
        goal.append([here("told"), "=", True])
    else:
        data.remove("told")
    flow = {"id": id, "name": c.use_case, "definition": next(t["means"] for t in c.terms if t["term"] == c.domain["aggregate"]), "data": data if go else [x for x in data if x != "verdict"], "about": c.domain["about"], "starts": {"operator": c.asks}, "goal": goal}
    return {"id": id, "kind": "process", "name": c.use_case, "says": f"{len(steps)} steps. Their order comes out of what each one needs.", "cards": [("concept", flow), *(("action", s) for s in steps)],
            "sources": [_from("use-cases.yaml", c.use_case), _from("domain.yaml", ", ".join(f"{t['command']}: {t['from']} to {t['to']}" for t in c.domain["transitions"])), _from("api.yaml", ", ".join(c.operations[x]["how"] for x in [*(q["query"] for q in c.domain["queries"]), *used])), *_decided(c, *used, *(q["query"] for q in c.domain["queries"]))]}


def with_products(c, all_, products, topics=False):
    """The cards of the pieces, each one with the products that may see it, where it came from and its department: [(kind, card)]. `topics`: whether the company orders its answers by topic. Then those of the service have one of their own, which only says what the concept is, so it tells nothing of a closed answer."""
    if topics:
        all_ = _by_topic(c, all_)
        products = {**products, TOPIC: [x for x in CHOSEN if any(x in products.get(p["id"], []) for p in all_ if p["kind"] == "article")]}
    return [(kind, {**card, "_dep": c.department, "backend": f"{c.id} {c.version}", "products": [*products.get(p["id"], []), "sdlc"], "source": [{"where": f"{c.id} {c.version}, {s['where']}", "sentence": s["sentence"]} for s in p["sources"]]}) for p in all_ for kind, card in p["cards"]]


def _by_topic(c, all_):
    concept, noun = all_[0], c.concept
    topic = {"id": TOPIC, "kind": "topic", "sources": concept["sources"], "cards": [("topic", {"id": noun, "name": concept["name"], "covers": concept["says"], "concepts": [noun]})]}
    filed = [{**p, "cards": [(kind, {**card, "topic": noun}) for kind, card in p["cards"]]} if p["kind"] == "article" else p for p in all_]
    return [*filed, topic] if any(p["kind"] == "article" for p in all_) else filed


def words(c):
    """How customers call the new concept, in each language."""
    return next(t["said"] for t in c.terms if t["term"] == c.domain["aggregate"])


# ---- What is still missing to sign it

def missing(c, given, products, languages):
    """Why it cannot be signed yet, in words. Nothing: it can."""
    found, all_ = [f"Nobody has answered: {q['says']}" for q in questions(c) if q["id"] not in given], pieces(c, given)
    opened = lambda p, product: product in products.get(p["id"], [])      # noqa: E731
    concept, process = all_[0], all_[-1]
    found += [f"No product would see “{concept['name']}”: open something to one of them."] if not any(products.get(p["id"]) for p in all_) else []
    for p in all_:
        if p["kind"] == "article" and opened(p, "assistant") and not opened(concept, "assistant"):
            found.append(f"“{p['name']}” is open to OntAll Assistant, but “{concept['name']}”, which it is about, is not.")
        if p["kind"] == "policy" and opened(process, "flows") and not opened(p, "flows"):
            found.append(f"The flow follows the rule “{p['name']}”, but the rule is not open to OntAll Flows.")
        found += [f"“{p['name']}” is open to OntAll Assistant and says “{x}”, which is a technical word of the service." for x in leaks(c, p) if opened(p, "assistant")]
    lacks = sorted(set(languages) - words(c).keys())
    return [*found, *([f"glossary.yaml does not say how customers call it in: {', '.join(lacks)}"] if lacks and opened(concept, "assistant") else [])]


def leaks(c, piece):
    """The technical words of the service that are in what a customer could read of a piece."""
    text = " ".join(str(v) for _, card in piece["cards"] for k, v in card.items() if k in ("name", "definition", "states", "questions", "answer", "rule", "if_fails", "effect"))
    return sorted(x for x in c.technical() if re.search(rf"(?<!\w){re.escape(x)}(?!\w)", text, re.I))


def together(model, cards, more, product):
    """What a product sees of the company with these cards added to it."""
    all_ = {kind: dict(group) for kind, group in cards.items()}
    for kind, card in more:
        all_.setdefault(kind, {})[card["id"]] = card
    return check.for_product(all_, product)
