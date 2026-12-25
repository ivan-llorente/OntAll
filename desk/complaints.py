"""The complaints desk: who can review each complaint, what they find out, what they decide and the answer that the customer gets.
A complaint is also a case, so what can be done and written in it is that of cases.py and replying.py. What is of a complaint alone is here: whoever took part cannot review it, it has a deadline, and its answer always says where to go next."""
import datetime

from assistant import attending, complaints, deadlines, hours, requests
from assistant.db import as_jsonb
from assistant.hiding import hide

from . import cases, conversations, drafts, people, replying, shift
from .content import number, one_of, text
from .errors import Changed, Missing, Mistake, NotAllowed

STATES = {"received": "Received", "looking": "Looking into it", "waiting_customer": "Waiting for the customer", "answered": "Answered", "closed": "Closed"}
OUTCOMES = replying.OUTCOMES
DONE = {"nothing": "Nothing", "explain": "Explain it", "correct": "Correct something", "report": "Report a piece"}
KEPT = datetime.timedelta(days=30)      # for how long the answered ones are in the list
WHY, NOTE = 2000, 4000                  # letters
NONE = "There is no such complaint."


# ---- Which one, and who can review it

class Complaint:
    """A complaint with its case, for one person of the staff. Read again each time."""

    def __init__(self, db, company, who, given):
        people.need_somewhere(who, "handle_case")
        self.db, self.company, self.who, self.number = db, company, who, text(given, "number")
        systems = cases.systems_of(db, company)
        complaints.settle(db, systems.company, systems.space)
        self.row = db.one("select * from complaint where space = %s and number = %s and case_id is not null", systems.space, self.number)
        if not self.row:
            raise Missing(NONE, given["number"], "number")
        self.given = {**given, "case": self.row["case_id"]}
        self.case = cases.Case(db, company, who, self.given)

    def mine(self, answered=False):
        """For whoever is going to do something with it."""
        self.case.mine()
        if self.row["answer"] and not answered:
            raise Changed("This complaint is already answered.")
        return self

    def locked(self, c):
        """The complaint and its case, for nobody else to change them until the transaction ends."""
        now = c.execute("select assigned, closed from support_case where id = %s for update", (self.case.id,)).fetchone()
        row = c.execute("select * from complaint where id = %s for update", (self.row["id"],)).fetchone()
        if now["closed"] or now["assigned"] != self.who.id:
            raise Changed("Somebody has changed this complaint meanwhile. Open it again.")
        return row

    def note(self, c, what, body=None):
        people.note(c, self.company, self.who, what, "complaint", self.number, body)


def _words(given, name, says, most):
    value = given.get(name)
    if not isinstance(value, str) or not value.strip() or "\0" in value or any("\ud800" <= x <= "\udfff" for x in value):
        raise Mistake(says, name)
    if len(value.strip()) > most:
        raise Mistake(f"It is too long: {most:,} letters at most.", name)
    return hide(value.strip())


# ---- The queue

def _order(row, now):
    """The late ones first, then those whose deadline is not known, then those with little time left and then the rest by their day."""
    due = row["answer_by"]
    late, unknown = bool(due and due < now), row["due"] is None
    return 0 if late else 1 if unknown else 2 if due and row["hurry"] <= now else 3, row["due"] or datetime.date.max, row["at"]


def _due(row, where, now):
    """{says, late, hurry, unknown}. Without data of its country, it says who to ask."""
    if row["answer"]:
        return {"says": f"Answered on {cases._day(row['answered_at'].astimezone(where).date())}", "late": False, "hurry": False, "unknown": False}
    found = cases.term(row, where, now)
    says = cases.UNKNOWN if not row["due"] else "Stopped while the customer answers" if not found else found["says"] if found["late"] else f"Answer before {found['says']}"
    return {"says": says, "late": bool(found and found["late"]), "hurry": bool(found and row["hurry"] <= now), "unknown": not row["due"]}


def _subject(row, says):
    """What it is about, by what the conversation was about."""
    on = row["about"]
    return ", ".join(says.piece("topic", t) for t in on["topics"]) or says.team(on["department"]) or "Not known yet"


