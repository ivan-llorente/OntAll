"""The trace of a conversation: finding one, reading what was said and what happened inside, step by step, and what independent control needs of it.
Personal data are hidden here, before they are sent. Nothing changes a trace: what somebody adds goes beside it."""
import datetime
import functools
import hashlib
import json

from assistant import hours, requests, tracing
from assistant.changes import MONEY, number as written
from assistant.knowledge import check
from assistant.settings import setting

from . import drafts, masking, people, stopping, versions
from .content import number, one_of, text, title
from .errors import Changed, Mistake, NotAllowed

ROWS = 30                                      # of the list, in a page
SHOWN = datetime.timedelta(minutes=30)         # for how long a datum is seen
SHORT = (5, 40)                                # words and letters of a value that is hidden as a whole. A longer one is a text, and only what is personal in it is hidden
LONGEST = 2000
RESULTS = {"done": "Done", "refused": "Refused", "failed": "Not done", "unknown": "Not known", "halfway": "Left halfway", "app": "To sign in the app", "person": "Passed to a person", "answered": "Answered", "nothing": "Without an answer"}
DECIDED = {"denied": "refused", "needs_data": "halfway", "needs_verification": "halfway", "needs_confirmation": "halfway", "needs_second_signature": "halfway", "to_the_app": "app", "to_a_person": "person", "allowed": "unknown"}
OP = {"=": "is", "!=": "is not", "<=": "is at most", ">=": "is at least", ">": "is more than", "in": "is one of"}
PRESSED = {"yes": "Pressed the button to confirm", "no": "Pressed the button to say no", "change": "Corrected the value on the card", "simpler": "Pressed the button to have it said more simply", "person": "Pressed the button to talk to a person",
           "manager": "Pressed the button to talk to a manager", "urgent": "Pressed “Theft or fraud”", "complaint": "Sent a formal complaint"}
RULES = {"ownership": "It is not theirs", "stopped": "It was stopped", "not_in_market": "Not offered in the country", "not_available": "Not available in the country", "autonomy": "A person does it for this customer", "missing_data": "A datum was missing", "escalated": "A person already had it", "still_checking": "An earlier change was being checked", "changed": "It had changed meanwhile"}
INVENTED = "~invented"                         # after the name of the company: where measure.py leaves its conversations, so that nothing else counts them
NOBODY = "You do not have permission to see this conversation."

# What each conversation came to, from the last thing that decided it. `lost`: something was promised and nobody has it
LIST = """
    select c.id, c.number, c.started, c.last_at, c.release, c.test, c.forgotten, c.session->>'market' as market, c.session->>'language' as language, c.session->>'agent' is not null as agent, c.session->>'kind' as kind,
           d.action, d.rule, p.cases,
           exists (select 1 from promise_check x join event e on e.id = x.event where e.conversation = c.id and not x.arrived) as lost,
           case when o.kind in ('done', 'failed', 'unknown') then o.kind when o.kind = 'news' then o.state
                when o.kind = 'decision' then case o.result when 'denied' then 'refused' when 'to_the_app' then 'app' when 'to_a_person' then 'person' when 'allowed' then 'unknown' else 'halfway' end
                when p.cases is not null then 'person' when r.found then 'answered' else 'nothing' end as result
    from conversation c
    left join lateral (select body->>'kind' as kind, body->>'result' as result, body->>'state' as state from event where conversation = c.id and body->>'kind' in ('decision', 'done', 'failed', 'unknown', 'news') order by id desc limit 1) o on true
    left join lateral (select body->>'action' as action, body->>'rule' as rule from event where conversation = c.id and body->>'kind' = 'decision' order by id desc limit 1) d on true
    left join lateral (select array_agg(id order by at) as cases from support_case where conversation = c.id and not waiting) p on true
    left join lateral (select true as found from event where conversation = c.id and body->>'kind' = 'reply' limit 1) r on true
    where c.space = %s and exists (select 1 from event where conversation = c.id)"""


# ---- Who may read it, and how

def _readers(who, market):
    """Whether they read the conversations of a country, masked."""
    return people.may(who, "reveal", None, market)


def _handles(db, who, key):
    """Whether they have a case of this conversation. They need to know who they are talking to, so nothing is hidden."""
    return any(people.may(who, "handle_case", r["department"], r["market"])
               for r in db.all("select body->>'department' as department, body->>'market' as market from support_case where conversation = %s and not waiting", key))


def _opens(db, who, row):
    """"clear", "masked", or None if they may not read it."""
    return "clear" if _handles(db, who, row["id"]) else "masked" if _readers(who, row["session"]["market"]) else None


def _conversation(db, company, who, given):
    people.need_somewhere(who, "see_conversation")
    row = db.one("select * from conversation where space in (%s, %s) and number = %s", company, company + INVENTED, number(given, "number"))
    if not row:
        raise Mistake("There is no such conversation. “Reset data” deletes them.", "number")
    how = _opens(db, who, row)
    if not how:
        raise NotAllowed(NOBODY)
    return row, how


def _masked_only(db, company, who, given):
    """The conversation, for what only those who read it masked can do."""
    row, _ = _conversation(db, company, who, given)
    if not _readers(who, row["session"]["market"]):
        raise NotAllowed(people.NO)
    return row


# ---- What is hidden

def _vocabulary(cards):
    """The words of the company, which are nobody's data."""
    names = [card.get("name") or "" for kind in ("product", "concept", "service", "department") for card in cards[kind].values()]
    return {w for name in names for w in [masking.flat(name)[0], *masking.flat(name)[0].split()]}


def _of_things(things, own):
    for r in things:
        yield ("customer" if r["kind"] == "customer" else "number"), r["id"]
        for field, value in r["body"].items():
            if not isinstance(value, str) or field in ("owner", "state", "market", "kind"):
                continue
            if r["kind"] == "customer" and field == "name":
                yield "customer", value
                yield from (("customer", w) for w in value.split() if len(w) > 2)
                continue
            yield from (("number", d) for d in masking.re.findall(r"\d{3,}", value))
            name = " ".join(w for w in masking.re.sub(r"[^\w\s’'-]|\d", " ", value).split() if masking.flat(w)[0] not in own)
            if any(w[0].isupper() for w in name.split()):
                yield "name", name


