"""What reaches the customer's chat from the person who has their case: their messages, the actions that they prepare and how the case ends.
The gate is the same as always, with the human agent in it. Who of the staff may do each thing is looked at before, in desk/cases.py."""
import dataclasses
import datetime

from . import changes, complaints, deadlines, exceptions, hours, signatures, stops, tracing
from .db import as_jsonb
from .guard import CHANGED, Gate, Session, decide, package, with_own
from .knowledge import as_json
from .systems import STILL, Refused

AGREED = 3                                    # cases of before that the chat knows of when the customer comes back
REMEMBERED = datetime.timedelta(days=30)      # and for how long after they were closed
RUN = ("done", "failed", "unknown")
FREE = {"escalated": [], "offered": [], "signals": {}, "counters": {"unresolved": 0, "failed_verifications": 0}, "handed": False}      # the chat begins again, once nobody has the case


def moment():
    return hours.clock().isoformat(timespec="seconds")


def session_of(row, agent=None):
    """The session of the customer's conversation as it is now, with the person who has the case. row: one of `conversation`."""
    session = Session(**row["session"])
    return dataclasses.replace(session, agent=agent, customer=session.customer if session.kind == "customer" else None)


def identified(session):
    return bool(session.customer) and session.verification != "none"


def of_chat(company, systems, session):
    """What the chat uses to write for the customer, without an agent in it."""
    return Gate(company, systems, dataclasses.replace(session, agent=None), {}, None)


def _event(c, systems, conversation, body):
    return c.execute("insert into event (space, conversation, body) values (%s, %s, %s) returning id", (systems.space, conversation, as_jsonb({"at": moment(), **body}))).fetchone()["id"]


def _tell(c, conversation, *said):
    """For the assistant to know it the next time that the customer writes."""
    c.execute("update conversation set aside = aside || %s, last_at = now(), forgotten = null where id = %s", (as_jsonb(list(said)), conversation))


def attended(db, conversation):
    """Whether a person has the conversation now, so the page has to ask whether they have written."""
    return bool(db.one("select 1 from support_case where conversation = %s and not waiting and closed is null limit 1", conversation))


def answered(systems, conversation):
    """The customer has written or pressed something: what was waiting for them waits no more, and the time to answer begins again. That of a complaint only stopped if its country says so."""
    with systems.db.tx() as c:
        for r in c.execute("update support_case set state = 'open' where conversation = %s and state = 'for_customer' returning id, kind", (conversation,)).fetchall():
            if r["kind"] == deadlines.COMPLAINT:
                complaints.goes_on(c, systems.company, r["id"])
            else:
                deadlines.start(c, systems.company, r["id"])


# ---- What can be done

def rule(systems, session, action, target, parameters, state=None, exception=None, confirmed=False):
    """What the gate answers now, without running anything. `exception`: one that was authorised, or that somebody thinks of authorising: {policy, by, id}. `confirmed`: what it would answer if the customer had said yes."""
    d = decide(systems.company, {**(state or systems.state(session, action, target)), "exception": exception}, session, action, target, parameters, confirmed)
    if d["result"] not in ("denied", "to_a_person", "needs_data") and systems.not_known(action["id"], target, session.agent):
        return {**STILL, "steps": with_own(STILL, d["steps"])}
    return d


def possible(systems, session, first=None):
    """Every action of the agent on what the customer has, with what the gate says of it: [(action, target, thing, decision)]. `first`: the thing that the case is about."""
    if not identified(session):
        return []
    things = systems.customer_things(session.customer)
    state = {**things, "agent": {session.agent: systems.agent(session.agent)}}
    found = [({**a, "id": k}, id, thing) for k, a in systems.company.group(session.market, "agent", "action").items() for id, thing in things.get(a["target"], {}).items()]
    stopped = systems.stops()
    return [(a, id, thing, rule(systems, session, a, id, {}, {**state, "stop": stops.of(stopped, "action", a["id"], session.market)} if systems.heeds else state)) for a, id, thing in sorted(found, key=lambda x: (x[1] != first, x[1] != session.customer))]


# ---- What the person writes

