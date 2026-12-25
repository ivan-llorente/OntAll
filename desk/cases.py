"""The cases that the chat passed to a person: whose each one is, what is known in each one, what can be done and how it ends. What is written to the customer is in replying.py.
What code has checked, what the customer has said and what the AI writes never go together. Whoever does not have the team and the country of a case knows that it exists, and nothing else."""
import datetime
import math

from assistant import attending, changes, complaints, exceptions, hours, requests, stops, tracing
from assistant.agents import provider
from assistant.db import as_jsonb
from assistant.deadlines import COMPLAINT
from assistant.hiding import hide
from assistant.loading import check
from assistant.systems import Systems

from . import conversations, drafts, excepting, leaks, people, second
from .content import number, one_of, release_of, text, title
from .errors import Changed, Missing, Mistake, NotAllowed

NO_NAME = "Somebody who has not signed in"
SENTENCE, NOTE, VALUE, WRITTEN = 500, 1000, 1000, 4000       # letters
WRONG = {"missing": "Information is missing", "not_true": "It is wrong", "not_clear": "It is not clear"}
STATES = {"open": "Open", "for_customer": "Waiting for the customer", "passed": "Passed to another team", "solved": "Solved"}
ELSEWHERE = "This case exists, but it is of another team or country, so you cannot see what is in it."
CODE = ("urgent_visitor", "complaint", "unconfirmed")      # reasons whose summary is always written by code
WRITTEN_BY_CODE = ("Nobody has summed up the conversation.", "Last message: ")
IDENTITY = {"strong": "Identity: strong", "basic": "Identity: signed in", "none": "Without identification"}
FIXED = ("approved_text", "interface")
UNKNOWN = "Deadline not known. Ask Risk"      # of a complaint, if the rules of its country do not give it or nobody has signed them


def systems_of(db, company):
    """With what is published now. The cases are those of the real chat: the experiments have theirs in spaces of their own."""
    return Systems(db, release_of(db, company, drafts.active(db, company)))


class Open:
    """The datum as it is, for whoever has the case."""
    text = whole_text = staticmethod(lambda value: value)


# ---- Whose it is

def handles(who, department, market, markets):
    """Whether it is of their team and country. If nobody knows the country, it is of that team in any of them."""
    return any(people.may(who, "handle_case", department, m) for m in ([market] if market else markets))


def apart(db, conversation):
    """Who took part in what a conversation is about, so they cannot review a complaint about it: {person: what they did and when}. What is done in the complaint itself does not count."""
    rows = db.all("""with own as (select id, assigned, at from support_case where conversation = %s and kind <> %s and not waiting)
        select x.person, bool_or(x.decided) as decided, bool_or(x.signed) as signed, min(x.at) as at from (
            select o.assigned as person, false as decided, false as signed, coalesce((select min(r.at) from record r where r.about_kind = 'case' and r.about_id = o.id and r.person = o.assigned and r.what = 'took a case'), o.at) as at from own o
            union all select m.by, false, false, m.at from case_message m join own on own.id = m.case_id
            union all select a.by, false, false, a.at from case_action a join own on own.id = a.case_id
            union all select r.asked_by, false, false, r.at from exception_request r join own on own.id = r.case_id
            union all select r.decided_by, true, false, r.decided_at from exception_request r join own on own.id = r.case_id
            union all select g.signed_by, false, true, g.decided_at from second_signature g join own on own.id = g.case_id
            union all select v.from_person, false, false, v.at from case_moved v join own on own.id = v.case_id
            union all select v.to_person, false, false, v.at from case_moved v join own on own.id = v.case_id) x
        where x.person is not null group by x.person""", conversation, COMPLAINT)
    return {r["person"]: r for r in rows}


def apart_says(company, market, did):
    at = did["at"].astimezone(hours.zone(company, market) if market else None)
    return f"You {'authorised or refused something in' if did['decided'] else 'signed or refused something in' if did['signed'] else 'attended'} this case on {at.day} {at:%B}."


def _row(db, systems, given):
    value = text(given, "case")
    found = db.one("""select s.*, c.session, c.release, c.number as talk from support_case s join conversation c on c.id = s.conversation where s.space = %s and s.id = %s and not s.waiting""", systems.space, value)
    if not found:
        raise Missing("There is no such case. “Reset data” deletes them.", value, "case")
    return found