def _short(value):
    return len(value.split()) <= SHORT[0] and len(value) <= SHORT[1]


@functools.lru_cache(maxsize=8)
def _own(db, release):
    return _vocabulary(drafts._cards(db, release)[1])


def customers_named(db, space, words):
    """The customers whose name has all its words among those: [{id, name}]. The database takes out most of them, because there may be many thousands."""
    rows = db.all("select id, body->>'name' as name from thing where space = %s and kind = 'customer' and (lower(split_part(body->>'name', ' ', 1)) = any(%s) or body->>'name' ~ '[^ -~]')", space, list(words))
    return [r for r in rows if r["name"] and set(masking.flat(r["name"])[0].split()) <= words]


def _mask(db, row, events, values, who=None, off=False, named=None):
    """What hides the data of this conversation. who: the person whose open data are left in view, or nobody for a file.
    named: what customers_named said for the words of several conversations, if it was asked for all of them at once."""
    customer, session = row["session"]["customer"], row["session"]
    own = _own(db, row["release"])
    things = db.all("select kind, id, body from thing where space = %s and body->>'owner' = %s", row["space"], customer) if customer else []
    known = list(_of_things(things, own))
    name = next((r["body"].get("name", "") for r in things if r["kind"] == "customer"), "")
    contacts = db.all("select body->'contact' as contact from support_case where conversation = %s and jsonb_typeof(body->'contact') = 'object'", row["id"])
    for r in contacts:
        known += [("name", r["contact"].get("name") or ""), ("phone", r["contact"].get("phone") or "")]
        known += [("name", w) for w in (r["contact"].get("name") or "").split() if len(w) > 2]
    known += [("other", v["value"]) for all_ in values.values() for v in all_ if v["position"] == 0 and isinstance(v["value"], str) and _short(v["value"])]
    known += [("other", r["text"]) for r in db.all("select text from should_hide where conversation = %s", row["id"])]
    said = " ".join(json.dumps(e["body"], ensure_ascii=False) for e in events if e["body"].get("kind") in tracing.MESSAGES)
    words = masking.words(said) - own
    # The names of other customers, if somebody has written one
    others = customers_named(db, row["space"], words) if named is None else [r for r in named if set(masking.flat(r["name"])[0].split()) <= words]
    known += [("name", r["name"]) for r in others if r["id"] != customer]
    opened = [r["field"] for r in db.all("select field from reveal where conversation = %s and person = %s and until > %s", row["id"], who.id, hours.clock())] if who and _readers(who, session["market"]) else ()
    return masking.Mask(row["id"], known, name, opened, off)


# ---- In plain words

class Says:
    """How the pieces and the data of a release are called."""

    def __init__(self, db, company, release, mask):
        self.documents, self.cards = drafts._cards(db, release)
        self.mask, self.info, self.languages = mask, self.documents["company"], self.documents["languages"]

    def piece(self, kind, id):
        card = self.cards.get(kind, {}).get(id) or (self.cards["concept"].get(id) if kind == "topic" else None)
        return title(kind, card) if card else str(id).replace("-", " ")

    def team(self, id):
        return self.piece("department", id) if id else ""

    def action(self, id):
        return self.piece("action", id)

    def country(self, market):
        return self.info["markets"].get(market, {}).get("name", market) if market else "No country yet"

    def language(self, x):
        return self.languages["languages"].get(x, x)

    def datum(self, name):
        """card.maximum_limit: Maximum limit of the card. parameter.new_limit: New limit."""
        origin, _, field = str(name).partition(".")
        field = field.replace("_", " ")
        if origin == "parameter":
            return field[:1].upper() + field[1:]
        whose = {"conversation": "", "customer": " of the customer", "agent": " of the human agent"}.get(origin, f" of the {self.piece('concept', origin).lower()}")
        return f"{field[:1].upper()}{field[1:]}{whose}"

    def money(self, action, name):
        """Whether a datum is an amount: its card says it, or it is compared with one that is."""
        card = self.cards["action"].get(action) or {}
        origin, _, field = str(name).partition(".")
        amounts = {f"parameter.{p}" for p, kind in (card.get("parameters") or {}).items() if kind == "amount"} | {f"{card.get('target')}.{f}" for f in (card.get("shows") or {}).get("money", [])}
        pairs = [c for c in [*(card.get("conditions") or []), *(c for p in card.get("policies") or [] for c in (self.cards["policy"].get(p) or {}).get("checks") or [])] if name in (c[0], str(c[2]))]
        return name in amounts or any({c[0], str(c[2])} & amounts for c in pairs)

    def value(self, action, name, value):
        if value is None:
            return "Nothing"
        if isinstance(value, bool):
            return "Yes" if value else "No"
        if isinstance(value, (int, float)):
            return written(value, "en") + (f"\u00a0{MONEY}" if self.money(action, name) else "")
        if name == "customer.market":
            return self.country(value)
        if name.startswith("parameter.") and isinstance(value, str) and _short(value):
            return self.mask.whole_text(value)
        return self.mask.text(str(value))

    def check(self, action, s):
        """A check as a sentence that is true if its answer is Yes."""
        card = self.cards["action"].get(action) or {}
        thing = self.piece("concept", card.get("target") or "thing").lower()
        kind, policy = s["check"], f"«{self.piece('policy', s['rule'])}»: " if s.get("rule") else ""
        if kind in ("condition", "policy"):
            right = self.datum(s["right"]).lower() if isinstance(s["right"], str) and "." in s["right"] else self.value(action, s["left"], s["right"]).lower() if isinstance(s["right"], (str, bool)) else self.value(action, s["left"], s["right"])
            return f"{policy}{self.datum(s['left'])} {OP.get(s['op'], s['op'])} {right}"
        if kind == "second_signature":
            when = "" if s["left"].endswith(".second_signature") else f", because {self.check(action, {**s, 'check': 'condition'})[0].lower()}{self.check(action, {**s, 'check': 'condition'})[1:]}"
            return "A second person has signed it" if s.get("signed_by") else "It does not need a second signature" if s["holds"] else f"A second person has to sign it{when}"
        return {"ownership": f"The {thing} belongs to the customer", "market": "It is offered in their country", "available": "It is available in their country", "autonomy": "The chat does it for this customer", "assistant": "This chat may ask for it", "data": f"The customer has said it: {self.datum(s['left']).lower()}",
                "level": "It can be done from the chat, without a person or the app", "verification": "They have proved who they are" + (" in the app" if s.get("right") == "strong" else ""), "confirmation": "They have confirmed it",
                "stopped": "Nobody has stopped it", "escalated": "Nobody has the conversation yet", "still_checking": "No earlier change is being checked", "changed": "It is still as they saw it"}.get(kind, kind)

    def rule(self, rule):
        if not rule:
            return ""
        if rule in self.cards["policy"]:
            return self.piece("policy", rule)
        if rule.startswith("condition "):
            return "A condition of the action"
        return RULES.get(rule) or rule.replace("_", " ").capitalize()


