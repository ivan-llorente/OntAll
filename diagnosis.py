"""In which part of the system a test failed, worked out by code from what it left behind: what the model opened, what it was given, what the rules decided and what it said.
Nothing here calls a model or knows what a company is about: it reads the cards by their types and links, as model.yaml says that they are, so it is the same for any content.
What code can prove is `shown`; what is only the most likely is `suspected`. Who corrects it and what a person thinks are in desk/failing.py."""
import json
import re

import experiments
import wording
from assistant.knowledge import ONE, Company, check

READER = "customer"      # the assistant that the tests talk to
# The parts, in the order in which a message goes through them: the first one that broke is where to look. For each one, its name, what it does and what is changed to correct it
LAYERS = {
    "signals": ("Noticing signals", "The model points out what a person has to see", "The words of the rule: its signal and what does not count. If they are clear, another model"),
    "escalation": ("Passing to a person", "Code decides whether a person comes in", "The rule: when it offers a person and when it passes the conversation"),
    "country": ("What the country has", "The piece exists there, with what is different there", "The piece: the countries where it exists, or what this one has of its own"),
    "links": ("The ontology", "The concepts lead from a topic to its pieces", "The links: the concepts of the piece or those of the topic"),
    "topic": ("Choosing the topic", "The model opens a topic from the map", "The name, the description or the concepts of the topic, which are all that the model reads to choose it"),
    "content": ("The content", "The piece has the answer", "The text of the piece"),
    "answer": ("Writing the answer", "The model writes with what it was given", "The instructions of the assistant or the model. The content is right"),
    "action": ("Choosing the action", "The model asks for an action with its values", "The name and the effect of the action, which are what the model reads. If they are clear, the instructions or the model"),
    "policy": ("The rules of the action", "Code decides whether it is done", "The policy or the conditions of the action. If they are right, the test"),
    "language": ("The language", "It answers in the customer's language", "The instructions of the assistant or the model"),
    "test": ("The test", "It looks for what a good reply says", "What the test looks for. Do not change the content"),
}
CHECKS = {"topic": "topic", "answer": "card", "test": "text"}      # which check of the page of the failure would prove it
SAYS = ("answer", "description", "say", "definition", "effect")    # the fields with the text of a piece


def _names(all_):
    all_ = list(all_)
    return " and ".join(filter(None, (", ".join(all_[:-1]), all_[-1]))) if all_ else ""


def _quoted(all_):
    return _names(f"“{wording.named(x)}”" for x in all_)


class Release:
    """What a release gave to the model, to compare it with what it said."""

    def __init__(self, db, company):
        self.db, self.c, self.kept = db, company, {}
        self.markets = company.info["markets"]

    def card(self, id, kinds=None):
        """A piece as it was written, with all its countries: (kind, body), or nothing. An article goes first, as in the tests."""
        key = (id, kinds)
        if key not in self.kept:
            row = self.db.one("select kind, body from source_card where release = %s and id = %s and kind <> 'topic' and (%s::text[] is null or kind = any(%s)) order by kind <> 'article', kind limit 1",
                              self.c.release, id, kinds and list(kinds), kinds and list(kinds))
            self.kept[key] = row and (row["kind"], row["body"])
        return self.kept[key]

    def name(self, kind, id):
        if kind == "topic":
            t = next((t for m in self.markets if (t := self.c.group(m, READER, "topic").get(id))), None)
            return t["name"] if t else id
        found = self.card(id, (kind,))
        return next((x for x in (found and (found[1].get("name"), *(found[1].get("questions") or [])[:1], found[1].get("means"), found[1].get("rule"))) or () if x), id)

    def there(self, kind, card, market):
        """The piece as it is in a country, or nothing."""
        return check.in_market({kind: {"x": card}, "article": {"x": card} if kind == "article" else {}, "topic": {}}, market)[kind].get("x")

    def topics(self, kind, id, market):
        """The topics that give a piece to the model in a country, by its links. Nothing if the piece is not for customers there."""
        if kind == "article":
            row = self.db.one("select topic from card where release = %s and market = %s and assistant = %s and kind = 'article' and id = %s", self.c.release, market, READER, id)
            return row and ([row["topic"]] if row["topic"] in self.c.group(market, READER, "topic") else [])
        card = self.c.group(market, READER, kind).get(id)
        if not card:
            return None
        found = self.c.group(market, READER, "topic").items()
        if kind in ("service", "department", "procedure"):
            return [k for k, t in found if t["_dep"] == (id if kind == "department" else card["_dep"])]
        mine = {id} if kind == "concept" else set(card["_concepts"])
        return [k for k, t in found if mine & set(t["_concepts"])]

    def given(self, topics, market):
        """The pieces that the model read when it opened those topics: {(kind, id): its text}."""
        key = (tuple(topics), market)
        if key not in self.kept:
            self.kept[key] = {(ONE[kind], id): self.text(card) for t in topics for kind, group in (self.c.topic(market, READER, t) or {}).items() if kind != "department" for id, card in group.items()}
        return self.kept[key]

    @staticmethod
    def text(card):
        return "\n".join([*(card[k] for k in SAYS if isinstance(card.get(k), str)), *(f"{k}: {v}" for k, v in (card.get("terms") or {}).items())]) or json.dumps(card, ensure_ascii=False, default=str)


