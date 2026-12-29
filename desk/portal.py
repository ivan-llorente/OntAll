"""What the home page says: the two products, a rule that both of them follow and what waits for whoever is signed in.
Everybody can open it, also without having said who they are, so only a rule that customers are told leaves here."""
from assistant.loading import check
from flows import cards
from flows.planning import PROGRAM, Case, Planner

from . import cases, flows, inbox, people, second


def _with_example(db, company):
    """This company if its flows have the example of the home page. If not, another one that has it."""
    def has(x):
        return cards.there(x) and "home" in cards.settings(x)
    if has(company):
        return company
    rows = db.all("select company from release where active and company not like '%%~check' order by company")
    return next((r["company"] for r in rows if has(r["company"])), None)


def _in_a_country(desk, example, market):
    """What the rule says there, what the assistant answers with it and how far the flow gets. The gate and the planner say it, as with a real case."""
    here, flow = check.in_market(desk.cards, market), desk.cards["concept"][example["flow"]]
    rule, world = here["policy"][example["policy"]], {kind: {"?": {"owner": "?", "market": market, "name": "?", **thing}} for kind, thing in example["things"].items()}
    team = {"department": flow["_dep"], "market": market}      # of the example too: whoever works there today does not change what the page explains
    staff = {PROGRAM: {**desk.settings["program"], "id": PROGRAM, "name": "The program", "kind": "program", **team}, "?": {**example["person"], "id": "?", "name": "?", "kind": "person", **team}}
    facts = {**dict.fromkeys(flow["data"]), **{kind: "?" for kind in flow.get("about") or []}, "owner": "?"}
    if "registered_by" in facts:
        facts["registered_by"] = "?"
    planner = Planner(desk.model, desk.cards, Case("?", flow["id"], market, facts, "?", "basic"), world, staff, [])
    way, holds = planner.plan(), all(check.holds(c, example["things"]) for c in rule["checks"])
    stopped = next(({"name": a["name"], "says": says} for a, _, says in planner.obstacles()), None) if way is None else None
    return {"id": market, "name": desk.markets[market], "says": rule["rule"], "holds": holds, "answer": example["if_so"] if holds else rule["if_fails"], "stopped": stopped,
            "way": [{"name": s.action["name"] if s.action else "The customer proves who they are", "actor": "code" if s.who == PROGRAM else "person"} for s in way or []]}


def _rule(desk):
    """The example of the company: one rule and one invented order, in the two products."""
    example = desk.settings["home"]
    return {"asks": example["asks"], "flow": desk.flows[example["flow"]]["name"], "countries": [_in_a_country(desk, example, m) for m in desk.markets]}


def _waiting(db, company, who):
    """How much waits for this person, in the two products. What they may not open is not here."""
    found = []
    if people.somewhere(who, "handle_case"):
        mine = [c for c in flows.CALLS["flows_list"](db, company, who, {})["cases"] if c["yours"]]
        found += [{"product": "flows", "page": "flows", "name": "Flow cases", "n": len(mine)}] if cards.there(company) else []
        found.append({"product": "assistant", "page": "cases", "name": "Cases of customers", "n": cases.list_(db, company, who, {})["totals"]["mine"]})
    if people.somewhere(who, "sign_second"):
        found.append({"product": "assistant", "page": "signatures", "name": "Second signatures", "n": len(second.list_(db, company, who, {})["signatures"])})
    if any(people.somewhere(who, verb) for verb in ("sign_as_owner", "sign_as_market", "sign_as_risk", "sign_as_actions", "sign_language")):
        found.append({"product": "assistant", "page": "inbox", "name": "Changes to sign", "n": inbox.list_(db, company, who, {})["totals"]["sign"]})
    return found


def portal(db, company, who, given):
    example = _with_example(db, company)
    desk = flows.Desk(db, example, who) if example else None
    return {"flows": desk and {"company": example, "rule": _rule(desk),
                               "name": db.one("select d.body->>'name' as name from document d join release r on r.id = d.release where r.company = %s and r.active and d.name = 'company'", example)["name"]},
            "waiting": _waiting(db, company, who) if who else []}


CALLS = {"portal": portal}
