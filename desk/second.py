"""The second signature of an action on a customer's data that nobody may do alone. Whoever has the case asks for it, and somebody who has not taken part in it signs.
Whoever signs sees what code has checked and what nobody has. The opinion of whoever asks is only sent once they have said what proves it. When they sign, the gate looks at everything again: assistant/signatures.py."""
import dataclasses

from assistant import attending, exceptions, hours, requests, signatures, variants
from assistant.db import as_jsonb
from assistant.guard import decide as gate

from . import cases, conversations, drafts, excepting, people
from .content import number, one_of, text
from .drafts import ODD
from .errors import Changed, Missing, Mistake, NotAllowed

NEEDED = "This needs the signature of a second person. Until somebody else signs, nothing runs."
STATES = {"asked": "Waiting for a signature", "more": "They ask for more proof", "signed": "Signed", "refused": "Refused", "expired": "Expired", "withdrawn": "Withdrawn"}
SAID, NOTHING = "said", "nothing"      # what may prove it apart from the facts: what the customer said in the chat, or none of it
TIME = "The time passed and nobody had signed it."
WORDS = 3                              # messages of the customer that are always shown, the last ones
GONE = "What it is about is no longer there."


# ---- What needs it

def mark(case, action, field):
    """What the card says of the second signature in the country of the case, as the gate reads it: what the assistants read does not have it."""
    card = case.now.cards["action"].get(action, {})
    return variants.own(card, case.market).get(field, card.get(field))


def when(case, action):
    """"always", "sometimes" (it depends on a condition) or None."""
    needs = mark(case, action, "second_signature")
    return "always" if needs is True else "sometimes" if needs else None


def proved(case, action, target):
    """Whether the same person who writes now proved who they are for this action."""
    return bool(case.db.one("""select 1 from case_action a join event e on e.conversation = %s and e.id > %s and e.body->>'kind' = 'prepared' and e.body->>'prepared' = a.id::text
                               where a.case_id = %s and a.action = %s and a.target = %s and a.verified limit 1""", case.talk["id"], case.session.cut, case.id, action, target))


def session_of(case, action, target):
    return dataclasses.replace(case.session, verification="strong") if proved(case, action, target) else case.session


# ---- Who may sign

def took_part(db, case):
    """Whoever did something in any of the cases of this conversation, or had one of them."""
    return {r["person"] for r in db.all("""with own as (select id, assigned from support_case where conversation = (select conversation from support_case where id = %s))
        select assigned as person from own union select m.by from case_message m join own on own.id = m.case_id union select a.by from case_action a join own on own.id = a.case_id
        union select h.by from case_help h join own on own.id = h.case_id union select g.asked_by from second_signature g join own on own.id = g.case_id
        union select x from exception_request r join own on own.id = r.case_id cross join lateral unnest(array[r.asked_by, r.decided_by]) x
        union select x from case_moved v join own on own.id = v.case_id cross join lateral unnest(array[v.from_person, v.to_person, v.by]) x""", case) if r["person"]}


def signs(who, department, market):
    return people.may(who, "sign_second", department, market)


def able(db, case):
    """Who could sign now something of this case."""
    apart = took_part(db, case.id) | {case.who.id}
    return [p for p in people.staff(db, case.company) if p.id not in apart and signs(p, case.department, case.market)]


# ---- What is known, all of it worked out by code

def _event(case, *kinds, **having):
    """The last event of those kinds since the customer writes: when it was."""
    return next((e["at"] for e in reversed(cases._events(case)) if e["body"]["kind"] in kinds and all(e["body"].get(k) == v for k, v in having.items())), None)


def _changes(case, action):
    """The data of the target that the action writes."""
    return set(case.now.effects.get(action["id"], {}))