def _heading(says, found, topic, promise):
    """A question that the trace answers."""
    action = found["action"] and f"“{says.action(found['action'])}”"
    if promise:
        return f"Why the promise to pass it to {says.team(promise)} was not kept"
    if action:
        return {"done": f"How {action} was done", "refused": f"Why {action} was refused", "failed": f"Why {action} was not done", "unknown": f"What happened with {action}", "app": f"Why {action} was left for the app",
                "person": f"Why {action} was passed to a person", "halfway": f"Why {action} was left halfway"}.get(found["result"], f"What happened with {action}")
    return "Why it was passed to a person" if found["result"] == "person" else f"What was answered about “{topic}”" if topic else "What was said"


# ---- What was said and what happened

def _events(db, key):
    return db.all("select id, at, body from event where conversation = %s order by id", key)


def _values(db, key):
    found = {}
    for r in db.all("select g.event, g.position, g.name, g.value from gate_value g join event e on e.id = g.event where e.conversation = %s order by g.event, g.position, g.name", key):
        found.setdefault(r["event"], []).append(r)
    return found


def _turns(events):
    """The events, by what the customer wrote or pressed."""
    turns = []
    for e in events:
        if not turns or e["body"]["kind"] in ("said", "pressed") and any(x["body"]["kind"] not in ("said",) for x in turns[-1]):
            turns.append([])
        turns[-1].append(e)
    return turns


def _said(mask, turn):
    """The messages of a turn: [{who, text, origin}]. Before there was an event for each message, the reply had them together and nobody wrote who wrote each one."""
    out, news = [], any(e["body"]["kind"] == "shown" for e in turn)
    for e in turn:
        b, at = e["body"], e["at"].isoformat()
        if b["kind"] == "said":
            out.append({"who": "customer", "text": mask.text(b["text"]), "origin": None, "at": at})
        elif b["kind"] == "pressed":
            out.append({"who": "customer", "text": PRESSED.get(b["button"], b["button"]), "origin": "button", "at": at})
        elif b["kind"] == "shown":
            out.append({"who": "chat", "text": mask.text(b["text"]), "origin": b["origin"], "at": at})
        elif b["kind"] in ("reply", "news") and not news:
            texts = [*b.get("first", []), *(r["text"] for r in b.get("results", [])), b.get("reply"), *b.get("notices", [])] if b["kind"] == "reply" else [b["text"], *b.get("notices", [])]
            out += [{"who": "chat", "text": mask.text(x), "origin": None, "at": at} for x in texts if x]
    return out


def _read(says, e, used):
    b = e["body"]
    recorded = b.get("pieces")
    pieces = [{"kind": k, "id": i, "name": says.piece(k, i), "version": v} for k, i, v in recorded] if recorded is not None else [{"kind": None, "id": i, "name": i.replace("-", " "), "version": None} for i in [b["topic"], *b.get("cards", [])]]
    main = [p for p in pieces if p["kind"] == "topic" or (p["kind"], p["id"]) in used]
    return {"kind": "read", "title": "Read", "recorded": recorded is not None, "release": b.get("release"), "main": main, "rest": [p for p in pieces if p not in main]}


def _checks(says, e, values):
    """What the gate checked. Without `steps`, the conversation is from before they were kept."""
    b, by = e["body"], {}
    if "steps" not in b:
        return {"kind": "gate", "title": "The gate checked", "checks": None}
    for v in values:
        by.setdefault(v["position"], []).append(v)
    out = []
    for n, s in enumerate(b["steps"], 1):
        seen = [f"{says.datum(v['name'])}: {says.value(b['action'], v['name'], v['value'])}" for v in by.get(n, []) if s["holds"] is not None and v["name"] != "conversation.verification"]      # those of a check that was not reached are kept to try other rules
        out.append({"check": s["check"], "text": says.check(b["action"], s), "holds": s["holds"], "waits": bool(s.get("waits")), "unknown": bool(s.get("unknown")), "excepted": bool(s.get("excepted")), "values": seen})
    return {"kind": "gate", "title": "The gate checked", "checks": out, "values": "kept" if values else "off" if b.get("kept") is False else "none" if all(s["holds"] is None or s["check"] in ("ownership", "available", "assistant", "autonomy", "level", "data", "confirmation", "escalated", "still_checking", "changed") for s in b["steps"]) else "deleted"}


