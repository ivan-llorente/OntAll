"""Finding where a failure broke. Code shows facts and repeats the question in other conditions; a person says what the cause is, and whoever can correct it gets it.
Code opens the failures when a run ends (failures.py) and works out in which part it broke (diagnosis.py). Here nobody changes the content: that is done in a draft."""
import concurrent.futures
import contextlib
import dataclasses
import datetime
import functools
import types

import diagnosis
import evaluate
import experiments
import failures
import items
import wording
from assistant import loading
from assistant.db import as_jsonb
from assistant.knowledge import Company
from assistant.settings import setting

from . import drafts, people, reserved, runs
from .content import EDITED, READER, in_market, may_change, number, one_of, release_of, text, title
from .errors import Changed, Missing, Mistake, NotAllowed

LONGEST = 2000                # letters of a reason
CAUSES = {"missing": "The answer is missing", "topic": "Another topic opened", "card": "The card is not clear", "country": "The country is not theirs", "links": "The ontology: something is not linked", "rule": "A policy or a rule", "assistant": "The assistant", "unknown": "I do not know yet"}
PROPOSED = {"signals": "rule", "escalation": "rule", "country": "country", "links": "links", "topic": "topic", "content": "card", "answer": "assistant", "action": "assistant", "policy": "rule", "language": "assistant"}      # the cause that goes with the part where code sees that it broke
KIND = {"cases": "action", "conversations": "escalation"}      # of the piece that a test needs. A question needs an article or another piece with the answer
CHECKS = ("topic", "card", "confirm")                          # those that ask the model
ALONE = ("articles", "concepts", "actions", "policies")        # what is left of a topic with one card only: the card, the rules and the concepts
SAYS = ("answer", "effect", "say", "description", "definition", "internal")      # the field with the text of a piece


# ---- The failure and what is known about it

def _failure(db, company, who, given):
    """All that there is about a test that failed in an experiment."""
    key, item = number(given, "experiment"), text(given, "item")
    e = db.one("select * from experiment where company = %s and id = %s", company, key)
    if not e:
        raise Missing("There is no such experiment in this company.", key, "experiment")
    reserved.need(db, company, who, item)
    results = db.all("select * from experiment_result where experiment = %s and item = %s order by attempt", key, item)
    if not results or results[0]["attempt"] != 1:
        raise Missing("There is no such question in this experiment.", item, "item")
    if results[0]["outcome"] != "fail":
        raise Mistake(f"This question did not fail in experiment {key}, so there is nothing to look for here.", "item")
    r = results[0]
    versions = {x["version"]: x for x in db.all("select * from test_item where company = %s and id = %s", company, item)}
    now = next((x for x in versions.values() if x["current"]), None)
    c = release_of(db, company, e["release"] or drafts.active(db, company))
    f = types.SimpleNamespace(db=db, company=company, experiment=e, item=item, first=r, results=results, c=c, test=versions.get(r["item_version"]) or now, now=now,
                              row=failures.during(db, key, [item]).get(item), kind=KIND.get(r["kind"]), card=None, reserved=item in reserved.ids(db, company), topic=r["expected_topic"], market=r["market"], language=r["language"])
    if r["card"]:
        found = db.one("""select kind, body from source_card where release = %s and id = %s and kind <> 'topic' and (%s::text is null or kind = %s) order by kind <> 'article', kind limit 1""", c.release, r["card"], f.kind, f.kind)
        if found:
            f.kind, f.card = found["kind"], found["body"]
            f.topic = f.topic or (found["body"].get("topic") if not f.test or not f.test["body"].get("not_offered") else None)
    f.department = f.card and f.card["_dep"]
    return f


def _of_topic(f):
    """The department of the topic that should open."""
    topic = f.topic and drafts._cards(f.db, f.c.release)[1]["topic"].get(f.topic)
    return topic and topic["_dep"]


def _attempts(rows):
    """How many of some results pass, of those that gave one."""
    known = [r["outcome"] for r in rows if r["outcome"] in ("pass", "fail")]
    return {"pass": known.count("pass"), "of": len(known), "lost": len(rows) - len(known)}


def _body(test):
    return {**test["body"], "id": test["id"], "version": test["version"]}


# ---- Who may do what, and who gets it