ROWS = """select q.*, s.body, s.assigned, s.answer_by, s.hurry, s.late, s.closed, s.conversation, s.kind, s.state as case_state, t.body->>'name' as name, c.test from complaint q
          join support_case s on s.id = q.case_id join conversation c on c.id = q.conversation left join thing t on t.space = q.space and t.kind = 'customer' and t.id = q.customer where q.space = %s"""


def list_(db, company, who, given):
    """The complaints of their teams and countries by deadline, and the answers that they have to read as language reviewers."""
    if not people.somewhere(who, "handle_case") and not people.somewhere(who, "sign_language"):
        raise NotAllowed(people.NO)
    asked = one_of(given, "show", ["mine", "free", "answered"], drafts.ODD)
    systems, now = cases.systems_of(db, company), hours.clock()
    complaints.settle(db, systems.company, systems.space)
    info, says, names, staff = systems.company.info, conversations.Says(db, company, systems.company.release, cases.Open), drafts._names(db, company), people.staff(db, company)
    db.run("update support_case set late = answer_by where space = %s and kind = 'complaint' and closed is null and answer_by < %s and late is distinct from answer_by", systems.space, now)
    rows = db.all(f"{ROWS} and (q.state <> 'closed' or q.answered_at >= %s)", systems.space, now - KEPT)
    open_ = [r for r in rows if not r["answer"]]
    seen = [r for r in rows if cases.handles(who, r["body"]["department"], r["market"], info["markets"])]
    groups = {"all": [r for r in seen if not r["answer"]], "answered": [r for r in seen if r["answer"]]}
    groups |= {"mine": [r for r in seen if r["assigned"] == who.id and r["state"] != "closed"], "free": [r for r in groups["all"] if not r["assigned"]]}
    chosen, spoken = groups[asked or "all"], {}
    chosen = sorted(chosen, key=lambda r: r["answered_at"], reverse=True) if asked == "answered" else sorted(chosen, key=lambda r: _order(r, now))

    def one(r):
        place = r["body"]["department"], r["market"]
        if place not in spoken:
            spoken[place] = shift._spoken(staff, *place, info)
        language, lacks = shift._language(r, spoken[place], says)
        did = cases.apart(db, r["conversation"]).get(who.id)
        free = not r["assigned"] and not r["answer"]
        why = cases.apart_says(company, r["market"], did) if did else None if who.human_agent and systems.agent(who.human_agent) else "You are not a human agent in the company's systems."
        return {"number": r["number"], "customer": r["name"] or r["customer"], "subject": _subject(r, says), "words": r["text"], "country": says.country(r["market"]), "language": language, "lacks": lacks, "state": r["state"], "state_says": STATES[r["state"]], "test": r["test"],
                "assigned": names.get(r["assigned"], r["assigned"]), "mine": r["assigned"] == who.id, "can_take": free and not why, "why_not": why if free else None, "nobody": free and not shift._able(db, company, systems, r)[0], "due": _due(r, hours.zone(company, r["market"]), now)}
    return {"complaints": [one(r) for r in chosen], "totals": {k: len(v) for k, v in groups.items()}, "elsewhere": len(open_) - len(groups["all"]), "handles": people.somewhere(who, "handle_case"), "to_read": _to_read(db, company, who, systems, says, names)}


# ---- One complaint

def _others(case):
    """The cases of what they complain of: who attended each one, what they did and how it ended."""
    did, out = cases._prepared(case), []
    for r in case.db.all("select id, body, assigned, state, outcome, at from support_case where conversation = %s and kind <> 'complaint' and not waiting order by at", case.talk["id"]):
        out.append({"number": requests.number(r["id"]), "team": case.says.team(r["body"]["department"]), "by": case.names.get(r["assigned"], r["assigned"]), "at": r["at"].isoformat(), "state_says": cases.STATES[r["state"]], "needs": r["body"]["summary_en"],
                    "outcome": r["outcome"], "did": [f"{a['says']} {a['state_says']}" for a in did if a["case"] == r["id"]]})
    return out


def _spoken(q):
    return shift._spoken(people.staff(q.db, q.company), q.case.department, q.case.market, q.case.now.info)


def _readers(q, language):
    """Who can read an answer before it is sent: only if nobody of the team speaks the language. Neither whoever writes it nor whoever took part."""
    if language in _spoken(q):
        return []
    apart = cases.apart(q.db, q.row["conversation"])
    return [p for p in people.staff(q.db, q.company) if p.id != q.who.id and p.id not in apart and people.may(p, "sign_language", q.case.department, q.case.market, language=language)]