def write(c, systems, session, case, by, text, written_in, language, translated=None, sources=(), reason=None):
    """A message to the customer, in their same conversation. Returns its number."""
    id = c.execute("""insert into case_message (case_id, from_kind, by, text, language, translated, written_in, sources, reason) values (%s, 'care', %s, %s, %s, %s, %s, %s, %s) returning id""",
                   (case["id"], by, text, language, translated, written_in, as_jsonb(list(sources)), reason)).fetchone()["id"]
    team = case["body"]["department"]
    _event(c, systems, session.id, {"kind": "person", "message": id, "case": case["id"], "to": team})
    _shown(c, systems, session.id, [("person", translated or text)], language)
    _tell(c, session.id, {"everybody": True, "says": f"A person of the team {team} wrote to them in this chat: {translated or text!r}. That person reads what they answer. If their next message is an answer to it, do not answer in the person's name: "
                                                    "say in one sentence that the person will read it here."})
    return id


def _shown(c, systems, conversation, texts, language):
    for event in tracing.shown(systems.company, language, texts):
        _event(c, systems, conversation, event)


# ---- Preparing an action, and what the customer answers

def key_of(row, conversation):
    return f"{conversation}:case-{row['id']}"


def prepare(systems, session, case, action, target, parameters, by, phone=False):
    """Sends the card to the customer or, if they have confirmed it by telephone, carries it out. Returns the row and the decision: without a row, nothing was prepared."""
    exception = exceptions.find(systems.db, case["id"], action["id"], target, parameters, by)
    d = rule(systems, session, action, target, parameters, exception=exception)
    _decided(systems, session, action, target, parameters, d)
    ready = d["result"] in ("needs_verification", "needs_confirmation", "to_the_app", "allowed") or d["result"] == "needs_data" and not phone and not changes.known(systems.company, action)      # only who they are is asked
    if not ready or phone and d["result"] not in ("needs_confirmation", "allowed"):
        return None, d
    with systems.db.tx() as c:
        c.execute("update case_action set state = 'withdrawn', ended = now() where case_id = %s and action = %s and target = %s and state = 'waiting'", (case["id"], action["id"], target))      # the last one is the good one
        row = c.execute("insert into case_action (case_id, action, target, parameters, by, agent, by_phone, state, exception) values (%s, %s, %s, %s, %s, %s, %s, %s, %s) returning *",
                        (case["id"], action["id"], target, as_jsonb(parameters), by, session.agent, phone, "running" if phone else "to_sign" if d["result"] == "to_the_app" else "waiting", exception and exception["id"])).fetchone()
        if not phone:
            _event(c, systems, session.id, {"kind": "prepared", "prepared": row["id"], "case": case["id"], "action": action["id"], "target": target})
            _tell(c, session.id, {"says": f"A person of the team {case['body']['department']} prepared the action {action['id']} on {target}, and the customer has {'the card to confirm it' if changes.known(systems.company, action) else 'to prove who they are'} on their screen. Do not do it yourself."})
    if d["result"] == "to_the_app":
        systems.to_sign(key_of(row, session.id), action, target, parameters)
    if phone:
        _carry_out(systems, session, case, row, action, (systems.state(session, action, target)[action["target"]].get(target) or {}).get(action.get("shows", {}).get("now")))
        with systems.db.tx() as c:
            _event(c, systems, session.id, {"kind": "prepared", "prepared": row["id"], "case": case["id"], "action": action["id"], "target": target})
    return systems.db.one("select * from case_action where id = %s", row["id"]), d


def _decided(systems, session, action, target, parameters, d):
    systems.log(session.id, {"at": moment(), "kind": "decision", "by": "person", "action": action["id"], "target": target, "parameters": parameters, "result": d["result"], "rule": d["rule"], "to": d["department"], "steps": d.get("steps", [])})


def _thing(systems, session, action, target):
    return systems.state(session, action, target)[action["target"]].get(target) or {}


def signed(systems, session, case, row, action, by, signature):
    """Somebody gives the second signature, and the action is carried out with all the data locked. Returns {state}, or {refused: what the gate answered} if it can no longer be done, and then nothing was done nor said to the customer."""
    result = _carry_out(systems, session, case, row, action, (row["seen"] or {}).get("now"), {"id": signature, "by": by})
    if "refused" not in result:
        with systems.db.tx() as c:
            _event(c, systems, session.id, {"kind": "prepared", "prepared": row["id"], "case": case["id"], "action": action["id"], "target": row["target"], "signed": by})
    return result


