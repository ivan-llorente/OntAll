"""The supervisor's shift: which cases are about to be late, which have nobody or nobody who speaks their language, and what waits for a decision that only they can take.
The order is worked out each time that the page asks, so it changes by itself. Who may have each case is looked at again when it is given."""
import datetime
import zoneinfo

from assistant import complaints, hours, requests, signatures
from assistant.deadlines import COMPLAINT
from assistant.loading import about

from . import cases, conversations, drafts, excepting, people
from .content import text
from .errors import Changed, Mistake, NotAllowed

SOON = datetime.timedelta(minutes=30)
GAP = "The customer chooses another language or automatic translation. Complaints are reviewed by a person who speaks the language."
READS = ("supervise", "sign_test")      # Quality only opens it for the decisions that are too quick


# ---- Who can have a case

def _team(staff, department, market, markets):
    """Those who can attend the cases of a team in a country: with permission, and somebody in the company's systems."""
    return [p for p in staff if p.active and p.human_agent and cases.handles(p, department, market, markets)]


def _spoken(staff, department, market, info):
    """The languages that somebody of the team speaks there. If nobody has written them, those that the country says that its people speak."""
    known = [p.speaks for p in _team(staff, department, market, info["markets"]) if p.speaks is not None]
    return {x for speaks in known for x in speaks} if known else {x for m in ([market] if market else info["markets"]) for x in info["markets"][m]["human_languages"]}


# ---- The page

def _zone(who, systems):
    """Where the hours of the page are: in the country of whoever looks, if it is only one, or where the company is."""
    markets = [m for m in systems.company.info["markets"] if any(people.may(who, "supervise", d, m) for d in systems.company.cards["department"])]
    where = hours.zone(systems.company.folder, markets[0]) if len(markets) == 1 else None
    return where or zoneinfo.ZoneInfo(about(systems.company.folder).get("timezone") or "UTC")


def order(rows, now):
    """The late ones first, then those with less than a quarter of their time left, and then the rest by their hour. Those that wait for the customer go last."""
    def key(r):
        due, waits = r["answer_by"], r["state"] == "for_customer" and r["kind"] != COMPLAINT
        return waits, 0 if due and due < now else 1 if r["hurry"] and r["hurry"] <= now else 2, due or datetime.datetime.max.replace(tzinfo=datetime.UTC), r["at"]
    return sorted(rows, key=key)


def _heading(rows, decisions, now):
    """The most urgent thing, in a sentence."""
    late, soon = sum(bool(r["answer_by"]) and r["answer_by"] < now for r in rows), sum(bool(r["answer_by"]) and now <= r["answer_by"] <= now + SOON for r in rows)
    said = lambda n, one, more: f"{n} {one if n == 1 else more}"      # noqa: E731
    if late:
        return said(late, "case is late", "cases are late") + (f", and {said(soon, 'is', 'are')} due in the next half hour" if soon else "")
    if soon:
        return said(soon, "case is due", "cases are due") + " in the next half hour"
    if decisions:
        return said(decisions, "request waits", "requests wait") + " for your decision"
    if nobody := sum(r["assigned"] is None for r in rows):
        return said(nobody, "case has", "cases have") + " nobody"
    return "Nothing is about to be late" if rows else "There are no open cases"


def _language(row, spoken, says):
    """In which language they write and who understands them: (what it says, whether nobody does)."""
    b = row["body"]
    writes, chosen = b["customer_language"], b["language_chosen"]
    lacks, name = writes not in spoken, says.language(writes)
    if chosen == requests.SOMEBODY:
        return f"{name}, translated", lacks
    if chosen and chosen != writes:
        return f"{name}, they chose {says.language(chosen)}", lacks
    return (f"{name}, no speaker", True) if lacks else (name, False)


def _review(db, company, systems, row, names):
    """What stops a complaint, if it is that nobody can review it, or that whoever has it cannot any more."""
    if row["kind"] != COMPLAINT:
        return None
    able = _able(db, company, systems, row)[0]
    if not able:
        return "Nobody can review this complaint"
    if row["assigned"] and row["assigned"] not in {p.id for p in able}:
        return f"{names.get(row['assigned'], row['assigned'])} cannot review it any more. Give it to somebody else"
    return None


