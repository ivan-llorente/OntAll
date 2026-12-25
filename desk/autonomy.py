"""What the chat does by itself in each country: the grid, the plans by which it grows, and going back.
What the gate does with it is in assistant/autonomy.py. A plan says by which phases an action grows, what each one needs and what stops it, and somebody who did not write it signs it.
Within a signed plan, one person moves the action to its next phase if its conditions are met. Going back is immediate, and it is only noted."""
from assistant import stops
from assistant.autonomy import CHAT, OFF, PERSON, SHADOW, STATES, row
from assistant.db import as_jsonb
from assistant.settings import setting

from . import drafts, people, risk, signing
from .content import number, one_of, release_of, text
from .errors import Changed, Missing, Mistake, NotAllowed

SHARES = (5, 25, 100)
STEPS = [(OFF, 100), (PERSON, 100), (SHADOW, 100), *((CHAT, n) for n in SHARES)]      # from less to more
COMPARED = 30                 # comparisons that shadow needs, whatever the plan says: with fewer, they prove little
LIMITS = {"not_applied": "Not applied", "complaints": "Complaints", "corrected": "Corrected by a person"}      # what stops it, and how it is called
MOST = {"cases": 100_000, "days": 365, "not_applied": 100_000, "complaints": 100_000, "corrected": 100_000}
DOES = {"person": "a person does it", "app": "the customer signs it in the app"}      # what a level leaves for somebody else
DECISIONS = {"approve": "signed a plan of autonomy", "reject": "rejected a plan of autonomy"}
OVER = {"active": "It is already approved.", "rejected": "It was already rejected.", "withdrawn": "Whoever wrote it has withdrawn it.", "replaced": "Another plan has taken its place."}
STALE = "It has changed meanwhile. Look at it again."


# ---- The steps

def rank(state, share):
    """How far a step goes. Two of them are the same step if they have the same rank."""
    return STATES.index(state) * 1000 + (share if state == CHAT else 0)


def top(level):
    """The most that a level lets the customer's chat do."""
    return rank(PERSON, 100) if level["customer"] == "person" else rank(CHAT, 100)


def called(state, share, app=False):
    does = "App" if app else "Chat"
    return {OFF: "Off", PERSON: "Person", SHADOW: "Shadow"}.get(state) or (does if share == 100 else f"{does}, {share} % of customers")


class _Place:
    """An action in a country, as it is published now."""

    def __init__(self, c, action, market):
        self.c, self.action, self.market = c, action, market
        self.card = c.cards["action"][action]
        there = risk.in_market(self.card, market)
        self.department, self.name, self.level = self.card["_dep"], self.card["name"], (there or self.card)["level"]
        self.does = c.model["levels"][self.level]
        self.app, self.country = self.does["customer"] == "app", c.info["markets"][market]["name"]

    def effective(self, now):
        """The step that counts: never more than the level allows, whatever the table says."""
        return (now["state"], now["share"]) if rank(now["state"], now["share"]) <= top(self.does) else (PERSON, 100)

    def called(self, state, share):
        return called(state, share, self.app)


def _company(db, company):
    return release_of(db, company, drafts.active(db, company))


def _actions(c):
    """Those that the customers' chat can ask for, with the countries where they are."""
    markets = c.info["markets"]
    return {id: [m for m in markets if m in a.get("markets", markets)] for id, a in c.cards["action"].items() if a.get("only") != "agent"}


def _place(c, given):
    action, market, all_ = text(given, "action"), text(given, "market"), _actions(c)
    if action not in all_:
        raise Missing("There is no such action for the customers' chat in what is published now.", action, "action")
    if market not in all_[action]:
        raise Mistake("It is not offered in that country.", "market")
    return _Place(c, action, market)


# ---- What each person may do

def _may(who, verb, p):
    return people.may(who, verb, p.department, p.market, "autonomy" if verb != "stop" else "action")


def _goes_back(who, p):
    """Whoever moves it and whoever can stop it. Nobody has to give them permission."""
    return _may(who, "move_phase", p) or _may(who, "stop", p)


def signers(db, company, p, author, n=None):
    """Which permissions sign each position of a plan of this person, and who has them: (needed, [{person: with which}])."""
    n = n or setting(db, company, "signatures.autonomy")
    return signing.for_autonomy(n, people.staff(db, company), (author,), [("autonomy", p.department, (p.market,), None)])