def _missing(q):
    """What the data of the country lack for an answer to be sent, or None."""
    country, company = q.case.says.country(q.row["market"]), q.case.now
    if not (company.info.get("complaint_rules") or {}).get(q.row["market"]):
        return f"It cannot be answered yet: nobody has written the complaint rules of {country}, so it is not known where the customer can go next. Ask Risk."
    own = complaints.rules(company, q.row["market"])
    if not own:
        return f"It cannot be answered yet: nobody has signed the complaint rules of {country}, so it is not known where the customer can go next. Ask Risk."
    if not (own.get("next") or {}).get("body"):
        return f"It cannot be answered yet: the complaint rules of {country} do not say where the customer can go next. Ask Risk."
    return None if hours.zone(company.folder, q.row["market"]) else f"It cannot be answered yet: the time zone of {country} is missing, so its dates are not known."


def _next(q, language):
    return complaints.next_step(q.case.now, q.row["market"], q.row["about"]["department"], q.row["at"], language)


def get(db, company, who, given):
    """All that there is to know of a complaint. `case` is the same as in Cases. `before`: what the page had read."""
    q = Complaint(db, company, who, given)
    row, case, where, now = q.row, q.case, hours.zone(company, q.row["market"]), hours.clock()
    whole = {**row, **{k: case.row[k] for k in ("answer_by", "hurry")}}
    language, lacks = shift._language(case.row, _spoken(q), case.says)
    subject = _subject(row, case.says)
    to, apart = cases.reply_language(case)["to"], bool(case.apart)      # whoever took part does not see what is thought of it
    decision = {"outcome": row["outcome"], "why": row["outcome_why"], "done": row["done"], "by": case.names.get(row["decided_by"], row["decided_by"])}
    return {"number": row["number"], "text": row["text"], "language": row["language"], "translation": row["translation"] if row["translation"] and row["translation"]["language"] == case.language else None, "at": row["at"].isoformat(), "state": row["state"], "state_says": STATES[row["state"]],
            "title": f"{case.customer()} makes a formal complaint", "subject": subject, "country": case.says.country(row["market"]), "speaks": language, "lacks": lacks, "due": _due(whole, where, now),
            "others": _others(case), "missing": _missing(q), "next": _next(q, to), "next_here": _next(q, case.language) if to != case.language else None, "readers": [p.name for p in _readers(q, to)],
            "outcomes": OUTCOMES, "ways": DONE, "decision": None if apart else decision, "apart": case.apart, "answer": row["answer"], "answered_at": row["answered_at"] and row["answered_at"].isoformat(),
            "notes": [] if apart else [{"by": case.names.get(n["by"], n["by"]), "text": n["text"], "at": n["at"].isoformat()} for n in db.all("select * from complaint_note where complaint = %s order by id", row["id"])],
            "readings": [] if apart else [_reading(r, case.names) for r in db.all("select * from complaint_reading where complaint = %s order by id desc", row["id"])],
            "price": cases._help(case)["prices"]["conversation"], "case": cases.view(case, q.given)}


def take(db, company, who, given):
    q = Complaint(db, company, who, given)
    if q.row["answer"]:
        raise Changed("This complaint is already answered.")
    cases.take(db, company, who, q.given)
    return get(db, company, who, given)


def note(db, company, who, given):
    q = Complaint(db, company, who, given).mine(answered=True)
    value = _words(given, "text", "Write the note.", NOTE)
    with db.tx() as c:
        q.locked(c)
        c.execute("insert into complaint_note (complaint, by, text, at) values (%s, %s, %s, %s)", (q.row["id"], who.id, value, hours.clock()))
        q.note(c, "wrote a note in a complaint")
    return get(db, company, who, given)


def translate(db, company, who, given):
    """What the customer says, in the language of whoever looks into it. It goes beside their words, which stay as they are."""
    q = Complaint(db, company, who, given).mine(answered=True)
    if q.row["language"] == q.case.language:
        raise Mistake("There is nothing to translate.")

    def read(reply):
        return next((m.text.strip() for m in reply.messages if m.text.strip()), None)
    _, done = replying._ask(q.case, "conversation", replying.CONVERSATION.format(company=q.case.now.info["name"], to=q.case.says.language(q.case.language)), {"messages": [{"n": 1, "text": q.row["text"]}]}, replying.Messages, read)
    db.run("update complaint set translation = %s where id = %s", as_jsonb({"language": q.case.language, "text": done}), q.row["id"])
    return get(db, company, who, given)


