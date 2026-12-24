"""The exceptions to a policy: whoever has a case asks for one, and somebody else decides. The gate says whether it can be asked for, and decides again when the action runs.
What is authorised counts for that action, that thing and those values, for an hour and once: assistant/exceptions.py."""
import dataclasses
import statistics

from assistant import attending, changes, exceptions, hours, requests
from assistant.db import as_jsonb
from assistant.hiding import hide
from assistant.loading import check

from . import cases, people
from .content import number, one_of, text
from .drafts import ODD
from .errors import Changed, Mistake, NotAllowed

VERB = {"supervisor": "supervise"}      # what lets somebody authorise, for each of the `authorisers` of model.yaml
STATES = {"asked": "Waiting for a decision", "authorised": "Authorised", "refused": "Refused", "another": "Another amount", "withdrawn": "Withdrawn", "used": "Used", "expired": "Its hour has passed"}
QUICK = {"least": 10, "share": 0.9, "seconds": 15}      # from how many decisions in a week, how many of them authorised and how fast, somebody may be signing without looking
REVIEWED = 5
NONE = "This policy admits no exceptions."


def supervises(who, department, market, markets):
    """Whether it is of the teams and countries that they supervise. If nobody knows the country, any of them is enough."""
    return any(people.may(who, "handle_case", department, m) and people.may(who, "supervise", department, m) for m in ([market] if market else markets))


# ---- Whether it can be asked for

def admits(case, policy):
    """The exception that a policy admits in the country of the case, as the gate reads it: {by, up_to}. Nothing if it admits none."""
    card = case.now.cards["policy"].get(policy)
    if card and case.market:
        card = check.in_market({"policy": {policy: card}, "topic": {}, "article": {}}, case.market)["policy"].get(policy)
    return (card or {}).get("exception") or {}


def limit(case, action, policy):
    """Up to where it may be authorised, in words."""
    return ". ".join(case.says.check(action["id"], {"check": "condition", "left": a, "op": op, "right": b}) for a, op, b in admits(case, policy)["up_to"])


def possible(case, action, target, parameters, d, session=None):
    """Whether somebody could authorise what the gate has just refused, `d`: (True, up to where) or (False, why not)."""
    policy = d["rule"]
    exception = admits(case, policy)
    if d["result"] != "denied" or not exception:
        return False, NONE
    after = attending.rule(case.systems, session or case.session, action, target, parameters, exception={"policy": policy, "by": exception["by"], "id": None})
    if after["result"] == "denied" and after["rule"] == policy:
        return False, f"Nobody can authorise that. The most that can be authorised: {limit(case, action, policy)}."
    if after["result"] in ("denied", "to_a_person"):
        return False, f"It cannot be authorised either, because of something else: {case.says.rule(after['rule'])}."
    return True, limit(case, action, policy)


def asked(case, given):
    """What the page asks for: (action, target, parameters)."""
    id, target = text(given, "action"), text(given, "target")
    card = case.now.group(case.market, "agent", "action").get(id) if case.known else None
    if not card or target not in case.things.get(card["target"], {}):
        raise Mistake("That cannot be done in this case.", "action")
    action = {**card, "id": id}
    return action, target, cases._parameters(action, given)


def ask(db, company, who, given):
    """Whoever has the case asks for an exception, with the reason."""
    case = cases.Case(db, company, who, given).mine()
    (action, target, parameters), reason = asked(case, given), cases._sentence(given, "reason", "Write why it should be done.")
    d = attending.rule(case.systems, case.session, action, target, parameters)
    if d["result"] != "denied":
        raise Mistake("It needs nobody's authorisation. Prepare it.")
    can, why = possible(case, action, target, parameters, d)
    if not can:
        raise Changed(f"It cannot be done. {why}")
    if not _deciders(db, case, who.id):
        raise Mistake("There is nobody who can authorise it in this team and country.")
    with db.tx() as c:
        if not c.execute("select 1 from support_case where id = %s and closed is null and assigned = %s for update", (case.id, who.id)).fetchone():
            raise Changed("Somebody has changed this case meanwhile. Open it again.")
        c.execute("update exception_request set state = 'withdrawn' where case_id = %s and action = %s and target = %s and state = 'asked'", (case.id, action["id"], target))      # the last one is the good one
        id = c.execute("insert into exception_request (case_id, action, target, parameters, policy, reason, asked_by, at) values (%s, %s, %s, %s, %s, %s, %s, %s) returning id",
                       (case.id, action["id"], target, as_jsonb(parameters), d["rule"], reason, who.id, hours.clock())).fetchone()["id"]
        people.note(c, company, who, "asked for an exception to a policy", "case", case.id, {"exception": id, "policy": d["rule"], "action": action["id"], "target": target})
    return cases.get(db, company, who, given)