# ---- What has happened since each action is where it is

OF_CHAT = "v.session->>'market' = a.market and not v.test and v.session->>'agent' is null"
DONE = f"""select a.action, a.market, count(*) as n, count(*) filter (where d.state <> 'done') as not_applied,
                  count(*) filter (where exists (select 1 from action_done e join conversation w on w.id = e.conversation where e.space = d.space and e.action = d.action and e.target = d.target and e.at > d.at and e.state = 'done'
                                                 and (strpos(e.key, ':case-') > 0 or w.session->>'agent' is not null))) as corrected
           from autonomy a join action_done d on d.space = a.company and d.action = a.action and d.at >= a.since join conversation v on v.id = d.conversation and {OF_CHAT}
           where a.company = %(company)s and (%(action)s::text is null or a.action = %(action)s and a.market = %(market)s) and strpos(d.key, ':case-') = 0 and (d.state in ('done', 'failed') or d.state = 'unknown' and d.next_check is null) group by 1, 2"""
LEFT = f"""select a.action, a.market, count(*) as n from autonomy a join to_sign t on t.space = a.company and t.action = a.action and t.at >= a.since join conversation v on v.id = regexp_replace(t.key, ':[^:]*$', '') and {OF_CHAT}
           where a.company = %(company)s and (%(action)s::text is null or a.action = %(action)s and a.market = %(market)s) and strpos(t.key, ':case-') = 0 group by 1, 2"""
PASSED = f"""select a.action, a.market, count(*) as n from autonomy a join support_case s on s.space = a.company and s.body #>> '{{attempt,action}}' = a.action and s.body #>> '{{attempt,result}}' = 'to_a_person' and s.at >= a.since and not s.waiting
             join conversation v on v.id = s.conversation and {OF_CHAT} where a.company = %(company)s and (%(action)s::text is null or a.action = %(action)s and a.market = %(market)s) group by 1, 2"""
COMPARED_ = """select a.action, a.market, count(*) filter (where p.outcome = 'same') as same, count(*) filter (where p.outcome = 'different') as different, count(*) filter (where p.outcome = 'not_comparable') as not_comparable, count(*) filter (where p.outcome is null) as waiting
               from autonomy a join shadow_proposal p on p.space = a.company and p.action = a.action and p.market = a.market and p.at >= a.since join conversation v on v.id = p.conversation and not v.test
               where a.company = %(company)s and (%(action)s::text is null or a.action = %(action)s and a.market = %(market)s) group by 1, 2"""
# A complaint counts for an action if the chat did it, left it for the app or passed it on in the same conversation. Code does not read what it says
COMPLAINED = f"""select a.action, a.market, count(*) as n, count(*) filter (where exists (select 1 from support_case s where s.conversation = k.conversation and s.body #>> '{{complaint,number}}' = k.number and s.state = 'solved')) as solved
                 from autonomy a join complaint k on k.space = a.company and k.at >= a.since join conversation v on v.id = k.conversation and {OF_CHAT}
                 where a.company = %(company)s and (%(action)s::text is null or a.action = %(action)s and a.market = %(market)s)
                 and (exists (select 1 from action_done d where d.conversation = v.id and d.action = a.action and d.at >= a.since and strpos(d.key, ':case-') = 0)
                      or exists (select 1 from to_sign t where t.space = a.company and t.action = a.action and t.at >= a.since and regexp_replace(t.key, ':[^:]*$', '') = v.id)
                      or exists (select 1 from support_case s where s.conversation = v.id and s.body #>> '{{attempt,action}}' = a.action and s.at >= a.since and not s.waiting)) group by 1, 2"""


def figures(c, company, action=None, market=None):
    """What has happened with each action in each country since it is where it is: {(action, market): figures}. Tests, and what people do with their own assistant, do not count."""
    found, asked = {}, {"company": company, "action": action, "market": market}
    for name, sql in (("done", DONE), ("left", LEFT), ("passed", PASSED), ("compared", COMPARED_), ("complained", COMPLAINED)):
        for r in c.execute(sql, asked).fetchall():
            found.setdefault((r.pop("action"), r.pop("market")), {})[name] = r
    return found