def facts(case, action, target, confirmed=False):
    """What code has checked, with its hour and where it comes from: [{id, text, at, origin}]. What the action changes is not a proof of itself. `confirmed`: the customer said yes in the chat."""
    found, now, own = [], case.hour(case.at), _changes(case, action)

    def add(id, words, at, origin):
        found.append({"id": id, "text": words, "at": at, "origin": origin})
    if session_of(case, action["id"], target).verification == "strong":
        at = _event(case, "verified")
        add("identity", "They have proved who they are", at and case.hour(at), "The app")
    if confirmed:
        at = _event(case, "pressed", button="yes")
        add("confirmed", "They have confirmed it", at and case.hour(at), "The chat")
    for block in cases._checked(case)[0]:
        rows = [r for r in block["rows"] if not (block["id"] == target and r["field"] in own) and case.things[block["kind"]][block["id"]][r["field"]] is not None]
        if rows:
            add(f"thing:{block['kind']}/{block['id']}", f"{block['name']}. {'; '.join(f'{r['name']}: {r['value']}' for r in rows)}", now, "The company's systems")
    for p in action["policies"]:
        card = case.now.group(case.market, "agent", "policy").get(p)
        steps = [s for s in _asked(case, action, target, {})["steps"] if s.get("rule") == p]
        if card and steps and all(s["holds"] and not s.get("excepted") for s in steps):
            add(f"rule:{p}", f"It meets the rule: {card['rule']}", now, "The gate")
    for x in cases._tried(case, cases._events(case)):
        if x["says"] == "Done":
            add(f"did:{x['action']}", f"Done in the chat: {x['action']}", None, "The chat")
    return found


def _asked(case, action, target, parameters):
    return attending.rule(case.systems, session_of(case, action["id"], target), action, target, parameters, confirmed=True)


def against(case, row, action):
    """What goes against it, and what nobody has checked: [{text, quote}]. Nobody classifies it: the customer's words, what was refused and the data that are missing are always here."""
    found, events = [], cases._events(case)
    wrote = [e["body"]["text"] for e in events if e["body"]["kind"] == "said"]
    for words in dict.fromkeys(x for x in (case.body["customer_note"], case.body["original_words"], *wrote[-WORDS:]) if x):
        found.append({"text": "They said it in the chat, and nobody has checked it", "quote": words})
    found += [{"text": f"They wrote it, and nobody has checked it: {x['what'][:1].lower()}{x['what'][1:]}", "quote": x["text"]} for x in cases._checked(case)[1]]
    if row["by_phone"]:
        found.append({"text": f"Only {case.names.get(row['asked_by'], row['asked_by'])} says that the customer has confirmed it, by telephone", "quote": None})
    if rule := (case.body["escalation"] or {}).get("rule"):
        found.append({"text": f"The chat passed the case because of: {case.says.piece('escalation', rule)}", "quote": None})
    if n := sum(e["body"]["kind"] == "not_verified" for e in events):
        found.append({"text": f"They failed to prove who they are {n} time{'' if n == 1 else 's'}", "quote": None})
    found += [{"text": f"{x['says']} before in this conversation: {x['action']}" + (f". {x['rule']}" if x["rule"] else ""), "quote": None} for x in cases._tried(case, events) if x["bad"]]
    found += [{"text": f"There is no data of: {cases._named(f)}, {case.called(kind, id, thing)}", "quote": None} for kind, group in case.things.items() for id, thing in group.items() for f, v in thing.items() if v is None]
    return found


def what_changes(case, action, target, parameters):
    """What there will be when it is signed, in sentences: the data that change, what the customer may do from then on and what stays. What whoever asks has written is not here."""
    kind, thing, out = action["target"], case.things[action["target"]][target], []
    after = dict(thing)
    for f, v in case.systems.changes(action, parameters).items():
        wrote = next((p for p, sort in action["parameters"].items() if sort == "text" and case.now.effects[action["id"]].get(f) == f"${p}"), None)
        after[f] = (thing.get(f) or 0) + v["add"] if isinstance(v, dict) else v
        out.append(f"{cases._named(f)}: a new text, which you see after answering." if wrote else f"{cases._named(f)}: {cases._value(case, kind, f, thing.get(f))} becomes {cases._value(case, kind, f, after[f])}.")
    if not out:
        out.append(f"{action['effect'].rstrip('.')}.")
    alone, things = dataclasses.replace(case.session, agent=None), {k: dict(g) for k, g in case.things.items()}
    then = {**things, kind: {**things[kind], target: after}}
    opens, shuts, stays = [], [], []
    for id, card in case.now.group(case.market, "customer", "action").items():
        for t in things.get(card["target"], {}):
            was, will = (gate(case.now, state, alone, {**card, "id": id}, t, {}, False)["result"] == "denied" for state in (things, then))
            if was != will:
                (opens if was else shuts).append(card["name"])
                if (now := (card.get("shows") or {}).get("now")) and things[card["target"]][t].get(now) is not None and not (t == target and now in _changes(case, action)):
                    stays.append(f"{cases._named(now)} of {case.called(card['target'], t, things[card['target']][t])}: it is still {cases._value(case, card['target'], now, things[card['target']][t][now])}.")
    name, listed = case.customer(), lambda x: people.listed([f"“{n}”" for n in dict.fromkeys(x)])
    if opens:
        out.append(f"{name} will be able to ask the chat again for {listed(opens)}.")
    if shuts:
        out.append(f"{name} will no longer be able to ask the chat for {listed(shuts)}.")
    return out + list(dict.fromkeys(stays))