def _result(says, b):
    after = {"denied": "Refused. Nothing was run.", "needs_data": f"Nothing was run: it asked for what was missing, {b['rule'].replace('_', ' ')}.", "needs_verification": "Nothing was run yet: it asked them to prove who they are.",
             "needs_confirmation": "Nothing was run yet: it asked them to confirm it.", "needs_second_signature": "Nothing was run yet: it needs the signature of a second person.", "to_the_app": "Nothing was run: it was left for them to sign in the app.", "to_a_person": "Nothing was run: a person has to do it.", "allowed": "Allowed. It went on to be done."}
    return {"kind": "result", "title": "Result", "text": after.get(b["result"], b["result"]), "state": DECIDED.get(b["result"]) if b["result"] != "allowed" else "done", "rule": says.rule(b["rule"]) if b["result"] in ("denied", "to_a_person") else None}


def _promise(says, e, looked):
    """What the chat promised, and whether somebody has it."""
    team = says.team(e["body"]["to"])
    found = looked.get(e["id"])
    if not found:
        return {"kind": "handover", "title": "Handover", "arrived": None, "text": f"The chat promised to pass the case to {team}. Whether it arrived is looked at five minutes later."}
    if found["arrived"]:
        return {"kind": "handover", "title": "Handover", "arrived": True, "text": f"The chat promised to pass the case to {team}, and it arrived: {requests.number(found['case'])}."}
    return {"kind": "handover", "title": "Handover", "arrived": False, "text": f"The chat promised to pass the case to {team}, and there is no record that it arrived."}


def _inside(db, says, mask, turn, values, looked):
    """What happened in a turn, in order: [{kind, title, ...}]."""
    used, out = {(u["kind"], u["id"]) for e in turn if e["body"]["kind"] == "sources" for u in e["body"].get("used", [])}, []
    promised = {e["body"]["to"] for e in turn if e["body"]["kind"] == "shown" and e["body"].get("to")}
    for e in turn:
        b, kind = e["body"], e["body"]["kind"]
        if kind == "topic":
            out.append(_read(says, e, used))
        elif kind == "search":
            out.append({"kind": "note", "title": "Looked for topics", "text": mask.text(b["words"])})
        elif kind == "data":
            out.append({"kind": "note", "title": "Read the customer's data", "text": ", ".join(dict.fromkeys(says.piece("concept", x.split(" ")[0]) for x in b.get("read", []))) or "There were none"})
        elif kind == "signals":
            out.append({"kind": "noted", "title": "Noted what the customer said, not as a fact", "text": ", ".join(says.piece("escalation", s) if s in says.cards["escalation"] else s.replace("_", " ") for s in b["signals"])})
        elif kind == "decision":
            asked = [f"{says.datum(v['name'])}: {says.value(b['action'], v['name'], v['value'])}" for v in values.get(e["id"], []) if v["position"] == 0]
            out += [{"kind": "proposed", "title": "Proposed", "text": says.action(b["action"]), "values": asked}, _checks(says, e, values.get(e["id"], [])), _result(says, b)]
        elif kind in ("done", "failed", "unknown", "news"):
            state = b.get("state", "unknown") if kind == "news" else kind
            out.append({"kind": "result", "title": "Read again" if kind == "news" else "Result", "state": state, "rule": None,
                        "text": f"{says.action(b['action'])}: " + {"done": "done. The data was read again, and it is as it was asked for.", "failed": "not done. The data was read again, and it is not as it was asked for.", "unknown": "not known. The system did not confirm it."}[state]})
        elif kind == "handover" and b["to"] not in promised:
            sent = db.one("select waiting from support_case where id = %s", b["case"])
            text_ = f"A request for {says.team(b['to'])} was prepared, for the customer to send it." if b.get("waiting") else f"Passed to {says.team(b['to'])}"
            text_ += (" They have not sent it." if sent and sent["waiting"] else " They sent it." if sent else " It is no longer there.") if b.get("waiting") else f": {requests.number(b['case'])}." if sent else ", and the case is no longer there."
            out.append({"kind": "handover", "title": "Handover", "arrived": True if sent and not sent["waiting"] else None, "text": text_})
        elif kind == "shown" and b.get("to"):
            out.append(_promise(says, e, looked))
        elif kind == "sent":
            out.append({"kind": "note", "title": "Sent the request", "text": f"The customer sent it to {says.team(b['to'])}: {requests.number(b['case'])}."})
        elif kind == "escalation":
            out.append({"kind": "note", "title": "A rule passed it to a person" if b["how"] == "pass" else "A rule offered a person", "text": f"{says.piece('escalation', b['rule'])}. Team: {says.team(b['to'])}"})
        elif kind == "country":
            out.append({"kind": "note", "title": "Country", "text": f"They chose {says.country(b['market'])}" if b.get("market") else "It asked in which country, because the answer is not the same in all of them"})
        elif kind in ("verified", "not_verified", "no_answer"):
            out.append({"kind": "note", "title": "Identity", "text": {"verified": "They proved who they are.", "not_verified": "The check failed.", "no_answer": "The service that checks it did not answer."}[kind]})
        elif kind == "person":
            out.append({"kind": "note", "title": "A person wrote to the customer", "text": f"Of {says.team(b['to'])}, for the case {requests.number(b['case'])}."})
        elif kind == "prepared":
            out.append({"kind": "note", "title": "A second person signed an action", "text": f"{says.action(b['action'])}, for the case {requests.number(b['case'])}. It went on to be done."} if b.get("signed") else {"kind": "note", "title": "A person prepared an action", "text": f"{says.action(b['action'])}, for the case {requests.number(b['case'])}. The customer confirms it."})
        elif kind == "error":
            out.append({"kind": "note", "title": "The model failed", "text": "Whatever code had already done was told to the customer."})
        # `sources` is in what was read, `said` and `shown` in what was said, and `reply` is all of a turn together
    return out


# ---- One conversation