class _Figures:
    """Those of one place, in the words of the step where it is."""

    def __init__(self, p, step, found):
        self.p, self.state = p, step[0]
        self.signs = p.app and self.state == CHAT
        done, compared, complained = found.get("done", {}), found.get("compared", {}), found.get("complained", {})
        self.same, self.different, self.apart, self.waiting = (compared.get(k, 0) for k in ("same", "different", "not_comparable", "waiting"))
        self.cases = {OFF: 0, PERSON: found.get("passed", {}).get("n", 0), SHADOW: self.same + self.different, CHAT: found.get("left", {}).get("n", 0) if self.signs else done.get("n", 0)}[self.state]
        # The app does not tell this program what the customer signed, so there it is not known. Never supposed
        self.not_applied, self.corrected = (None, None) if self.signs else (done.get("not_applied", 0), done.get("corrected", 0)) if self.state == CHAT else (None, None)
        self.complaints, self.solved = complained.get("n", 0), complained.get("solved", 0)

    def short(self):
        """For its cell in the grid."""
        if self.state == OFF:
            return ""
        if not self.cases and not (self.state == SHADOW and self.waiting + self.apart):
            return "No cases yet"
        if self.state == CHAT:
            return f"{self.cases} left to sign" if self.signs else f"{self.not_applied} of {self.cases} not applied"
        return f"{self.cases} {'case' if self.cases == 1 else 'cases'} passed" if self.state == PERSON else self.shadow()

    def shadow(self):
        return f"In {self.same} of {self.cases} the person did the same" if self.cases else "Nothing compared yet"

    def exceeded(self, stop_when):
        """The criteria to stop that it exceeds: [(name, how many, the most there can be)]."""
        return [(k, n, stop_when[k]) for k in LIMITS if (n := getattr(self, k)) is not None and n > stop_when[k]]


# ---- The page of all of them

def _exceptions(c, action, markets):
    """The level of an action, and the countries that have another one: "Sensitive. In Italy the customer signs it in the app."."""
    card, levels, others = c.cards["action"][action], c.model["levels"], {}
    base = card["level"]
    for m in markets:
        if (there := risk.in_market(card, m)["level"]) != base:
            others.setdefault(there, []).append(c.info["markets"][m]["name"])
    first = f"{base.capitalize()}{': ' + DOES[levels[base]['customer']] if levels[base]['customer'] in DOES else ''}."
    return " ".join([first, *(f"In {people.listed(names)} {DOES.get(levels[k]['customer'], f'it is {k}')}." for k, names in others.items())])


def _active_plans(db, company):
    return {(r["action"], r["market"]): r for r in db.all("select * from autonomy_plan where company = %s and state = 'active'", company)}


def _notice(p, f, plan):
    """What to say of an action that exceeds the criteria of its plan, or nothing."""
    over = f.exceeded(plan["stop_when"]) if plan else []
    if not over:
        return None
    told = {"not_applied": lambda n, most: f"On reading again, {n} of {f.cases} had not been applied. The maximum that the plan sets is {most}.",
            "complaints": lambda n, most: f"There {'is' if n == 1 else 'are'} {n} complaint{'' if n == 1 else 's'} in conversations where it was used. The maximum that the plan sets is {most}.",
            "corrected": lambda n, most: f"A person has had to repeat {n} of {f.cases}. The maximum that the plan sets is {most}."}
    return {"action": p.action, "name": p.name, "market": p.market, "country": p.country, "says": f"{p.country} exceeds your criterion to stop “{p.name}”. " + " ".join(told[k](n, most) for k, n, most in over)}


def list_(db, company, who, given):
    """Every action in every country, what exceeds its criteria and the plans that wait for a signature."""
    people.need(who, "read")
    c = _company(db, company)
    now = {(r["action"], r["market"]): r for r in db.all("select * from autonomy where company = %s", company)}
    with db.tx() as t:
        found = figures(t, company)
    plans, stopped, notices, rows, markets = _active_plans(db, company), stops.active(db.all, company), [], [], c.info["markets"]
    for action, there in _actions(c).items():
        cells = {}
        for m in there:
            p = _Place(c, action, m)
            r = now.get((action, m)) or {"state": OFF, "share": 100, "reason": "Nobody has decided yet what the chat does with it."}
            step = p.effective(r)
            f = _Figures(p, step, found.get((action, m), {}))
            halted = bool(stops.of(stopped, "action", action, m))
            if (notice := _notice(p, f, plans.get((action, m)))) and not halted:
                notices.append({**notice, "stop": _may(who, "stop", p)})
            cells[m] = {"state": step[0], "says": p.called(*step), "figure": f.short(), "reason": r["reason"], "stopped": halted}
        card = c.cards["action"][action]
        rows.append({"id": action, "name": card["name"], "department": c.cards["department"][card["_dep"]]["name"], "says": _exceptions(c, action, there), "cells": cells, "stop": any(_may(who, "stop", _Place(c, action, m)) for m in there)})
    return {"markets": {m: x["name"] for m, x in markets.items()}, "actions": rows, "notices": notices, "waiting": [{k: v for k, v in x.items() if k != "at_"} for x in pending(db, company, who)],
            "moves": people.somewhere(who, "move_phase"), "anybody": any(people.somewhere(x, "move_phase") for x in people.staff(db, company))}