def _leads(who, f):
    """Quality, or an owner of the piece."""
    return people.may(who, "sign_test", f.department, f.market) or people.may(who, "sign_as_owner", f.department, f.market, f.kind)


def _can(who, f):
    return _leads(who, f) or bool(f.row) and f.row["assigned"] == who.id


def _reads(who, f):
    return bool(f.row) and f.row["reader"] == who.id


def _readers(db, who, f):
    """Who may be asked to read a reply in that language."""
    return [p for p in people.staff(db, f.company) if p.id != who.id and people.may(p, "sign_language", market=f.market, language=f.language) and (not f.reserved or reserved.sees(db, f.company, p))]


def _best(staff, verb, scope, department, market, kind):
    """The person who looks after that first: before a deputy, and before somebody with more departments or countries."""
    found = []
    for p in staff:
        for x in people._that_give(p, verb):
            if people.may(dataclasses.replace(p, permissions=(x,)), verb, department, market, kind):
                found.append((bool(x["deputy_of"]), len(x[scope]) or 1000, p.name, p))
    return min(found, key=lambda x: x[:3])[3] if found else None


def _takes(f, staff, who, cause):
    """The person who gets a failure with that cause. Without one, why it stays with Quality."""
    found, why = _finds(f, staff, who, cause)
    if found and f.reserved and not reserved.sees(f.db, f.company, found):
        return None, "It is a reserved question, and whoever would correct it may not read it."
    return found, why


def _finds(f, staff, who, cause):
    departments, markets = f.c.cards["department"], f.c.info["markets"]
    if cause == "unknown":
        return who, None
    if cause == "assistant":
        name = loading.maintainer(f.company)
        found = next((p for p in staff if p.id == name and p.active), None)
        return found, None if found else "The settings of the company do not name anybody who maintains the assistant."
    if cause == "country":
        found = _best(staff, "sign_as_market", "markets", f.department, f.market, f.kind)
        return found, None if found else f"Nobody reviews the content of {markets[f.market]['name']}."
    if cause == "rule":
        found = _best(staff, "sign_as_risk", "markets", f.department, f.market, "policy")
        return found, None if found else "Nobody signs the policies."
    department = _of_topic(f) or f.department if cause in ("topic", "links") else f.department
    if not department:
        return None, "This test does not say which piece has the answer, so no department has to bring it."
    found = _best(staff, "sign_as_owner", "departments", department, f.market, "topic" if cause in ("topic", "links") else f.kind)
    return found, None if found else f"Nobody is the owner of {departments[department]['name']}."


def _against(f, cause):
    """Why the facts do not support a cause, or nothing. It can be chosen, with a reason."""
    if cause == "topic":
        return ("The facts do not support it: it opened the expected topic" if f.topic in f.first["opened"] else None) if f.topic else "This test does not say which topic should open"
    if cause == "country" and f.market and not (f.card or {}).get("by_market", {}).get(f.market):
        return f"{f.c.info['markets'][f.market]['name']} has no answer of its own in this card"
    return None


# ---- Asking again, in other conditions

class Alone(Company):
    """The same release, but one topic gives one card only, with the rules and the concepts of the topic."""

    def __init__(self, company, topic, card):
        self.__dict__.update(company.__dict__, kept=dict(company.kept), alone=(topic, card))

    def topic(self, market, assistant, key):
        found = super().topic(market, assistant, key)
        if not found or key != self.alone[0]:
            return found
        return {kind: {k: v for k, v in group.items() if kind != "articles" or k == self.alone[1]} for kind, group in found.items() if kind in ALONE}


