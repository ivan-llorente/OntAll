"""What would have happened with another rule: the gate again, with the values that it saw in the last days. No model is called.
A decision whose values are not kept, or that needs one that nobody looked at, cannot be checked, and it says so: nothing is ever supposed."""
import collections
import dataclasses
import hashlib
import itertools
import json

from assistant.db import as_jsonb
from assistant.loading import check

from . import drafts, people, risk, rules
from .content import number, title
from .errors import Changed, Mistake, NotAllowed
from .wording import OWN

DAYS = 90
MOST = 5000            # decisions that are looked at, the last ones
SHOWN = 20             # cases that a person classifies. With more, a sample
FEW = 20               # with fewer decisions than these, they prove little
SAMPLE = 5             # cases that whoever signs classifies
NOT_ASKED = ("escalated", "still_checking", "changed", "stopped", "not_available")      # what was refused to everybody or without asking the gate: it says nothing about a rule
RANK = {"denied": 0, "to_a_person": 1, "to_the_app": 2, "needs_data": 3, "needs_verification": 3, "needs_confirmation": 3, "needs_second_signature": 3, "allowed": 3}
SAID = {"allowed": "Allowed", "to_the_app": "To sign in the app", "to_a_person": "A person has to do it", "needs_data": "It asks for what is missing",
        "needs_verification": "Allowed, after proving who they are", "needs_confirmation": "Allowed, after confirming it", "needs_second_signature": "Allowed, with a second signature", "denied": "Refused"}
ODD = "The server did not understand what the page sent."


class Gone:
    """A datum that was not kept. Whoever compares it cannot decide."""
    def _no(self, *_):
        raise KeyError("not kept")
    __eq__ = __ne__ = __lt__ = __le__ = __gt__ = __ge__ = _no
    __hash__ = None


GONE = Gone()


# ---- The rules that change

def only(edits):
    return {k: e for k, e in edits.items() if k[0] in rules.EDITED}


def actions(old, new, edits):
    """The actions that decide something else with these edits, or could."""
    found = {id for kind, id in only(edits) if kind == "action"}
    return sorted(found | {a["id"] for kind, id in only(edits) if kind == "policy" for cards in (old, new) for a in rules.users(cards, id)})


def few(cards, action):
    """The cards that the gate needs for one action, so that asking it many times is quick."""
    card = cards["action"].get(action)
    used = {p for part in (card or {}, *(card or {}).get("by_market", {}).values()) for p in part.get("policies") or []}
    return {"action": {action: card} if card else {}, "policy": {p: cards["policy"][p] for p in used if p in cards["policy"]}, "article": {}, "topic": {}}


def _before(cards, edits):
    """The cards as they were before the edits. For a change that is already published, those of now are not."""
    cards = {**cards, **{kind: dict(cards[kind]) for kind in rules.EDITED}}
    for (kind, id), e in only(edits).items():
        cards[kind].pop(id, None)
        cards[kind] |= {id: e["before"]} if e["before"] else {}
    return cards