# ---- One action in one country

def _steps(p, plan):
    """The phases of a plan, for the page."""
    return [{**x, "says": p.called(x["state"], x["share"])} for x in plan["phases"]]


def _shown(db, company, p, plan, who, names):
    """A plan, with who has signed it and who still can."""
    signed = db.all("select * from plan_signature where plan = %s order by position", plan["id"])
    _, able = signing.for_autonomy(len(plan["needed"]), people.staff(db, company), (plan["author"],), [("autonomy", p.department, (p.market,), None)], plan["needed"])
    left = [x for n, x in enumerate(able, 1) if n not in {s["position"] for s in signed}]
    gone = {s["person"] for s in signed}
    return {"id": plan["id"], "phases": _steps(p, plan), "stop_when": [{"id": k, "name": name, "most": plan["stop_when"][k]} for k, name in LIMITS.items()], "reason": plan["reason"], "by": names.get(plan["author"], plan["author"]), "at": plan["at"].isoformat(),
            "signed": [names.get(s["person"], s["person"]) for s in signed], "mine": plan["author"] == who.id, "can": plan["state"] == "pending" and who.id not in gone and any(who.id in x for x in left),
            "waits_for": [sorted("You" if id == who.id else names.get(id, id) for id in x if id not in gone) for x in left] if plan["state"] == "pending" else []}


def _conditions(p, f, plan, phase, days, halted, names):
    """What is needed to leave a phase, with how it is: [{name, says, ok}]. `ok` is None for what is not known, or is only told."""
    at, most, out = plan["phases"][phase], plan["stop_when"], []

    def add(name, says, ok):
        out.append({"name": name, "says": says, "ok": ok})
    if f.state != OFF:
        needed = max(at["cases"], COMPARED) if f.state == SHADOW else at["cases"]
        add("Cases", f"{f.cases} of {needed} needed", f.cases >= needed)
        add("Time", f"{days} {'day' if days == 1 else 'days'}, and {at['days']} needed", days >= at["days"])
    if f.state == SHADOW:
        add("Compared", f"{f.shadow()}. {f.different} different, {f.apart} not comparable", None)
    if f.state == CHAT:
        for k in ("not_applied", "corrected"):
            n = getattr(f, k)
            add(LIMITS[k], "Not known: the app does not say what the customer signed" if n is None else f"{n} of {f.cases}. The maximum is {most[k]}", None if n is None else n <= most[k])
    if f.state != OFF:
        left = f.complaints - f.solved
        add(LIMITS["complaints"], f"{f.complaints}{', solved' if f.complaints and not left else f', {left} not solved' if left else ''}. The maximum is {most['complaints']}", f.complaints <= most["complaints"] and not left)
    if halted:
        add("Stopped", f"Somebody has stopped it in {p.country}", False)
    if rank(plan["phases"][phase + 1]["state"], plan["phases"][phase + 1]["share"]) > top(p.does):
        add("Level", f"Its level is now {p.level}, so {DOES['person']}", False)
    add("Plan", f"Approved by {people.listed(names)}", True)
    return out


NOW = "select a.*, extract(epoch from now() - since) / 86400 as days from autonomy a where company = %s and action = %s and market = %s"


def _now(c, p, company, lock=False):
    """Its row, with the whole days that it has been there."""
    found = c.execute(NOW + (" for update" if lock else ""), (company, p.action, p.market)).fetchone()
    return {**found, "days": int(found["days"])} if found else {**row(c, company, p.action, p.market), "days": 0}