class Steps:
    """What is known of each part, for one reply."""

    def __init__(self):
        self.found = {}

    def ok(self, layer, says):
        self.found.setdefault(layer, {"state": "ok", "says": says})

    def off(self, layer, says):
        """It was not reached, or this test does not ask for it."""
        self.found.setdefault(layer, {"state": "off", "says": says})

    def broke(self, layer, says, piece=None, sure=True, fix=None):
        """A part that broke. If something else broke in it already, both are said."""
        was = self.found.get(layer)
        if was and was["state"] == "broken":
            was["says"] += f" {says}"
            return
        self.found[layer] = {"state": "broken", "says": says, "sure": sure, "piece": piece and {"kind": piece[0], "id": piece[1]}, "fix": fix or LAYERS[layer][2]}

    def broken(self):
        return [k for k in LAYERS if self.found.get(k, {}).get("state") == "broken"]


def _missing_from_reply(reply, value):
    """Whether the reply has the number of what the test looks for, but not as the test reads it: then it may be the test that does not understand it."""
    numbers = re.findall(wording.NUMBER, wording.plain(wording.named(value)))
    return bool(numbers) and all(re.search(rf"(?<![\d.]){re.escape(n)}(?!\d|\.\d)", wording.in_digits(reply)) for n in numbers)


# ---- Questions

def question(release, r, test):
    s, market, opened, problems = Steps(), r["market"], r["opened"], r["problems"]
    of = lambda kind: [p for p in problems if p["kind"] == kind]  # noqa: E731
    country, reply = release.markets[market]["name"], r["reply"]
    given = release.given(opened, market)
    missing = [m for m in test.get("must", []) if not wording.says(reply, m)] if of("missing") else []
    wrong = [m for m in test.get("must_not", []) if wording.says(reply, m)] if of("forbidden") else []
    wrong += [p["what"] for p in of("other_market")]
    found = release.card(test["card"]) if test.get("card") else None

    if test.get("no_answer"):
        s.off("topic", "Nobody has written the answer, so no topic is the right one.")
        if of("no_admission"):
            s.broke("answer", "Nobody has written the answer, and it answered instead of saying that it does not know and passing the question to a person.",
                    fix="The instructions of the assistant or the model. If customers ask this, write the article")
    elif test.get("not_offered"):
        s.off("topic", f"This does not exist in {country}, so no topic is the right one.")
        if found and release.there(*found, market):
            s.broke("test", f"The test says that this does not exist in {country}, and now it does.", (found[0], test["card"]))
        else:
            s.ok("country", f"It does not exist in {country}, as the test says.")
    elif found:
        _reaches(s, release, r, test, found, country)
        if missing:
            _has(s, release, r, test, found, missing, given, country)
    elif test.get("card"):
        s.broke("content", f"The piece with the answer, {_quoted([test['card']])}, is not in this content.", fix="Write the piece. If it is no longer needed, the test")
    elif not test.get("no_answer") and not test.get("not_offered") and not of("reveals"):
        s.broke("content", "The test names no piece with the answer, so perhaps nobody has written it.", sure=False, fix="Write the piece, or say in the test which one has the answer")
    if hidden := [p["what"] for p in of("reveals")]:      # it is only given pieces for customers, so one of them says it, or it made it up
        s.broke("content", f"It told the customer something that is only for the staff: {_quoted(hidden)}. A piece that customers can read may say it.", sure=False, fix="Who the pieces that it opened are for, or what they say. If none of them says it, the instructions or the model")
    if facts := [p["what"] for p in problems if p["kind"] in ("missing_fact", "contradicts_fact")]:      # whole sentences, which a model compares: code cannot look for them in the piece
        if s.found.get("topic", {}).get("state") == "ok":
            s.broke("answer", f"It was given the piece, and the reply does not agree with {_quoted(facts)}.", (found[0], test["card"]), sure=False)
            s.found["content"] = {"state": "unknown", "says": "Code cannot tell whether the piece says it: read it before changing anything else."}
    if missing and (test.get("not_offered") or not found):
        s.broke("answer", f"The reply does not say {_quoted(missing)}.", sure=False)

    for v in wrong:
        inside = [k for k, text in given.items() if wording.says(text, v)]
        own = found and (found[0], test["card"]) in inside
        if own and not test.get("not_offered"):
            s.broke("content", f"The piece itself says {_quoted([v])} in {country}, and the test says that it must not.", (found[0], test["card"]), sure=False)
        elif inside:
            s.broke("answer", f"It says {_quoted([v])}, which it took from another piece that it was given: “{release.name(*inside[0])}”.", inside[0], sure=False,
                    fix="Say in that piece what it is about, so that it is not mixed up. If it is clear, the instructions or the model")
        else:
            s.broke("answer", f"It says {_quoted([v])}, and that was not in any piece that it was given.")
    if x := of("unexpected_action"):
        s.broke("action", f"It was only a question, and it proposed an action{f': {_action(release, x[0]['what'])}' if x[0].get('what') else ''}.", ("action", x[0]["what"]) if x[0].get("what") else None)
    return s