# ---- Those that no longer count

def sweep(db, space):
    """The time of a request passes also if nobody looks at it."""
    for r in db.all("select g.id from second_signature g join support_case s on s.id = g.case_id where s.space = %s and g.state = 'asked' and g.expires <= %s", space, hours.clock()):
        with db.tx() as c:
            signatures.over(c, r["id"], "expired", TIME)


def _moved(case, row):
    """What has changed since it was asked for, in words, or nothing."""
    says = {"new": "there is a new {}", "gone": "there is no longer a {}", "changed": "it has changed: the data of the {}"}
    return people.listed(list(dict.fromkeys(says[how].format(case.says.piece("concept", kind).lower()) for kind, _, how in found))) if (found := signatures.moved(row["fingerprint"], case.things)) else ""


def _still(db, case, row):
    """A request that waits, or nothing if something has changed since then: it ends here."""
    if row["state"] in ("asked", "more") and (moved := _moved(case, row)):
        with db.tx() as c:
            signatures.over(c, row["id"], "expired", f"{moved[:1].upper()}{moved[1:]}.")
        return db.one("select * from second_signature where id = %s", row["id"])
    return row


# ---- As whoever has the case asks for it

def _proof(given, offered):
    ids = given.get("proof")
    if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids) or set(ids) - {f["id"] for f in offered}:
        raise Mistake(ODD if ids else "Say what proves it.", "proof")
    if not ids:
        raise Mistake("Say what proves it.", "proof")
    return list(dict.fromkeys(ids))


def _own_words(action, parameters):
    """The parameters without what somebody wrote."""
    return {k: v for k, v in parameters.items() if action["parameters"].get(k) != "text"}