def _next(c, db, company, p, now, names):
    """The next phase of the plan that it follows, with what it needs, or nothing if there is none."""
    plan = now["plan"] and c.execute("select * from autonomy_plan where id = %s and state = 'active'", (now["plan"],)).fetchone()
    if not plan or now["phase"] + 1 >= len(plan["phases"]):
        return None
    f = _Figures(p, p.effective(now), figures(c, company, p.action, p.market).get((p.action, p.market), {}))
    signed = [names.get(s["person"], s["person"]) for s in c.execute("select person from plan_signature where plan = %s order by position", (plan["id"],)).fetchall()]
    halted = stops.of(stops.active(lambda *a: c.execute(a[0], a[1:]).fetchall(), company), "action", p.action, p.market)
    conditions, to = _conditions(p, f, plan, now["phase"], now["days"], halted, signed), plan["phases"][now["phase"] + 1]
    return {"plan": plan["id"], "phase": now["phase"] + 1, "state": to["state"], "share": to["share"], "says": p.called(to["state"], to["share"]), "conditions": conditions, "ok": all(x["ok"] is not False for x in conditions),
            "missing": [x["name"].lower() for x in conditions if x["ok"] is False]}


def _history(db, company, p, names):
    rows = db.all("select * from record where company = %s and about_kind = 'autonomy' and about_id = %s and body->>'market' = %s order by id desc limit 50", company, p.action, p.market)
    return [{"by": names.get(r["person"], r["person"]), "what": r["what"], "at": r["at"].isoformat(), "from": r["body"].get("from"), "to": r["body"].get("to"), "why": r["body"].get("why")} for r in rows]


def get(db, company, who, given):
    """One action in one country: where it is, whether it can move on, the way back, its plans and what was done."""
    people.need(who, "read")
    c = _company(db, company)
    p, names = _place(c, given), drafts._names(db, company)
    with db.tx() as t:
        now = _now(t, p, company)
        found = figures(t, company, p.action, p.market).get((p.action, p.market), {})
        next_ = _next(t, db, company, p, now, names)
    step = p.effective(now)
    f, here = _Figures(p, step, found), rank(*step)
    active = db.one("select * from autonomy_plan where company = %s and action = %s and market = %s and state = 'active'", company, p.action, p.market)
    waits = db.one("select * from autonomy_plan where company = %s and action = %s and market = %s and state = 'pending'", company, p.action, p.market)
    refused = db.one("select * from autonomy_plan where company = %s and action = %s and market = %s order by id desc limit 1", company, p.action, p.market)
    notice, halted = _notice(p, f, active), bool(stops.of(stops.active(db.all, company), "action", p.action, p.market))
    needed, able = signers(db, company, p, who.id)
    moves = _may(who, "move_phase", p)
    return {"action": p.action, "name": p.name, "market": p.market, "country": p.country, "markets": {m: c.info["markets"][m]["name"] for m in _actions(c)[p.action]}, "department": c.cards["department"][p.department]["name"],
            "level": _exceptions(c, p.action, _actions(c)[p.action]), "state": step[0], "share": step[1], "says": p.called(*step), "figure": f.short(), "reason": now["reason"], "since": now["since"] and now["since"].isoformat(),
            "by": names.get(now["by"]) if now["by"] else None, "stopped": halted, "notice": None if halted else notice and notice["says"], "next": next_, "phase": now["phase"],
            "back": [{"state": s, "share": n, "says": p.called(s, n)} for s, n in reversed(STEPS) if rank(s, n) < here],
            "steps": [{"state": s, "share": n, "says": p.called(s, n)} for s, n in STEPS if here <= rank(s, n) <= top(p.does)], "compared": COMPARED,
            "plan": active and _shown(db, company, p, active, who, names), "pending": waits and _shown(db, company, p, waits, who, names),
            "rejected": {"by": names.get(refused["decided_by"], refused["decided_by"]), "why": refused["why_not"], "at": refused["decided_at"].isoformat()} if refused and refused["state"] == "rejected" and refused["author"] == who.id else None,
            "signers": [sorted(names.get(id, id) for id in x) for x in able] if moves and signing._fits([list(x) for x in able]) else [], "can": {"move": moves, "back": _goes_back(who, p), "stop": _may(who, "stop", p)}, "history": _history(db, company, p, names)}


# ---- Writing a plan

def _whole(given, name, says):
    value = given.get(name) if isinstance(given, dict) else None
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= MOST[name]:
        raise Mistake(f"{says} has to be a whole number, from 0 to {MOST[name]:,}.", name)
    return value