def _deciders(db, case, but):
    return [p for p in people.staff(db, case.company) if p.id != but and supervises(p, case.department, case.market, case.markets)]


# ---- As whoever has the case sees them

def _state(row):
    return "expired" if row["state"] == "authorised" and row["expires"] <= hours.clock() else row["state"]


def _values(case, action, values):
    return "; ".join(f"{cases._named(k)}: {case.says.value(action, f'parameter.{k}', v)}" for k, v in values.items())


def card_target(case, action):
    return case.now.group(case.market, "agent", "action").get(action, {}).get("target")


def of_case(case):
    """Those of this case, with what was decided."""
    out = []
    for r in case.db.all("select * from exception_request where case_id = %s and state <> 'withdrawn' order by id", case.id):
        state, by = _state(r), case.names.get(r["decided_by"], r["decided_by"])
        says = {"asked": "A supervisor has to decide.", "authorised": f"{by} has authorised it until {r['expires'] and case.hour(r['expires'])}. It can be done once.", "refused": f"{by} has refused it.", "used": f"{by} authorised it, and it has been used.",
                "expired": f"{by} authorised it, and nobody used it in its hour. Ask for it again.", "another": f"{by} would authorise this instead: {_values(case, r['action'], r['other'] or {})}. Ask for it."}[state]
        ways = {}
        if state == "authorised" and r["decided_by"] != case.who.id and (thing := case.things.get(card_target(case, r["action"]), {}).get(r["target"])):
            action = {**case.now.group(case.market, "agent", "action")[r["action"]], "id": r["action"]}
            d = attending.rule(case.systems, case.session, action, r["target"], r["parameters"], exception=exceptions.still(case.db, r["id"]))
            ways = {k: v for k, v in cases._option(case, action, r["target"], thing, d).items() if k in ("chat", "phone")}
        out.append({"id": r["id"], **ways, "fields": cases.fields(case.now.group(case.market, "agent", "action").get(r["action"], {"parameters": {}})), "action": r["action"], "name": case.says.action(r["action"]), "target": r["target"], "parameters": r["parameters"], "values": _values(case, r["action"], r["parameters"]), "state": state, "state_says": STATES[state], "says": says, "note": r["note"], "reason": r["reason"],
                    "other": {**r["parameters"], **r["other"]} if state == "another" and r["other"] else None, "mine": r["decided_by"] == case.who.id})
    return out


# ---- As whoever decides sees them

def _amount(case, action, policy):
    """The number on which the limit depends, which is what can be asked to be another one, or None."""
    return next((p for p, kind in action["parameters"].items() if kind in ("amount", "number") and any(c[0] == f"parameter.{p}" for c in admits(case, policy).get("up_to", []))), None)


def _request(db, company, who, row):
    """A request with its case and what the gate says of it now, with the limits of whoever asked."""
    case = cases.Case(db, company, who, {"case": row["case_id"]})
    asker = people.person(db, company, row["asked_by"])
    card = case.now.group(case.market, "agent", "action").get(row["action"])
    thing = card and case.things.get(card["target"], {}).get(row["target"])
    if not card or not thing or not asker or not asker.human_agent:
        return case, None, None, None, (False, "What it is about is no longer there.")
    action, session = {**card, "id": row["action"]}, dataclasses.replace(case.session, agent=asker.human_agent)
    d = attending.rule(case.systems, session, action, row["target"], row["parameters"])
    can = possible(case, action, row["target"], row["parameters"], d, session) if d["result"] == "denied" else (False, "It no longer needs to be authorised.")
    return case, action, session, d, can