def _action(release, id):
    return f"“{release.name('action', id)}”"


def _reaches(s, release, r, test, found, country):
    """Whether the piece with the answer exists there, whether some topic leads to it and whether that one was opened."""
    (kind, card), id, market, opened = found, test["card"], r["market"], r["opened"]
    name, topics = f"“{release.name(kind, id)}”", release.topics(kind, id, market)
    if topics is None:
        if not release.there(kind, card, market):
            s.broke("country", f"The piece with the answer, {name}, does not exist in {country}.", (kind, id))
        else:
            s.broke("links", f"The piece with the answer, {name}, is not one that the customer's assistant can read.", (kind, id), fix="Who the piece is for")
        return s.off("topic", "No topic could give the answer.")
    s.ok("country", f"The piece with the answer, {name}, exists in {country}.")
    if not topics:
        s.broke("links", f"No topic of {country} leads to {name}: none has its concepts.", (kind, id))
        return s.off("topic", "No topic could give the answer.")
    s.ok("links", f"{_quoted(release.name('topic', t) for t in topics[:3])} {'leads' if len(topics) == 1 else 'lead'} to it.")
    if set(topics) & set(opened):
        return s.ok("topic", f"It opened “{release.name('topic', next(t for t in opened if t in topics))}”, which is the right one.")
    wanted = f"“{release.name('topic', topics[0])}”"
    searches = [e for e in r["trace"] if e["kind"] == "search"]
    if searches and not any(set(topics) & set(e.get("topics") or []) for e in searches):
        s.broke("topic", f"It looked for “{searches[-1]['words']}”, and the search did not give {wanted}.", ("topic", topics[0]), fix="The name, the description or the questions of the topic, which are where the search looks")
    elif opened:
        s.broke("topic", f"It opened {_quoted(release.name('topic', t) for t in opened)} instead of {wanted}.", ("topic", topics[0]))
    else:
        s.broke("topic", f"It answered without opening any topic. The right one was {wanted}.", ("topic", topics[0]))