def _phases(p, now, given):
    """The phases that somebody has written, checked: from where it is now to more and more, and never more than its level allows."""
    asked = given.get("phases")
    if not isinstance(asked, list) or not all(isinstance(x, dict) and (x.get("state"), x.get("share", 100)) in STEPS for x in asked):
        raise Mistake(drafts.ODD, "phases")
    steps = [(x["state"], x.get("share", 100)) for x in asked]
    if len(steps) < 2:
        raise Mistake("Choose at least one phase after the one of now.", "phases")
    if steps[0] != p.effective(now):
        raise Changed(f"It is now in “{p.called(*p.effective(now))}”, so the plan has to begin there. Look at it again.")
    if any(rank(*a) >= rank(*b) for a, b in zip(steps, steps[1:], strict=False)):
        raise Mistake("Each phase has to go further than the one before.", "phases")
    if rank(*steps[-1]) > top(p.does):
        raise Mistake(f"Its level in {p.country} is {p.level}, so {DOES['person']}. It never goes beyond “Person”.", "phases")
    out = []
    for n, (x, (state, share)) in enumerate(zip(asked, steps, strict=True)):
        last = n == len(steps) - 1
        cases, days = (0, 0) if last or state == OFF else (_whole(x, "cases", f"The cases of “{p.called(state, share)}”"), _whole(x, "days", f"The days of “{p.called(state, share)}”"))
        if state == SHADOW and not last and cases < COMPARED:
            raise Mistake(f"Shadow needs {COMPARED} cases at least. With fewer, the comparison proves little.", "phases")
        out.append({"state": state, "share": share, "cases": cases, "days": days})
    return out


def _turn(c, company, p):
    """Two changes of the same action in the same country take turns."""
    c.execute("select pg_advisory_xact_lock(7268, hashtext(%s))", (f"{company} {p.action} {p.market}",))


def _need(allowed):
    if not allowed:
        raise NotAllowed(people.NO)


def propose(db, company, who, given):
    """Asks for a plan to be signed. Until then, and also after it, customers get the same: what is signed is the way, and moving along it is done by a person."""
    p = _place(_company(db, company), given)
    _need(_may(who, "move_phase", p))
    reason = signing._said(given, "reason", "Say why. Whoever signs will read it, and it stays in the history.")
    limits = {k: _whole(given.get("stop_when"), k, f"“{name}”") for k, name in LIMITS.items()}
    with db.tx() as c:
        _turn(c, company, p)
        phases = _phases(p, _now(c, p, company), given)
        if c.execute("select 1 from autonomy_plan where company = %s and action = %s and market = %s and state = 'pending'", (company, p.action, p.market)).fetchone():
            raise Changed("Another plan already waits for a signature. It has to be decided or withdrawn first.")
        needed, able = signers(db, company, p, who.id)
        if not signing._fits([list(x) for x in able]):
            raise Mistake("There are not enough people to sign it. Ask the access administrator for another person.")
        id = c.execute("insert into autonomy_plan (company, action, market, phases, stop_when, needed, author, reason) values (%s, %s, %s, %s, %s, %s, %s, %s) returning id",
                       (company, p.action, p.market, as_jsonb(phases), as_jsonb(limits), as_jsonb(needed), who.id, reason)).fetchone()["id"]
        people.note(c, company, who, "asked for a plan of autonomy", "autonomy", p.action, {"market": p.market, "plan": id, "why": reason})
    return get(db, company, who, given)


def _waiting(c, company, given):
    plan = c.execute("select * from autonomy_plan where company = %s and id = %s for update", (company, number(given, "plan"))).fetchone()
    if not plan:
        raise Mistake("There is no such plan.", "plan")
    if plan["state"] != "pending":
        raise Changed(OVER[plan["state"]])
    return plan