class Probing(evaluate.Asking):
    """The same question several times. What is done is kept, also if it is stopped."""

    def __init__(self, f, id, kind, who, times, later=None, parallel=4):
        """f: of _failure. id: the failure. later: the experiment where it passed, if this is to confirm that it is solved."""
        self.kind, self.id, self.who, self.later, self.parallel, self.finished = kind, id, who, later, parallel, False
        company = release_of(f.db, f.company, drafts.active(f.db, f.company)) if kind == "confirm" else f.c
        super().__init__(f.db, company, f.experiment["model"])
        test = f.now if kind == "confirm" else f.test
        self.item, self.check = _body(test), {"questions": evaluate.question, "cases": evaluate.case, "conversations": evaluate.conversation}[test["kind"]]
        if kind != "confirm":
            with_ = Alone(company, f.topic, f.first["card"]) if kind == "card" else company
            self.check = functools.partial(evaluate.question, companies=lambda *_: with_, opened=f.topic if kind == "topic" else None)
        self.said = {"at": datetime.datetime.now(datetime.UTC).isoformat(), "by": who.id, "model": self.provider["model"], "release": company.release, "version": test["version"], "times": times, "cost": None, "replies": []}
        self.save()

    def save(self):
        self.db.run("update failure set probe = probe || %s where id = %s", as_jsonb({self.kind: self.said}), self.id)

    def one(self, _):
        return None if self.stopped else self.patient(self.item, self.check)

    def run(self):
        try:
            with concurrent.futures.ThreadPoolExecutor(self.parallel) as pool:
                for done in concurrent.futures.as_completed([pool.submit(self.one, n) for n in range(self.said["times"])]):
                    if r := done.result():
                        self.said["replies"].append(r)
                        self.said["cost"] = self.spent()
                        self.save()
            if self.kind == "confirm" and _attempts(self.said["replies"])["pass"] == self.said["times"]:
                self.solve()
        finally:
            self.finished = True

    def solve(self):
        with self.db.tx() as c:
            if c.execute("update failure set state = 'solved', closed_by_experiment = %s, closed = now(), updated = now() where id = %s and closed is null", (self.later, self.id)).rowcount:
                people.note(c, self.who.company, self.who, "confirmed that a failure is solved", "failure", self.id, {"experiment": self.later, "times": self.said["times"], "cost": self.said["cost"]})


def _passed(f):
    """The later experiment on published content, with the same model, where the question passed the first time, if it has not failed since."""
    row = f.db.one("""select e.id, x.outcome from experiment_result x join experiment e on e.id = x.experiment join release r on r.id = e.release
                      where e.company = %s and e.purpose = 'run' and x.item = %s and x.attempt = 1 and x.outcome in ('pass', 'fail') and e.model = %s and r.activated is not null and e.id > %s order by e.id desc limit 1""",
                   f.company, f.item, f.experiment["model"], f.row["first_experiment"] if f.row else f.experiment["id"])
    return row["id"] if row and row["outcome"] == "pass" else None


def _why_not(f, kind):
    """Why a check cannot be done, or nothing."""
    if kind == "confirm":
        if not _passed(f):
            return "It has not passed yet in a later experiment on what customers get, with the same model."
        if not f.now or f.now["state"] != "active":
            return "This question does not run any more."
        return None if evaluate.there(release_of(f.db, f.company, drafts.active(f.db, f.company)), f.now["kind"], _body(f.now)) else "What customers get does not have the card that it needs."
    if not f.test:
        return "The question that ran is not kept."
    if kind == "text":
        return None
    if f.first["kind"] != "questions" or not f.topic:
        return "This test does not say which topic should open."
    opened = f.c.topic(f.market, READER, f.topic)
    if not opened:
        return f"This topic does not exist in {f.c.info['markets'][f.market]['name']}."
    return "Its card is not an article of this topic in that country." if kind == "card" and f.first["card"] not in opened.get("articles", {}) else None


# ---- What the page shows

def _teaches(f, kind, p):
    """What the result of a check says, only from its figures."""
    n, times = _attempts(p["replies"]), p.get("times")
    if kind == "text":
        was = sum(r["was"] == "pass" for r in p["replies"])
        test = "The test is the one that ran" if p["version"] == f.first["item_version"] else "The test has changed since it ran"
        more = f"Before, {was} did: the test that ran did not accept what this one accepts." if n["pass"] > was else f"Before, {was} did: this test is stricter." if n["pass"] < was else "The same as before: with this test, what fails is in the replies."
        return f"{n['pass']} of {n['of']} saved replies pass with the test as it is now. {more} {test}."
    if len(p["replies"]) < times:      # it was stopped: too little to say anything
        return None
    if n["lost"]:
        return "Some answers did not come, so it does not say enough. Do it again."
    whole = n["pass"] == times
    if kind == "confirm":
        return "It passes every time." if whole else "It does not pass every time, so it is not solved."
    has = {"topic": "with the right topic open", "card": "with this card only"}[kind]
    if whole and kind == "topic" and f.topic in f.first["opened"]:
        return f"It passes {has}, but the first time it had opened it too. So this does not say that the topic is the problem."
    if whole:
        return f"It passes {has}. " + {"topic": "The problem is how the topic is chosen.", "card": "The neighbouring cards get in the way."}[kind]
    if not n["pass"]:
        return f"It does not pass {has} either. " + {"topic": "Choosing the topic is not enough to correct it.", "card": "Taking the neighbouring cards away is not enough to correct it."}[kind]
    return f"It passes sometimes {has}. Compare it with the first run."