def ask(db, company, who, given):
    """Asks for the second signature of what the customer has confirmed: in the chat, `prepared`, or by telephone."""
    case, row = cases.Case(db, company, who, given).mine(), None
    if given.get("prepared") is not None:
        sweep(db, case.systems.space)
        row = db.one("select * from case_action where id = %s and case_id = %s and state in ('confirmed', 'to_second') and not by_phone", number(given, "prepared"), case.id)
        if not row:
            raise Changed("That is no longer waiting for a second signature.")
        given = {**given, "action": row["action"], "target": row["target"], "parameters": row["parameters"]}
    elif given.get("phone") is not True:
        raise Mistake("The customer has to confirm it first.", "phone")
    action, target, parameters = excepting.asked(case, given)
    if row:
        parameters = row["parameters"]
    session, exception = session_of(case, action["id"], target), exceptions.find(db, case.id, action["id"], target, parameters, who.id)
    d = attending.rule(case.systems, session, action, target, parameters, exception=exception, confirmed=True)
    if d["result"] == "allowed":
        raise Mistake("It does not need a second signature. Prepare it.")
    if d["result"] == "needs_verification":
        raise Mistake("The customer has to prove who they are in the chat first.")
    if d["result"] != "needs_second_signature":
        raise Changed(f"It cannot be done. {d['say']}")
    field = (action.get("shows") or {}).get("now")
    now = {"now": case.things[action["target"]][target].get(field)}
    if row and (row["seen"] or {}).get("now") != now["now"] or isinstance(given.get("before"), dict) and cases._changed(case, cases._checked(case)[2], given["before"]):
        raise Changed("The data has changed since then. Look at it again" + (", and prepare it again for the customer to confirm it." if row else "."))
    reason, proof = cases._sentence(given, "reason", "Write why it should be done."), _proof(given, facts(case, action, target, bool(row)))
    if not able(db, case):
        raise Mistake("There is nobody now who can give the second signature in this team and country, so it cannot be done. Tell your supervisor.")
    minutes = mark(case, action["id"], "signature_minutes") or signatures.MINUTES
    at = hours.clock()
    with db.tx() as c:
        if not c.execute("select 1 from support_case where id = %s and closed is null and assigned = %s for update", (case.id, who.id)).fetchone():
            raise Changed("Somebody has changed this case meanwhile. Open it again.")
        for old in c.execute("select id from second_signature where case_id = %s and action = %s and target = %s and state in ('asked', 'more')", (case.id, action["id"], target)).fetchall():      # the last one is the good one
            signatures.over(c, old["id"], "withdrawn", "It was asked for again.")
        if row:
            prepared = c.execute("update case_action set state = 'to_second', by = %s, agent = %s, exception = %s, ended = null where id = %s and state = 'confirmed' returning id", (who.id, case.agent, exception and exception["id"], row["id"])).fetchone()
        else:
            prepared = c.execute("insert into case_action (case_id, action, target, parameters, by, agent, by_phone, verified, seen, state, exception) values (%s, %s, %s, %s, %s, %s, true, %s, %s, 'to_second', %s) returning id",
                                 (case.id, action["id"], target, as_jsonb(parameters), who.id, case.agent, session is not case.session, as_jsonb(now), exception and exception["id"])).fetchone()
        if not prepared:      # somebody is signing it at this moment
            raise Changed("That is no longer waiting for a second signature.")
        id = c.execute("""insert into second_signature (case_id, prepared, action, target, parameters, reason, proof, fingerprint, asked_by, at, minutes, expires) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s + %s * interval '1 minute') returning id""",
                       (case.id, prepared["id"], action["id"], target, as_jsonb(parameters), reason, proof, as_jsonb(signatures.marks(case.things)), who.id, at, minutes, at, minutes)).fetchone()["id"]
        people.note(c, company, who, "asked for a second signature", "case", case.id, {"signature": id, "action": action["id"], "target": target})
    attending._decided(case.systems, session, action, target, _own_words(action, parameters), {**d, "steps": [{**s, "values": {k: v for k, v in (s.get("values") or {}).items() if not k.startswith("parameter.") or k.partition(".")[2] in _own_words(action, parameters)}} for s in d["steps"]]})
    return cases.get(db, company, who, given)


def reply(db, company, who, given):
    """Whoever asked gives the proof that they were asked for. The clock goes on from where it was, and whoever signs has to say again what proves it."""
    case = cases.Case(db, company, who, given).mine()
    row = db.one("select g.*, a.by_phone from second_signature g join case_action a on a.id = g.prepared where g.id = %s and g.case_id = %s", number(given, "id"), case.id)
    row = row and _still(db, case, row)
    if not row or row["state"] != "more" or row["asked_by"] != who.id:
        raise Changed(f"It no longer waits for you. {row['why']} It has to be asked for again." if row and row["state"] == "expired" else "It no longer waits for you.")
    answer, action = cases._sentence(given, "text", "Write what proves it."), case.now.group(case.market, "agent", "action").get(row["action"])
    proof = _proof(given, facts(case, {**action, "id": row["action"]}, row["target"], not row["by_phone"])) if given.get("proof") and action else row["proof"]
    if not able(db, case):
        raise Mistake("There is nobody now who can give the second signature in this team and country.")
    now = hours.clock()
    with db.tx() as c:
        if not c.execute("update second_signature set state = 'asked', expires = %s + time_left, time_left = null, answers = '{}', proof = %s, talk = talk || %s where id = %s and state = 'more'", (now, proof, as_jsonb([{"by": who.id, "answers": answer, "at": now.isoformat()}]), row["id"])).rowcount:
            raise Changed("It no longer waits for you.")
        people.note(c, company, who, "gave more proof for a second signature", "case", case.id, {"signature": row["id"]})
    return cases.get(db, company, who, given)