def to_decide(db, company, who, row):
    """A request, ready to be decided: what they want, what code has checked, and what would change."""
    case, action, session, d, (can, why) = _request(db, company, who, row)
    names, customer = case.names, case.customer()
    base = {"id": row["id"], "case": case.id, "number": requests.number(case.id), "by": names.get(row["asked_by"], row["asked_by"]), "at": case.hour(row["at"]), "reason": row["reason"], "can": can, "why_not": None if can else why, "yours": row["asked_by"] == who.id}
    if not action:
        return {**base, "says": f"{base['by']} asked for an exception.", "blocked": "", "checked": [], "effect": "", "amount": None, "button": "Authorise", "limit": ""}
    thing, words = case.things[action["target"]][row["target"]], changes.Words(case.now, "en")
    after = attending.rule(case.systems, session, action, row["target"], row["parameters"], exception={"policy": row["policy"], "by": who.id, "id": row["id"]})
    checked = [case.says.check(action["id"], s) for s in after["steps"] if s["holds"] and s["check"] in ("ownership", "condition", "policy")]
    n = db.one("select count(*) as n from support_case where space = %s and not waiting and body->>'customer' = %s and body->>'verification' <> 'none'", case.systems.space, case.session.customer)["n"]
    checked.append(f"There {'is 1 case' if n == 1 else f'are {n} cases'} of this customer on record, this one included")
    broken = next((s for s in reversed(d["steps"]) if s["holds"] is False), {})
    own = [f"{case.says.datum(k)}: {case.says.value(action['id'], k, v)}" for k, v in (broken.get("values") or {}).items() if not k.startswith("parameter.")]
    amount, field = _amount(case, action, row["policy"]), action.get("shows", {}).get("now")
    was, new = (words.now(action, thing), words.new(action, thing, row["parameters"])[0]) if "shows" in action else ("", "")
    value = amount and case.says.value(action["id"], f"parameter.{amount}", row["parameters"].get(amount))
    name = action["name"][:1].lower() + action["name"][1:]
    return {**base, "says": f"{base['by']} wants to {name}{f' of {value}' if value else ''}. Customer: {customer}.", "values": _values(case, action["id"], {k: v for k, v in row["parameters"].items() if k != amount}),
            "blocked": ". ".join(x for x in (case.says.rule(row["policy"]), *own) if x), "checked": checked, "effect": f"{cases._named(field)}: from {was} to {new}" if field and was and new else action["effect"],
            "amount": amount and {"name": amount, "label": cases._named(amount), "value": row["parameters"].get(amount), "money": action["parameters"][amount] == "amount"}, "button": f"Authorise {value}" if value else "Authorise", "limit": why if can else ""}


def waiting(db, company, who, systems):
    """The requests that this person may decide, and those that they asked for themselves. The first time that they have one in front of them is written down."""
    rows = db.all("""select r.*, s.body->>'department' as department, s.body->>'market' as market from exception_request r join support_case s on s.id = r.case_id
                     where s.space = %s and s.closed is null and r.state = 'asked' order by r.id""", systems.space)
    mine = [r for r in rows if supervises(who, r["department"], r["market"], systems.company.info["markets"])]
    if new := [r["id"] for r in mine if r["asked_by"] != who.id and who.id not in r["opened"]]:
        db.run("update exception_request set opened = opened || %s where id = any(%s)", as_jsonb({who.id: hours.clock().isoformat()}), new)
    return mine