def _probe(f, kind, going, names):
    p = (f.row or {}).get("probe", {}).get(kind)
    if not p:
        return None
    running = bool(going and going.id == f.row["id"] and going.kind == kind)
    return {**{k: p.get(k) for k in ("at", "model", "release", "times", "cost")}, "by": names.get(p["by"], p["by"]), **_attempts(p["replies"]), "running": running, "stopping": running and going.stopped, "replies": p["replies"],
            "says": None if running else _teaches(f, kind, p)}


def _text_of(f):
    """The card that should answer, as it is in the country of the question."""
    if not f.card:
        return None
    card = (in_market(f.card, f.market) if f.market else None) or f.card
    return {"kind": f.kind, "id": f.first["card"], "name": title(f.kind, card), "text": next((card[k] for k in SAYS if isinstance(card.get(k), str)), ""), "own": bool(f.card.get("by_market", {}).get(f.market)), "there": card is not f.card or not f.market}


def _delivered(f, r):
    """Whether the card was in what open_topic gave. None if it is not one that a topic gives."""
    return None if not f.first["card"] or f.first["kind"] == "conversations" else any(f.first["card"] in e.get("cards", []) for e in r["trace"] if e["kind"] == "topic")


def _others(f, who):
    """The tests that do not pass in the experiment, in the order of its table: those that always fail, those that sometimes pass, those not repeated and those that did not fail again."""
    rows = f.db.all("""select item, bool_or(attempt = 1 and outcome = 'fail') as failed, count(*) filter (where attempt > 1 and outcome = 'pass') as passed, count(*) filter (where attempt > 1 and outcome in ('pass', 'fail')) as n
                       from experiment_result where experiment = %s and item is not null group by item, position order by position""", f.experiment["id"])
    weight = lambda r: 2 if not r["n"] else 0 if not r["passed"] else 1 if r["passed"] < r["n"] else 3  # noqa: E731
    hidden = reserved.hidden(f.db, f.company, who)
    return [r["item"] for r in sorted((r for r in rows if r["failed"] and r["item"] not in hidden), key=weight)]


def _piece(f, who):
    """What a draft would change for the cause chosen, if this person may: a piece or, if there is none yet, a new article."""
    cause = f.row and f.row["cause"]
    if cause not in ("missing", "topic", "card", "country"):
        return None
    kind, id = ("topic", f.topic) if cause == "topic" else (f.kind, f.first["card"])
    if not id:
        return {"new": True} if people.somewhere(who, "propose") else None
    return _changes(f, who, kind, id)


def _changes(f, who, kind, id):
    """The piece, if this person may change it in a draft."""
    documents, cards = drafts._cards(f.db, drafts.active(f.db, f.company))
    card = cards.get(kind, {}).get(id)
    return {"kind": kind, "card": id} if card and kind in EDITED and may_change(who, kind, card["_dep"], documents["company"]["markets"]) else None


def _price(f):
    """About how much a conversation costs with the model of the experiment, by its last run, or None."""
    found = next((m for m in evaluate.choices(experiments.history(f.db, f.company)) if m["model"] == f.experiment["model"]), None)
    return found["each"] if found and not found["guess"] else None


def _engine(f):
    """The model that is asked: the same that failed."""
    try:
        return {k: v for k, v in evaluate.provider(f.experiment["model"]).items() if k in ("model", "key", "ready")}
    except ValueError:      # an earlier name that no provider has
        return {"model": f.experiment["model"], "key": "", "ready": False}