def of_case(case):
    """Those of this case, for whoever has it. Others know that there is one, and not why: they may be the ones who sign."""
    sweep(case.db, case.systems.space)
    out = []
    for r in case.db.all("select g.*, a.by_phone from second_signature g join case_action a on a.id = g.prepared where g.case_id = %s and g.state <> 'withdrawn' order by g.id", case.id):
        r, mine = {**r, **(_still(case.db, case, r) or {})}, r["asked_by"] == case.who.id
        by, action = case.names.get(r["signed_by"], r["signed_by"]), case.now.group(case.market, "agent", "action").get(r["action"])
        says = {"asked": f"Until somebody else signs, nothing runs. It expires at {r['expires'] and case.hour(r['expires'])}.", "more": "Whoever signs asks for more proof. The time is stopped until you answer.", "signed": f"{by} signed it.",
                "refused": f"{by} refused it. Nothing was done.", "expired": f"The request has expired, and nothing was done. {r['why']} It has to be asked for again."}[r["state"]]
        question = next((x["asks"] for x in reversed(r["talk"]) if "asks" in x), None)
        out.append({"id": r["id"], "action": r["action"], "target": r["target"], "prepared": r["prepared"], "name": case.says.action(r["action"]), "state": r["state"], "state_says": STATES[r["state"]], "says": says, "mine": mine,
                    **({"reason": r["reason"], "why": r["why"] if r["state"] == "refused" else "", "asks": question if r["state"] == "more" else None, "proof": r["proof"], "proofs": facts(case, {**action, "id": r["action"]}, r["target"], not r["by_phone"]) if r["state"] == "more" and action else []} if mine else {})})
    return out


def confirmed(case):
    """What the customer has confirmed in the chat and lacks the signature: {prepared: the facts to choose from}."""
    group = case.now.group(case.market, "agent", "action")
    return {r["id"]: facts(case, {**group[r["action"]], "id": r["action"]}, r["target"], True) for r in case.db.all("select id, action, target from case_action where case_id = %s and state = 'confirmed'", case.id)
            if r["action"] in group and r["target"] in case.things.get(group[r["action"]]["target"], {})}


# ---- As whoever signs sees it

ROW = """select g.*, a.by_phone, a.verified, s.body->>'department' as department, s.body->>'market' as market from second_signature g join support_case s on s.id = g.case_id join case_action a on a.id = g.prepared where s.space = %s"""


def list_(db, company, who, given):
    """What waits for their signature. What they may not sign is not here."""
    people.need_somewhere(who, "sign_second")
    systems = cases.systems_of(db, company)
    sweep(db, systems.space)
    says, names, now, out = conversations.Says(db, company, systems.company.release, cases.Open), drafts._names(db, company), hours.clock(), []
    for r in db.all(f"{ROW} and g.state = 'asked' and s.closed is null order by g.expires", systems.space):
        if not signs(who, r["department"], r["market"]) or who.id in took_part(db, r["case_id"]) | {r["asked_by"]}:
            continue
        customer = db.one("select t.body->>'name' as name from support_case s join thing t on t.space = s.space and t.kind = 'customer' and t.id = s.body->>'customer' where s.id = %s", r["case_id"])
        out.append({"id": r["id"], "name": says.action(r["action"]), "customer": customer and customer["name"], "number": requests.number(r["case_id"]), "country": says.country(r["market"]), "team": says.team(r["department"]), "by": names.get(r["asked_by"], r["asked_by"]),
                    "expires": r["expires"].isoformat(), "seconds": int((r["expires"] - now).total_seconds())})
    return {"signatures": out, "quick": [q for q in excepting.quick(db, who, systems) if q["yours"]]}