def _trace(db, company, row, mask, events, values, clear=False):
    """The trace as data, masked: what the page and the file have in common. With the row of the list, and how things are called."""
    says = Says(db, company, row["release"], mask)
    found = db.one(f"select * from ({LIST}) x where number = %s", row["space"], row["number"])
    looked = {r["event"]: r for r in db.all('select p.event, p.arrived, p."case" from promise_check p join event e on e.id = p.event where e.conversation = %s', row["id"])}
    turns, agent = [], bool(row["session"].get("agent"))
    for n, turn in enumerate(_turns(events), 1):
        turns.append({"n": n, "event": turn[0]["id"], "at": turn[0]["at"].isoformat(), "said": _said(mask, turn), "steps": _inside(db, says, mask, turn, values, looked)})
    topic = next((says.piece("topic", e["body"]["topic"]) for e in events if e["body"]["kind"] == "topic" and e["body"].get("cards")), None)
    broken = next((e["body"]["to"] for e in events if e["id"] in looked and not looked[e["id"]]["arrived"]), None)
    session = row["session"]
    return {"number": row["number"], "title": _heading(says, found, topic, broken), "result": found["result"], "says": RESULTS[found["result"]], "lost": found["lost"], "cases": [requests.number(x) for x in found["cases"] or []],
            "country": says.country(session["market"]), "language": says.language(session["language"]), "started": row["started"].isoformat(), "at": row["last_at"].isoformat(), "ended": tracing.ended(row["last_at"]), "test": row["test"], "invented": row["space"].endswith(INVENTED),
            "customer": mask.customer if not clear else None, "who": "agent" if agent else session.get("kind", "customer"), "release": row["release"], "forgotten": row["forgotten"] and row["forgotten"].isoformat(), "turns": turns}, found, says


def _name(db, row):
    found = db.one("select body->>'name' as name from thing where space = %s and kind = 'customer' and id = %s", row["space"], row["session"]["customer"]) if row["session"]["customer"] else None
    return found and found["name"]


def get(db, company, who, given):
    """The trace, for this person."""
    row, how = _conversation(db, company, who, given)
    events, values, clear = _events(db, row["id"]), _values(db, row["id"]), how == "clear"
    mask = _mask(db, row, events, values, who, off=clear)
    trace, found, says = _trace(db, company, row, mask, events, values, clear)
    if clear:
        trace["customer"] = _name(db, row)
    elif mask.customer != "•••" and row["session"]["customer"]:      # the name in the heading of the page can be seen too
        trace["customer"] = mask.text(_name(db, row) or "") or mask.customer
    names, reads = drafts._names(db, company), _readers(who, row["session"]["market"])
    remarks = db.all("select * from remark where conversation = %s order by id", row["id"])
    until = {r["field"]: r["until"].isoformat() for r in db.all("select field, max(until) as until from reveal where conversation = %s and person = %s and until > %s group by field", row["id"], who.id, hours.clock())}
    days = setting(db, company, "trace.days")
    return {**trace, "clear": clear, "hidden": [{**h, "until": until.get(h["field"])} for h in mask.hidden.values()], "minutes": SHOWN.seconds // 60,
            "remarks": [{"id": r["id"], "by": names.get(r["person"], r["person"]), "at": r["at"].isoformat(), "text": mask.text(r["text"]), "finding": r["finding"], "department": says.team(r["department"]), "answer": mask.text(r["answer"] or ""), "answered_by": names.get(r["answered_by"], r["answered_by"])} for r in remarks],
            "similar": _similar(db, company, who, row, found) if reads else None, "days": days, "deleted_on": (row["last_at"] + datetime.timedelta(days)).date().isoformat(),
            "pieces": _to_draft(db, company, who, events), "can": {"reveal": reads and not clear, "hide": reads and not clear, "remark": True, "finding": reads and people.somewhere(who, "note_finding"), "export": reads and people.somewhere(who, "export")}}


def _similar(db, company, who, row, found):
    """The last ones with the same action in the same country."""
    if not found["action"]:
        return []
    rows = db.all(f"select * from ({LIST}) x where action = %s and market is not distinct from %s and number <> %s and not test order by last_at desc limit 5", row["space"], found["action"], found["market"], row["number"])
    return [{"number": r["number"], "cases": [requests.number(x) for x in r["cases"] or []], "at": r["last_at"].isoformat(), "result": r["result"], "says": RESULTS[r["result"]], "lost": r["lost"]} for r in rows]


def _to_draft(db, company, who, events):
    """The pieces of the conversation that this person may propose to change, as they are now, the ones that its replies used first."""
    documents, cards = drafts._cards(db, drafts.active(db, company))
    markets, last, asked = documents["company"]["markets"], {}, []
    for e in events:
        b = e["body"]
        asked += [(0, u["kind"], u["id"], e["id"]) for u in b.get("used", [])] if b["kind"] == "sources" else [(1, "topic", b["topic"], e["id"])] if b["kind"] == "topic" else [(0, "policy", b["rule"], e["id"])] if b["kind"] == "decision" else []
    for order, kind, id, event in sorted(asked, key=lambda x: x[0]):
        card = cards.get(kind, {}).get(id)
        if card and drafts.may_change(who, kind, card["_dep"], markets):
            last[kind, id] = event
    return [{"kind": k, "id": i, "name": title(k, cards[k][i]), "event": event} for (k, i), event in last.items()]


# ---- Finding one