def content_of(published, cards, edits):
    """A mark of the rules, those published and those of the draft: a replay counts while it is the same."""
    all_ = [[a, few(published, a), few(cards, a)] for a in actions(published, cards, edits)]
    return hashlib.sha256(json.dumps(all_, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()


# ---- One decision, asked again

@dataclasses.dataclass
class Decision:
    """What there is of a decision to ask it again. `ways`: what is not known of it for sure, with each value that it could have."""
    action: str
    who: str                  # customer or agent
    values: dict
    ways: list
    target: str = "x"
    signed: str | None = None         # who gave the second signature, if there was one
    autonomy: dict | None = None      # what the chat did by itself for that customer that day. It is not a rule, so it is the same before and after the change


def asked(model, cards, d, verification, confirmed, foreign=False):
    """The gate's answer, or nothing if a datum is not there."""
    card = cards["action"].get(d.action)
    if not card:
        return None
    of = lambda origin: {k.partition(".")[2]: v for k, v in d.values.items() if k.partition(".")[0] == origin}  # noqa: E731
    market = d.values.get("customer.market")
    if market is None:
        return None
    customer, thing = {**of("customer"), "owner": "x"}, {**of(card["target"]), "owner": "x"}
    state = {"customer": {"x": customer}, **({card["target"]: {"x": thing}} if card["target"] != "customer" else {}), "agent": {"x": {"department": None if foreign else card["_dep"], "market": market, **of("agent")}}}
    case = {"action": d.action, "target": "x", "customer": "x", "parameter": of("parameter"), "confirmed": confirmed, "verification": verification, "language": d.values.get("conversation.language", GONE), **({"agent": "x"} if d.who == "agent" else {}), **({"autonomy": d.autonomy} if d.autonomy else {}), **({"signed": {"by": d.signed, "id": None}} if d.signed else {})}
    try:
        return check.gate(model, cards, state, case)
    except (KeyError, TypeError):
        return None


def way(a, b):
    """What changes for the customer between two answers of the gate."""
    x, y = RANK[a[0]], RANK[b[0]]
    return "allowed" if y > x else "refused" if y < x else "same" if a[0] == b[0] else "other"


def compared(d, was, now):
    """[(way, before, after)] of a decision, the only one there can be, or nothing if it cannot be known. `was` and `now`: (model, cards)."""
    found = {}
    for options in d.ways:
        a, b = asked(*was, d, *options), asked(*now, d, *options)
        if not a or not b:
            return None
        found.setdefault(way(a, b), (a, b))
    return next(((k, *v) for k, v in found.items()), None) if len(found) == 1 else None


def rebuilt(row, values, model, cards):
    """A decision as it was, or nothing if what is kept of it does not give the same answer with the rules of its day."""
    steps = {s["check"]: s for s in row["steps"]}
    if not values.get("customer.market"):
        return None
    d = Decision(row["action"], steps.get("assistant", {}).get("left") or "customer", values, [])
    if "autonomy" in steps:
        d.autonomy = {"on": True, "chat": steps["autonomy"]["chat"]}
    d.signed = steps.get("second_signature", {}).get("signed_by")
    proof, level = steps.get("confirmation", {}).get("holds"), steps.get("level", {}).get("holds")
    ways = itertools.product([values["conversation.verification"]] if "conversation.verification" in values else ["none", "basic", "strong"], [True, False] if proof is None else [proof],
                             [False] if d.who == "customer" or level or "agent.department" in values else [False, True])
    d.ways = [w for w in ways if (r := asked(model, cards, d, *w)) and (r[0], r[1]) == (row["result"], row["rule"])]
    return d if d.ways else None


# ---- All the decisions of the last days

def _rows(db, company, names):
    """The decisions about those actions, one for each thing that was tried: asking for what was missing, for a yes, and doing it, is one."""
    rows = db.all("""select e.id, e.at, e.conversation, e.body->>'action' as action, e.body->>'target' as target, e.body->>'result' as result, e.body->>'rule' as rule, e.body->'steps' as steps, c.release, c.number
                     from event e join conversation c on c.id = e.conversation join release r on r.id = c.release
                     where r.company = %s and c.space = %s and not c.test and e.body->>'kind' = 'decision' and e.body->>'action' = any(%s) and e.body->>'rule' <> all(%s) and e.at > now() - %s * interval '1 day'
                     order by e.id desc limit %s""", company, company, names, list(NOT_ASKED), DAYS, MOST + 1)
    values = {}
    for v in db.all("select event, name, value from gate_value where event = any(%s) and expires > now() order by event, position", [r["id"] for r in rows]):
        values.setdefault(v["event"], {})[v["name"]] = v["value"]
    last = {}
    for r in rows[:MOST]:
        r["values"] = values.get(r["id"], {})
        asked_for = sorted((k, str(v)) for k, v in r["values"].items() if k.startswith("parameter."))
        last.setdefault(json.dumps([r["conversation"], r["action"], r["target"], asked_for, RANK.get(r["result"]) == 0]), r)
    return list(last.values()), len(rows) > MOST


def _rules_of(db, release, names):
    """The rules with which a conversation was decided."""
    cards = {"action": {}, "policy": {}}
    for r in db.all("select kind, id, body from source_card where release = %s and kind in ('action', 'policy')", release):
        cards[r["kind"]][r["id"]] = r["body"]
    return db.one("select body from document where release = %s and name = 'model'", release)["body"], {a: few(cards, a) for a in names}


def _told(cards, market, action, answer):
    """An answer of the gate, for the page: what happened, and what the customer hears if it was refused."""
    result, rule, _ = answer
    card = risk.in_market(cards["action"].get(action), market)
    policy = risk.in_market(cards["policy"].get(rule), market)
    text = policy["if_fails"] if policy else (card or {}).get("say_if_not") if rule.startswith("condition ") else None
    return {"result": result, "rule": rule, "says": SAID[result], "text": text if result == "denied" else None}


def _sample(cases, answered):
    """At most 20, of situations as different as possible: one of each before the second of any. Those already answered go first."""
    groups = collections.OrderedDict()
    for x in sorted(cases, key=lambda x: x["key"] not in answered):
        groups.setdefault(x["group"], []).append(x)
    return [x for turn in itertools.zip_longest(*groups.values()) for x in turn if x][:SHOWN]


def _looks_at(cards, action, market):
    """The conditions of an action in a country, with those of its policies."""
    card = risk.in_market(cards["action"].get(action), market)
    return rules._all_of(cards, market, card) if card else []


def _changed_data(old, new, action, market):
    """The data of the conditions that change."""
    a, b = _looks_at(old, action, market), _looks_at(new, action, market)
    return list(dict.fromkeys(x for c in [*(c for c in a if c not in b), *(c for c in b if c not in a)] for x in c[::2] if rules.is_datum(new, x)))


def invented(documents, old, new, edits):
    """Decisions that nobody has made, at both sides of each limit that changes: 0, 1 and 2 deferrals. Everything else in them meets the rules."""
    markets, model, found = documents["company"]["markets"], documents["model"], {}
    for action in actions(old, new, edits):
        for m in markets:
            a, b = _looks_at(old, action, m), _looks_at(new, action, m)
            card = risk.in_market(new["action"].get(action), m)
            if not card or risk.in_market(old["action"].get(action), m) is None:
                continue
            fine = {"customer.market": m, **{f"parameter.{p}": 1 if how in ("amount", "number") else "x" for p, how in card["parameters"].items()}}
            for datum, how, x in [*b, *a]:
                other = rules.is_datum(new, x)
                fine[datum] = fine.setdefault(x, 1) if other else x[0] if how == "in" else (not x if isinstance(x, bool) else x + 1 if isinstance(x, (int, float)) else "another") if how == "!=" else x
            moves = [{}]
            for datum, how, x in [c for c in [*a, *b] if (c in a) != (c in b)]:
                if rules.is_datum(new, x):
                    continue
                if isinstance(x, (int, float)) and not isinstance(x, bool):
                    moves += [{datum: v} for v in (x - 1, x, x + 1) if v >= 0]
                elif isinstance(x, bool):
                    moves += [{datum: v} for v in (True, False)]
                elif datum.endswith(".state"):
                    moves += [{datum: s} for s in new["concept"][datum.partition(".")[0]]["states"]]
                else:
                    moves += [{datum: v} for v in (x if isinstance(x, list) else [x])]
            for move in moves if len(moves) == 1 else moves[1:]:
                values = {**fine, **move}
                d = Decision(action, card.get("only") or "customer", values, [("strong", True, False)])
                r = compared(d, (model, few(old, action)), (model, few(new, action)))
                if r and r[0] != "same":
                    data = list(move) or []
                    key = json.dumps(["invented", action, r[0], move or values], sort_keys=True)
                    if key not in found:      # the same in another country is the same case
                        found[key] = {"key": key, "event": None, "reference": None, "action": action, "market": m, "invented": situation(documents, new, action, values, data, bool(data)), "way": r[0],
                                      "before": _told(old, m, action, r[1]), "after": _told(new, m, action, r[2]), "group": key}
    return list(found.values())


def situation(documents, cards, action, values, first=(), rest=True):
    """A decision in words, without who it was: "Defer an instalment, in Portugal: deferrals this year 1, missed instalments 0". A text that somebody wrote is not told."""
    card, shown = cards["action"].get(action) or {}, []
    known = {x for m in documents["company"]["markets"] for c in _looks_at(cards, action, m) for x in c[::2] if rules.is_datum(cards, x)} | {f"parameter.{p}" for p, how in card.get("parameters", {}).items() if how in ("amount", "number")} | set(first)
    for datum in dict.fromkeys([*first, *sorted(known)]):
        v = values.get(datum)
        if v is None or datum == "customer.market" or isinstance(v, str) and not datum.endswith(".state") or not rest and first and datum not in first:
            continue
        shown.append(f"{rules._field(datum)} {rules.value(v)}")
    where = documents["company"]["markets"].get(values.get("customer.market"), {}).get("name")
    return f"{card.get('name', action)}{f', in {where}' if where else ''}{': ' + ', '.join(shown) if shown else ''}"


def replayed(db, company, documents, old, new, edits, answered=()):
    """All of it: {"figures": {total, same, allowed, refused, other, unknown}, "cases": [...], "more"}."""
    names, model = actions(old, new, edits), documents["model"]
    rows, more = _rows(db, company, names)
    theirs, was, now, cases, figures = {}, {a: few(old, a) for a in names}, {a: few(new, a) for a in names}, [], collections.Counter()
    for row in rows:
        if row["rule"] == "ownership":      # it was not theirs, whatever the rule says
            figures["same"] += 1
            continue
        if row["release"] not in theirs:
            theirs[row["release"]] = _rules_of(db, row["release"], names)
        action, (its_model, its_cards) = row["action"], theirs[row["release"]]
        d = rebuilt(row, row["values"], its_model, its_cards[action]) if row["steps"] else None
        r = d and compared(d, (model, was[action]), (model, now[action]))
        figures[r[0] if r else "unknown"] += 1
        if r and r[0] != "same":
            m = row["values"]["customer.market"]
            data = _changed_data(old, new, action, m)
            cases.append({"key": f"event {row['id']}", "event": row["id"], "reference": str(row["number"]), "invented": None, "way": r[0], "action": action, "market": m, "before": _told(old, m, action, r[1]), "after": _told(new, m, action, r[2]),
                          "group": (r[0], action, m, *(str(row["values"].get(x)) for x in data))})
    cases = _sample(cases, answered)
    if sum(figures.values()) - figures["unknown"] < FEW:
        cases += invented(documents, old, new, edits)[:SHOWN]
    return {"figures": {k: figures[k] for k in ("same", "allowed", "refused", "other", "unknown")} | {"total": sum(figures.values())}, "cases": cases, "more": more}


# ---- The replay of a draft

def _all(db, draft, edits):
    """The documents, and the cards that are published and those of the draft."""
    documents, published = drafts._cards(db, drafts.active(db, draft["company"]))
    return documents, published, drafts._with(published, edits)


def last(db, draft, content=None):
    return db.one("select * from replay where draft = %s and (%s::text is null or content = %s) order by id desc limit 1", draft, content, content)


def sent(db, request):
    """The one that goes with a request for a signature."""
    return db.one("select * from replay where request = %s order by id desc limit 1", request)


def run(db, company, who, draft):
    """Asks the gate again and saves what it says. What this draft's writers had answered stays in the cases that change in the same way."""
    edits = drafts._edits(db, draft["id"])
    if not only(edits):
        raise Mistake("This draft does not change any rule.")
    documents, published, cards = _all(db, draft, edits)
    if wrong := drafts._problems(documents, cards, edits, company):
        raise Mistake("It cannot be tried yet. " + " ".join(p["text"] for p in wrong[:3]))
    content = content_of(published, cards, edits)
    before = {(r["key"], r["way"], r["before"]["result"], r["after"]["result"]): r for r in db.all("select c.* from replay_case c join replay r on r.id = c.replay where r.draft = %s and c.wanted is not null order by c.replay", draft["id"])}
    found = replayed(db, company, documents, published, cards, edits, {k[0] for k in before})
    with db.tx() as c:
        now = c.execute("select revision, state from draft where id = %s for update", (draft["id"],)).fetchone()
        if now["revision"] != draft["revision"] or now["state"] not in drafts.OPEN:
            raise Changed("The draft has changed meanwhile. Look at it again.", {"revision": now["revision"]})
        id = c.execute("""insert into replay (draft, revision, content, since, until, total, same, allowed, refused, other, unknown, more, by)
                          values (%(draft)s, %(revision)s, %(content)s, now() - %(days)s * interval '1 day', now(), %(total)s, %(same)s, %(allowed)s, %(refused)s, %(other)s, %(unknown)s, %(more)s, %(by)s) returning id""",
                       {"draft": draft["id"], "revision": draft["revision"], "content": content, "days": DAYS, **found["figures"], "more": found["more"], "by": who.id}).fetchone()["id"]
        for n, x in enumerate(found["cases"], 1):
            said = before.get((x["key"], x["way"], x["before"]["result"], x["after"]["result"])) or {}
            c.execute("insert into replay_case (replay, n, event, reference, invented, key, way, before, after, wanted, by, at) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                      (id, n, x["event"], x["reference"], x["invented"], x["key"], x["way"], as_jsonb(x["before"]), as_jsonb(x["after"]), said.get("wanted"), said.get("by"), said.get("at")))
        people.note(c, company, who, "tried a rule with past decisions", "draft", draft["id"], {"revision": draft["revision"], **found["figures"]})
    return id


def classify(db, company, who, draft, answers):
    """What whoever writes the change says of each case: whether it is what they wanted."""
    row = last(db, draft["id"], content_of(*_all(db, draft, edits)[1:], edits) if (edits := drafts._edits(db, draft["id"])) else "")
    if not row:
        raise Changed("The rule has changed since it was tried. Try it again.")
    with db.tx() as c:
        if c.execute("select state from draft where id = %s for update", (draft["id"],)).fetchone()["state"] not in drafts.OPEN:
            raise Changed("It is already waiting for a signature. Withdraw it to change an answer.")
        for n, wanted in _answers(answers).items():
            if not c.execute("update replay_case set wanted = %s, by = %s, at = now() where replay = %s and n = %s", (wanted, who.id, row["id"], n)).rowcount:
                raise Mistake(ODD, "answers")
        people.note(c, company, who, "classified the cases of a rule", "draft", draft["id"], {"replay": row["id"], "cases": len(answers)})


def _answers(given):
    if not isinstance(given, dict) or not given or not all(isinstance(n, str) and n.isdecimal() and len(n) < 4 and isinstance(x, bool) for n, x in given.items()):
        raise Mistake(ODD, "answers")
    return {int(n): x for n, x in given.items()}


def view(db, row, who, documents, published, cards, author=True):
    """A replay for the page. The number of a conversation is only for whoever reads conversations."""
    reads, names = people.somewhere(who, "reveal"), drafts._names(db, who.company)
    cases = db.all("select c.*, e.body->>'action' as action from replay_case c left join event e on e.id = c.event where c.replay = %s order by c.n", row["id"])
    values = {}
    for v in db.all("select event, name, value from gate_value where event = any(%s) and expires > now()", [x["event"] for x in cases if x["event"]]):
        values.setdefault(v["event"], {})[v["name"]] = v["value"]

    def said(x):
        if x["invented"]:
            return x["invented"]
        its = values.get(x["event"])
        return situation(documents, cards, x["action"], its, _changed_data(published, cards, x["action"], its["customer.market"])) if its and its.get("customer.market") else "Its data have been deleted, because the time that they are kept has passed."
    return {"id": row["id"], "revision": row["revision"], "at": row["at"].isoformat(), "days": DAYS, "few": row["total"] - row["unknown"] < FEW, "checked": row["total"] - row["unknown"], **{k: row[k] for k in ("total", "same", "allowed", "refused", "other", "unknown", "more")},
            "changes": row["allowed"] + row["refused"] + row["other"],
            "cases": [{"n": x["n"], "reference": x["reference"] if reads else None, "real": not x["invented"], "situation": said(x), "way": x["way"], "before": x["before"], "after": x["after"],
                       **({"wanted": x["wanted"], "by": names.get(x["by"], x["by"])} if author else {})} for x in cases]}


# ---- Whether it can be sent, and the signature

def _wrong_terms(edits, documents):
    """The terms without a definition of the policies that change, with their country if they are only of one."""
    found, markets = {}, documents["company"]["markets"]
    for (kind, id), e in edits.items():
        if kind != "policy" or not e["body"]:
            continue
        for x in rules.undefined(e["body"]):
            found[id, x["term"]] = x["text"]
        for f in drafts.differing(e["before"], e["body"], markets):
            if f.startswith(OWN) and (there := risk.in_market(e["body"], m := f.removeprefix(OWN))):
                for x in rules.undefined(there):
                    found.setdefault((id, x["term"]), f"In {markets[m]['name']}: {x['text']}")
    return list(dict.fromkeys(found.values()))


def ready(db, draft, edits, mine=True):
    """Whether a draft can be sent as far as its rules go, and why not. A change that widens what is allowed, or that code cannot compare, needs every case classified.
    `mine`: whether it is for somebody who has written it. The others are not told what the writers have answered."""
    changes = only(edits)
    if not changes:
        return {"ok": True, "way": None, "reasons": []}
    documents, published, cards = _all(db, draft, edits)
    way, reasons = rules.ways(documents, published, cards, changes)["way"], _wrong_terms(changes, documents)
    row = last(db, draft["id"], content_of(published, cards, edits))
    widens = way in (rules.WIDENS, rules.MIXED)
    if not row:
        reasons += ["It widens what is allowed, so it has to be tried first with what has already happened. Open it in Policies."] if widens else []
    else:
        n = db.one("select count(*) filter (where wanted = false) as wrong, count(*) filter (where wanted is null) as waiting from replay_case where replay = %s", row["id"])
        wrong, waiting = n["wrong"], n["waiting"] if widens else 0
        parts = [*([f"{wrong} case{'' if wrong == 1 else 's'} should not change"] if wrong else []), *([f"{waiting} {'is' if waiting == 1 else 'are'} still to be classified"] if waiting else [])]
        if parts:
            reasons.append(f"{' and '.join(parts)}." if mine else "Whoever writes it has not finished with the cases that change.")
    return {"ok": not reasons, "way": way, "reasons": reasons}


def sent_with(c, draft, request, edits, cards, db):
    """Inside the transaction that sends the draft: whoever signs sees this replay, and not a later one."""
    if not only(edits):
        return
    company = c.execute("select company from draft where id = %s", (draft,)).fetchone()["company"]
    content = content_of(drafts._cards(db, drafts.active(db, company))[1], cards, only(edits))
    c.execute("update replay set request = %s where id = (select max(id) from replay where draft = %s and content = %s)", (request, draft, content))


def _sampled(db, row):
    return [r["n"] for r in db.all("select n from replay_case where replay = %s and wanted is not null order by n limit %s", row["id"], SAMPLE)] if row else []


def _of_signer(db, row, person):
    return {r["n"]: r["wanted"] for r in db.all("select n, wanted from replay_check where replay = %s and person = %s", row["id"], person)} if row else {}


def missing(db, request, person):
    """Whether this person has cases to classify before approving."""
    row = sent(db, request)
    return bool(set(_sampled(db, row)) - _of_signer(db, row, person).keys())


def answer(db, company, who, draft, request, answers):
    """What whoever signs says of the sample, all at once and only once: after it, they see what the writers said."""
    row, given = sent(db, request), _answers(answers)
    if not row or set(given) != set(_sampled(db, row)):
        raise Mistake("Classify all the cases of the sample.", "answers")
    with db.tx() as c:
        for n, wanted in given.items():
            if not c.execute("insert into replay_check (replay, n, person, wanted) values (%s, %s, %s, %s) on conflict do nothing", (row["id"], n, who.id, wanted)).rowcount:
                raise Changed("You have already classified these cases.")
        people.note(c, company, who, "classified a sample of a rule", "draft", draft["id"], {"replay": row["id"], "cases": len(given)})


def for_whoever_signs(db, draft, request, who, documents, cards, edits, authors, can):
    """What a review page says about the rules that change, or nothing. The answers of the writers are not in it until whoever signs has given theirs."""
    changes = only(edits)
    if not changes:
        return None
    cards = drafts._with(cards, changes)
    published = _before(cards, changes)
    ways, markets = rules.ways(documents, published, cards, changes), documents["company"]["markets"]
    row = sent(db, request["id"])
    said, sample = _of_signer(db, row, who.id), _sampled(db, row)
    open_ = who.id in authors or bool(said) or not can
    shown = view(db, row, who, documents, published, cards, open_) if row else None
    if shown:
        for x in shown["cases"]:
            if x["n"] in said:
                x["mine"] = said[x["n"]]
        if not open_:      # neither which ones they said it of, beyond these, nor how many
            shown["cases"] = [x for x in shown["cases"] if x["n"] in sample]
    return {"way": ways["way"], "says": rules.WAYS[ways["way"]], "phases": PHASES if ways["way"] in (rules.WIDENS, rules.MIXED) else None,
            "rules": [{"kind": kind, "id": id, "name": title(kind, e["body"] or e["before"]), "heading": rules.heading(documents, cards, kind, e["before"], e["body"]) if e["body"] else "", "before": rules.sentence(cards, e["before"][rules.CHECKS[kind]]) if e["before"] else None, "after": rules.sentence(cards, e["body"][rules.CHECKS[kind]]) if e["body"] else None,
                       "countries": [{"name": markets[m]["name"], "way": w, "says": rules.WAYS[w], "after": rules.sentence(cards, there[rules.CHECKS[kind]]) if (there := risk.in_market(e["body"], m)) else None} for m, w in ways["markets"][kind, id].items() if w != rules.SAME]} for (kind, id), e in changes.items()],
            "replay": shown, "sample": sample if can and not open_ else [], "signer": bool(said), "waits": bool(can and not open_ and sample)}


PHASES = "It counts as soon as it is published, for whoever the chat already does this by itself. In a country where a person does it, a person goes on doing it: see Autonomy."


def draft_of(db, company, given, name="draft"):
    row = db.one("select * from draft where company = %s and id = %s", company, number(given, name))
    if not row:
        raise Mistake("There is no such draft.", name)
    return row


def need_author(db, who, draft):
    if not drafts.may_ask(who, draft, drafts.authors(db, draft["id"])):
        raise NotAllowed("Only somebody who has written this draft can do this.")