def _turn(row, who, decisions, names, model, actions):
    """Who has to do the next thing."""
    asked = next((r for r in decisions if r["case_id"] == row["id"]), None)
    if asked:
        by = names.get(asked["asked_by"], asked["asked_by"])
        return "Another supervisor: you ask them to decide" if asked["asked_by"] == who.id else f"You: {by} asks you to decide"
    if not row["assigned"]:
        return "Not assigned"
    has = "You" if row["assigned"] == who.id else names.get(row["assigned"], row["assigned"])
    if row["prepared"]:
        action = actions.get(row["prepared"]["action"])
        strong = action and model["levels"][action["level"]]["verification"] == "strong" and row["verification"] != "strong" and not row["prepared"]["verified"]
        return f"{has}, {'identity check' if strong else 'confirmation'} pending"
    return f"{has}, waiting for the customer" if row["state"] == "for_customer" else f"{has}, attending"


def get(db, company, who, given):
    """The shift as it is now. Quality only gets the decisions that are too quick."""
    if not any(people.somewhere(who, verb) for verb in READS):
        raise NotAllowed(people.NO)
    systems, now = cases.systems_of(db, company), hours.clock()
    where, info = _zone(who, systems), systems.company.info
    at = now.astimezone(where)
    base = {"now": f"{at:%A} {at.day} {at:%B}, {at:%H:%M %Z}", "quick": excepting.quick(db, who, systems), "supervises": people.somewhere(who, "supervise")}
    if not base["supervises"]:
        return {**base, "heading": "The shift", "cases": [], "decisions": [], "gaps": [], "gap": GAP}
    says, names, staff = conversations.Says(db, company, systems.company.release, cases.Open), drafts._names(db, company), people.staff(db, company)
    complaints.settle(db, systems.company, systems.space)
    rows = db.all("""select s.*, t.body->>'name' as name, c.session->>'kind' as writes, c.session->>'verification' as verification, c.test, p.prepared from support_case s join conversation c on c.id = s.conversation
                     left join thing t on t.space = s.space and t.kind = 'customer' and t.id = s.body->>'customer'
                     left join lateral (select jsonb_build_object('action', action, 'verified', verified) as prepared from case_action where case_id = s.id and state = 'waiting' order by id desc limit 1) p on true
                     where s.space = %s and not s.waiting and s.closed is null and not exists (select 1 from complaint where case_id = s.id and answer is not null)""", systems.space)
    mine = order([r for r in rows if excepting.supervises(who, r["body"]["department"], r["body"]["market"], info["markets"])], now)
    if late := [r["id"] for r in mine if r["answer_by"] and r["answer_by"] < now and r["late"] != r["answer_by"]]:
        db.run("update support_case set late = answer_by where id = any(%s) and answer_by < %s", late, now)
    decisions, spoken, gaps, out = excepting.waiting(db, company, who, systems), {}, {}, []
    for r in mine:
        b = r["body"]
        place = b["department"], b["market"]
        if place not in spoken:
            spoken[place] = _spoken(staff, *place, info)
        language, lacks = _language(r, spoken[place], says)
        if lacks:
            gap = gaps.setdefault((b["customer_language"], *place), {"language": says.language(b["customer_language"]), "team": says.team(place[0]), "country": says.country(place[1]), "cases": 0, "complaints": 0})
            gap["cases"] += 1
            gap["complaints"] += r["kind"] == COMPLAINT
        blocked = _review(db, company, systems, r, names)
        out.append({"id": r["id"], "complaint": (b["complaint"] or {}).get("number"), "blocked": bool(blocked), "no_term": "No term" if r["kind"] != COMPLAINT else "Stopped while they answer" if r["due"] else cases.UNKNOWN, "number": requests.number(r["id"]), "customer": cases.name_of(r), "needs": b["summary_en"], "by_model": not cases._by_code(b), "team": says.team(b["department"]), "country": says.country(b["market"]), "kind": r["kind"], "test": r["test"],
                    "language": language, "lacks": lacks, "turn": blocked or _turn(r, who, decisions, names, systems.company.model, systems.company.cards["action"]), "assigned": r["assigned"], "due": cases.term(r, where, now), "hurry": bool(r["hurry"] and r["hurry"] <= now and r["answer_by"])})
    to_me = [excepting.to_decide(db, company, who, r) for r in decisions]
    return {**base, "heading": _heading(mine, sum(not d["yours"] for d in to_me), now), "cases": out, "decisions": to_me, "gaps": sorted(gaps.values(), key=lambda g: (-g["cases"], g["language"])), "gap": GAP}