def decide(db, company, who, given):
    """Authorises a request, refuses it or asks for another amount. Whoever asked never decides."""
    people.need_somewhere(who, "supervise")
    how = one_of(given, "how", ["authorise", "refuse", "another"], ODD)
    systems = cases.systems_of(db, company)
    row = db.one("select r.*, s.body->>'department' as department, s.body->>'market' as market from exception_request r join support_case s on s.id = r.case_id where s.space = %s and r.id = %s", systems.space, number(given, "id"))
    if not how or not row:
        raise Mistake("There is no such request." if how else ODD, "id")
    if not supervises(who, row["department"], row["market"], systems.company.info["markets"]):
        raise NotAllowed(cases.ELSEWHERE)
    if row["asked_by"] == who.id:
        raise NotAllowed("You asked for it, so somebody else has to decide.")
    if row["state"] != "asked":
        raise Changed("Somebody has already decided it, or it was withdrawn.")
    case, action, _, _, (can, why) = _request(db, company, who, row)
    note, other, now = given.get("note") or "", None, hours.clock()
    if not isinstance(note, str) or "\0" in note or len(note) > cases.SENTENCE:
        raise Mistake(f"Write it in {cases.SENTENCE} letters at most.", "note")
    if how == "authorise" and not can:
        raise Changed(why)
    if how == "another":
        name = action and _amount(case, action, row["policy"])
        if not name:
            raise Mistake("There is no amount to change in this request.")
        other = {name: cases._parameters({"parameters": {name: action["parameters"][name]}}, {"parameters": {name: given.get("amount")}})[name]}
        if other[name] == row["parameters"].get(name):
            raise Mistake("That is the amount that they have asked for.", "amount")
        able, up_to = possible(case, action, row["target"], {**row["parameters"], **other}, {"result": "denied", "rule": row["policy"]}, dataclasses.replace(case.session, agent=people.person(db, company, row["asked_by"]).human_agent))
        if not able:
            raise Mistake(up_to, "amount")
    state = {"authorise": "authorised", "refuse": "refused", "another": "another"}[how]
    with db.tx() as c:
        if not c.execute("""update exception_request set state = %s, decided_by = %s, decided_at = %s, expires = %s, other = %s, note = %s where id = %s and state = 'asked'
                            and exists (select 1 from support_case where id = case_id and closed is null)""",
                         (state, who.id, now, now + exceptions.LASTS if how == "authorise" else None, other and as_jsonb(other), hide(note.strip()), row["id"])).rowcount:
            raise Changed("Somebody has already decided it, or the case is closed.")
        people.note(c, company, who, {"authorise": "authorised an exception to a policy", "refuse": "refused an exception to a policy", "another": "asked for another amount in an exception"}[how], "case", row["case_id"], {"exception": row["id"], "policy": row["policy"]})
    return {"state": state, "says": {"authorise": f"Authorised until {case.hour(now + exceptions.LASTS)}. {case.names.get(row['asked_by'], row['asked_by'])} can do it once.", "refuse": "Refused.", "another": "They have been asked for another amount. It needs a new request."}[how]}


# ---- Those that are decided too quickly

def quick(db, who, systems):
    """Who has authorised almost everything, in a few seconds, in the last seven days: [{yours, who, says, review}]. Each person sees only their own; Quality sees all of them, with some to review."""
    rows = db.all("""select r.*, s.body->>'department' as department, s.body->>'market' as market, c.number as talk
                     from (select id, case_id, decided_by, decided_at, opened, state in ('authorised', 'used') as yes, false as signs from exception_request
                           union all select id, case_id, signed_by, decided_at, opened, state = 'signed', true from second_signature) r join support_case s on s.id = r.case_id join conversation c on c.id = s.conversation
                     where s.space = %s and r.decided_by is not null and r.decided_at > %s - interval '7 days' order by md5(r.id::text), r.signs""", systems.space, hours.clock())
    people_, found = {r["id"]: r["name"] for r in db.all("select id, name from person where company = %s", who.company)}, []
    for person in sorted({r["decided_by"] for r in rows}):
        reviews = [r for r in rows if r["decided_by"] == person and people.may(who, "sign_test", r["department"], r["market"])]
        if person != who.id and not reviews:
            continue
        own = [r for r in rows if r["decided_by"] == person] if person == who.id else reviews
        yes = [r for r in own if r["yes"]]
        took = [(r["decided_at"] - hours.datetime.datetime.fromisoformat(r["opened"][person])).total_seconds() for r in own if person in r["opened"]]
        if len(own) < QUICK["least"] or len(yes) < QUICK["share"] * len(own) or not took or statistics.median(took) > QUICK["seconds"]:
            continue
        median = round(statistics.median(took))
        found.append({"yours": person == who.id, "who": people_.get(person, person), "says": f"{len(yes)} of {len(own)} {'authorised or signed' if any(r['signs'] for r in own) else 'authorised'} this week, with a median of {median} second{'' if median == 1 else 's'}. Quality will review {min(REVIEWED, len(yes))} at random.",
                      "review": [{"talk": r["talk"], "number": requests.number(r["case_id"]), "at": r["decided_at"].isoformat()} for r in yes[:REVIEWED]] if reviews and person != who.id else []})
    return found


CALLS = {"exception_ask": ask, "exception_decide": decide}
