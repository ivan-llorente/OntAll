"""Formal complaints. They are apart from any other message: they keep the customer's exact words, have a number and a deadline, and reach the team that handles them.
The deadline comes from `complaint_rules` in company.yaml, once somebody responsible has signed it. Without that, there is none: it is not taken from an article."""
import datetime
import traceback
import uuid

from . import deadlines, hours, requests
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


def rules(company, market):
    """Those of a country, or None if there are none or nobody has signed them."""
    own = (company.info.get("complaint_rules") or {}).get(market)
    return own if own and own["signed"] else None


def _within(own, department):
    """The terms that a complaint may have: one, if it is known what it is about or it makes no difference."""
    return [x["within"] for x in own["answer"] if department in (x.get("departments") or [])] or [x["within"] for x in own["answer"] if "departments" not in x or not department]


def terms(company, market, department, begins, shortest=False):
    """What may be promised: {due, next, until}, with None for what nobody has signed or is not known. `begins`: when they complained.
    `shortest`: if it is not known what it is about and the terms differ, the first of them, which is right whatever it is. The desk goes by it."""
    nothing = {"due": None, "next": None, "until": None}
    own, where = rules(company, market), hours.zone(company.folder, market)
    if not own or not where:
        return nothing
    day, after = begins.astimezone(where).date(), own.get("next") or {}

    def last(x):
        return hours.after(market, day, x["number"], x["unit"])
    fits = _within(own, department)
    same = bool(fits) and all(x == fits[0] for x in fits)      # without knowing what it is about, only if it makes no difference
    every = [last(x) for x in fits]
    due = every[0] if same else min(every) if shortest and every and all(every) else None
    return {"due": due, "next": after.get("body"), "until": last(after["until"]) if after.get("until") else None}


def next_step(company, market, department, begins, language):
    """The paragraph of an answer that says where to go next and until when, or None if the data of the country do not say it. Nobody writes it: it is of the rules."""
    found, texts = terms(company, market, department, begins), company.languages["interface_texts"]
    if not found["next"]:
        return None
    said = [texts["complaint_next"][language].replace("{body}", found["next"])]
    if found["until"]:
        said.append(texts["complaint_until"][language].replace("{date}", day(language, found["until"])))
    return " ".join(said)


def day(language, date):
    """A date in figures, as each language writes it."""
    return date.strftime({"de": "%d.%m.%Y", "eu": "%Y/%m/%d"}.get(language, "%d/%m/%Y"))


def ways(company, session):
    """The languages to choose from for the answer, if the team does not speak the customer's. None: it is not asked."""
    spoken = company.info["markets"][session.market]["human_languages"]
    return None if session.language in spoken else [requests.SOMEBODY, *spoken]


def proposal(db, conversation, session, most):
    """What the customer has written in this conversation, for them to correct it. Their own words: nobody sums them up."""
    rows = db.all("select body->>'text' as text from event where conversation = %s and id > %s and body->>'kind' = 'said' order by id desc limit %s", conversation, session.cut, MANY)
    text = "\n".join(r["text"] for r in reversed(rows))
    return text if len(text) <= most else text[-most:]


def shown(terms):
    return {k: v.isoformat() if isinstance(v, datetime.date) else v for k, v in terms.items()}