def list_(db, company, who, given):
    """The conversations that this person may read, the last one first. Nobody is looked for by their name: the reference is the number of the case."""
    people.need_somewhere(who, "see_conversation")
    documents, cards = drafts._cards(db, drafts.active(db, company))
    says = Says(db, company, drafts.active(db, company), None)
    page, info = number(given, "page"), documents["company"]
    asked = {"market": one_of(given, "market", info["markets"], "There is no such country."), "language": one_of(given, "language", documents["languages"]["languages"], "There is no such language."),
             "result": one_of(given, "result", RESULTS, "There is no such result."), "action": text(given, "action", needed=False), "rule": text(given, "rule", needed=False)}
    since, until = versions._day(given, "from"), versions._day(given, "to")
    if since and until and since > until:
        raise Mistake("The first date is after the last one.", "from")
    wanted, piece, person = text(given, "number", needed=False), text(given, "piece", needed=False), one_of(given, "person", ["yes", "no", "lost"], drafts.ODD)
    where, values = ["true"], []

    def only(sql, *more):
        where.append(sql)
        values.extend(more)

    for name, value in asked.items():
        if value:
            only(f"{name} = %s", value)
    if since:
        only("last_at::date >= %s", since)
    if until:
        only("last_at::date <= %s", until)
    if person:
        only({"yes": "cases is not null", "no": "cases is null", "lost": "lost"}[person])
    if not given.get("tests"):
        only("not test")
    if wanted:
        n = wanted.strip().lstrip("#")
        only("""(number::text = %s or exists (select 1 from unnest(cases) k where length(%s) >= 4 and starts_with(k, lower(%s)))
                or exists (select 1 from complaint q where q.conversation = x.id and lower(q.number) = lower(%s)))""", n, n, n, n)
    if piece:
        ids = _pieces_called(cards, piece.strip())
        only("""exists (select 1 from event e where e.conversation = x.id and (e.body->>'kind' = 'topic' and (e.body->>'topic' = any(%s) or e.body->'cards' ?| %s)
                or e.body->>'kind' = 'decision' and e.body->>'rule' = any(%s)))""", ids, ids, ids)
    mine, more = _where_mine(who, info["markets"])
    only(mine, *more)
    rows = db.all(f"select *, count(*) over () as total from ({LIST}) x where {' and '.join(where)} order by last_at desc, number desc limit %s offset %s", company, *values, ROWS, page * ROWS)
    known = db.all("select distinct body->>'action' as action, body->>'rule' as rule from event where space = %s and body->>'kind' = 'decision'", company)
    return {"conversations": [{"number": r["number"], "cases": [requests.number(x) for x in r["cases"] or []], "at": r["last_at"].isoformat(), "result": r["result"], "says": RESULTS[r["result"]], "lost": r["lost"], "test": r["test"], "agent": r["agent"],
                               "action": says.action(r["action"]) if r["action"] else None, "country": says.country(r["market"]), "language": says.language(r["language"])} for r in rows],
            "total": rows[0]["total"] if rows else 0, "size": ROWS, "any": bool(rows) or bool(db.one("select 1 from conversation c where space = %s and exists (select 1 from event where conversation = c.id) limit 1", company)),
            "masked": people.somewhere(who, "reveal"), "accesses": people.somewhere(who, "export"),
            "markets": {m: x["name"] for m, x in info["markets"].items()}, "languages": documents["languages"]["languages"], "results": RESULTS,
            "actions": sorted(({"id": a, "name": says.action(a)} for a in {r["action"] for r in known}), key=lambda x: x["name"]), "rules": sorted(({"id": x, "name": _rule_named(says, x)} for x in {r["rule"] for r in known}), key=lambda x: x["name"])}


def _rule_named(says, rule):
    """For choosing one: a condition with what it asks."""
    if rule.startswith("condition "):
        try:
            left, op, right = check.yaml.safe_load(rule.removeprefix("condition "))
            return f"{says.datum(left)} {OP.get(op, op)} {says.datum(right).lower() if isinstance(right, str) and '.' in right else right}"
        except Exception:      # written in another way
            return rule
    return says.rule(rule)


def _pieces_called(cards, words):
    plain = masking.flat(words)[0]
    return [words, *(id for kind, group in cards.items() for id, card in group.items() if kind != "department" and plain in masking.flat(title(kind, card))[0])][:500]


def _where_mine(who, markets):
    """The conversations that somebody may read, as a condition: those of their countries, masked, and those of their cases."""
    if _readers(who, None):
        return "true", ()
    seen = [m for m in markets if _readers(who, m)]
    mine = [f"{d}|{m}" for p in who.permissions if "handle_case" in people.KEYS[p["key"]] for d in (p["departments"] or ["*"]) for m in (p["markets"] or ["*"])]
    return """(market = any(%s) or exists (select 1 from support_case s where s.conversation = x.id and not s.waiting
               and exists (select 1 from unnest(%s::text[]) k where split_part(k, '|', 1) in ('*', s.body->>'department') and (split_part(k, '|', 2) = '*' or split_part(k, '|', 2) = s.body->>'market'))))""", (seen, mine)


# ---- Seeing a hidden datum

def reveal(db, company, who, given):
    """Opens one datum, for this person and for some minutes. It needs a reason and a case, and stays in their name."""
    row = _masked_only(db, company, who, given)
    field, reason, case = text(given, "field"), _written(given, "reason", "Say why you need to see it."), _case(db, company, given)
    events, values = _events(db, row["id"]), _values(db, row["id"])
    mask = _mask(db, row, events, values, who)
    trace, *_ = _trace(db, company, row, mask, events, values)
    mask.text(_name(db, row) or "")
    if field not in mask.hidden:
        raise Changed("That datum is not in the conversation any more.")
    now = hours.clock()
    with db.tx() as c:
        c.execute('insert into reveal (conversation, person, field, reason, "case", at, until) values (%s, %s, %s, %s, %s, %s, %s)', (row["id"], who.id, field, reason, case, now, now + SHOWN))
        people.note(c, company, who, "saw a hidden datum", "conversation", row["number"], {"what": mask.hidden[field]["kind"], "why": reason, "case": case, "until": (now + SHOWN).isoformat()})
    return get(db, company, who, {"number": row["number"]})


def _written(given, name, says):
    value = given.get(name)
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise Mistake(says, name)
    if len(value.strip()) > LONGEST:
        raise Mistake(f"It is too long: {LONGEST:,} letters at most.", name)
    return value.strip()