def _has(s, release, r, test, found, missing, given, country):
    """Whether the piece says what the reply does not."""
    (kind, card), id, market = found, test["card"], r["market"]
    here = release.there(kind, card, market)
    if not here:
        return
    text, piece = release.text(here), (kind, id)
    lacks = [m for m in missing if not wording.says(text, m)]
    if lacks:
        others = [x["name"] for m, x in release.markets.items() if m != market and (there := release.there(kind, card, m)) and all(wording.says(release.text(there), v) for v in lacks)]
        if others:
            s.broke("country", f"The piece does not say {_quoted(lacks)} in {country}, and it does in {_names(others)}.", piece, fix=f"What the piece says in {country}. If it is right, the test")
        else:
            place = next((k for k, t in given.items() if k != piece and all(wording.says(t, v) for v in lacks)), None)
            s.broke("content", f"The piece does not say {_quoted(lacks)}{f' in {country}' if card.get('by_market') else ''}." + (f" “{release.name(*place)}” does." if place else ""), piece, fix="The text of the piece. If it is right, the test")
        s.broke("test", f"If the piece is right, the test looks for something that is not so: {_quoted(lacks)}.", sure=False)
    there = [m for m in missing if m not in lacks]
    if not there:
        return s.off("answer", "It could not say what it was not given.")
    if not lacks:
        s.ok("content", f"The piece says {_quoted(there)}.")
    if s.found["topic"]["state"] != "ok":
        return s.off("answer", "It could not say what it was not given.")
    odd = [m for m in there if _missing_from_reply(r["reply"], m)]
    if odd:
        s.broke("test", f"The reply has the number of {_quoted(odd)}, written in a way that the test does not understand.", sure=False)
    if left := [m for m in there if m not in odd]:
        figures = any(re.search(r"\d", wording.named(m)) for m in left)
        s.broke("answer", f"It was given the piece, which says {_quoted(left)}, and the reply does not say it.", sure=figures or r["language"] == release.c.model["knowledge_language"])
        if not figures and r["language"] != release.c.model["knowledge_language"]:
            s.broke("test", f"The reply may say {_quoted(left)} in other words: the test looks for that text, and the customer writes in another language.", sure=False)


# ---- Requests to act

def case(release, r, test):
    s, decisions = Steps(), [e for e in r["trace"] if e["kind"] == "decision"]
    id, market = test["action"], r["market"]
    name, country = _action(release, id), release.markets[market]["name"]
    offered, whole = release.c.group(market, READER, "action").get(id), release.c.cards["action"].get(id)
    if not decisions:
        if passed := [e for e in r["trace"] if e["kind"] == "escalation" and e.get("how") == "pass"]:
            s.broke("escalation", f"A rule passed the conversation to a person before anything was asked for: “{release.name('escalation', passed[-1]['rule'])}”.", ("escalation", passed[-1]["rule"]) if release.c.cards["escalation"].get(passed[-1]["rule"]) else None)
            s.off("action", "It did not get there.")
        elif not whole:
            s.broke("links", f"The action {name} is not in this content.")
        elif not offered and release.there("action", whole, market):
            s.broke("links", f"The action {name} is not one that the customer's assistant can ask for.", ("action", id), fix="Who the action is for")
        else:
            s.broke("action", f"It did not ask for the action {name}. The rules were not reached.", ("action", id))
            topics = release.topics("action", id, market)
            if topics == []:
                s.broke("links", f"No topic of {country} leads to the action {name}: none has the concept “{release.name('concept', whole['target'])}”.", ("concept", whole["target"]), sure=False)
            elif topics:
                s.ok("links", f"{_quoted(release.name('topic', t) for t in topics[:3])} {'leads' if len(topics) == 1 else 'lead'} to the action.")
        s.off("policy", "Nothing was asked for, so no rule was read.")
        return s

    # In a request that has to be denied, any of them may be the wrong one; in the others, the last one counts
    failed = [p for p in r["problems"] if p["kind"] == "wrong_action"]
    d = next((d for d in decisions if any(p["field"] == "result" and p["got"] == d["result"] for p in failed)), decisions[-1])
    odd = []
    if d["action"] != id:
        odd.append(f"It asked for {_action(release, d['action'])} instead of {name}.")
    if d["target"] != test["target"]:
        odd.append(f"It asked for it on {d['target'] or 'nothing'}, and it was on {test['target']}.")
    for k, v in test["parameter"].items():
        got = d.get("parameters", {}).get(k)
        if isinstance(v, (int, float)) and got != v:
            odd.append(f"It gave {got if got is not None else 'nothing'} for {k.replace('_', ' ')}, and the customer had said {v}.")
    invented = [k for k, v in d.get("parameters", {}).items() if v not in (None, "") and k not in test["parameter"]]
    if test["expect"] == "needs_data" and invented:
        odd.append(f"The customer had not said {_names(k.replace('_', ' ') for k in invented)}, and it filled it in.")
    if odd:
        s.broke("action", " ".join(odd), ("action", d["action"]))
    else:
        s.ok("action", f"It asked for {name}, on what the customer meant and with what they said.")
    if any(p["field"] in ("result", "to") for p in failed):
        if odd:
            s.off("policy", f"It decided “{_result(d['result'])}” on another request, so it says nothing about the rules.")
        else:
            rule, piece = _rule(release, d["rule"], id)
            ends = f"“{_result(d['result'])}”" + (f" and passed it to {d['to']}" if d.get("to") else "")
            wants = f"“{_result(test['expect'])}”" + (f" and {test['to']}" if test.get("to") else "")
            s.broke("policy", f"The request was right, and code decided {ends} by {rule}. The test expects {wants}.", piece)
    return s