# ---- Giving a case to somebody

def _one(db, company, who, given):
    people.need_somewhere(who, "supervise")
    systems = cases.systems_of(db, company)
    row = cases._row(db, systems, given)
    if not excepting.supervises(who, row["body"]["department"], row["body"]["market"], systems.company.info["markets"]):
        raise NotAllowed(cases.ELSEWHERE)
    if row["closed"]:
        raise Changed("This case is closed.")
    return systems, row


def _able(db, company, systems, row):
    """Those who may have it. Whoever took part in what somebody complains of cannot review the complaint."""
    apart = cases.apart(db, row["conversation"]) if row["kind"] == COMPLAINT else {}
    team = _team(people.staff(db, company), row["body"]["department"], row["body"]["market"], systems.company.info["markets"])
    return [p for p in team if p.id not in apart and systems.agent(p.human_agent)], len([p for p in team if p.id in apart])


def candidates(db, company, who, given):
    """Who can have a case: how many they have now and whether they speak its language."""
    systems, row = _one(db, company, who, given)
    able, apart = _able(db, company, systems, row)
    says, names = conversations.Says(db, company, systems.company.release, cases.Open), drafts._names(db, company)
    load = {r["assigned"]: r["n"] for r in db.all("select assigned, count(*) as n from support_case where space = %s and not waiting and closed is null and assigned is not null group by assigned", systems.space)}
    b = row["body"]
    language, kind = b["customer_language"], {"complaint": "complaints", "urgent": "urgent cases"}.get(row["kind"], "this kind of case")
    people_ = [{"id": p.id, "name": p.name, "cases": load.get(p.id, 0), "speaks": None if p.speaks is None else language in p.speaks, "has": p.id == row["assigned"], "you": p.id == who.id} for p in able]
    return {"case": row["id"], "number": requests.number(row["id"]), "customer": cases.name_of({**row, "name": _name(db, systems, b), "writes": db.one("select session->>'kind' as kind from conversation where id = %s", row["conversation"])["kind"]}),
            "language": says.language(language), "had": row["assigned"], "had_name": names.get(row["assigned"], row["assigned"]), "says": f"Only people with permission for {says.country(b['market']) if b['market'] else 'this team'} and {kind} appear.",
            "apart": f"{apart} {'person' if apart == 1 else 'people'} of the team took part in what the customer complains of, so they do not appear." if apart else None, "people": sorted(people_, key=lambda p: (p["has"], not p["speaks"], p["cases"], p["name"]))}


def _name(db, systems, body):
    row = body["customer"] and db.one("select body->>'name' as name from thing where space = %s and kind = 'customer' and id = %s", systems.space, body["customer"])
    return row and row["name"]


def assign(db, company, who, given):
    """Gives a case to somebody who may have it. `had`: who had it on the page, so that nobody takes it away from somebody who has just got it. What was being written stays with the case."""
    systems, row = _one(db, company, who, given)
    to, had = text(given, "to"), given.get("had")
    person = next((p for p in _able(db, company, systems, row)[0] if p.id == to), None)
    if not person:
        raise NotAllowed("That person cannot have this case: they need permission for its team and country, and not to have taken part in what the customer complains of.")
    if to == row["assigned"]:
        raise Mistake(f"{person.name} already has it.", "to")
    with db.tx() as c:
        now = c.execute("select assigned, closed from support_case where id = %s for update", (row["id"],)).fetchone()
        if now["closed"] or now["assigned"] != had:
            raise Changed("This case is closed." if now["closed"] else "Somebody else has this case now. Look at it again.")
        c.execute("update support_case set assigned = %s where id = %s", (to, row["id"]))
        signatures.withdraw(c, row["id"], "The case has somebody else now.")
        complaints.looked_into(c, row["id"])
        c.execute("insert into case_moved (case_id, from_person, to_person, by, at) values (%s, %s, %s, %s, %s)", (row["id"], had, to, who.id, hours.clock()))
        people.note(c, company, who, "gave a case to somebody", "case", row["id"], {"from": had, "to": to})
    names = drafts._names(db, company)
    return {"says": f"{person.name} has the case {requests.number(row['id'])} now." + (f" {names.get(had, had)} has been told." if had and had != who.id else "")}


CALLS = {"shift_get": get, "shift_people": candidates, "shift_assign": assign}