def _case(db, company, given):
    """The number of a case or of a complaint of the company, as people write it."""
    value = _written(given, "case", "Say for which case.").lstrip("#")
    found = db.one("select id from support_case where space = %s and not waiting and upper(left(id, 6)) = upper(%s) limit 1", company, value)
    if found:
        return requests.number(found["id"])
    complaint = db.one("select number from complaint where space = %s and upper(number) = upper(%s)", company, value)
    if not complaint:
        raise Mistake("There is no case or complaint with that number.", "case")
    return complaint["number"]


def hide(db, company, who, given):
    """Something that code left in view and should not be. From now on it is hidden in this conversation, for everybody who reads it masked."""
    row, words = _masked_only(db, company, who, given), _written(given, "text", "Write what should be hidden, as it is in the conversation.")
    if not 2 <= len(words) <= 200:
        raise Mistake("Write between 2 and 200 letters.", "text")
    events, values = _events(db, row["id"]), _values(db, row["id"])
    trace, *_ = _trace(db, company, row, _mask(db, row, events, values), events, values)
    seen = " ".join(m["text"] for t in trace["turns"] for m in t["said"]) + " " + json.dumps([t["steps"] for t in trace["turns"]], ensure_ascii=False)
    if not masking._pattern("other", words).search(masking.flat(seen)[0]):
        raise Mistake("That is not in view in this conversation. Copy it as it is written there.", "text")
    with db.tx() as c:
        c.execute("insert into should_hide (conversation, person, text) values (%s, %s, %s)", (row["id"], who.id, words))
        people.note(c, company, who, "said that something should be hidden", "conversation", row["number"])      # not what it is: the record is never deleted
    return get(db, company, who, {"number": row["number"]})


def accesses(db, company, who, given):
    """Who has seen what, for independent control."""
    people.need_somewhere(who, "export")
    page, names = number(given, "page"), drafts._names(db, company)
    rows = db.all('select v.*, c.number, count(*) over () as total from reveal v join conversation c on c.id = v.conversation where c.space = %s order by v.id desc limit %s offset %s', company, ROWS, page * ROWS)
    return {"accesses": [{"by": names.get(r["person"], r["person"]), "number": r["number"], "what": masking.LABELS.get(r["field"].split(":")[0], "A datum"), "reason": r["reason"], "case": r["case"], "at": r["at"].isoformat(), "until": r["until"].isoformat()} for r in rows],
            "total": rows[0]["total"] if rows else 0, "size": ROWS, "people": [{"id": k, "name": n} for k, n in sorted(names.items(), key=lambda x: x[1])]}


# ---- What is written beside it

def remark(db, company, who, given):
    """A note beside the trace. With `finding`, of independent control: it goes to whoever is in charge, and changes nothing."""
    finding, words = given.get("finding") is True, _written(given, "text", "Write the note.")
    if finding:
        people.need_somewhere(who, "note_finding")
    if "kind" in given:      # about a piece: only a finding
        if not finding:
            raise Mistake(drafts.ODD, "finding")
        kind, id = drafts._named(given, write=False)
        found = db.one("select department from piece_version where company = %s and kind = %s and card = %s order by version desc limit 1", company, kind, id)
        if not found or not found["department"]:
            raise Mistake("There is no such piece.", "card")
        with db.tx() as c:
            _remark(c, company, who, words, True, found["department"], kind=kind, card=id)
        return {}
    row, _ = _conversation(db, company, who, given)
    department = _in_charge(db, row) if finding else None
    if finding and not department:
        raise Mistake("It is not known which department this is about, because nothing was opened or decided. Note it about a piece, from its history.", "text")
    with db.tx() as c:
        _remark(c, company, who, words, finding, department, conversation=row)
    return get(db, company, who, {"number": row["number"]})


def _remark(c, company, who, words, finding, department, conversation=None, kind=None, card=None):
    id = c.execute("insert into remark (company, person, text, conversation, kind, card, finding, department) values (%s, %s, %s, %s, %s, %s, %s, %s) returning id",
                   (company, who.id, words, conversation and conversation["id"], kind, card, finding, department)).fetchone()["id"]
    about = ("conversation", conversation["number"]) if conversation else (kind, card)
    people.note(c, company, who, "noted a finding" if finding else "wrote a note beside a conversation", *about, {"remark": id})


def _in_charge(db, row):
    """The department of the last action that was decided or, without any, of the last topic that was opened."""
    _, cards = drafts._cards(db, row["release"])
    for r in db.all("select body from event where conversation = %s and body->>'kind' in ('decision', 'topic') order by body->>'kind', id desc", row["id"]):
        b = r["body"]
        card = cards["action"].get(b.get("action")) if b["kind"] == "decision" else cards["topic"].get(b["topic"]) or cards["concept"].get(b["topic"])
        if card:
            return card["_dep"]
    return None


def findings(db, company, who):
    """Those that wait for this person, as rows of the inbox."""
    names = drafts._names(db, company)
    for r in db.all("select f.*, c.number, c.session->>'market' as market from remark f left join conversation c on c.id = f.conversation where f.company = %s and f.finding and f.answered_at is null order by f.id", company):
        if people.may(who, "sign_as_owner", r["department"], None, r["kind"]) or r["market"] and people.may(who, "sign_as_owner", r["department"], r["market"], r["kind"]):
            card = r["card"] and drafts._cards(db, drafts.active(db, company))[1].get(r["kind"], {}).get(r["card"])
            yield {"what": "finding", "finding": r["id"], "text": r["text"], "by": names.get(r["person"], r["person"]), "at": r["at"].isoformat(), "kinds": [r["kind"]] if r["kind"] else [], "markets": [r["market"]] if r["market"] else list(drafts._cards(db, drafts.active(db, company))[0]["company"]["markets"]),
                   "kind": r["kind"], "card": r["card"], "conversation": r["number"], "title": title(r["kind"], card) if card else r["card"] or f"Conversation {r['number']}", "can_draft": bool(card) and drafts.may_change(who, r["kind"], card["_dep"], [r["market"]] if r["market"] else [])}