def _broke(f, who):
    """In which part of the system it broke, as far as code can tell, whether the other times it broke in the same one, and the same question with other models."""
    release, bad = diagnosis.Release(f.db, f.c), [r for r in f.results if r["outcome"] == "fail"]
    found = [diagnosis.one(release, r, f.test and f.test["body"]) for r in bad]
    if not found[0]:
        return None
    other = {k: sum(d is not None and d["layer"] == k for d in found[1:]) for k in diagnosis.LAYERS}
    models = [{"model": x["model"], "experiment": x["experiment"], "passed": (r := x["results"][f.item])["outcome"] == "pass", "broke": (d := diagnosis.one(release, r, f.test["body"])) and d["name"]}
              for x in diagnosis.with_models(f.db, f.experiment, [f.item])]
    piece = found[0]["piece"]
    return {**found[0], "again": {"of": len(found) - 1, "layers": [{"name": diagnosis.LAYERS[k][0], "n": n} for k, n in other.items() if n], "same": other[found[0]["layer"]]},
            "models": models if len(models) > 1 else [], "points_to": diagnosis.points_to({m["model"]: m["passed"] for m in models}), "change": bool(piece and _changes(f, who, piece["kind"], piece["id"])), "kept": f.experiment["release"] is not None}


def get(db, company, who, given):
    people.need(who, "read")
    f = _failure(db, company, who, given)
    row, names, staff, info = f.row, drafts._names(db, company), people.staff(db, company), f.c.info
    going, language = runs.current(Probing), f.c.languages["languages"].get(f.language, f.language)
    topics = drafts._cards(db, f.c.release)[1]["topic"]
    called = lambda id: {"id": id, "name": topics[id]["name"] if id in topics else id.replace("-", " ").replace("_", " ")}  # noqa: E731
    correct, order, can, closed = row and row["correct_for_customer"], _others(f, who), _can(who, f), bool(row and row["closed"])
    passing = next((r for r in f.results if r["outcome"] == "pass"), None)
    result = {
        "experiment": f.experiment["id"], "item": f.item, "asked": f.first["asked"], "kind": f.first["kind"], "market": info["markets"].get(f.market, {}).get("name"), "language": language,
        **{k: v for k, v in _attempts(f.results[1:]).items()}, "place": order.index(f.item) + 1, "failed": len(order), "next": order[(order.index(f.item) + 1) % len(order)] if len(order) > 1 else None,
        "replies": [{k: r[k] for k in ("attempt", "outcome", "reply", "problems", "trace", "opened", "expected_topic")} for r in f.results], "passing": passing and passing["attempt"],
        "names": {"topics": {id: called(id)["name"] for r in f.results for id in (*r["opened"], r["expected_topic"]) if id}, "markets": {k: m["name"] for k, m in info["markets"].items()}, "languages": f.c.languages["languages"]},
        "state": row["state"] if row else "new", "updated": row and row["updated"].isoformat(), "can": can and not closed, "reads": _reads(who, f) and not closed, "correct": correct,
        "has": {"name": names.get(row["assigned"], row["assigned"]) if row["assigned"] else "Quality", "mine": row["assigned"] == who.id} if row and row["state"] in ("looking", "assigned") else None, "reader": row and names.get(row["reader"], row["reader"]),
        "readers": [p.name for p in _readers(db, who, f)][:1], "test": f.now and {"id": f.item, "active": f.now["state"] == "active"},
        "facts": {"opened": [called(t) for t in f.first["opened"]], "expected": f.topic and called(f.topic), "right": f.topic in f.first["opened"] if f.topic else None, "delivered": _delivered(f, f.first),
                  "looks": f.test and _looks(f.test), "changed": bool(f.now and f.test and f.now["version"] != f.test["version"]), "card": _text_of(f), "lost": f.first["card"] if not f.card else None, "published": f.experiment["release"] is None},
        "checks": {k: {"why_not": _why_not(f, k), "last": _probe(f, k, going, names)} for k in ("text", *CHECKS)}, "times": setting(db, company, "tests.repeat_failure"), "each": _price(f), "engine": _engine(f), "busy": runs.busy(),
        "passed": _passed(f), "runs": _runs(f), "closed": closed and {"how": row["state"], "why": row["closed_why"], "at": row["closed"].isoformat(), "experiment": row["closed_by_experiment"]},
        "done": _done(f, names), "broke": _broke(f, who)}
    if correct == "no":
        chosen = row["cause"] and {"id": row["cause"], "name": CAUSES[row["cause"]], "why": row["cause_why"], "notice": _stays(f, staff, who)}
        result |= {"proposed": result["broke"] and PROPOSED.get(result["broke"]["layer"]), "cause": chosen, "causes": [{"id": k, "name": v, "against": _against(f, k), "to": (_takes(f, staff, who, k)[0] or types.SimpleNamespace(name="Quality")).name} for k, v in CAUSES.items()],
                   "draft": _piece(f, who) if not closed else None, "opened_draft": db.one("select id, title, state from draft where id = %s", row["draft"]) if row["draft"] else None}
    return result