def file(db, company, systems, session, text, act=True, answers=None):
    """Registers the complaint and gives it to its team, all together. The same text twice in a conversation is one complaint. Returns what the customer has to keep.
    `answers`: the language that they chose for the answer, or `translation`, if they were asked.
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
            if answers is not None:
                case["language_chosen"] = requests.chosen(case, answers)
            key = uuid.uuid4().hex[:12]
            c.execute("insert into support_case (id, space, conversation, same, body, due) values (%s, %s, %s, %s, %s, %s)", (key, systems.space, session.id, as_json(["complaint", row["number"]]), as_jsonb(case), promised["due"]))
            deadlines.start(c, company, key)
            c.execute("update complaint set case_id = %s where id = %s", (key, row["id"]))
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


# ---- While the desk looks into it

def settle(db, company, space):
    """Gives their deadline to the open complaints that had none when they arrived, if the rules of their country have been signed since. It counts from the day of the complaint."""
    for r in db.all("select q.id, q.market, q.at, q.about, q.waiting_since, s.id as case_id, s.body from complaint q join support_case s on s.id = q.case_id where q.space = %s and q.due is null and q.answer is null", space):
        if due := terms(company, r["market"], r["about"]["department"], r["at"], shortest=True)["due"]:
            with db.tx() as c:
                if c.execute("update complaint set due = %s where id = %s and due is null", (due, r["id"])).rowcount:
                    _until(c, company, r, due, r["waiting_since"] is not None and stops_waiting(company, r["market"]))


def _until(c, company, row, due, stopped=False):
    answer_by, hurry = (None, None) if stopped else deadlines.of(company, row["body"], row["at"], due)
    c.execute("update support_case set due = %s, answer_by = %s, hurry = %s where id = %s", (due, answer_by, hurry, row["case_id"]))


def stops_waiting(company, market):
    """Whether the deadline stops there while the customer has to answer something."""
    return bool((rules(company, market) or {}).get("waiting_stops"))


def looked_into(c, case):
    """Somebody has it now."""
    c.execute("update complaint set state = 'looking' where case_id = %s and state = 'received'", (case,))


def waits(c, company, case):
    """The customer has been asked for something. The deadline goes on, unless the rules of the country say that it stops."""
    row = c.execute("update complaint set state = 'waiting_customer', waiting_since = %s where case_id = %s and state = 'looking' returning market", (hours.clock(), case)).fetchone()
    c.execute("update support_case set state = 'for_customer' where id = %s and closed is null", (case,))
    if row and stops_waiting(company, row["market"]):
        deadlines.missed(c, case)
        c.execute("update support_case set answer_by = null, hurry = null where id = %s", (case,))


def goes_on(c, company, case):
    """The customer has answered. If the deadline had stopped, it ends as many days later as they took."""
    row = c.execute("select q.*, s.body from complaint q join support_case s on s.id = q.case_id where q.case_id = %s and q.state = 'waiting_customer' for update of q", (case,)).fetchone()
    if not row:
        return
    c.execute("update complaint set state = 'looking', waiting_since = null where id = %s", (row["id"],))
    c.execute("update support_case set state = 'open' where id = %s and state = 'for_customer'", (case,))
    if row["due"] and stops_waiting(company, row["market"]):
        due = _later(company, row)
        c.execute("update complaint set due = %s where id = %s", (due, row["id"]))
        _until(c, company, row, due)


def _later(company, row):
    where, market = hours.zone(company.folder, row["market"]), row["market"]
    asked, now = row["waiting_since"].astimezone(where).date(), hours.clock().astimezone(where).date()
    working = any(x["unit"] == "working_days" for x in _within(rules(company, market), row["about"]["department"]))
    if working:
        holidays = hours.Holidays(market)
        days = [asked + datetime.timedelta(n) for n in range(1, (now - asked).days + 1)]
        later = hours.after(market, row["due"], sum(d.weekday() < 5 and d not in holidays for d in days), "working_days")
        if later:
            return later
    return row["due"] + (now - asked)


# ---- What the customer sees of theirs

def of_customer(db, space, customer):
    """The complaints of a customer, the last one first: how each one is, what they have to answer and the answer. They stay there also when they come back another day."""
    rows = db.all("""select q.*, m.text as asked, m.translated, m.language as asked_in, m.written_in from complaint q
        left join lateral (select * from case_message where case_id = q.case_id and q.state = 'waiting_customer' order by id desc limit 1) m on true
        where q.space = %s and q.customer = %s order by q.id desc""", space, customer)
    question = lambda r: {"text": r["translated"] or r["asked"], "language": r["asked_in"], "original": r["asked"] if r["translated"] else None, "written_in": r["written_in"]} if r["asked"] else None      # noqa: E731
    return [{"number": r["number"], "text": r["text"], "at": r["at"].isoformat(), "state": "answered" if r["answer"] else r["state"], "due": r["due"] and r["due"].isoformat(), "late": bool(r["due"] and r["due"] < hours.clock().date()), "next": r["about"]["next"], "until": r["about"]["until"],
             "question": question(r), "answer": r["answer"] and {k: r["answer"][k] for k in ("text", "language", "original", "written_in")}} for r in rows]


def reply(db, company, space, customer, number, text):
    """The customer answers what the desk asked, maybe from another conversation. It is kept in the one of the complaint, where the desk reads it."""
    with db.tx() as c:
        row = c.execute("select conversation, case_id from complaint where space = %s and customer = %s and number = %s and state = 'waiting_customer' for update", (space, customer, number)).fetchone()
        if not row:
            return False
        c.execute("insert into event (space, conversation, body) values (%s, %s, %s)", (space, row["conversation"], as_jsonb({"at": hours.clock().isoformat(timespec="seconds"), "kind": "said", "text": text})))
        c.execute("update conversation set aside = aside || %s, last_at = now(), forgotten = null where id = %s", (as_jsonb([{"says": f"The customer answered the team that looks into their complaint {number}: {text!r}."}]), row["conversation"]))
        goes_on(c, company, row["case_id"])
    return True