def decide(db, company, who, given):
    """Who is right, why and what is done about it. It can be changed until the answer is sent."""
    q = Complaint(db, company, who, given).mine()
    outcome, done = one_of(given, "outcome", OUTCOMES, drafts.ODD), one_of(given, "done", DONE, drafts.ODD)
    if not outcome:
        raise Mistake("Say whether the customer is right.", "outcome")
    if not done:
        raise Mistake("Say what is done about it.", "done")
    why = _words(given, "why", "Write why.", WHY)
    with db.tx() as c:
        if q.locked(c)["answer"]:
            raise Changed("This complaint is already answered.")
        c.execute("update complaint set outcome = %s, outcome_why = %s, done = %s, decided_by = %s where id = %s", (outcome, why, done, who.id, q.row["id"]))
        q.note(c, "decided a complaint", {"outcome": outcome, "why": why, "done": done})
    return get(db, company, who, given)


# ---- The answer

def _ready(q, given):
    """The answer with everything that it needs: (the message, where to go next as the customer reads it, the same in the language in which it was written)."""
    if missing := _missing(q):
        raise Mistake(missing)
    if not q.row["outcome"]:
        raise Mistake("Decide first whether the customer is right, and write why.", "outcome")
    m, to = replying.checked(q.case, given), cases.reply_language(q.case)["to"]
    if m.to not in (to, q.row["language"]):
        raise Mistake(f"The answer goes in {q.case.says.language(to)}. See it in that language before sending it, or say that you have written it in it.")
    return m, _next(q, m.to), _next(q, m.written)


def _read_as(q, m):
    """The last time that somebody was asked to read exactly this, or None."""
    return q.db.one("select * from complaint_reading where complaint = %s and text = %s and language = %s and original is not distinct from %s order by id desc limit 1",
                    q.row["id"], m.translated or m.text, m.to, m.text if m.translated else None)


def see(db, company, who, given):
    """The whole answer, as the customer will read it. Nothing is sent."""
    q = Complaint(db, company, who, given).mine()
    m, here, there = _ready(q, given)
    readers, read = _readers(q, m.to), _read_as(q, m)
    return {"text": m.translated or m.text, "next": here, "language": m.to, "language_name": q.case.says.language(m.to), "original": m.text if m.translated else None, "outcome": OUTCOMES[q.row["outcome"]],
            "readers": [p.name for p in readers], "read": read and _reading(read, q.case.names), "can_send": not readers or bool(read and read["good"])}


def ask_reading(db, company, who, given):
    """Asks the language reviewers to read the answer, because nobody of the team speaks its language."""
    q = Complaint(db, company, who, given).mine()
    m, _, _ = _ready(q, given)
    if not _readers(q, m.to):
        raise Mistake("Nobody has to read it. Send it.")
    with db.tx() as c:
        if q.locked(c)["answer"]:
            raise Changed("This complaint is already answered.")
        if not c.execute("select 1 from complaint_reading where complaint = %s and text = %s and language = %s and original is not distinct from %s and good is distinct from false", (q.row["id"], m.translated or m.text, m.to, m.text if m.translated else None)).fetchone():
            c.execute("delete from complaint_reading where complaint = %s and good is null", (q.row["id"],))      # the last one is the good one
            c.execute("insert into complaint_reading (complaint, text, language, original, written_in, asked_by, at) values (%s, %s, %s, %s, %s, %s, %s)",
                      (q.row["id"], m.translated or m.text, m.to, m.text if m.translated else None, m.written if m.translated else None, who.id, hours.clock()))
            q.note(c, "asked for the answer to a complaint to be read", {"language": m.to})
    return get(db, company, who, given)