class Case:
    """A case, for one person of the staff. It is read whole from the database each time, so it is always as it is now."""

    def __init__(self, db, company, who, given):
        people.need_somewhere(who, "handle_case")
        self.db, self.company, self.who, self.systems = db, company, who, systems_of(db, company)
        self.row = _row(db, self.systems, given)
        self.id, self.body, self.now = self.row["id"], self.row["body"], self.systems.company
        self.market, self.department, self.markets = self.body["market"], self.body["department"], self.now.info["markets"]
        if not handles(who, self.department, self.market, self.markets):
            raise NotAllowed(ELSEWHERE)
        self.agent = who.human_agent if who.human_agent and self.systems.agent(who.human_agent) else None
        self.talk = {"id": self.row["conversation"], "session": self.row["session"]}
        self.session = attending.session_of(self.talk, self.agent)
        self.known = self.body["verification"] != "none" and attending.identified(self.session)      # somebody else may be writing now in a customer's session
        self.things = self.systems.customer_things(self.session.customer) if self.known else {}
        self.says = conversations.Says(db, company, self.now.release, Open)
        self.then = conversations.Says(db, company, self.row["release"], Open)      # what the chat went by
        self.names, self.at = drafts._names(db, company), hours.clock()
        did = apart(db, self.row["conversation"]).get(who.id) if self.row["kind"] == COMPLAINT else None
        self.apart = did and apart_says(self.now.folder, self.market, did)      # why this person cannot review it, if it is a complaint about what they did
        self.language = self.markets[self.market]["main"] if self.market else self.now.model["knowledge_language"]      # of whoever attends it

    def hour(self, moment):
        return changes.hour(self.now.folder, self.market, moment)

    def mine(self):
        """For whoever is going to do something: the case is theirs and nobody has closed it."""
        if self.row["closed"]:
            raise Changed("This case is closed.")
        if not self.agent:
            raise NotAllowed("You are not a human agent in the company's systems, so you can only read the case.")
        if self.apart:
            raise NotAllowed(f"{self.apart} Somebody who did not take part has to review the complaint.")
        if self.row["assigned"] != self.who.id:
            raise NotAllowed(f"{self.names.get(self.row['assigned'], self.row['assigned'])} has this case." if self.row["assigned"] else "Take the case first.")
        return self

    def that_day(self):
        """The company as it was for the customer in that conversation, with the pieces of then."""
        return release_of(self.db, self.company, self.row["release"])

    def customer(self):
        """How to call whoever it is. A name that they said themselves does not say who they are."""
        name = self.known and self.things.get("customer", {}).get(self.session.customer, {}).get("name")
        return name or (self.body["contact"] or {}).get("name") or NO_NAME

    def target(self):
        """The thing that the case is about: (kind, id, thing), or nothing."""
        return next(((kind, id, group[id]) for kind, group in self.things.items() for id in group if id == self.body["target"]), None)

    def called(self, kind, id, thing):
        """A thing of the customer, by the data that say which one it is. Its id, if there are several and nothing else tells them apart."""
        name = self.says.piece("concept", kind)
        if kind == "customer":
            return self.customer()
        own = thing.get("name") or thing.get("shop") or (thing.get("to") if isinstance(thing.get("to"), str) else None)
        return f"{name}, {own}" if own else name if len(self.things.get(kind, {})) == 1 else f"{name} {id}"

    def internal(self):
        return {f"{kind}.{f}" for kind, c in self.now.cards["concept"].items() for f in c.get("internal_data", [])}

    def written(self):
        """The data in which an action leaves the words of whoever asked for it: {kind.datum}. They are read by code, but nobody has checked what they say."""
        found = set()
        for id, action in self.now.cards["action"].items():
            for field, value in self.now.effects.get(id, {}).items():
                if isinstance(value, str) and value.startswith("$") and action["parameters"].get(value[1:]) == "text":
                    found.add(f"{action['target']}.{field}")
        return found


# ---- The list

def list_(db, company, who, given):
    """The open cases of their teams and countries, the urgent ones first. Of the others, only how many there are."""
    people.need_somewhere(who, "handle_case")
    asked = one_of(given, "show", ["mine", "free"], drafts.ODD)
    systems = systems_of(db, company)
    complaints.settle(db, systems.company, systems.space)
    markets, says, names = systems.company.info["markets"], conversations.Says(db, company, systems.company.release, Open), drafts._names(db, company)
    rows = db.all("""select s.*, t.body->>'name' as name, c.session->>'kind' as writes, c.test from support_case s join conversation c on c.id = s.conversation
                     left join thing t on t.space = s.space and t.kind = 'customer' and t.id = s.body->>'customer'
                     where s.space = %s and not s.waiting and s.closed is null and not exists (select 1 from complaint where case_id = s.id and answer is not null) order by s.kind <> 'urgent', s.answer_by nulls last, s.at""", systems.space)
    seen = [r for r in rows if handles(who, r["body"]["department"], r["body"]["market"], markets)]
    chosen = [r for r in seen if not asked or (r["assigned"] == who.id if asked == "mine" else r["assigned"] is None)]
    now = hours.clock()
    asked_for = {r["case_id"]: r for r in db.all("select distinct on (case_id) * from exception_request where case_id = any(%s) and state in ('asked', 'authorised', 'refused', 'another') order by case_id, id desc", [r["id"] for r in seen])}

    def one(r):
        b, due, exception = r["body"], term(r, hours.zone(company, r["body"]["market"]), now), asked_for.get(r["id"])
        return {"id": r["id"], "number": requests.number(r["id"]), "customer": name_of(r), "needs": b["summary_en"], "by_model": not _by_code(b), "words": b["customer_note"] or b["original_words"],
                "language": says.language(b["customer_language"]), "country": says.country(b["market"]), "team": says.team(b["department"]), "kind": r["kind"], "complaint": (b["complaint"] or {}).get("number"), "state": r["state"], "state_says": STATES[r["state"]], "assigned": names.get(r["assigned"], r["assigned"]),
                "mine": r["assigned"] == who.id, "test": r["test"], "due": due_says(r, due), "overdue": bool(due and due["late"]), "exception": exception and excepting.STATES[excepting._state(exception)], "at": r["at"].isoformat()}
    return {"cases": [one(r) for r in chosen], "totals": {"all": len(seen), "mine": sum(r["assigned"] == who.id for r in seen), "free": sum(r["assigned"] is None for r in seen)}, "elsewhere": len(rows) - len(seen), "moved": _moved(db, who, systems, names), "reports": _my_reports(db, company, who, says)}


def name_of(row):
    """How to call the customer of a row of the list. A name that they said themselves does not say who they are."""
    b = row["body"]
    known = b["verification"] != "none" and row["writes"] == "customer"
    return row["name"] if known and row["name"] else (b["contact"] or {}).get("name") or NO_NAME


def _day(day):
    return day and f"{day.day} {day:%B %Y}"