def _carry_out(systems, session, case, row, action, seen, signature=None):
    """The customer has said yes. The gate looks again with the data locked, and what is read afterwards says how it ended. Returns the note if it has changed since they saw it, and then nothing was done."""
    company, db, chat = systems.company, systems.db, of_chat(systems.company, systems, session)
    words, field, read, last = chat.words(), action.get("shows", {}).get("now"), {}, []

    def still_so(state):
        read.update(state[action["target"]].get(row["target"]) or {})
        d = decide(company, state, session, action, row["target"], row["parameters"], True)
        last[:] = d["steps"]
        return CHANGED if d["result"] == "allowed" and read.get(field) != seen else d

    def ended(state, text, at=None):
        db.run("update case_action set state = %s, note = %s, ended = now() where id = %s", state, text, row["id"])
        with db.tx() as c:
            _shown(c, systems, session.id, [("approved_text", text)], words.language)
            _tell(c, session.id, {"says": f"The customer confirmed the action {action['id']} on {row['target']} that a person of the team had prepared{' by telephone' if row['by_phone'] else ''}, and it was {dict(done='done', failed='not done', unknown='not known whether it was done').get(state, 'not done')}. They have read: {text!r}."})
        return {"state": state if state in RUN else "none", "text": text, "at": at, "card": None}

    def wait():
        """They have said yes, and it lacks the signature of a second person. Nothing has been done."""
        text = words.fixed("second_person")
        with db.tx() as c:
            c.execute("update case_action set state = 'confirmed', note = %s where id = %s", (text, row["id"]))
            _shown(c, systems, session.id, [("approved_text", text)], words.language)
            _tell(c, session.id, {"says": f"The customer confirmed the action {action['id']} on {row['target']}, and a second person of the team has to review it before it is done. Nothing has changed yet. They have read: {text!r}."})
        return {"state": "none", "text": text, "at": None, "card": None}
    try:
        r = systems.run(key_of(row, session.id), session, action, row["target"], row["parameters"], still_so, seen, row["exception"], signature)
    except Refused as refused:
        d = refused.decision
        _decided(systems, session, action, row["target"], row["parameters"], {**d, "steps": with_own(d, last)})
        if signature:
            return {"refused": d}
        if d["result"] == "needs_second_signature" and not row["by_phone"]:
            return wait()
        if d is CHANGED and not row["by_phone"]:
            return None
        text = words.fixed("still_checking") if d is STILL else " ".join(x for x in (words.fixed("not_done"), changes.is_now(words, action, read, seen)) if x)
        return ended("refused", text)
    if signature:      # with who signed it, and the values that were asked for
        _decided(systems, session, action, row["target"], row["parameters"], {"result": "allowed", "rule": action["level"], "department": None, "steps": last})
    systems.log(session.id, {"at": moment(), "kind": r["state"], "by": "person", "action": action["id"], "target": row["target"]})
    at = r["checked_at"] and changes.hour(company.folder, session.market, r["checked_at"])
    return ended(r["state"], changes.ended(words, action, r["state"], r["now"], row["parameters"], seen), at)


def _question(systems, session, row, action, note=""):
    """What the customer has to answer now, and what they have in front of them: who they are, if it has not been proved, and then the card. Without one, it can no longer be done."""
    chat = of_chat(systems.company, systems, session)
    words, thing, d = chat.words(), _thing(systems, session, action, row["target"]), rule(systems, session, action, row["target"], row["parameters"], exception=exceptions.still(systems.db, row["exception"]))
    if not changes.known(systems.company, action) and (session.verification == "strong" or d["result"] not in ("needs_data", "needs_verification")):
        return None
    if d["result"] in ("needs_data", "needs_verification"):
        return {"kind": "verify", "text": chat.asks_identity(words, action, thing, row["parameters"]), "card": None}
    if d["result"] not in ("needs_confirmation", "allowed"):
        return None
    now = thing.get(action["shows"].get("now"))
    systems.db.run("update case_action set seen = %s where id = %s and state = 'waiting'", as_jsonb({"now": now}), row["id"])
    asked = chat.asks_yes(words, {"target": row["target"]}, action, thing, row["parameters"], "", note, now, 1)
    return {"kind": "confirm", "text": asked["text"], "card": {**asked["card"], "change": None}}