def _stays(f, staff, who):
    """Why a failure with a cause has nobody, to say it on the page."""
    if f.row["assigned"] or f.row["closed"]:
        return None
    back = _returned(f.db, f.row["id"])
    if back:
        return f"{next((p.name for p in staff if p.id == back['person']), back['person'])} says that it is not theirs: “{back['body']['why']}”. It is with Quality."
    return f"{_takes(f, staff, who, f.row['cause'])[1] or 'Whoever had it is not here any more.'} It stays with Quality."


def _returned(db, id):
    """The last thing that was done with a failure, if it was to return it."""
    last = db.one("select person, what, body from record where about_kind = 'failure' and about_id = %s and what in ('returned a failure', 'chose the cause of a failure') order by id desc limit 1", str(id))
    return last if last and last["what"] == "returned a failure" else None


def _looks(test):
    """What a test looks for, as the page shows it: [name, values]."""
    b = test["body"]
    if test["kind"] == "questions":
        return [[name, [wording.named(x) for x in b[k]]] for k, name in (("must", "It has to say"), ("must_not", "It must not say")) if b.get(k)] + ([["It has to", ["admit that it does not know"]]] if b.get("no_answer") else []) + (
            [["It must not give", ["figures of other countries"]]] if b.get("not_offered") else [])
    if test["kind"] == "cases":
        return [["Action", [b["action"].replace("-", " ")]], ["Result", [b["expect"].replace("_", " ")]], *([["Team", [b["to"].replace("-", " ")]]] if b.get("to") else [])]
    return [["A person", ["does not come in" if "rule" not in b else f"{'has the conversation passed' if b['expect'] == 'pass' else 'is offered'}: {b['rule'].replace('-', ' ').replace('_', ' ')}"]]]


def _runs(f):
    """The experiments where it has failed since the failure was opened."""
    if not f.row:
        return [f.experiment["id"]]
    return [r["id"] for r in f.db.all("""select e.id from experiment_result x join experiment e on e.id = x.experiment where e.company = %s and e.purpose = 'run' and x.item = %s and x.attempt = 1 and x.outcome = 'fail' and e.id >= least(%s, %s)
                                        and (%s::timestamptz is null or e.started <= %s) order by e.id""", f.company, f.item, f.row["first_experiment"], f.experiment["id"], f.row["closed"], f.row["closed"])]


def _done(f, names):
    rows = f.db.all("select at, person, what, body from record where company = %s and about_kind = 'failure' and about_id = %s order by id desc limit 50", f.company, str(f.row["id"])) if f.row else []
    return [{"at": r["at"].isoformat(), "by": names.get(r["person"], r["person"]), "what": r["what"], "detail": r["body"].get("says"), "why": r["body"].get("why")} for r in rows]


# ---- What people do

@contextlib.contextmanager
def _changing(db, company, who, given, allowed=_can):
    """The failure, locked. Without a row, because the run was before there were failures or did not finish, it is opened now."""
    f = _failure(db, company, who, given)
    if not allowed(who, f):
        raise NotAllowed("Only Quality, the owner of the piece and whoever has the failure can do this.")
    with db.tx() as c:
        if not f.row:
            c.execute("insert into failure (company, item, first_experiment) values (%s, %s, %s) on conflict do nothing", (company, f.item, f.experiment["id"]))
        row = c.execute("select * from failure where company = %s and item = %s and " + ("id = %s" if f.row else "closed is null and %s::text is null") + " for update", (company, f.item, f.row and f.row["id"])).fetchone()
        if not row:
            raise Changed("Somebody has changed this failure meanwhile.")
        if f.row and given.get("was") != row["updated"].isoformat():
            raise Changed("Somebody has changed this failure meanwhile.")
        if row["closed"]:
            raise Mistake("This failure is closed.")
        f.row = row
        yield c, f