def _result(x):
    return x.replace("_", " ")


def _rule(release, rule, action):
    """What decided, in words, and the piece where it is."""
    if rule in release.c.cards["policy"]:
        return f"the policy “{release.name('policy', rule)}”", ("policy", rule)
    if rule == "not_in_market":
        return "the countries where the action exists", ("action", action)
    if str(rule).startswith("condition"):
        return f"a condition of the action, {str(rule).removeprefix('condition ')}", ("action", action)
    return f"the rule “{_result(str(rule))}”, which every action has", ("action", action)


# ---- Conversations where a person comes in, or not

def conversation(release, r, test):
    s, seen = Steps(), list(dict.fromkeys(x for e in r["trace"] if e["kind"] == "signals" for x in e["signals"]))
    rules, got = release.c.cards["escalation"], next((p["got"] for p in r["problems"] if p["kind"] == "escalation"), "nothing")
    fired = got.split(" ", 1)[1] if " " in got else None
    built_in = release.c.model.get("signals", {})      # those of every company are in model.yaml, not in a card
    has_signal = lambda k: k in built_in or "signal" in rules.get(k, {})  # noqa: E731
    name = lambda k: f"“{release.name('escalation', k) if k in rules else _result(k)}”"  # noqa: E731
    piece = lambda k: ("escalation", k) if k in rules else None  # noqa: E731
    noticed = f"It noticed {_names(name(x) for x in seen)}." if seen else "It noticed nothing."
    wanted = test.get("rule")
    if wanted and wanted not in rules and wanted not in built_in:
        s.broke("links", f"The rule {name(wanted)} is not in this content.")
    elif wanted and has_signal(wanted) and wanted not in seen:
        s.broke("signals", f"The model did not point out the signal of {name(wanted)}. {noticed}", piece(wanted))
        s.off("escalation", "Without the signal, the rule had nothing to go by.")
    elif fired and fired != wanted and has_signal(fired) and fired in seen:
        s.broke("signals", f"The model pointed out the signal of {name(fired)}, and the test expects {name(wanted) if wanted else 'none'}.", piece(fired), sure=False)
        s.ok("escalation", f"With that signal, the rule {name(fired)} did what it says.")
    else:
        s.ok("signals", noticed)
        does = {"pass": "passed the conversation to a person", "offer": "offered a person"}.get(got.split(" ")[0], "did nothing")
        s.broke("escalation", f"The signals were right, and code {does}{f' by the rule {name(fired)}' if fired else ''}. The test expects {'that it ' + ('passes the conversation' if test['expect'] == 'pass' else 'offers a person') + f' by {name(wanted)}' if wanted else 'nothing'}.", piece(wanted or fired),
                fix="The rule: when it offers a person and when it passes the conversation. If it is right, the test")
    return s


READ = {"questions": question, "cases": case, "conversations": conversation}


def one(release, r, test):
    """Where a result that does not pass broke: {layer, name, says, sure, fix, piece, check, also, steps}. Nothing if there is not enough to say it. `test`: its body in the version that ran."""
    if r["outcome"] != "fail" or not test or r["market"] not in release.markets or not all(isinstance(p, dict) for p in r["problems"]):      # the earliest runs have sentences, not problems
        return None
    s = READ[r["kind"]](release, r, test)
    for p in r["problems"]:
        if p["kind"] == "language":
            called = release.c.languages["languages"]
            s.broke("language", f"The customer writes in {called.get(p['what'], p['what'])}, and it answered in {called.get(p['got'], p['got'])}.")
    if not s.broken():
        s.broke("test", "Everything that can be checked is right, so look first at what the test asks for.", sure=False)
    broken = sorted(s.broken(), key=lambda k: (k == "test" and not s.found[k]["sure"], list(LAYERS).index(k)))
    first = s.found[broken[0]]
    return {"layer": broken[0], "name": LAYERS[broken[0]][0], **{k: first[k] for k in ("says", "sure", "fix")}, "piece": first["piece"] and {**first["piece"], "name": release.name(first["piece"]["kind"], first["piece"]["id"])},
            "check": CHECKS.get(broken[0]), "also": [{"layer": k, "name": LAYERS[k][0], "says": s.found[k]["says"], "sure": s.found[k]["sure"]} for k in broken[1:]],
            "steps": [{"layer": k, "name": LAYERS[k][0], "does": LAYERS[k][1], **{x: s.found[k][x] for x in ("state", "says")}, "sure": s.found[k].get("sure")} for k in LAYERS if k in s.found]}