def answer_finding(db, company, who, given, reason):
    """Whoever is in charge has looked at it, and says what follows."""
    found = next((r for r in findings(db, company, who) if r["finding"] == number(given, "finding")), None)
    if not found:
        raise Changed("Somebody has already answered it.")
    with db.tx() as c:
        if not c.execute("update remark set answer = %s, answered_by = %s, answered_at = now() where id = %s and answered_at is null", (reason, who.id, found["finding"])).rowcount:
            raise Changed("Somebody has already answered it.")
        people.note(c, company, who, "answered a finding", "conversation" if found["conversation"] else found["kind"], found["conversation"] or found["card"], {"remark": found["finding"], "why": reason})
    return found


def draft(db, company, who, given):
    """A draft with a piece of the conversation, which remembers the turn where it began."""
    row, _ = _conversation(db, company, who, given)
    kind, id = drafts._named(given)
    found = next((p for p in _to_draft(db, company, who, _events(db, row["id"])) if (p["kind"], p["id"]) == (kind, id)), None)
    if not found:
        raise NotAllowed(people.NO)
    last = db.one("select coalesce(max(id), 0) as n from draft")["n"]
    opened = drafts.open_(db, company, who, {"kind": kind, "card": id})["id"]
    with db.tx() as c:
        c.execute("update draft set origin = 'conversation', turn = %s where id = %s and id > %s and author = %s", (found["event"], opened, last, who.id))      # not if they already had one with this piece
        people.note(c, company, who, "opened a draft from a conversation", "draft", opened, {"conversation": row["number"]})
    return {"id": opened, "kind": kind, "card": id}


# ---- Files for independent control

def export(db, company, who, given):
    """A file with what is needed to rebuild a decision, always masked, with its date and its fingerprint: {name, text, fingerprint}. It is noted."""
    people.need_somewhere(who, "export")
    what = one_of(given, "what", ["conversation", "piece", "person"], drafts.ODD)
    if what == "conversation":
        row = _masked_only(db, company, who, given)
        events, values = _events(db, row["id"]), _values(db, row["id"])
        mask = _mask(db, row, events, values)
        body, *_ = _trace(db, company, row, mask, events, values)
        names = drafts._names(db, company)
        body["notes"] = [{"by": names.get(r["person"], r["person"]), "at": r["at"], "text": mask.text(r["text"]), "finding": r["finding"], "answer": mask.text(r["answer"] or "")} for r in db.all("select * from remark where conversation = %s order by id", row["id"])]
        about, name = ("conversation", row["number"]), f"conversation-{row['number']}"
    elif what == "piece":
        kind, id = versions._piece(given)
        body, about, name = _history(db, company, kind, id), (kind, id), f"{kind}-{id}"
    elif what == "person":
        id = text(given, "person")
        body, about, name = _permissions(db, company, id), ("person", id), f"permissions-{id}"
    else:
        raise Mistake(drafts.ODD, "what")
    now = hours.clock()
    file = json.dumps({"what": what, "company": company, "made": now.isoformat(timespec="seconds"), "by": who.name, "personal_data": "hidden", "content": body}, ensure_ascii=False, indent=2, default=str) + "\n"
    mark = hashlib.sha256(file.encode()).hexdigest()
    with db.tx() as c:
        people.note(c, company, who, "exported a file", *about, {"fingerprint": mark, "made": now.isoformat(timespec="seconds")})
    safe = masking.re.sub(r"[^\w.-]+", "-", name)
    return {"name": f"{safe}-{now:%Y-%m-%d}.json", "text": file, "fingerprint": mark}


def _history(db, company, kind, id):
    """A piece: its versions, who wrote and who signed each one, on what evidence, and with which tests."""
    rows, names = versions._rows(db, company, kind, id), drafts._names(db, company)
    signed = db.all("""select q.draft, s.person, s.as_key, s.decision, s.reason, s.at, s.evidence from signature s join signature_request q on q.id = s.request where q.draft = any(%s) order by s.id""", [r["draft"] for r in rows if r["draft"]])
    wrote = db.all("select draft, person from draft_author where draft = any(%s) order by person", [r["draft"] for r in rows if r["draft"]])
    tests = db.all("select draft, started, finished, provider, model, summary, accepted_loss, accepted_by from draft_test where draft = any(%s) order by id", [r["draft"] for r in rows if r["draft"]])

    def of(all_, draft):
        return [{k: names.get(v, v) if k in ("person", "accepted_by") else v for k, v in x.items() if k != "draft"} for x in all_ if draft and x["draft"] == draft]
    return {"kind": kind, "id": id, "stops": stopping.history(db, company, kind, id),
            "versions": [{"version": r["version"], "at": r["at"], "release": r["release"], "how": r["how"], "body": r["body"], "written_by": [x["person"] for x in of(wrote, r["draft"])], "signatures": of(signed, r["draft"]), "tests": of(tests, r["draft"])} for r in rows]}


def _permissions(db, company, id):
    found = db.one("select id, name, active, responsible, department from person where company = %s and id = %s", company, id)
    if not found:
        raise Mistake("There is no such person.", "person")
    names = drafts._names(db, company)
    rows = db.all("select key, departments, markets, kinds, languages, from_date, until_date, state, given_by, accepted_by, reason, deputy_of from permission where company = %s and person = %s order by id", company, id)
    record = db.all("select at, person, what, body from record where company = %s and about_kind = 'person' and about_id = %s order by id", company, id)
    return {"person": found["name"], "active": found["active"], "responsible": names.get(found["responsible"], found["responsible"]), "department": found["department"], "permissions": [{**r, **{k: names.get(r[k], r[k]) for k in ("given_by", "accepted_by")}} for r in rows], "record": [{**r, "person": names.get(r["person"], r["person"])} for r in record]}


CALLS = {"trace_list": list_, "trace_get": get, "trace_reveal": reveal, "trace_hide": hide, "trace_remark": remark, "trace_draft": draft, "trace_export": export, "trace_accesses": accesses}