def _of_customer(systems, conversation, id):
    """A prepared action of this conversation, with its case and its session. The company is the one of now: a person decides with today's rules."""
    row = systems.db.one("""select a.*, s.body, s.id as case_id from case_action a join support_case s on s.id = a.case_id where a.id = %s and s.conversation = %s and s.space = %s""", id, conversation["id"], systems.space)
    if not row or Session(**conversation["session"]).kind != "customer":
        raise ValueError("there is no such action")
    session = session_of(conversation, row["agent"])
    action = systems.company.group(session.market, "agent", "action").get(row["action"])
    return row, {"id": row["case_id"], "body": row["body"]}, dataclasses.replace(session, verification="strong") if row["verified"] else session, action and {**action, "id": row["action"]}


def answer(systems, conversation, id, yes, failed=False, silent=False, kind="confirm"):
    """The customer presses a button of what a person prepared. Returns {results, question}, like a reply of the chat. In a real channel, the identity check arrives from the app."""
    db = systems.db
    row, case, session, action = _of_customer(systems, conversation, id)
    chat = of_chat(systems.company, systems, session)
    words = chat.words()

    def nothing(state, text):
        with db.tx() as c:
            c.execute("update case_action set state = %s, note = %s, ended = now() where id = %s and state = 'waiting'", (state, text, id))
            _shown(c, systems, session.id, [("approved_text", text)], words.language)
            _tell(c, session.id, {"says": f"The customer proved who they are for the action {row['action']} on {row['target']}. It is not done: a person of the team goes on with it, and a second one has to review it. They have read: {text!r}." if state == "proved" else f"The customer did not go on with the action {row['action']} on {row['target']} that a person of the team had prepared. They have read: {text!r}."})
        return {"results": [{"state": "none", "text": text, "at": None, "card": None}], "question": None}

    if row["state"] == "running":
        return {"results": [{"state": "unknown", "text": words.fixed("still_checking"), "at": None, "card": None}], "question": None}
    if row["state"] != "waiting" or not action:
        done = row["state"] in (*RUN, "proved", "confirmed", "to_second") and row["note"]
        return {"results": [{"state": row["state"] if row["state"] in RUN and done else "none", "text": done or words.fixed("no_longer"), "at": None, "card": None}], "question": None}
    answered(systems, session.id)
    systems.log(session.id, {"at": moment(), "kind": "pressed", "button": "yes" if yes else "no"})
    if not yes:
        if failed or silent:
            systems.log(session.id, {"at": moment(), "kind": "no_answer" if silent else "not_verified"})
        return nothing("declined", words.fixed("not_proved" if failed or silent else "not_wanted"))
    if kind == "verify" and session.verification != "strong":
        db.run("update case_action set verified = true where id = %s", id)
        systems.log(session.id, {"at": moment(), "kind": "verified"})
        session = dataclasses.replace(session, verification="strong")
        if not changes.known(systems.company, action):      # there is no card to confirm: whoever has the case goes on with them
            return nothing("proved", words.fixed("second_person"))
        question = _question(systems, session, row, action)
        return {"results": [], "question": question} if question else nothing("refused", words.fixed("not_done"))
    asked = _question(systems, session, row, action)
    if not asked:
        return nothing("refused", words.fixed("not_done"))
    if asked["kind"] == "verify" or kind == "verify":
        return {"results": [], "question": asked}
    if not db.run("update case_action set state = 'running' where id = %s and state = 'waiting'", id):      # two presses at once are one
        return {"results": [{"state": "unknown", "text": words.fixed("still_checking"), "at": None, "card": None}], "question": None}
    try:
        result = _carry_out(systems, session, case, row, action, (row["seen"] or {}).get("now"))
    except BaseException:
        db.run("update case_action set state = 'waiting' where id = %s and state = 'running'", id)      # its key runs only once, so it can be pressed again
        raise
    if result:
        return {"results": [result], "question": None}
    db.run("update case_action set state = 'waiting' where id = %s and state = 'running'", id)      # it is no longer as they saw it, so they are asked again
    question = _question(systems, session, row, action, words.fixed("it_changed", now=words.now(action, _thing(systems, session, action, row["target"]))))
    return {"results": [], "question": question} if question else nothing("refused", words.fixed("not_done"))


# ---- What the customer's page asks for