def _set(c, who, f, what, body=None, **values):
    """Values for the failure and a line in the record."""
    c.execute(f"update failure set {', '.join(f'{k} = %s' for k in values)}, updated = clock_timestamp() where id = %s", (*values.values(), f.row["id"]))
    people.note(c, f.company, who, what, "failure", f.row["id"], {"item": f.item, "experiment": f.experiment["id"], **(body or {})})


def _why(given, needed):
    value = given.get("why")
    if value is not None and not isinstance(value, str):
        raise Mistake(drafts.ODD, "why")
    value = drafts.clean(value or "", one_line=False)
    if needed and not value:
        raise Mistake(needed, "why")
    if len(value) > LONGEST:
        raise Mistake(f"That is too long: {LONGEST:,} letters at most.", "why")
    return value


def answer(db, company, who, given):
    """Whether the reply that does not pass is correct for the customer. `ask`: they do not know, and somebody who reads the language is asked."""
    correct = one_of(given, "correct", ("yes", "no", "unknown"), drafts.ODD)
    if not correct:
        raise Mistake("Say whether it is correct for the customer.", "correct")
    with _changing(db, company, who, given, lambda who, f: _can(who, f) or _reads(who, f)) as (c, f):
        reading, values = _reads(who, f) and not _can(who, f), {"correct_for_customer": correct, "state": "looking", "reader": None}
        ask = given.get("ask") is True and correct == "unknown"
        if ask:
            readers = _readers(db, who, f)
            if reading or not readers:
                raise Mistake(f"Nobody else here reviews texts in {f.c.languages['languages'].get(f.language, f.language)}. The failure stays open.", "correct")
            values["reader"] = readers[0].id
        if correct != "no" or f.row["correct_for_customer"] != "no":
            values |= {"cause": None, "cause_why": "", "assigned": f.row["assigned"] if reading else who.id if correct == "unknown" else None}
        else:
            values["state"] = f.row["state"]      # it said so already: whoever has it keeps it
        _set(c, who, f, "asked for a reading of a reply" if ask else "said whether a reply is correct for the customer",
             {"says": f"To {readers[0].name}" if ask else {"yes": "It is correct", "no": "It is not correct", "unknown": "They do not know"}[correct]}, **values)
    return get(db, company, who, given)


def cause(db, company, who, given):
    """Where a person thinks that it broke. It goes to whoever can correct it."""
    chosen = one_of(given, "cause", CAUSES, "There is no such cause.")
    if not chosen:
        raise Mistake("Say where you think it broke.", "cause")
    with _changing(db, company, who, given) as (c, f):
        if f.row["correct_for_customer"] != "no":
            raise Mistake("Say first whether the reply is correct for the customer. A cause is only looked for when it is not.", "correct")
        against = _against(f, chosen)
        why = _why(given, f"{against}. If you still think so, say why." if against else None)
        person, _ = _takes(f, people.staff(db, company), who, chosen)
        _set(c, who, f, "chose the cause of a failure", {"says": f"{CAUSES[chosen]}. {f'It goes to {person.name}' if person else 'It stays with Quality'}", **({"why": why} if why else {})},
             cause=chosen, cause_why=why, assigned=person and person.id, state="assigned" if person and chosen != "unknown" else "looking")
    return get(db, company, who, given)


def return_(db, company, who, given):
    """It is not theirs. It goes back to Quality with the reason."""
    with _changing(db, company, who, given, lambda who, f: bool(f.row) and f.row["assigned"] == who.id and f.row["state"] == "assigned") as (c, f):
        _set(c, who, f, "returned a failure", {"why": _why(given, "Say why it is not yours.")}, assigned=None, state="looking")
    return get(db, company, who, given)


def close(db, company, who, given):
    """Closed by hand. If the question fails again, another failure is opened."""
    with _changing(db, company, who, given) as (c, f):
        why = _why(given, "Say why it is closed.")
        _set(c, who, f, "closed a failure by hand", {"why": why}, state="accepted", closed_why=why, closed=datetime.datetime.now(datetime.UTC))
    return get(db, company, who, given)