def term(row, where, now):
    """When a case has to be answered, in words: {says, late}. The hour, or the day too if it is not today; how late it is, if it is. A complaint has a whole day. None: without a term, or while the customer has to answer."""
    due = row["answer_by"]
    if not due:
        return None
    if due < now:
        gone = int((now - due).total_seconds() // 60)
        n, unit = (gone // 1440, "day") if gone >= 2880 else (gone // 60, "hour") if gone >= 120 else (max(gone, 1), "minute")
        return {"says": f"{n} {unit}{'' if n == 1 else 's'} late", "late": True}
    if row["due"]:
        return {"says": _day(row["due"]), "late": False}
    there, today = due.astimezone(where), now.astimezone(where).date()
    return {"says": f"{there:%H:%M}" if there.date() == today else f"{there.day} {there:%B}, {there:%H:%M}", "late": False}


def due_says(row, due):
    """The same, for the page. That of a complaint is always told, also when it is not known."""
    return due["says"] if due else UNKNOWN if row["kind"] == COMPLAINT and not row["due"] else None


def _moved(db, who, systems, names):
    """The cases that a supervisor has taken from this person or given to them, until they say that they have seen it."""
    rows = db.all("select v.* from case_moved v join support_case s on s.id = v.case_id where s.space = %s and %s in (v.from_person, v.to_person) and v.by <> %s and not %s = any(v.seen) order by v.id", systems.space, who.id, who.id, who.id)
    named = lambda x: names.get(x, x)      # noqa: E731
    return [{"id": r["id"], "case": r["case_id"] if r["to_person"] == who.id else None, "says": f"{named(r['by'])} has given you the case {requests.number(r['case_id'])}" + (f", which {named(r['from_person'])} had." if r["from_person"] else ".") if r["to_person"] == who.id
             else f"{named(r['by'])} has given your case {requests.number(r['case_id'])} to {named(r['to_person'])}. What you were writing goes with it."} for r in rows]


def moved_seen(db, company, who, given):
    db.run("update case_moved set seen = seen || %s::text where id = %s and %s in (from_person, to_person) and not %s = any(seen)", who.id, number(given, "id"), who.id, who.id)
    return {}


def _by_code(body):
    return body["reason"] in CODE or any(x in body["summary_en"] for x in WRITTEN_BY_CODE)


# ---- What is known

def _checked(case):
    """Everything that was read of the customer now, what the case is about first: ([block], [what somebody wrote], {thing: {datum: value}} to compare it later)."""
    internal, said, blocks, words, read = case.internal(), case.written(), [], [], {}
    target = case.target()
    every = [(kind, id, thing) for kind, group in case.things.items() for id, thing in group.items()]
    for kind, id, thing in sorted(every, key=lambda x: (not target or x[1] != target[1], x[0] != "customer", x[0], x[1])):
        rows = []
        for field, value in thing.items():
            name = f"{kind}.{field}"
            if field == "owner" or kind == "customer" and field == "name":
                continue
            shown = _value(case, kind, field, value)
            if name in said:
                words.append({"what": f"{_named(field)}, in {case.called(kind, id, thing)}" if kind != "customer" else _named(field), "text": str(value)})
                continue
            rows.append({"field": field, "name": _named(field), "value": shown, "internal": name in internal})
            read.setdefault(f"{kind}/{id}", {})[field] = value
        blocks.append({"id": id, "kind": kind, "name": case.called(kind, id, thing), "target": bool(target) and id == target[1], "rows": rows})
    return blocks, words, read


def _named(field):
    return field[:1].upper() + field[1:].replace("_", " ")


def _value(case, kind, field, value):
    if isinstance(value, bool) or value is None:
        return {True: "Yes", False: "No", None: "Nothing"}[value]
    if kind == "customer" and field == "market":
        return case.says.country(value)
    money = any(a["target"] == kind and field in (a.get("shows") or {}).get("money", []) for a in case.now.cards["action"].values())
    if isinstance(value, (int, float)):
        return changes.number(value, "en") + (f"\u00a0{changes.MONEY}" if money else "")
    reason = case.now.group(case.market, "agent", "reason").get(value) if isinstance(value, str) else None
    return f"{str(value).replace('-', ' ')}: {reason['means']}" if reason else str(value)


def _changed(case, read, before):
    """What is not as the page had it: [{thing, name, before, now}]."""
    if not isinstance(before, dict):
        return []
    found = []
    for key in dict.fromkeys([*before, *read]):
        was, now = before.get(key), read.get(key, {})
        kind, _, id = str(key).partition("/")
        if not isinstance(was, dict) and was is not None:
            raise Mistake(drafts.ODD, "before")
        thing = case.things.get(kind, {}).get(id, {})
        for field in dict.fromkeys([*(was or {}), *now]):
            if (was or {}).get(field) != now.get(field):
                found.append({"thing": key, "field": field, "name": f"{_named(field)}, {case.called(kind, id, thing) if thing else id}", "before": _value(case, kind, field, (was or {}).get(field)), "now": _value(case, kind, field, now.get(field))})
    return found


def _events(case):
    """What happened since whoever writes now began to write: before, it was another person."""
    return case.db.all("select id, at, body from event where conversation = %s and id > %s order by id", case.talk["id"], case.session.cut)


def _tried(case, events):
    """What the chat asked the gate for and how it ended, with the rule and its text."""
    out, seen = [], set()
    for e in events:
        b = e["body"]
        if b.get("by") == "person" or b["kind"] not in ("decision", "done", "failed", "unknown", "news"):
            continue
        action = case.then.action(b["action"])
        if b["kind"] == "decision":
            if b["result"] not in ("denied", "to_a_person", "to_the_app"):
                continue
            card, own = case.then.cards["policy"].get(b["rule"]), case.then.cards["action"].get(b["action"]) or {}
            rule_ = card and (check.in_market({"policy": {b["rule"]: card}, "topic": {}, "article": {}}, case.market)["policy"].get(b["rule"]) if case.market else card)
            row = {"says": {"denied": "Refused", "to_a_person": "A person has to do it", "to_the_app": "Left to be signed in the app"}[b["result"]], "bad": b["result"] == "denied", "action": action, "rule": case.then.rule(b["rule"]) if b["result"] == "denied" else "",
                   "text": rule_["rule"] if rule_ else own.get("say_if_not", "") if b["rule"].startswith("condition") else ""}
            row["text"] = "" if row["text"] == row["rule"] else row["text"]
        else:
            state = b.get("state", "unknown") if b["kind"] == "news" else b["kind"]
            row = {"says": {"done": "Done", "failed": "Not done", "unknown": "Not known whether it was done"}[state], "bad": state != "done", "action": action, "rule": "", "text": ""}
        if (key := tuple(row.values())) not in seen:
            seen.add(key)
            out.append(row)
    return out


def _told(case, events):
    """The fixed texts that they have already read, for nobody to repeat or contradict them."""
    said = [*case.body["already_said"], *(e["body"]["text"] for e in events if e["body"]["kind"] == "shown" and e["body"]["origin"] in FIXED)]
    return list(dict.fromkeys(x for x in said if x))


# ---- The conversation

def talk(case, events):
    """What was said, in order: [{id, who, name, text, language, translated}]. The original is always there, with the translation beside it."""
    kept = {r["event"]: r["text"] for r in case.db.all("select event, text from event_text where language = %s and event = any(%s) and position = 0", case.language, [e["id"] for e in events])}
    actions = {r["id"]: r for r in _prepared(case)}
    messages = {r["id"]: r for r in case.db.all("select m.* from case_message m join support_case s on s.id = m.case_id where s.conversation = %s", case.talk["id"])}
    each, out, writes = any(e["body"]["kind"] == "shown" for e in events), [], case.body["customer_language"]
    for e in reversed(events):       # the language in which they wrote is the one in which they were answered
        b = e["body"]
        item = {"id": e["id"], "at": e["at"].isoformat(), "translated": kept.get(e["id"])}
        writes = b["language"] if b["kind"] == "reply" else writes
        if b["kind"] == "said":
            out.append({**item, "who": "customer", "name": "The customer", "text": b["text"], "language": writes})
        elif b["kind"] == "pressed":
            out.append({**item, "who": "customer", "name": "The customer", "text": conversations.PRESSED.get(b["button"], b["button"]), "language": None})
        elif b["kind"] == "shown" and b["origin"] != "person":
            out.append({**item, "who": "model" if b["origin"] == "model" else "code", "name": "The assistant" if b["origin"] == "model" else "Fixed text", "text": b["text"], "language": b["language"]})
        elif b["kind"] == "reply" and not each:
            texts = [*b.get("first", []), *(r["text"] for r in b.get("results", [])), b.get("reply"), *b.get("notices", [])]
            out.append({**item, "who": "model", "name": "The chat", "text": "\n".join(x for x in texts if x), "language": b["language"]})
        elif b["kind"] == "person" and (m := messages.get(b["message"])):
            out.append({**item, "who": "person", "name": f"{case.names.get(m['by'], m['by'])}, {case.says.team(b['to'])}", "text": m["translated"] or m["text"], "language": m["language"], "translated": m["text"] if m["translated"] else item["translated"], "wrote": m["written_in"] if m["translated"] else None})
        elif b["kind"] == "prepared" and (a := actions.get(b["prepared"])):
            out.append({**item, "who": "person", "name": case.names.get(b.get("signed") or a["by"], b.get("signed") or a["by"]), "text": f"{'Gave the second signature. ' if b.get('signed') else ''}{a['says']} {a['state_says']}", "language": None, "action": a["id"]})
    return [x for x in reversed(out) if x["text"]]


def _prepared(case):
    """What people have prepared in this conversation, with how it is now. A change that nobody confirmed is looked at again later, so its last word is in action_done."""
    rows = case.db.all("""select a.*, d.state as last from case_action a join support_case s on s.id = a.case_id left join action_done d on d.key = s.conversation || ':case-' || a.id where s.conversation = %s order by a.id""", case.talk["id"])
    states = {"waiting": "Waiting for the customer to confirm it.", "running": "On its way.", "done": "Done.", "failed": "Not done: the system did not make the change.", "unknown": "It is not known whether it was done. It is being looked at again.",
              "proved": "They have proved it in the app.", "confirmed": "The customer has confirmed it. It needs the signature of a second person.", "to_second": "Waiting for the signature of a second person. Nothing has run.", "unsigned": "Not done: it did not get its second signature.",
              "declined": "The customer did not confirm it.", "refused": "Not done: when they confirmed it, it could no longer be done.", "withdrawn": "Withdrawn.", "to_sign": "The customer has to sign it in the app."}
    out = []
    for r in rows:
        state = r["last"] if r["state"] == "unknown" and r["last"] in ("done", "failed") else r["state"]
        mine, kinds = r["by"] == case.who.id or r["state"] != "to_second", (case.now.cards["action"].get(r["action"]) or {}).get("parameters", {})
        given = "; ".join(f"{_named(k)}: {case.says.value(r['action'], f'parameter.{k}', v)}" for k, v in r["parameters"].items() if mine or kinds.get(k) != "text")      # what somebody wrote is their opinion, and whoever may sign reads it later
        did = "Confirmed by telephone" if r["by_phone"] and r["state"] in ("to_second", "unsigned") else "Done by telephone" if r["by_phone"] else "Prepared" if (case.now.cards["action"].get(r["action"]) or {}).get("shows") else "Asked them to prove who they are, for"
        out.append({"id": r["id"], "case": r["case_id"], "action": r["action"], "target": r["target"], "by": r["by"], "says": f"{did}: {case.says.action(r['action'])}{f' ({given})' if given else ''}.", "state": state, "state_says": states[state], "by_phone": r["by_phone"], "at": r["at"].isoformat()})
    return out


# ---- What it is based on

def basis(case, events):
    """The pieces with which this case can be answered, numbered: the thing as it was read, the rules that refused, the internal guides and what the chat opened. For a complaint, what applied that day: the pieces of then, also those of each action that was tried, with what they say now if it is not the same. Each one has the version that there is now, and says if somebody has stopped it: no draft rests on it."""
    found, market, target, complaint = [], case.market, case.target(), case.row["kind"] == COMPLAINT
    company = case.that_day() if complaint else case.now
    assistant = {k: company.group(market, "agent", k) for k in ("policy", "procedure", "article", "product", "topic", "action")}
    if target:
        kind, id, thing = target
        own = case.internal() | case.written()
        data = "; ".join(f"{_named(f)}: {_value(case, kind, f, v)}" for f, v in thing.items() if f != "owner" and f"{kind}.{f}" not in own)
        found.append({"kind": "data", "card": id, "name": f"State of the {case.says.piece('concept', kind).lower()}, read at {case.hour(case.at)}", "text": data, "internal": False})

    def says(kind, card):
        return {"policy": lambda: card["rule"], "procedure": lambda: ". ".join(card["steps"]), "article": lambda: card["answer"], "product": lambda: card["description"], "action": lambda: ". ".join(x for x in (card["effect"], card.get("say_if_not")) if x)}[kind]()

    def add(kind, id, card, internal=False):
        words = says(kind, card)
        if complaint:
            today = case.now.group(market, "agent", kind).get(id)
            now = says(kind, today) if today else None
            card = {**card, **({"since": now} if now != words else {})}
        found.append({"kind": kind, "card": id, "name": title(kind, {**card, "id": id}), "text": words, "internal": internal, **({"since": card["since"]} if "since" in card else {}), **({"never": card["never_promise"]} if card.get("never_promise") else {}), **({"steps": card["steps"]} if kind == "procedure" else {})})
    rules = [e["body"]["rule"] for e in events if e["body"]["kind"] == "decision" and e["body"]["result"] == "denied"] + [(case.body["attempt"] or {}).get("rule")]
    if complaint:
        tried = [a for a in dict.fromkeys(e["body"]["action"] for e in events if e["body"]["kind"] == "decision") if a in assistant["action"]]
        rules += [p for a in tried for p in assistant["action"][a]["policies"]]
        for id in tried:
            add("action", id, assistant["action"][id], assistant["action"][id].get("only") == "agent")
    for id in dict.fromkeys(r for r in rules if r in assistant["policy"]):
        add("policy", id, assistant["policy"][id], assistant["policy"][id].get("only") == "agent")
    for id in case.body["procedures"]:
        if card := assistant["procedure"].get(id):
            add("procedure", id, card, True)
    halted, under = case.systems.stops(), {}
    used = [(u["kind"], u["id"]) for e in events if e["body"]["kind"] == "reply" for u in e["body"].get("used", [])]
    for topic in case.session.looked:
        opened = company.topic(market, "agent", topic) if topic in assistant["topic"] else None
        under |= {id: topic for id in (opened or {}).get("articles", {})}
        used += [("article", id) for id in (opened or {}).get("articles", {})] + [("product", id) for id in (opened or {}).get("products", {})]
    for kind, id in list(dict.fromkeys(used))[:None if complaint else 8]:
        if card := assistant.get(kind, {}).get(id):
            add(kind, id, card)
    for x in found:
        x["stopped"] = bool(stops.of(halted, x["kind"], x["card"], market) or x["kind"] == "article" and x["card"] in under and stops.of(halted, "topic", under[x["card"]], market))
    versions = {(k, i): v for k, i, v in tracing.pieces(case.db, case.company, company.release, [(x["kind"], x["card"]) for x in found if x["kind"] != "data"])} if complaint else {(r["kind"], r["card"]): r["version"] for r in case.db.all("select kind, card, max(version) as version from piece_version where company = %s and (kind, card) in (select * from unnest(%s::text[], %s::text[])) group by kind, card",
                                                                          case.company, [x["kind"] for x in found], [x["card"] for x in found])}
    country = case.says.country(market) if market else None
    return [{"n": n, "version": versions.get((x["kind"], x["card"])), "country": country if x["kind"] != "data" else None, **x} for n, x in enumerate(found, 1)]


# ---- What can be done

NEXT = {"needs_verification": "Allowed. The customer proves who they are and confirms it.", "needs_confirmation": "Allowed. The customer confirms it.", "allowed": "Allowed.", "to_the_app": "Allowed. The customer signs it in the app."}


def can_do(case):
    """Every action of the agent on what the customer has, with what the gate answers now. What to do with each answer is all that this adds."""
    if not case.agent or not case.known:
        return []
    return [_option(case, *x) for x in attending.possible(case.systems, case.session, case.body["target"])]


def fields(action):
    return [{"name": p, "label": _named(p), "number": kind in ("amount", "number"), "money": kind == "amount"} for p, kind in action["parameters"].items()]


def _option(case, action, id, thing, d):
    level, card = case.now.model["levels"][action["level"]], changes.known(case.now, action)
    result, says, why, rule_, may_ask = d["result"], NEXT.get(d["result"], ""), "", None, False
    if d["rule"] == "read":
        says = "Allowed. What it shows is already in this page."
    if result == "needs_data":
        says = "It can be prepared once it has what is asked for below."
    elif result == "to_a_person":
        says = f"{case.says.team(d['department'])} has to do it."
    elif result == "denied":
        broken = next((s for s in reversed(d["steps"]) if s["holds"] is False), {})
        data = [f"{case.says.datum(k)}: {case.says.value(action['id'], k, v)}" for k, v in (broken.get("values") or {}).items()] if broken.get("check") in ("condition", "policy") else []
        says = f"Blocked. {'. '.join(data) or case.says.rule(d['rule'])}."
        if d["rule"] in case.now.cards["policy"]:
            own = case.now.group(case.market, "agent", "policy")[d["rule"]]
            able = excepting.possible(case, action, id, {}, d)
            may_ask, why = able[0], f"{own['rule']}. " + (f"A supervisor can authorise it: {able[1]}." if able[0] else able[1])
            rule_ = {"kind": "policy", "card": d["rule"], "name": case.says.piece("policy", d["rule"])}
        elif d["rule"].startswith("condition"):
            why = action["say_if_not"]
        elif d["rule"] == "stopped":
            says, why = "Stopped.", "Somebody has stopped this action, so it does not run for anybody."
    open_ = result in NEXT or result == "needs_data"
    strong = level["verification"] != "strong" or case.session.verification == "strong" or second.proved(case, action["id"], id)
    signs = second.when(case, action["id"]) if open_ and level["agent"] == "runs" else None
    if signs == "always":
        says = "Allowed, with the signature of a second person." + ("" if strong else " First, the customer proves who they are.")
    return {"action": action["id"], "name": action["name"], "target": id, "thing": case.called(action["target"], id, thing), "kind": action["target"], "about": id == case.body["target"], "result": result, "rule": d["rule"], "says": says, "why": why, "policy": rule_, "to": d["department"],
            "fields": fields(action) if open_ or may_ask else [], "may_ask": may_ask,
            "second": signs, "proofs": second.facts(case, action, id) if signs and strong else [], "prove": signs == "always" and not card and not strong,
            "chat": open_ and level["agent"] != "person" and (card or level["agent"] == "app") and level["confirmation"], "phone": open_ and level["agent"] == "runs" and level["confirmation"] and strong and signs != "always", "sign": signs == "always" and strong, "effect": action["effect"]}


def _services(case):
    """What else the team has. When somebody answers is what its card says and, without it, nothing."""
    return [{"card": k, "name": s["name"], "text": s["description"], "hours": s.get("hours") or "", "phone": s.get("phone") or ""} for k, s in case.now.group(case.market, "agent", "service").items() if s["_dep"] == case.department]


# ---- The whole case

def _title(case):
    attempt, name = case.body["attempt"] or {}, case.customer()
    if case.row["kind"] == "complaint":
        return f"{name} makes a formal complaint"
    if attempt.get("action"):
        action = case.says.action(attempt["action"])
        return f"{name} wants to {action[:1].lower()}{action[1:]}"
    return f"{name} asks for a person of {case.says.team(case.department)}"


def reply_language(case):
    """In which language the customer reads what is sent, and why: {"to", "says", "accepted"}."""
    body, name = case.body, case.says.language
    writes, chosen = body["customer_language"], body["language_chosen"]
    if chosen == requests.SOMEBODY:
        return {"to": writes, "says": "Automatic translation, accepted by the customer", "accepted": True}
    if chosen:
        return {"to": chosen, "says": f"They chose {name(chosen)}", "accepted": False}
    if not isinstance(body["human_language"], list):
        return {"to": writes, "says": f"They write in {name(writes)}", "accepted": False}
    if case.row["kind"] == COMPLAINT:      # it has a deadline, so it cannot wait for them to choose: they get both
        return {"to": writes, "says": f"They write in {name(writes)}, which the team does not speak, and have not chosen how to go on. They get the translation with the original beside it", "accepted": False}
    return {"to": case.language, "says": f"They write in {name(writes)}, which the team does not speak, and have not said yet how they want to go on", "accepted": False}


def get(db, company, who, given):
    """All that there is to know of a case. `before`: what the page had read, to point out what has changed."""
    return view(Case(db, company, who, given), given)


def view(case, given):
    row, body, events = case.row, case.body, _events(case)
    checked, wrote, read = _checked(case)
    target, stands = case.target(), basis(case, events)
    hidden = {name for name in case.internal() for kind, _, field in [name.partition(".")] if any(thing.get(field) is True for thing in case.things.get(kind, {}).values())}
    words = [x for x in dict.fromkeys([body["customer_note"], body["original_words"]]) if x]
    language, mine = reply_language(case), row["assigned"] == case.who.id
    due = None if row["closed"] else term(row, hours.zone(case.company, case.market), case.at)
    kept = row["reply"] if mine and not row["closed"] else None
    labels = [x for x in (case.says.country(case.market), f"Writes in {case.says.language(body['customer_language'])}", IDENTITY["none" if not case.known else case.session.verification], target and case.called(*target)) if x]
    stop = "This case is closed." if row["closed"] else f"{case.apart} Somebody who did not take part has to review it." if case.apart else "You are not a human agent in the company's systems, so you can only read the case." if not case.agent else None if mine else f"{case.names.get(row['assigned'], row['assigned'])} has this case." if row["assigned"] else "Take the case to answer it."
    return {"id": case.id, "number": requests.number(case.id), "title": _title(case), "labels": labels, "kind": row["kind"], "state": row["state"], "state_says": STATES[row["state"]], "team": case.says.team(case.department), "due": None if row["closed"] else due_says(row, due), "overdue": bool(due and due["late"]), "outcome": row["outcome"],
            "assigned": case.names.get(row["assigned"], row["assigned"]), "mine": mine, "acts": stop is None, "stop": stop, "can_take": not row["assigned"] and not row["closed"] and bool(case.agent) and not case.apart, "known": case.known, "contact": body["contact"], "complaint": body["complaint"],
            "talk": row["talk"], "last": case.db.one("select coalesce(max(id), 0) as n from case_message where case_id = %s", case.id)["n"], "asks": {"text": body["summary_en"], "by_model": not _by_code(body)}, "read_at": case.hour(case.at), "read": read, "checked": checked, "changed": _changed(case, read, given.get("before")),
            "said": [{"what": "", "text": x} for x in words] + wrote, "tried": _tried(case, events), "told": _told(case, events), "earlier": _earlier(case), "messages": talk(case, events), "prepared": [a for a in _prepared(case) if a["case"] == case.id], "exceptions": excepting.of_case(case), "seconds": second.of_case(case), "lacks": second.confirmed(case) if mine else {}, "kept": kept and {"text": kept["text"], "by": None if kept["by"] == case.who.id else case.names.get(kept["by"], kept["by"])},
            "secret": [f"{case.says.datum(x)}: Yes. Do not say the cause." for x in sorted(hidden)], "basis": stands, "can": can_do(case), "services": _services(case),
            "language": {**language, "name": case.says.language(language["to"]), "mine": case.language, "mine_name": case.says.language(case.language)}, "names": case.now.languages["languages"], "wrong": WRONG, "reports": _reports_of(case),
            "teams": [{"id": k, "name": d["name"]} for k, d in case.now.group(case.market, "agent", "department").items() if k != case.department], "help": _help(case)}


def _help(case):
    """The AI that can be asked, about what each thing costs, by the last time, and the last draft of this case."""
    engine, prices = provider(), {}
    for r in case.db.all("""select distinct on (h.kind) h.kind, h.cost from case_help h join support_case s on s.id = h.case_id join conversation c on c.id = s.conversation join release r on r.id = c.release
                            where r.company = %s and h.model = %s and h.cost is not null order by h.kind, h.id desc""", case.company, engine["model"]):
        prices[r["kind"]] = r["cost"]
    last = case.db.one("select id, result from case_help where case_id = %s and kind = 'draft' and result is not null order by id desc limit 1", case.id)
    return {"engine": engine, "prices": {k: prices.get(k) for k in ("draft", "translation", "conversation")}, "draft": last and {"id": last["id"], **last["result"]}}


def _earlier(case):
    """What the other team did, if it came from one."""
    row = case.row["passed_from"] and case.db.one("select id, body->>'department' as department, assigned, outcome from support_case where id = %s", case.row["passed_from"])
    if not row:
        return None
    return {"number": requests.number(row["id"]), "team": case.says.team(row["department"]), "by": case.names.get(row["assigned"], row["assigned"]), "outcome": row["outcome"], "did": [f"{a['says']} {a['state_says']}" for a in _prepared(case) if a["case"] == row["id"]]}


# ---- Taking it, preparing an action and closing it

def take(db, company, who, given):
    """Only one person can take it, and it can be only taken if nobody has it."""
    case = Case(db, company, who, given)
    if not case.agent:
        raise NotAllowed("You are not a human agent in the company's systems, so you can only read the case.")
    if case.apart:
        raise NotAllowed(f"{case.apart} Somebody who did not take part has to review the complaint.")
    with db.tx() as c:
        if not c.execute("update support_case set assigned = %s where id = %s and assigned is null and closed is null", (who.id, case.id)).rowcount:
            now = c.execute("select assigned, closed from support_case where id = %s", (case.id,)).fetchone()
            raise Changed("This case is closed." if now["closed"] else "You already have this case." if now["assigned"] == who.id else f"{case.names.get(now['assigned'], now['assigned'])} has already taken it.")
        complaints.looked_into(c, case.id)
        people.note(c, company, who, "took a case", "case", case.id)
    return get(db, company, who, given)


def keep(db, company, who, given):
    """What is being written, for it not to be lost if the case is given to somebody else. It is not sent."""
    case, value = Case(db, company, who, given).mine(), given.get("text")
    if not isinstance(value, str) or "\0" in value or len(value) > WRITTEN or any("\ud800" <= x <= "\udfff" for x in value):
        raise Mistake(drafts.ODD, "text")
    if not db.run("update support_case set reply = %s where id = %s and assigned = %s and closed is null", as_jsonb({"text": hide(value), "by": who.id}) if value.strip() else None, case.id, who.id):
        raise Changed("Somebody has changed this case meanwhile. Open it again.")
    return {}


def _parameters(action, given):
    values, out = given.get("parameters") or {}, {}
    if not isinstance(values, dict):
        raise Mistake(drafts.ODD, "parameters")
    for p, kind in action["parameters"].items():
        v = values.get(p)
        if kind in ("amount", "number"):
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or not 0 < v < 10**12:
                raise Mistake(f"{_named(p)}: write a number above zero.", p)
            out[p] = int(v) if v == int(v) else v
        else:
            if not isinstance(v, str) or not v.strip() or "\0" in v or len(v) > VALUE:
                raise Mistake(f"{_named(p)}: write it, in {VALUE:,} letters at most.", p)
            out[p] = hide(v.strip())
    return out


def prepare(db, company, who, given):
    """Sends the card of an action to the customer or, with `phone`, carries out what they have confirmed by telephone. The gate decides with the data of this moment, whatever the page had."""
    case, phone = Case(db, company, who, given).mine(), given.get("phone") is True
    id, target = text(given, "action"), text(given, "target")
    card = case.now.group(case.market, "agent", "action").get(id) if case.known else None
    if not card or target not in case.things.get(card["target"], {}):
        raise Mistake("That cannot be done in this case.", "action")
    action = {**card, "id": id}
    ask = lambda exception=None: _option(case, action, target, case.things[card["target"]][target], attending.rule(case.systems, case.session, action, target, {}, exception=exception))      # noqa: E731
    option = ask()
    if option["may_ask"] and (exception := exceptions.find(db, case.id, id, target, _parameters(action, given), who.id)):
        option = ask(exception)
    if option["result"] in ("denied", "to_a_person"):
        raise Changed(f"{option['says']} {option['why']}".strip())
    if phone and option["sign"]:
        raise Changed(second.NEEDED, {"second": True})
    if not option["phone" if phone else "chat"] and (phone or not option["prove"]):
        raise Mistake("The customer has to prove who they are in the chat before anything can be confirmed by telephone." if phone else "There is no card of this for the customer. It can only be confirmed by telephone.")
    parameters, session = {} if option["prove"] and not phone else _parameters(action, given), second.session_of(case, id, target)
    if phone and attending.rule(case.systems, session, action, target, parameters, exception=exceptions.find(db, case.id, id, target, parameters, who.id), confirmed=True)["result"] == "needs_second_signature":
        raise Changed(second.NEEDED, {"second": True, "proofs": second.facts(case, action, target)})
    row, d = attending.prepare(case.systems, session if phone else case.session, {"id": case.id, "body": case.body}, action, target, parameters, who.id, phone)
    if not row:
        again, parameters = _option(case, action, target, case.systems.customer_things(case.session.customer)[card["target"]][target], d), parameters
        able, up_to = excepting.possible(case, action, target, parameters, d)
        if able:      # the page offers to ask for it
            raise Changed(f"{again['says']} {case.says.rule(d['rule'])}. A supervisor can authorise it: {up_to}.", {"may_ask": True})
        raise Changed(f"{again['says']} {again['why']}".strip())
    with db.tx() as c:
        people.note(c, company, who, "noted that the customer confirmed an action by telephone" if phone else "prepared an action for a customer", "case", case.id, {"action": id, "target": target, "prepared": row["id"], "state": row["state"]})
    return get(db, company, who, given)


def _sentence(given, name, says, most=SENTENCE):
    value = given.get(name)
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise Mistake(says, name)
    if len(value.strip()) > most:
        raise Mistake(f"It is too long: {most:,} letters at most.", name)
    return hide(value.strip())


def close(db, company, who, given):
    """Solved, passed to another team or waiting for the customer, with a sentence of what was agreed."""
    case = Case(db, company, who, given).mine()
    if case.row["kind"] == COMPLAINT:
        raise Mistake("A complaint ends with its answer. Open it in Complaints.")
    how = one_of(given, "how", ["solved", "passed", "for_customer"], drafts.ODD) or text(given, "how")
    sentence, to = _sentence(given, "sentence", "Write in a sentence what was done." if how == "passed" else "Write in a sentence what was agreed with the customer."), None
    if how == "passed":
        teams = [k for k in case.now.group(case.market, "agent", "department") if k != case.department]
        to = one_of(given, "to", teams, "There is no such team in that country.")
        if not to:
            raise Mistake("Choose the team.", "to")
    elif found := leaks.found(case.now, [sentence]):      # the chat may say it to the customer
        raise Mistake(f"The chat may tell this to the customer, and it has an internal sentence: “{found[0]}”", "sentence")
    with db.tx() as c:
        if not c.execute("select 1 from support_case where id = %s and closed is null and assigned = %s for update", (case.id, who.id)).fetchone():
            raise Changed("Somebody has changed this case meanwhile. Open it again.")
        new = attending.close(c, case.systems, case.talk, {**case.row, "body": case.body}, how, sentence, to)
        people.note(c, company, who, {"solved": "closed a case as solved", "passed": "passed a case to another team", "for_customer": "left a case waiting for the customer"}[how], "case", case.id, {"to": to, "new": new} if to else None)
    return {"closed": how != "for_customer", "number": new and requests.number(new)}


# ---- Reporting a fault, from the case

def report(db, company, who, given):
    """What a human agent finds wrong in a piece. It changes nothing for customers: whoever is in charge of it looks at it."""
    case = Case(db, company, who, given)
    kind, id, fault = one_of(given, "kind", check.PLURAL, "There is no such kind of piece.") or text(given, "kind"), text(given, "card"), one_of(given, "fault", WRONG, drafts.ODD)
    card, note = case.now.group(case.market, "agent", kind).get(id), given.get("note") or ""
    if not card:
        raise Mistake("There is no such piece in that country.", "card")
    if not fault:
        raise Mistake("Say what is wrong.", "fault")
    if not isinstance(note, str) or "\0" in note or len(note) > NOTE:
        raise Mistake(f"Write it in {NOTE:,} letters at most.", "note")
    harm = given.get("harm") is True
    with db.tx() as c:
        new = c.execute("""insert into fault_report (company, conversation, from_kind, kind, note, cards, release, market, language, by, harm, case_id) values (%s, %s, 'care', %s, %s, %s, %s, %s, %s, %s, %s, %s)
            on conflict (case_id, by, kind, (cards->0->>'kind'), (cards->0->>'id')) where from_kind = 'care' do update set note = excluded.note, harm = excluded.harm, at = now(), state = 'open' returning id""",
                        (company, case.talk["id"], fault, hide(note.strip()), as_jsonb([{"kind": kind, "id": id}]), case.now.release, case.market, case.body["customer_language"], who.id, harm, case.id)).fetchone()["id"]
        c.execute("delete from fault_decision where report = %s", (new,))      # said again after it was decided: it is looked at again
        equal = c.execute("""select count(*) as n from fault_report r where company = %s and state = 'open' and kind = %s and market is not distinct from %s and cards @> %s and id <> %s
                             and not exists (select 1 from fault_decision where report = r.id and kind = %s and card = %s)""", (company, fault, case.market, as_jsonb([{"kind": kind, "id": id}]), new, kind, id)).fetchone()["n"]
        people.note(c, company, who, "reported a fault", kind, id, {"report": new, "fault": fault, "harm": harm, "case": case.id})
    team = case.says.team(card["_dep"])
    return {"equal": equal, "says": (f"There {'was' if equal == 1 else 'were'} already {equal} equal report{'' if equal == 1 else 's'} and we have added yours." if equal else f"It changes nothing for customers. {team} will review it.") + (" Whoever is on call has been told too." if harm else "") + " We will tell you what is decided."}


def _report(says, r):
    x, d = r["cards"][0], r["decision"]
    decided = None if not d else f"{r['decided_by']} opened a draft to change it." if d == "draft" else f"{r['decided_by']} decided to change nothing: {r['reason']}"
    return {"id": r["id"], "kind": x["kind"], "card": x["id"], "name": says.piece(x["kind"], x["id"]), "country": says.country(r["market"]) if r["market"] else None, "says": WRONG.get(r["kind"], r["kind"]), "harm": r["harm"], "note": r["note"], "at": r["at"].isoformat(), "decided": decided}


REPORTS = """select r.*, f.decision, f.reason, p.name as decided_by from fault_report r left join fault_decision f on f.report = r.id left join person p on p.company = r.company and p.id = f.by where r.company = %s and r.from_kind = 'care' and r.by = %s"""


def _my_reports(db, company, who, says):
    """The last faults that this person reported, with what was decided."""
    return [_report(says, r) for r in db.all(f"{REPORTS} order by r.id desc limit 10", company, who.id)]


def _reports_of(case):
    return [_report(case.says, r) for r in case.db.all(f"{REPORTS} and r.case_id = %s order by r.id", case.company, case.who.id, case.id)]


CALLS = {"case_list": list_, "case_get": get, "case_take": take, "case_moved_seen": moved_seen, "case_keep": keep, "case_prepare": prepare, "case_close": close, "case_report": report}