def sign(db, company, who, given):
    """Another person decides on a plan. Never whoever wrote it."""
    decision = one_of(given, "decision", DECISIONS, drafts.ODD)
    if not decision:
        raise Mistake(drafts.ODD, "decision")
    why, c_ = signing._said(given, "reason", decision == "reject" and "Say why. Whoever wrote it will read it."), _company(db, company)
    found = db.one("select action, market from autonomy_plan where company = %s and id = %s", company, number(given, "plan"))
    if not found:
        raise Mistake("There is no such plan.", "plan")
    p = _place(c_, found)
    with db.tx() as c:
        _turn(c, company, p)
        plan = _waiting(c, company, given)
        if plan["author"] == who.id:
            raise NotAllowed("You wrote this plan, so somebody else signs it.")
        signed = {r["position"]: r["person"] for r in c.execute("select position, person from plan_signature where plan = %s", (plan["id"],)).fetchall()}
        if who.id in signed.values():
            raise Changed("You have already signed it. Somebody else has to sign too.")
        _, able = signing.for_autonomy(len(plan["needed"]), people.staff(db, company), (plan["author"],), [("autonomy", p.department, (p.market,), None)], plan["needed"])
        left = {n: [id for id in x if id not in signed.values()] for n, x in enumerate(able, 1) if n not in signed}
        mine = [n for n, x in left.items() if who.id in x]
        if not mine:
            names = drafts._names(db, company)
            raise NotAllowed(f"You cannot sign this plan. It is for: {'; '.join(people.listed([names.get(id, id) for id in x]) for x in left.values() if x) or 'nobody now'}.")
        to = p.called(plan["phases"][-1]["state"], plan["phases"][-1]["share"])
        if decision == "reject":
            c.execute("update autonomy_plan set state = 'rejected', decided_by = %s, decided_at = now(), why_not = %s where id = %s", (who.id, why, plan["id"]))
        else:
            now = _now(c, p, company, lock=True)
            _phases(p, now, plan)      # where it is, or its level, may have changed since it was written
            place = next((n for n in mine if signing._fits([[id for id in x if id != who.id] for k, x in left.items() if k != n])), mine[0])      # whoever could sign in two places takes the one that leaves the rest possible
            c.execute("insert into plan_signature (plan, position, person, as_key) values (%s, %s, %s, %s)", (plan["id"], place, who.id, able[place - 1][who.id]))
            if len(signed) + 1 == len(plan["needed"]):
                c.execute("update autonomy_plan set state = 'replaced' where company = %s and action = %s and market = %s and state = 'active'", (company, p.action, p.market))
                c.execute("update autonomy_plan set state = 'active', decided_by = %s, decided_at = now() where id = %s", (who.id, plan["id"]))
                _put(c, company, p, *p.effective(now), now["reason"], plan["id"], 0, now["by"] or who.id, now["since"])
        people.note(c, company, who, DECISIONS[decision], "autonomy", p.action, {"market": p.market, "plan": plan["id"], "to": to, **({"why": why} if why else {})})
    return get(db, company, who, found)


def withdraw(db, company, who, given):
    with db.tx() as c:
        plan = _waiting(c, company, given)
        if plan["author"] != who.id:
            raise NotAllowed("Only whoever wrote this plan can withdraw it.")
        c.execute("update autonomy_plan set state = 'withdrawn', decided_by = %s, decided_at = now() where id = %s", (who.id, plan["id"]))
        people.note(c, company, who, "withdrew a plan of autonomy", "autonomy", plan["action"], {"market": plan["market"], "plan": plan["id"]})
    return get(db, company, who, plan)


# ---- Moving on, and going back

def _put(c, company, p, state, share, reason, plan, phase, by, since=None):
    """Where it is from now on. The chat reads it before the next action."""
    c.execute("""insert into autonomy (company, action, market, state, share, reason, plan, phase, by, since) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, coalesce(%s, now()))
                 on conflict (company, action, market) do update set state = excluded.state, share = excluded.share, reason = excluded.reason, plan = excluded.plan, phase = excluded.phase, by = excluded.by, since = excluded.since""",
              (company, p.action, p.market, state, share, reason, plan, phase, by, since))


def move(db, company, who, given):
    """To the next phase of its plan, and only to that one, if everything that the plan asks for is met now. The page may be from some minutes ago, so all of it is looked at again."""
    p, names, asked = _place(_company(db, company), given), drafts._names(db, company), (number(given, "plan"), number(given, "phase"))
    _need(_may(who, "move_phase", p))
    with db.tx() as c:
        _turn(c, company, p)
        now = _now(c, p, company, lock=True)
        next_ = _next(c, db, company, p, now, names)
        if not next_ or (next_["plan"], next_["phase"]) != asked:
            raise Changed(STALE if now["plan"] else "There is no approved plan that goes further. It needs one, signed by another person.")
        if not next_["ok"]:
            raise Mistake("It cannot move on yet. " + " ".join(f"{x['name']}: {x['says']}." for x in next_["conditions"] if x["ok"] is False))
        _put(c, company, p, next_["state"], next_["share"], "", next_["plan"], next_["phase"], who.id)
        people.note(c, company, who, "moved an action to its next phase", "autonomy", p.action, {"market": p.market, "from": p.called(*p.effective(now)), "to": next_["says"], "plan": next_["plan"]})
    return get(db, company, who, given)


