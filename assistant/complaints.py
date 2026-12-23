"""Formal complaints. They are apart from any other message: they keep the customer's exact words, have a number and a deadline, and reach the team that handles them.
The deadline comes from `complaint_rules` in company.yaml, once somebody responsible has signed it. Without that, there is none: it is not taken from an article."""
import datetime
import traceback
import uuid

from . import deadlines, hours
from .db import as_jsonb
from .guard import decide, package, with_own
from .knowledge import as_json
from .loading import teams
from .systems import Refused

ACTION = "open-complaint"       # the one that the company's systems have for it, if they do
MANY = 6                        # messages of the customer in the text that is proposed


def team(company, market):
    """Who receives the complaints there."""
    own, here = teams(company.folder), company.group(market, "customer", "department")
    return next((t for t in (own.get("complaints"), own.get("unsure")) if t in here), next(iter(here)))


def about(db, company, session):
    """The team of what the conversation was about, or None if there is none or there are several."""
    topics = company.group(session.market, "customer", "topic")
    found = {topics[t]["_dep"] for t in session.looked if t in topics}
    return found.pop() if len(found) == 1 else None


def terms(company, market, department, now):
    """What may be promised: {due, next, until}, with None for what nobody has signed or is not known."""
    nothing = {"due": None, "next": None, "until": None}
    own, where = (company.info.get("complaint_rules") or {}).get(market), hours.zone(company.folder, market)
    if not own or not own["signed"] or not where:
        return nothing
    today, after = now.astimezone(where).date(), own.get("next") or {}

    def last(x):
        return hours.after(market, today, x["number"], x["unit"])
    fits = [x["within"] for x in own["answer"] if department in (x.get("departments") or [])] or [x["within"] for x in own["answer"] if "departments" not in x or not department]
    same = bool(fits) and all(x == fits[0] for x in fits)      # without knowing what it is about, only if it makes no difference
    return {"due": last(fits[0]) if same else None, "next": after.get("body"), "until": last(after["until"]) if after.get("until") else None}


def proposal(db, conversation, session, most):
    """What the customer has written in this conversation, for them to correct it. Their own words: nobody sums them up."""
    rows = db.all("select body->>'text' as text from event where conversation = %s and id > %s and body->>'kind' = 'said' order by id desc limit %s", conversation, session.cut, MANY)
    text = "\n".join(r["text"] for r in reversed(rows))
    return text if len(text) <= most else text[-most:]


def shown(terms):
    return {k: v.isoformat() if isinstance(v, datetime.date) else v for k, v in terms.items()}


def file(db, company, systems, session, text, act=True):
    """Registers the complaint and gives it to its team, all together. The same text twice in a conversation is one complaint. Returns what the customer has to keep.
    `act`: also asks for the action of the company's systems, unless it is the one that brought it here."""
    now, department, to = hours.clock(), about(db, company, session), team(company, session.market)
    promised = shown(terms(company, session.market, department, now))
    reader = session.language in company.info["markets"][session.market]["human_languages"]
    topics = company.group(session.market, "customer", "topic")
    on = {"department": department, "topics": [t for t in session.looked if t in topics], "next": promised["next"], "until": promised["until"], "reader": reader}
    with db.tx() as c:
        new = c.execute("""insert into complaint (space, customer, market, language, text, conversation, about, due, at) values (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                           on conflict (conversation, md5(text)) do nothing returning *""",
                        (systems.space, session.customer, session.market, session.language, text, session.id, as_jsonb(on), promised["due"], now)).fetchone()
        row = new or c.execute("select * from complaint where conversation = %s and md5(text) = md5(%s)", (session.id, text)).fetchone()
        if new:
            case = {**package(company, session, to, "complaint", f"A formal complaint, {row['number']}. The customer's words are the original ones." + (f" It is about: {', '.join(topics[t]['name'] for t in on['topics'])}." if on["topics"] else "")),
                    "original_words": text, "complaint": {"number": row["number"], "answer_before": promised["due"], "somebody_reads_its_language": reader}}
            key = uuid.uuid4().hex[:12]
            c.execute("insert into support_case (id, space, conversation, same, body, due) values (%s, %s, %s, %s, %s, %s)", (key, systems.space, session.id, as_json(["complaint", row["number"]]), as_jsonb(case), promised["due"]))
            deadlines.start(c, company, key)
            c.execute("insert into event (space, conversation, body) values (%s, %s, %s)", (systems.space, session.id, as_jsonb({"at": now.isoformat(timespec="seconds"), "kind": "handover", "case": key, "to": to, "reason": "complaint"})))
            c.execute("update conversation set aside = aside || %s where id = %s",
                      (as_jsonb([{"says": f"The customer has made a formal complaint, number {row['number']}, and the chat has given them the number. Another team reviews it."}]), session.id))
    if new and act:
        _ask(company, systems, session, row)
    return {"number": row["number"], "text": row["text"], "at": row["at"].isoformat(), "due": row["due"] and row["due"].isoformat(), "next": row["about"]["next"], "until": row["about"]["until"]}


def _ask(company, systems, session, row):
    """The action of the company's systems, if it has one. The button was the confirmation, and the gate decides as always. Whatever happens, the complaint is already registered."""
    action = company.group(session.market, "customer", "action").get(ACTION)
    if not action or action["target"] != "customer":
        return
    action, parameters = {**action, "id": ACTION}, dict.fromkeys(action["parameters"], row["text"])
    def trace(kind, **what):
        systems.log(session.id, {"at": hours.clock().isoformat(timespec="seconds"), "kind": kind, "action": ACTION, "target": session.customer, **what})
    last = []

    def still_so(state):
        d = decide(company, state, session, action, session.customer, parameters, True)
        last[:] = d["steps"]
        return d
    try:
        done = systems.run(f"complaint:{row['id']}", session, action, session.customer, parameters, still_so)
        trace(done["state"])
    except Refused as refused:
        d = refused.decision
        trace("decision", parameters={}, result=d["result"], rule=d["rule"], to=d["department"], steps=with_own(d, last))
    except Exception:
        traceback.print_exc()