def _one(db, company, who, given):
    """A request that this person may sign, with the case as whoever asked has it: (case, row, action)."""
    people.need_somewhere(who, "sign_second")
    systems = cases.systems_of(db, company)
    sweep(db, systems.space)
    row = db.one(f"{ROW} and g.id = %s", systems.space, number(given, "id"))
    if not row:
        raise Missing("There is no such request.", given["id"], "id")
    if not signs(who, row["department"], row["market"]):
        raise NotAllowed("This request exists, but it is of another team or country, so you cannot sign it.")
    if row["asked_by"] == who.id:
        raise NotAllowed("You asked for it, so somebody else has to sign.")
    if who.id in took_part(db, row["case_id"]):
        raise NotAllowed("You have taken part in this case, so somebody else has to sign.")
    asker, case = people.person(db, company, row["asked_by"]), None
    try:
        case = asker and cases.Case(db, company, asker, {"case": row["case_id"]})
    except NotAllowed:
        pass
    action = case and case.now.group(case.market, "agent", "action").get(row["action"])
    if not case or not case.agent:
        with db.tx() as c:
            signatures.over(c, row["id"], "expired", "Whoever asked for it can no longer attend the case.")
        raise Changed("The request has expired: whoever asked for it can no longer attend the case.")
    row = {**row, **_still(db, case, row)}
    if not action or row["target"] not in case.things.get(action["target"], {}):
        raise Changed(GONE)
    return case, row, {**action, "id": row["action"]}


def _options(case, row, action):
    """What may be answered to what proves it, the same for everybody: {id: text}."""
    return {**{f["id"]: f["text"] for f in facts(case, action, row["target"], not row["by_phone"])}, SAID: "What was said in the chat", NOTHING: "None is sufficient"}


def get(db, company, who, given):
    """A request, to be signed. `opinion` is only there once this person has said what proves it."""
    case, row, action = _one(db, company, who, given)
    if row["state"] == "asked" and who.id not in row["opened"]:
        db.run("update second_signature set opened = opened || %s where id = %s", as_jsonb({who.id: hours.clock().isoformat()}), row["id"])
    by, mine, waits = case.names.get(row["asked_by"], row["asked_by"]), row["answers"].get(who.id), row["state"] == "asked"
    signer = case.names.get(row["signed_by"], row["signed_by"])
    ended = {"asked": None, "more": f"{by} has been asked for more proof. The time is stopped.", "signed": f"{'You' if row['signed_by'] == who.id else signer} signed it.", "refused": f"{'You' if row['signed_by'] == who.id else signer} refused it. Nothing was done.",
             "expired": f"The request has expired. {row['why']} It has to be asked for again. Nothing was done.", "withdrawn": f"It is no longer asked for. {row['why']}"}[row["state"]]
    options = _options(case, row, action)
    return {"id": row["id"], "state": row["state"], "ended": ended, "name": action["name"], "customer": case.customer(), "country": case.says.country(row["market"]), "team": case.says.team(row["department"]), "by": by, "number": requests.number(case.id),
            "expires": row["expires"].isoformat() if waits else None, "seconds": int((row["expires"] - hours.clock()).total_seconds()) if waits else None,
            "values": [f"{cases._named(k)}: {case.says.value(action['id'], f'parameter.{k}', v)}" for k, v in _own_words(action, row["parameters"]).items()],
            "changes": what_changes(case, action, row["target"], row["parameters"]) if waits else [], "facts": facts(case, action, row["target"], not row["by_phone"]), "against": against(case, row, action),
            "options": [{"id": k, "text": v} for k, v in options.items()], "answer": mine and mine["id"], "asked": [x["asks"] for x in row["talk"] if "asks" in x], "replied": any("answers" in x for x in row["talk"]),
            "opinion": {"reason": row["reason"], "proof": [options.get(x, "Something that is no longer there") for x in row["proof"]], "wrote": [{"what": cases._named(k), "text": str(v)} for k, v in row["parameters"].items() if action["parameters"].get(k) == "text"],
                        "answers": [x["answers"] for x in row["talk"] if "answers" in x]} if mine else None}


def _waits(row):
    if row["state"] != "asked":
        raise Changed({"signed": "Somebody has already signed it.", "refused": "Somebody has already refused it.", "more": "More proof has been asked for, so it waits for the answer.", "withdrawn": f"It is no longer asked for. {row['why']}"}.get(row["state"]) or f"The request has expired. {row['why']} It has to be asked for again.")


def answer(db, company, who, given):
    """What supports it, for this person. Only then do they get the opinion of whoever asks. They may change it until they decide, and the record keeps each one."""
    case, row, action = _one(db, company, who, given)
    _waits(row)
    options = _options(case, row, action)
    said = one_of(given, "answer", options, ODD)
    if not said:
        raise Mistake("Say what proof supports it.", "answer")
    with db.tx() as c:
        if not c.execute("update second_signature set answers = answers || %s where id = %s and state = 'asked'", (as_jsonb({who.id: {"id": said, "says": options[said], "at": hours.clock().isoformat()}}), row["id"])).rowcount:
            raise Changed("It no longer waits for a signature.")
        people.note(c, company, who, "said what supports a second signature", "case", case.id, {"signature": row["id"], "answer": said, "before": (row["answers"].get(who.id) or {}).get("id")})
    return get(db, company, who, given)