def back(db, company, who, given):
    """To any step before, at once and without anybody's permission. If its plan has that phase, it goes on from there; if not, it needs another plan to grow again."""
    p, to = _place(_company(db, company), given), (given.get("state"), given.get("share", 100))
    if not isinstance(to[0], str) or to not in STEPS:
        raise Mistake(drafts.ODD, "state")
    if not _goes_back(who, p):
        raise NotAllowed(people.NO)
    why = signing._said(given, "reason", to[0] == OFF and "Say why it is turned off. Everybody who looks at the page will read it.")
    with db.tx() as c:
        _turn(c, company, p)
        now = _now(c, p, company, lock=True)
        here = p.effective(now)
        if rank(*to) >= rank(*here):
            raise Changed(f"It is already in “{p.called(*here)}”.")
        plan = now["plan"] and c.execute("select * from autonomy_plan where id = %s and state = 'active'", (now["plan"],)).fetchone()
        phase = next((n for n, x in enumerate(plan["phases"]) if (x["state"], x["share"]) == to), None) if plan else None
        if plan and phase is None:
            c.execute("update autonomy_plan set state = 'replaced' where id = %s", (plan["id"],))
        _put(c, company, p, *to, why, plan["id"] if phase is not None else None, phase, who.id)
        people.note(c, company, who, "took an action back to an earlier phase", "autonomy", p.action, {"market": p.market, "from": p.called(*here), "to": p.called(*to), **({"why": why} if why else {})})
    return get(db, company, who, given)


def reason(db, company, who, given):
    """Why it is where it is, when there is time to write it."""
    p, why = _place(_company(db, company), given), signing._said(given, "reason", "Write the reason.")
    _need(_goes_back(who, p))
    with db.tx() as c:
        _turn(c, company, p)
        if not c.execute("update autonomy set reason = %s where company = %s and action = %s and market = %s", (why, company, p.action, p.market)).rowcount:
            raise Mistake("Nobody has decided anything about it yet.")
        people.note(c, company, who, "wrote why an action is where it is", "autonomy", p.action, {"market": p.market, "why": why})
    return get(db, company, who, given)


# ---- For the inbox

def pending(db, company, who):
    """The plans that wait for a signature. One about an action that is no longer there waits for nobody."""
    c, names = _company(db, company), drafts._names(db, company)
    there = _actions(c)
    for plan in db.all("select * from autonomy_plan where company = %s and state = 'pending' order by id", company):
        if plan["market"] in there.get(plan["action"], ()):
            p = _Place(c, plan["action"], plan["market"])
            x = _shown(db, company, p, plan, who, names)
            yield {"id": plan["id"], "action": p.action, "market": p.market, "title": f"{p.name} in {p.country}: up to “{x['phases'][-1]['says']}”", "by": x["by"], "at": x["at"], "at_": plan["at"], "mine": x["mine"], "can": x["can"], "waits_for": x["waits_for"], "signed": x["signed"]}


def rejected(db, company, who, since):
    """Those of this person that somebody has rejected since a day."""
    c, names = _company(db, company), drafts._names(db, company)
    for r in db.all("select * from autonomy_plan where company = %s and author = %s and state = 'rejected' and decided_at::date > %s order by decided_at desc", company, who.id, since):
        if r["market"] in _actions(c).get(r["action"], ()):
            p = _Place(c, r["action"], r["market"])
            yield {"id": r["id"], "action": p.action, "market": p.market, "title": f"{p.name} in {p.country}: up to “{p.called(r['phases'][-1]['state'], r['phases'][-1]['share'])}”", "by": names.get(r["decided_by"], r["decided_by"]), "reason": r["why_not"], "at": r["decided_at"].isoformat()}


CALLS = {"autonomy_list": list_, "autonomy_get": get, "autonomy_propose": propose, "autonomy_sign": sign, "autonomy_withdraw": withdraw, "autonomy_move": move, "autonomy_back": back, "autonomy_reason": reason}