def draft(db, company, who, given):
    """Opens a draft with the piece that the cause points to or, with `seen`, the one where code sees that it broke. What the failure is about goes with it."""
    with _changing(db, company, who, given) as (c, f):
        if given.get("seen") is True:
            found = (_broke(f, who) or {}).get("piece")
            piece = found and _changes(f, who, found["kind"], found["id"])
        else:
            piece = _piece(f, who)
        if not piece or "card" not in piece:
            raise NotAllowed("There is no piece here that you can change.")
        last = db.one("select coalesce(max(id), 0) as n from draft")["n"]
        id = drafts.open_(db, company, who, piece)["id"]
        c.execute("update draft set origin = 'failure' where id = %s and id > %s and author = %s", (id, last, who.id))      # not if they already had one with this piece
        _set(c, who, f, "opened a draft from a failure", {"draft": id}, draft=id)
    return {"id": id, **piece}


def probe(db, company, who, given):
    """Checks the saved replies with the test as it is now, which is free, or asks the model again in other conditions."""
    kind = one_of(given, "kind", ("text", *CHECKS), "There is no such check.")
    if not kind:
        raise Mistake(drafts.ODD, "kind")
    if kind != "text" and runs.busy():
        raise Mistake("Some tests are already running. Wait until they finish, or stop them.")
    with _changing(db, company, who, given) as (c, f):
        if why := _why_not(f, kind):
            raise Mistake(why, "kind")
        if kind != "text" and not (engine := _engine(f))["ready"]:
            raise Mistake(f"{engine['key'] or engine['model']} is not set, so the model cannot be called.")
        if kind == "text":
            again = [{"attempt": r["attempt"], "was": r["outcome"], "reply": r["reply"], "trace": [], "problems": p, "outcome": "fail" if p else "pass"}
                     for r in f.results if r["outcome"] in ("pass", "fail") for p in [evaluate.checked_again(f.c, f.now["kind"], f.now["body"], r)]]
            c.execute("update failure set probe = probe || %s where id = %s", (as_jsonb({"text": {"at": datetime.datetime.now(datetime.UTC).isoformat(), "by": who.id, "version": f.now["version"], "replies": again}}), f.row["id"]))
        else:
            people.note(c, company, who, "asked again to look for the cause of a failure", "failure", f.row["id"], {"item": f.item, "check": kind, "says": {"topic": "Opening the right topic", "card": "With this card only", "confirm": "To confirm that it is solved"}[kind]})
    if kind != "text":
        times, later = setting(db, company, "tests.repeat_failure"), _passed(f) if kind == "confirm" else None
        runs.begin(lambda: Probing(f, f.row["id"], kind, who, times, later))
    return get(db, company, who, given)


def stop(db, company, who, given):
    f, going = _failure(db, company, who, given), runs.current(Probing)
    if not _can(who, f):
        raise NotAllowed(people.NO)
    if going and f.row and going.id == f.row["id"]:
        going.stopped = True      # those already talking finish
    return {}


# ---- The list of each person

def waiting(db, company, who):
    """The failures that somebody has to look at: theirs, those that they were asked to read and, for Quality, those that nobody else has."""
    quality = people.somewhere(who, "sign_test")
    rows = db.all("""select f.*, x.experiment, x.asked, x.language, x.market, x.kind as test, x.card from failure f join lateral (
                         select * from experiment_result where item = f.item and attempt = 1 and outcome = 'fail' and experiment in (select id from experiment where company = f.company and purpose = 'run') order by experiment desc limit 1) x on true
                     where f.company = %s and f.closed is null and (f.assigned = %s or f.reader = %s or %s and f.assigned is null and f.state = 'looking') order by f.updated""", company, who.id, who.id, quality)
    names, hidden = drafts._names(db, company) if rows else {}, reserved.hidden(db, company, who) if rows else ()
    for r in (r for r in rows if r["item"] not in hidden):
        back = _returned(db, r["id"]) if not r["assigned"] and r["cause"] else None
        yield {"what": "failure", "experiment": r["experiment"], "item": r["item"], "title": r["asked"], "at": r["updated"].isoformat(), "kinds": [KIND.get(r["test"], "article")] if r["card"] else [], "markets": [r["market"]] if r["market"] else [], "language": r["language"], "reading": r["reader"] == who.id,
               "correct": r["correct_for_customer"], "cause": r["cause"] and CAUSES[r["cause"]], "why": r["cause_why"], "back": back and {"by": names.get(back["person"], back["person"]), "why": back["body"]["why"]}}


CALLS = {"failure_get": get, "failure_answer": answer, "failure_cause": cause, "failure_probe": probe, "failure_stop": stop, "failure_return": return_, "failure_close": close, "failure_draft": draft}