def answer(db, company, who, given):
    """Sends the answer, once the person has seen it whole and confirms it. `next`: where to go next, as they saw it: code writes it, and it goes with every answer."""
    q = Complaint(db, company, who, given).mine()
    m, here, there = _ready(q, given)
    if given.get("next") != here:
        raise Changed("What is added about where to go next has changed. Look at the answer again.")
    if _readers(q, m.to) and not (_read_as(q, m) or {}).get("good"):
        raise Mistake(f"Nobody of the team speaks {q.case.says.language(m.to)}. Somebody who does has to read this answer first.")
    with db.tx() as c:
        replying.locked(c, q.case, given)
        q.locked(c)
        id, whole, original = replying.write(c, q.case, m, (here, there))
        c.execute("update complaint set state = 'answered', waiting_since = null, answer = %s, answered_at = %s where id = %s",
                  (as_jsonb({"text": whole, "language": m.to, "original": original, "written_in": m.written, "next": here}), hours.clock(), q.row["id"]))
        deadlines.missed(c, q.case.id)
        c.execute("update support_case set state = 'open', answer_by = null, hurry = null where id = %s", (q.case.id,))
        c.execute("delete from complaint_reading where complaint = %s and good is null", (q.row["id"],))
        q.note(c, "answered a complaint", {"message": id, "outcome": q.row["outcome"], **({"why": m.reason, "in_spite_of": m.breaks} if m.breaks else {})})
    return get(db, company, who, given)


def close(db, company, who, given):
    """Once it is answered and nothing else has to be done. Only a person closes it: time never does."""
    q = Complaint(db, company, who, given).mine(answered=True)
    if not q.row["answer"]:
        raise Mistake("Answer it before closing it.")
    with db.tx() as c:
        q.locked(c)
        attending.close(c, q.case.systems, q.case.talk, {**q.case.row, "body": q.case.body}, "solved", f"Their complaint {q.number} is answered in writing.")
        c.execute("update complaint set state = 'closed' where id = %s", (q.row["id"],))
        q.note(c, "closed a complaint")
    return get(db, company, who, given)


# ---- What a language reviewer reads

def _reading(row, names):
    return {"id": row["id"], "text": row["text"], "language": row["language"], "original": row["original"], "written_in": row["written_in"], "by": names.get(row["asked_by"], row["asked_by"]), "at": row["at"].isoformat(),
            "good": row["good"], "read_by": names.get(row["read_by"], row["read_by"]), "note": row["note"]}


PENDING = """select r.*, q.number, q.market, q.conversation, s.body->>'department' as department from complaint_reading r join complaint q on q.id = r.complaint join support_case s on s.id = q.case_id
             where q.space = %s and r.good is null and q.answer is null"""


def _may_read(db, who, row):
    return people.may(who, "sign_language", row["department"], row["market"], language=row["language"]) and row["asked_by"] != who.id and who.id not in cases.apart(db, row["conversation"])


def _to_read(db, company, who, systems, says, names):
    """The answers that wait for them. Only the texts: who complains, and of what, is not theirs to see."""
    if not people.somewhere(who, "sign_language"):
        return []
    return [{**_reading(r, names), "number": r["number"], "language_name": says.language(r["language"])} for r in db.all(f"{PENDING} order by r.id", systems.space) if _may_read(db, who, r)]


def read(db, company, who, given):
    """It reads well, or it has to change and why. The text is not theirs to change."""
    row = db.one(f"{PENDING} and r.id = %s", cases.systems_of(db, company).space, number(given, "reading"))
    if not row:
        raise Changed("That answer does not wait for anybody any more.")
    if not _may_read(db, who, row):
        raise NotAllowed(people.NO)
    good = given.get("good")
    if not isinstance(good, bool):
        raise Mistake(drafts.ODD, "good")
    says = "" if good else _words(given, "note", "Write what has to change.", NOTE)
    with db.tx() as c:
        if not c.execute("update complaint_reading set good = %s, note = %s, read_by = %s, read_at = %s where id = %s and good is null", (good, says, who.id, hours.clock(), row["id"])).rowcount:
            raise Changed("Somebody else has read it already.")
        people.note(c, company, who, "read the answer to a complaint", "complaint", row["number"], {"good": good, "note": says})
    return {}


CALLS = {"complaint_list": list_, "complaint_get": get, "complaint_take": take, "complaint_note": note, "complaint_translate": translate, "complaint_decide": decide, "complaint_see": see, "complaint_ask_reading": ask_reading,
         "complaint_answer": answer, "complaint_close": close, "complaint_read": read}