def news(systems, conversation, after=0):
    """What a person has written or prepared since then, for the customer's page: [{id, message} or {id, prepared, question} or {id, result}]."""
    session, found = session_of(conversation), []
    rows = systems.db.all("select id, body from event where conversation = %s and id > %s and body->>'kind' in ('person', 'prepared') order by id", session.id, max(after or 0, session.cut))
    names = {d: {x: systems.company.department(d, x) for x in systems.company.languages["languages"]} for d in systems.company.cards["department"]}
    for r in rows:
        b = r["body"]
        if b["kind"] == "person":
            m = systems.db.one("select text, translated, language, written_in from case_message where id = %s", b["message"])
            if m:
                found.append({"id": r["id"], "names": names.get(b["to"]), "message": {"text": m["translated"] or m["text"], "language": m["language"], "original": m["text"] if m["translated"] else None, "written_in": m["written_in"]}})
        elif session.kind == "customer":
            row, case, own, action = _of_customer(systems, conversation, b["prepared"])
            words = changes.Words(systems.company, session.language)
            item = {"id": r["id"], "names": names.get(case["body"]["department"]), "language": words.language}
            if row["state"] == "waiting" and action and (question := _question(systems, own, row, action)):
                found.append({**item, "prepared": row["id"], "question": question})
            elif row["state"] == "to_sign" and action:
                card = {**changes.card(words, action, row["target"], _thing(systems, own, action, row["target"]), row["parameters"], True), "go": "", "change": None}
                found.append({**item, "result": {"state": "to_sign", "text": words.fixed("to_sign"), "at": None, "card": card}})
            elif (row["by_phone"] or b.get("signed")) and row["note"]:
                found.append({**item, "result": {"state": row["state"] if row["state"] in RUN else "none", "text": row["note"], "at": None, "card": None}})
    return found


# ---- The end of a case

def close(c, systems, conversation, case, how, sentence, to=None):
    """`how`: solved, passed or for_customer. `sentence`: what was agreed. With `to`, another team goes on with it in a case of its own. Returns its id, or None."""
    session, team, new = Session(**conversation["session"]), case["body"]["department"], None
    deadlines.missed(c, case["id"])
    if how == "for_customer":
        c.execute("update support_case set state = 'for_customer', outcome = %s, answer_by = case when kind = 'complaint' then answer_by end, hurry = case when kind = 'complaint' then hurry end where id = %s", (sentence, case["id"]))
        _tell(c, session.id, {"says": f"A person of the team {team} waits for the customer to answer. What was agreed: {sentence!r}."})
        return None
    c.execute("update support_case set state = %s, closed = now(), outcome = %s, reply = null, same = same || ':' || id where id = %s", (how, sentence, case["id"]))      # the same thing may be asked for again later
    c.execute("update case_action set state = 'withdrawn', ended = now() where case_id = %s and state = 'waiting'", (case["id"],))
    c.execute("update exception_request set state = 'withdrawn' where case_id = %s and state = 'asked'", (case["id"],))
    signatures.withdraw(c, case["id"], "The case was closed.")
    if how == "passed":
        own = {**package(systems.company, session, to, case["body"]["reason"], case["body"]["summary_en"]), "department": to}
        body = {**case["body"], **{k: own[k] for k in ("department", "procedures")}, "already_said": case["body"]["already_said"]}
        new = systems.new_case(c, session.id, as_json([to, "passed", case["id"]]), body, case["id"])
        _event(c, systems, session.id, {"kind": "handover", "case": new, "to": to, "reason": case["body"]["reason"]})
        _tell(c, session.id, {"says": f"The team {team} has passed the conversation to {to}, which goes on with it."})
        return new
    others = c.execute("select 1 from support_case where conversation = %s and not waiting and closed is null and body->>'reason' <> 'complaint' limit 1", (session.id,)).fetchone()
    _tell(c, session.id, {"says": f"The person of the team {team} has ended. What was agreed with the customer: {sentence!r}.", **({} if others else {"free": True})})
    return None


def agreed(systems, customer):
    """What was agreed with this customer in their last cases, for the chat to know it if they come back."""
    rows = systems.db.all("""select s.body->>'department' as department, s.outcome, coalesce(s.closed, s.at) as at from support_case s join conversation c on c.id = s.conversation
        where s.space = %s and s.body->>'customer' = %s and s.outcome is not null and s.outcome <> '' and s.state in ('solved', 'for_customer') and s.body->>'verification' <> 'none' and c.session->>'kind' = 'customer'
          and coalesce(s.closed, s.at) >= %s order by 3 desc limit %s""", systems.space, customer, hours.clock() - REMEMBERED, AGREED)
    return [f"On {r['at']:%-d %B} a person of the team {r['department']} agreed this with them: {r['outcome']!r}. Say it only if it is about what they ask." for r in rows]