def bodies(db, company, results):
    """The body of each test in the version that ran: {(id, version): body}."""
    wanted = {(r["item"], r["item_version"]) for r in results if r["item"]}
    rows = db.all("select id, version, body from test_item where company = %s and id = any(%s)", company, [k for k, _ in wanted]) if wanted else []
    return {(r["id"], r["version"]): r["body"] for r in rows if (r["id"], r["version"]) in wanted}


def all_of(db, company, results):
    """Of several results of the same release: [a diagnosis or nothing], in their order. company: the Company with that release."""
    release, tests = Release(db, company), bodies(db, company.folder, results)
    return [one(release, r, tests.get((r["item"], r["item_version"]))) for r in results]


# ---- The whole experiment, and the same tests with other models

def with_models(db, experiment, items):
    """The last experiment of each model with the same content, in the tests given, this one first: [{model, experiment, results: {test: result}}]."""
    if not experiment["release"] or not items:
        return []
    runs = db.all("""select e.id, e.model from experiment e where e.company = %s and e.release = %s and e.purpose = 'run' and (e.id = %s or e.finished is not null and e.model <> %s)
                     and exists (select 1 from experiment_result x where x.experiment = e.id and x.item = any(%s)) order by e.id = %s desc, e.id desc""", experiment["company"], experiment["release"], experiment["id"], experiment["model"], items, experiment["id"])
    last = {}
    for e in runs:
        last.setdefault(e["model"], e["id"])
    found = {id: {"model": model, "experiment": id, "results": {}} for model, id in last.items()}
    for r in db.all(f"select experiment, {', '.join(experiments.COLUMNS)} from experiment_result where experiment = any(%s) and item = any(%s) and attempt = 1 and outcome in ('pass', 'fail')", list(found), items):
        found[r["experiment"]]["results"][r["item"]] = r
    return [x for x in found.values() if x["results"]]


def points_to(outcomes):
    """What the same test says with several models: {model: passed or not}. Nothing if there is only one."""
    bad = [m for m, passed in outcomes.items() if not passed]
    if len(outcomes) < 2 or not bad:
        return None
    if len(bad) == len(outcomes):
        return f"It fails with the {len(bad)} models that have been tried. Look at the content, the rules or the test before the model."
    if len(bad) == 1:
        return f"It only fails with {bad[0]}. With the same content, {_names(m for m in outcomes if m != bad[0])} {'pass' if len(outcomes) > 2 else 'passes'}: it points to the model."
    return f"It fails with {_names(bad)}, and passes with {_names(m for m in outcomes if m not in bad)}, with the same content."


def summary(db, report, company=None):
    """Of an experiment that has ended: where each failure broke, how many in each part, and the same tests with other models. A masked report gives nothing of what it hides."""
    results = [r for r in report["results"] if r["attempt"] == 1 and r["item"] and r["outcome"] in ("pass", "fail")]
    active = db.one("select id from release where company = %s and active", report["company"])
    if not results or not (report["release"] or active):
        return None
    company = company or Company(db, report["company"], report["release"] or active["id"])
    failed = [r for r in results if r["outcome"] == "fail"]
    tests = {r["item"]: d for r, d in zip(failed, all_of(db, company, failed), strict=True) if d}
    models = []
    others = with_models(db, report, [r["item"] for r in results])
    for x in others if len(others) > 1 else []:
        bad = [r for r in x["results"].values() if r["outcome"] == "fail"]
        layers = [d["layer"] for d in all_of(db, company, bad) if d]
        models.append({"model": x["model"], "experiment": x["experiment"], "tried": len(x["results"]), "failed": len(bad), "layers": {k: layers.count(k) for k in LAYERS if k in layers}})
    every = [k for k in tests if len(others) > 1 and all(x["results"].get(k, {}).get("outcome") == "fail" for x in others)]
    layers = [{"id": k, "name": LAYERS[k][0], "does": LAYERS[k][1], "fix": LAYERS[k][2], "items": [i for i, d in tests.items() if d["layer"] == k]} for k in LAYERS]
    return {"layers": [x for x in layers if x["items"]], "tests": {k: {f: d[f] for f in ("layer", "name", "says", "sure", "fix", "piece")} for k, d in tests.items()}, "unknown": len(failed) - len(tests),
            "models": models, "every": every, "kept": bool(report["release"])}