def decide(db, company, who, given):
    """Signs it, refuses it or asks for more proof. Signing carries it out."""
    how = one_of(given, "how", ["sign", "more", "refuse"], ODD)
    if not how:
        raise Mistake(ODD, "how")
    case, row, action = _one(db, company, who, given)
    _waits(row)
    mine = row["answers"].get(who.id)
    if not mine:
        raise Mistake("Say first what proof supports it.", "answer")
    if how == "sign":
        if mine["id"] == NOTHING:
            raise Mistake("You have said that no proof is sufficient, so you cannot sign it. Ask for more proof, or refuse it.", "answer")
        return _sign(db, company, who, case, row, action)
    note = cases._sentence(given, "note", "Write which proof is missing." if how == "more" else "Write why you refuse it.")
    now = hours.clock()
    with db.tx() as c:
        if how == "more":
            done = c.execute("""update second_signature set state = 'more', time_left = expires - %s, expires = null, talk = talk || %s where id = %s and state = 'asked' and expires > %s
                                and exists (select 1 from case_action where id = prepared and state = 'to_second')""", (now, as_jsonb([{"by": who.id, "asks": note, "at": now.isoformat()}]), row["id"], now)).rowcount
        else:
            done = c.execute("select 1 from case_action where id = %s and state = 'to_second' for update", (row["prepared"],)).fetchone() and signatures.over(c, row["id"], "refused", note, who.id)
        if not done:
            raise Changed("Somebody has already decided it, or its time has passed.")
        people.note(c, company, who, "asked for more proof before a second signature" if how == "more" else "refused a second signature", "case", case.id, {"signature": row["id"], "answer": mine["id"]})
    return {"state": "more" if how == "more" else "refused", "says": f"{case.names.get(row['asked_by'], row['asked_by'])} has been asked for more proof. The time is stopped." if how == "more" else "Refused. Nothing was done."}


def _sign(db, company, who, case, row, action):
    if not db.run("update case_action set state = 'running' where id = %s and state = 'to_second'", row["prepared"]):      # two people at once are one
        raise Changed("Somebody else is signing it, or has decided it.")
    prepared = db.one("select * from case_action where id = %s", row["prepared"])
    session = dataclasses.replace(case.session, verification="strong") if prepared["verified"] else case.session
    try:
        result = attending.signed(case.systems, session, {"id": case.id, "body": case.body}, prepared, action, who.id, row["id"])
    except BaseException:
        db.run("""update case_action a set state = case when g.state = 'signed' then 'unknown' else 'to_second' end from second_signature g where a.id = %s and g.id = %s and a.state = 'running'""", row["prepared"], row["id"])
        raise
    if "refused" in result:
        d = result["refused"]
        now = cases.Case(db, company, case.who, {"case": case.id})
        moved = _moved(now, row)
        why = TIME if row["expires"] <= hours.clock() else f"{moved[:1].upper()}{moved[1:]}." if moved else "The case has changed." if d["result"] == "needs_second_signature" else f"The gate no longer allows it: {case.says.rule(d['rule'])}."
        with db.tx() as c:
            signatures.over(c, row["id"], "expired", why)
        raise Changed(f"The request has expired, and nothing was done. {why} It has to be asked for again.")
    with db.tx() as c:
        people.note(c, company, who, "gave a second signature", "case", case.id, {"signature": row["id"], "action": action["id"], "target": row["target"], "answer": row["answers"][who.id]["id"], "state": result["state"]})
    return {"state": "signed", "says": {"done": "Signed, and it is done.", "failed": "Signed, but the system did not make the change."}.get(result["state"], "Signed. It is not known yet whether it was done: it is being looked at again.")}


CALLS = {"second_ask": ask, "second_reply": reply, "second_list": list_, "second_get": get, "second_answer": answer, "second_decide": decide}
